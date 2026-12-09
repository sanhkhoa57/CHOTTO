"""Nối sandbox vào Chotto Desktop.

Hợp đồng với chotto/service/handler.py: `LinkHandler.sandbox: Callable[[Engine, Result], Result] | None`.
    apply_sandbox(engine, result) -> Result
- URL gốc lấy từ result.url. Trả về Result MỚI (dataclasses.replace), chỉ nâng điểm/mức, không bao giờ hạ.
- Tự quyết có chạy hay không (policy) và tự giới hạn thời gian (cfg "sandbox_deadline_s").
- Fail-open: lỗi bất kỳ thì trả nguyên `result`.
- Có mạng, tối đa ~6 s: gọi trong thread nền, KHÔNG gọi trên UI thread.

Cấu hình đọc từ engine.cfg (không cần thêm vào DEFAULTS):
    sandbox_enabled (True) · sandbox_min_score (10) · sandbox_deadline_s (6) · sandbox_user_agent
    sandbox_cache_path (mặc định $CHOTTO_DATA_DIR/sandbox_cache.sqlite3, không có thì cache trong RAM)
    sandbox_semantic_mode ("shadow"): off | shadow | on, xem semantic/runtime.py
    sandbox_semantic_shadow_path (mặc định $CHOTTO_DATA_DIR/semantic_shadow.sqlite3, không có thì không ghi)
"""
from __future__ import annotations

import dataclasses
import logging
import os
import threading
import weakref
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .cache import VerdictCache
from .fetcher import DEFAULT_UA, FetchLimits, SafeFetcher
from .inspector import SandboxInspector
from .models import SandboxVerdict
from .scorer import DEFAULT_THRESHOLDS, LEVEL_ORDER

if TYPE_CHECKING:
    from chotto.engine import Engine, Result

log = logging.getLogger("chotto.sandbox")
MAX_REASONS = 4  # bằng engine._MAX_REASONS
_KEEP_ZERO_POINT = ("SB_REDIRECT_CROSS",)

_inspectors: weakref.WeakKeyDictionary[Engine, SandboxInspector] = weakref.WeakKeyDictionary()
_lock = threading.Lock()


def _thresholds(engine: Engine) -> dict[str, int]:
    th = engine.rules.get("thresholds", {}) if isinstance(engine.rules, Mapping) else {}
    return {"friction": int(th.get("friction", DEFAULT_THRESHOLDS["friction"])),
            "high": int(th.get("high", DEFAULT_THRESHOLDS["high"]))}


def build_inspector(engine: Engine) -> SandboxInspector:
    cfg: Mapping[str, Any] = engine.cfg

    def rescore(url: str) -> int:
        # Chỉ Tầng 1 + AI + Tầng 2 (nhanh, không chờ Tầng 3) cho tên miền đích.
        res, _job = engine.inspect_fast(url)
        return int(res.score)

    def is_trusted(host: str) -> bool:
        from chotto.tier2 import is_trusted as _is_trusted
        return bool(_is_trusted(host, engine.rules))

    _configure_semantic(cfg)
    cache_path = cfg.get("sandbox_cache_path")
    if cache_path is None and os.environ.get("CHOTTO_DATA_DIR"):
        cache_path = Path(os.environ["CHOTTO_DATA_DIR"]) / "sandbox_cache.sqlite3"
    fetcher = SafeFetcher(user_agent=str(cfg.get("sandbox_user_agent", DEFAULT_UA)),
                          limits=FetchLimits(deadline_s=float(cfg.get("sandbox_deadline_s", 6.0))))
    return SandboxInspector(
        rescore=rescore, thresholds=_thresholds(engine), is_trusted=is_trusted, fetcher=fetcher,
        cache=VerdictCache(cache_path), enabled=bool(cfg.get("sandbox_enabled", True)),
        min_score=int(cfg.get("sandbox_min_score", 10)))


def _configure_semantic(cfg: Mapping[str, Any]) -> None:
    from .semantic import runtime
    from .semantic.shadow import ShadowLog

    runtime.set_mode(str(cfg.get("sandbox_semantic_mode", "shadow")))
    path = cfg.get("sandbox_semantic_shadow_path")
    if path is None and os.environ.get("CHOTTO_DATA_DIR"):
        path = Path(os.environ["CHOTTO_DATA_DIR"]) / "semantic_shadow.sqlite3"
    if runtime.get_mode() != "off" and path is not None and runtime.get_shadow_log() is None:
        runtime.set_shadow_log(ShadowLog(path))


def _inspector_for(engine: Engine) -> SandboxInspector:
    with _lock:
        ins = _inspectors.get(engine)
        if ins is None:
            ins = build_inspector(engine)
            _inspectors[engine] = ins
        return ins


def merge_verdict(result: Result, verdict: SandboxVerdict) -> Result:
    """Hàm thuần: ghép verdict vào result, không chạy mạng. Chỉ nâng."""
    if not verdict.ran:
        return result
    old_level = str(result.level)
    new_score = max(int(result.score), verdict.final_score)
    new_level = _max_level(old_level, verdict.level)
    new_signals = [s.as_engine_signal() for s in verdict.signals if s.points > 0 or s.code in _KEEP_ZERO_POINT]
    sb_reasons = [r for r in verdict.reasons if r not in result.reasons]
    if new_level != old_level:
        reasons = (sb_reasons + list(result.reasons))[:MAX_REASONS]  # sandbox làm đổi mức: lý do của nó lên đầu
    else:
        reasons = (list(result.reasons) + sb_reasons)[:MAX_REASONS]
    changes: dict[str, Any] = {
        "score": new_score, "level": new_level, "reasons": reasons,
        "signals": list(result.signals) + new_signals,
    }
    return dataclasses.replace(result, **changes)


def apply_sandbox(engine: Engine, result: Result) -> Result:
    try:
        ins = _inspector_for(engine)
        verdict = ins.inspect(result.url, int(result.score), str(result.level))
        if verdict.ran:
            log.info("sandbox %s: +%d => %d %s (%d ms)", verdict.final_url, verdict.sandbox_points,
                     verdict.final_score, verdict.level, verdict.elapsed_ms)
        return merge_verdict(result, verdict)
    except Exception:
        log.exception("apply_sandbox lỗi, giữ nguyên kết quả")
        return result


def _max_level(a: str, b: str) -> str:
    ia = LEVEL_ORDER.index(a) if a in LEVEL_ORDER else 0
    ib = LEVEL_ORDER.index(b) if b in LEVEL_ORDER else 0
    return LEVEL_ORDER[max(ia, ib)]
