from __future__ import annotations

from urllib.parse import urlsplit

from .._urlfeat import reg_of
from ..models import Signal
from . import DetectContext


def _official_for_brand(ctx: DetectContext) -> bool:
    b = ctx.claimed_brand
    return bool(b and ctx.final_reg_domain in ctx.table.brand_domains.get(b, ()))


def password_form(ctx: DetectContext) -> Signal | None:
    """Ô mật khẩu chỉ đáng ngờ khi có bối cảnh: tự xưng thương hiệu không chính chủ,
    trang tự dựng trên nền tảng host, hoặc link đã chuyển hướng sang tên miền khác.
    Trang đăng nhập bình thường của một web bất kỳ KHÔNG bị cộng điểm (tránh báo nhầm)."""
    if not ctx.password_inputs or ctx.final_trusted or _official_for_brand(ctx):
        return None
    brand_fake = ctx.claimed_brand is not None and ctx.claimed_brand in ctx.table.brand_domains
    redirected = ctx.final_reg_domain != ctx.reg_domain
    if brand_fake or ctx.is_platform or redirected:
        why = "brand" if brand_fake else "platform" if ctx.is_platform else "redirect"
        return ctx.table.make("SB_PASSWORD_FORM", why)
    return None


def sensitive_field(ctx: DetectContext) -> Signal | None:
    hits = ctx.sensitive_hits
    if not hits or ctx.final_trusted or _official_for_brand(ctx):
        return None
    return ctx.table.make("SB_SENSITIVE_FIELD", ",".join(hits), what=", ".join(hits[:3]))


def _is_sink(host: str, sinks: frozenset[str]) -> bool:
    return any(host == s or host.endswith("." + s) for s in sinks)


def form_exfil(ctx: DetectContext) -> Signal | None:
    if ctx.page is None or ctx.final_trusted:
        return None
    page_scheme = urlsplit(ctx.final_url).scheme
    for form in ctx.page.forms:
        action = form.action
        if not action.startswith(("http://", "https://")):
            continue
        sp = urlsplit(action)
        host = (sp.hostname or "").lower()
        if _is_sink(host, ctx.table.form_sinks):
            return ctx.table.make("SB_FORM_EXFIL", action, domain=host)
        secret = any(i.type == "password" for i in form.inputs) or bool(ctx.sensitive_hits)
        if not secret:
            continue  # form tìm kiếm / đăng ký nhận tin gửi đi nơi khác là bình thường
        if reg_of(action) != ctx.final_reg_domain:
            return ctx.table.make("SB_FORM_EXFIL", action, domain=reg_of(action))
        if page_scheme == "https" and sp.scheme == "http":
            return ctx.table.make("SB_FORM_EXFIL", action, domain=host + " (không mã hoá)")
    return None


def http_plain_form(ctx: DetectContext) -> Signal | None:
    if urlsplit(ctx.final_url).scheme == "http" and ctx.asks_secrets:
        return ctx.table.make("SB_HTTP_PLAIN_FORM", ctx.final_url)
    return None
