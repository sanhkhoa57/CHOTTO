from __future__ import annotations

from ..models import Signal
from ..semantic.runtime import get_model
from . import DetectContext

MIN_TEXT_CHARS = 40   # trang gần như không có chữ: model không có gì để đọc


def semantic(ctx: DetectContext) -> Signal | None:
    """Model ngữ nghĩa đọc tiêu đề, form và chữ trên trang. Không có model thì không làm gì."""
    if getattr(ctx, "final_trusted", False) or ctx.page is None or not ctx.fetch.text:
        return None
    if len(ctx.page.text) < MIN_TEXT_CHARS:
        return None
    model = get_model()
    if model is None:
        return None
    p = model.score_html(ctx.fetch.text)
    if p is None:
        return None
    if p >= model.head.thr_high:
        return ctx.table.make("SB_SEMANTIC", f"p={p:.3f}", what="rất giống")
    if p >= model.head.thr_low:
        spec = ctx.table.signals["SB_SEMANTIC"]
        return ctx.table.make("SB_SEMANTIC", f"p={p:.3f}", points=int(spec["points_low"]), what="giống")
    return None
