"""SandboxInspector: điều phối policy → cache → fetch → parse → detectors → scorer.

Không bao giờ ném lỗi ra ngoài: lỗi nào cũng thành verdict giữ nguyên điểm/mức gốc.
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor

from . import extractor, policy, scorer
from urllib.parse import urlsplit

from ._urlfeat import host_of, is_platform_or_shortener, reg_of
from .cache import VerdictCache
from .detectors import DETECTORS, POST_DETECTORS, DetectContext, Detector, PostDetector
from .fetcher import SafeFetcher
from .models import FetchError, FetchResult, SandboxVerdict, Signal
from .table import SignalTable, load_table

log = logging.getLogger("chotto.sandbox")
MAX_SHOWN_REASONS = 3

# rescore(url) -> điểm của các tầng cũ cho URL đích (dùng khi link chuyển hướng sang tên miền khác).
Rescore = Callable[[str], int]


class SandboxInspector:
    def __init__(self, *, rescore: Rescore | None = None,
                 thresholds: Mapping[str, int] = scorer.DEFAULT_THRESHOLDS,
                 is_trusted: Callable[[str], bool] = lambda _host: False,
                 fetcher: SafeFetcher | None = None, cache: VerdictCache | None = None,
                 table: SignalTable | None = None, detectors: Sequence[Detector] = DETECTORS,
                 post_detectors: Sequence[PostDetector] = POST_DETECTORS,
                 enabled: bool = True, min_score: int = policy.DEFAULT_MIN_SCORE, max_workers: int = 2) -> None:
        self.rescore = rescore
        self.thresholds = dict(thresholds)
        self.is_trusted = is_trusted
        self.fetcher = fetcher or SafeFetcher()
        self.cache = cache
        self.table = table or load_table()
        self.detectors = tuple(detectors)
        self.post_detectors = tuple(post_detectors)
        self.enabled = enabled
        self.min_score = min_score
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="chotto-sandbox")
        self._inflight: dict[str, Future[SandboxVerdict]] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ công khai
    def inspect(self, url: str, base_score: int, base_level: str = "SAFE") -> SandboxVerdict:
        t0 = time.monotonic()
        try:
            return self._inspect(url, base_score, base_level, t0)
        except Exception:  # an toàn tuyệt đối: sandbox hỏng không được làm hỏng luồng chính
            log.exception("sandbox lỗi, giữ kết quả gốc")
            return self._passthrough(base_score, base_level, "internal_error", t0)

    def submit(self, url: str, base_score: int, base_level: str = "SAFE") -> Future[SandboxVerdict]:
        """Chạy nền. Hai lần bấm cùng một link trong lúc đang tải chỉ tải một lần."""
        with self._lock:
            fut = self._inflight.get(url)
            if fut is not None:
                return fut
            fut = self._pool.submit(self.inspect, url, base_score, base_level)
            self._inflight[url] = fut
        fut.add_done_callback(lambda _f: self._forget(url))
        return fut

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
        if self.cache is not None:
            self.cache.close()

    # ------------------------------------------------------------------ nội bộ
    def _forget(self, url: str) -> None:
        with self._lock:
            self._inflight.pop(url, None)

    def _passthrough(self, base: int, level: str, why: str, t0: float) -> SandboxVerdict:
        return SandboxVerdict(ran=False, skipped_reason=why, base_score=base, redirect_score=None,
                              sandbox_points=0, final_score=base, level=level,
                              elapsed_ms=int((time.monotonic() - t0) * 1000))

    def _inspect(self, url: str, base: int, base_level: str, t0: float) -> SandboxVerdict:
        why = policy.skip_reason(url, base, base_level, thresholds=self.thresholds, is_trusted=self.is_trusted,
                                 enabled=self.enabled, min_score=self.min_score)
        if why is not None:
            return self._passthrough(base, base_level, why, t0)
        if self.cache is not None:
            hit = self.cache.get(url)
            if hit is not None:
                return self._rebase(hit, base, base_level)

        fetch = self.fetcher.fetch(url)
        final_url = fetch.final_url or url
        page = None
        if fetch.text and fetch.content_type in ("text/html", "application/xhtml+xml"):
            try:
                page = extractor.parse(fetch.text, final_url)
            except Exception:
                log.exception("parse HTML lỗi")
        web_final = urlsplit(final_url).scheme.lower() in ("http", "https")
        # Đích là deep link mở app (zalo://…): không phải chuyển sang trang web khác, không chấm lại.
        final_reg = reg_of(final_url) if web_final else reg_of(url)
        final_trusted = False
        if web_final:  # is_trusted đã trả False cho trang con *.web.app, *.github.io…
            try:
                final_trusted = bool(self.is_trusted(host_of(final_url)))
            except Exception:
                log.exception("is_trusted lỗi")
        ctx = DetectContext(url=url, final_url=final_url, fetch=fetch, page=page, reg_domain=reg_of(url),
                            final_reg_domain=final_reg,
                            is_platform=is_platform_or_shortener(final_url) if web_final else False,
                            table=self.table, final_trusted=final_trusted)
        signals: list[Signal] = []
        for det in self.detectors:
            try:
                sig = det(ctx)
            except Exception:
                log.exception("detector %s lỗi", getattr(det, "__name__", det))
                continue
            if sig is not None:
                signals.append(sig)
        prior = tuple(signals)
        for post in self.post_detectors:
            try:
                signals.extend(post(ctx, prior))
            except Exception:
                log.exception("detector %s lỗi", getattr(post, "__name__", post))
        if fetch.error is not None and fetch.error is not FetchError.TLS_ERROR and not signals:
            signals.append(self.table.make("SB_UNREACHABLE", fetch.error.value))

        redirect_score = None
        if ctx.final_reg_domain and ctx.final_reg_domain != ctx.reg_domain and self.rescore is not None:
            try:
                redirect_score = int(self.rescore(final_url))
            except Exception:
                log.exception("chấm lại URL đích lỗi")
        verdict = self._build(base, base_level, redirect_score, signals, fetch, final_url, t0)
        if self.cache is not None:
            self.cache.put(url, verdict)
        return verdict

    def _build(self, base: int, base_level: str, redirect_score: int | None, signals: list[Signal],
               fetch: FetchResult, final_url: str, t0: float) -> SandboxVerdict:
        pts = scorer.sandbox_points(signals, self.table.cap)
        final = scorer.combine(base, redirect_score, pts)
        level = scorer.max_level(base_level, scorer.level_for(final, self.thresholds))
        shown = sorted((s for s in signals if s.points > 0 or s.code == "SB_REDIRECT_CROSS"),
                       key=lambda s: -s.points)[:MAX_SHOWN_REASONS]
        if not shown and fetch.error is not None:
            shown = [s for s in signals if s.code == "SB_UNREACHABLE"]
        return SandboxVerdict(
            ran=True, skipped_reason=None, base_score=base, redirect_score=redirect_score, sandbox_points=pts,
            final_score=final, level=level, signals=tuple(signals), reasons=tuple(s.reason for s in shown),
            final_url=final_url, fetch_error=fetch.error.value if fetch.error else None,
            elapsed_ms=int((time.monotonic() - t0) * 1000))

    def _rebase(self, hit: SandboxVerdict, base: int, base_level: str) -> SandboxVerdict:
        """Kết quả cache được tính trên điểm gốc cũ; tính lại theo điểm gốc lần này."""
        final = scorer.combine(base, hit.redirect_score, hit.sandbox_points)
        level = scorer.max_level(base_level, scorer.level_for(final, self.thresholds))
        return SandboxVerdict(
            ran=True, skipped_reason=None, base_score=base, redirect_score=hit.redirect_score,
            sandbox_points=hit.sandbox_points, final_score=final, level=level, signals=hit.signals,
            reasons=hit.reasons, final_url=hit.final_url, fetch_error=hit.fetch_error, elapsed_ms=0,
            from_cache=True)
