"""Detector = hàm thuần (không mạng, không I/O): DetectContext -> Signal | None."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import cached_property

from .._urlfeat import BRANDS, TOKEN_ONLY_BRANDS
from ..models import FetchResult, InputModel, PageModel, Signal
from ..table import SignalTable
from ..text import squash, tokens


@dataclass(frozen=True)
class DetectContext:
    url: str
    final_url: str
    fetch: FetchResult
    page: PageModel | None
    reg_domain: str
    final_reg_domain: str
    is_platform: bool
    table: SignalTable
    # Trang đích nằm trên tên miền tin cậy (tier2.is_trusted; trang con *.web.app, *.github.io… không tin cậy).
    # Ô mật khẩu, mã JS, form trên đó là của chính chủ (đăng nhập Google/GitHub), không phải của kẻ gian.
    final_trusted: bool = False

    # --- tiện ích dùng chung, tính một lần -------------------------------------------
    @cached_property
    def password_inputs(self) -> tuple[InputModel, ...]:
        if self.page is None:
            return ()
        return tuple(i for i in self.page.all_inputs() if i.type == "password")

    @cached_property
    def sensitive_hits(self) -> tuple[str, ...]:
        """Loại thông tin nhạy cảm mà trang hỏi (theo nhãn trong signals.json)."""
        if self.page is None:
            return ()
        hits: list[str] = []
        stacks = [i.haystack() for i in self.page.all_inputs()]
        for what, pats in self.table.sensitive_fields.items():
            if any(_has_phrase(h, p) for h in stacks for p in pats):
                hits.append(what)
        return tuple(hits)

    @cached_property
    def claimed_brand(self) -> str | None:
        """Thương hiệu trang TỰ XƯNG (khớp chính xác trên title, alt ảnh, 2 KB chữ đầu)."""
        if self.page is None:
            return None
        head = " ".join((self.page.title, " ".join(self.page.img_alts), self.page.text[:2048]))
        toks = set(tokens(head))
        title_sq = squash(self.page.title + " " + " ".join(self.page.img_alts))
        for b in BRANDS:
            if b in TOKEN_ONLY_BRANDS:
                if b in toks:
                    return b
            elif b in toks or b in title_sq:
                return b
        return None

    @property
    def asks_secrets(self) -> bool:
        return bool(self.password_inputs or self.sensitive_hits)


def _has_phrase(haystack: str, phrase: str) -> bool:
    """Khớp cụm từ theo ranh giới từ (đã fold). 'pin' không khớp 'shipping'."""
    if not haystack:
        return False
    h = " " + " ".join(tokens(haystack)) + " "
    p = " " + " ".join(tokens(phrase)) + " "
    if p in h:
        return True
    # tên trường kiểu camelCase / gạch dưới đã bị tokens tách; thử thêm bản squash cho cụm nhiều từ
    return len(p.split()) > 1 and squash(phrase) in squash(haystack)


Detector = Callable[[DetectContext], Signal | None]
# Chạy SAU detector luật cứng, nhận các tín hiệu đã có (prior) để gating theo cấu trúc.
PostDetector = Callable[[DetectContext, Sequence[Signal]], Sequence[Signal]]

from . import brand, content, forms, script, semantic, transport  # noqa: E402

DETECTORS: tuple[Detector, ...] = (
    transport.redirect_cross, transport.redirect_chain, transport.download, transport.tls_invalid,
    forms.password_form, forms.sensitive_field, forms.form_exfil, forms.http_plain_form,
    script.telegram_exfil, script.obfuscated_js,
    brand.brand_mismatch, brand.hotlink_brand,
    content.lure_vi, content.fullpage_iframe,
)
POST_DETECTORS: tuple[PostDetector, ...] = (semantic.semantic,)
