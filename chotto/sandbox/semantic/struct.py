"""Đặc trưng CẤU TRÚC của trang cho đầu phân loại kết hợp (embedding ngữ nghĩa + tín hiệu luật cứng).

Model vẫn không đọc URL (FR-11), nhưng không còn phải đoán mò từ chữ: biết trang có ô mật khẩu, ô OTP,
form gửi ra ngoài… thì phân biệt được "nói về OTP" và "đòi OTP".

Dùng chung cho lúc chạy (features(ctx, prior)) và lúc xuất dữ liệu train (features_from_html), để hai bên
tính đặc trưng bằng CÙNG một code. Chỉ lấy tín hiệu đọc được từ HTML; bỏ tín hiệu phụ thuộc mạng lúc tải
(chuyển hướng, TLS, tải file) vì snapshot offline không có chúng.
Đổi danh sách => tăng STRUCT_VERSION và train lại.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING

from .page_text import is_search_input

if TYPE_CHECKING:
    from ..detectors import DetectContext
    from ..models import Signal

STRUCT_VERSION = 1
# Tín hiệu luật cứng đọc CẤU TRÚC (dùng cho gating). SB_LURE_VI đọc chữ, bài báo cảnh báo cũng có, nên không tính.
STRUCT_RULES = frozenset({"SB_PASSWORD_FORM", "SB_SENSITIVE_FIELD", "SB_FORM_EXFIL", "SB_HTTP_PLAIN_FORM",
                          "SB_TELEGRAM_EXFIL", "SB_OBFUSCATED_JS", "SB_BRAND_MISMATCH", "SB_HOTLINK_BRAND",
                          "SB_FULLPAGE_IFRAME", "SB_DOWNLOAD", "SB_TLS_INVALID", "SB_REDIRECT_CHAIN"})
RULE_CODES = ("SB_PASSWORD_FORM", "SB_SENSITIVE_FIELD", "SB_FORM_EXFIL", "SB_HTTP_PLAIN_FORM",
              "SB_TELEGRAM_EXFIL", "SB_OBFUSCATED_JS", "SB_BRAND_MISMATCH", "SB_HOTLINK_BRAND",
              "SB_LURE_VI", "SB_FULLPAGE_IFRAME")
FEATURE_NAMES = (("has_input", "has_password_input", "asks_secret", "claims_brand", "n_inputs_log")
                 + tuple(f"rule:{c}" for c in RULE_CODES))


_NOT_ASKING = ("hidden", "submit", "button", "image", "reset", "checkbox", "radio", "range", "color")


def _asking_inputs(ctx: DetectContext) -> int:
    """Số ô nhập "đòi thông tin" (bỏ hidden/nút/ô tìm kiếm)."""
    if ctx.page is None:
        return 0
    return sum(1 for i in ctx.page.all_inputs()
               if i.type not in _NOT_ASKING and not is_search_input(i.type, i.name, i.placeholder))


def has_inputs(ctx: DetectContext) -> bool:
    return _asking_inputs(ctx) > 0


def structured(ctx: DetectContext, prior: Sequence[Signal]) -> bool:
    """Gating: trang có ô nhập đòi thông tin, hoặc có tín hiệu luật cứng về cấu trúc."""
    return has_inputs(ctx) or any(s.points > 0 and s.code in STRUCT_RULES for s in prior)


def features(ctx: DetectContext, prior: Sequence[Signal]) -> tuple[float, ...]:
    codes = {s.code for s in prior if s.points > 0}
    n = _asking_inputs(ctx)
    base = (float(n > 0), float(bool(ctx.password_inputs)), float(bool(ctx.sensitive_hits)),
            float(ctx.claimed_brand is not None), min(1.0, math.log1p(n) / 3.0))
    return base + tuple(float(c in codes) for c in RULE_CODES)


def features_from_html(html: str, url: str, final_url: str | None = None) -> tuple[float, ...]:
    """Tính đặc trưng từ snapshot HTML (lúc xuất dữ liệu train), chạy đúng các detector luật cứng."""
    from types import MappingProxyType

    from .. import extractor
    from .._urlfeat import is_platform_or_shortener, reg_of
    from ..detectors import DETECTORS, DetectContext
    from ..models import FetchResult
    from ..table import load_table

    final = final_url or url
    fetch = FetchResult(requested_url=url, final_url=final, status=200, content_type="text/html",
                        headers=MappingProxyType({}), body=b"", text=html)
    try:
        page = extractor.parse(html, final)
    except Exception:
        page = None
    ctx = DetectContext(url=url, final_url=final, fetch=fetch, page=page, reg_domain=reg_of(url),
                        final_reg_domain=reg_of(final), is_platform=is_platform_or_shortener(final),
                        table=load_table())
    prior: list[Signal] = []
    for det in DETECTORS:
        try:
            sig = det(ctx)
        except Exception:
            continue
        if sig is not None:
            prior.append(sig)
    return features(ctx, prior)
