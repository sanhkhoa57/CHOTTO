"""SB_SEMANTIC / SB_KIT_MATCH: model ngữ nghĩa + so khớp kit, chạy SAU các detector luật cứng.

Gating theo cấu trúc (chống báo nhầm bài báo cảnh báo lừa đảo, trang khuyến mãi…):
- Trang CÓ ô nhập đòi thông tin (không tính ô tìm kiếm) hoặc có tín hiệu luật cứng về cấu trúc
  (struct.STRUCT_RULES, không tính SB_LURE_VI vì bài báo cảnh báo cũng có): ngưỡng thường, p ≥ thr_low → +15, p ≥ thr_high → +30.
- Trang KHÔNG có ô nhập và KHÔNG có tín hiệu luật cứng nào: chỉ cộng khi p ≥ thr_strict (≈ 0,98), tối đa +15.
- Kit: cosine ≥ ngưỡng kit → +30 nếu trang có cấu trúc, +15 nếu không. Model và kit KHÔNG cộng dồn: lấy tín hiệu
  mạnh hơn, để riêng model không bao giờ vượt +30.
Chế độ shadow (mặc định): tính và ghi vào shadow log, không trả tín hiệu.
"""
from __future__ import annotations

from collections.abc import Sequence

from ..models import Signal
from ..semantic.kits import KitMatch
from ..semantic.runtime import Head, get_mode, get_model, get_shadow_log
from ..semantic.struct import features, structured
from . import DetectContext

MIN_TEXT_CHARS = 40   # trang gần như không có chữ: model không có gì để đọc
STRONG, WEAK = 30, 15


def decide(head: Head, p: float, kit: KitMatch | None, structured: bool) -> tuple[str, int, str] | None:
    """(mã, điểm, mô tả) theo gating, hoặc None. Hàm thuần để test và để công cụ đánh giá dùng lại."""
    best: tuple[str, int, str] | None = None
    if structured:
        if p >= head.thr_high:
            best = ("SB_SEMANTIC", STRONG, "rất giống")
        elif p >= head.thr_low:
            best = ("SB_SEMANTIC", WEAK, "giống")
    elif p >= head.thr_strict:
        best = ("SB_SEMANTIC", WEAK, "rất giống")
    if kit is not None:
        pts = STRONG if structured else WEAK
        if best is None or pts > best[1]:
            best = ("SB_KIT_MATCH", pts, kit.kit)
    return best


def semantic(ctx: DetectContext, prior: Sequence[Signal]) -> Sequence[Signal]:
    mode = get_mode()
    if mode == "off" or ctx.final_trusted or ctx.page is None or not ctx.fetch.text:
        return ()
    if len(ctx.page.text) < MIN_TEXT_CHARS:
        return ()
    model = get_model()
    if model is None:
        return ()
    rules = [s for s in prior if s.points > 0]
    is_struct = structured(ctx, prior)
    a = model.analyze(ctx.fetch.text, features(ctx, prior) if model.head.ws else ())
    if a is None:
        return ()
    kit = model.kits.match(a.emb) if model.kits is not None else None
    d = decide(model.head, a.p, kit, is_struct)
    sl = get_shadow_log()
    if sl is not None:
        sl.write(url=ctx.url, final_domain=ctx.final_reg_domain, p=a.p, kit=kit.kit if kit else None,
                 kit_cos=kit.cos if kit else None, structured=is_struct, rule_codes=[s.code for s in rules],
                 points=d[1] if d else 0, mode=mode)
    if mode != "on" or d is None:
        return ()
    code, pts, what = d
    ev = f"p={a.p:.3f}" + (f" kit={kit.kit} cos={kit.cos:.3f}" if kit else "")
    if code == "SB_KIT_MATCH":
        return (ctx.table.make(code, ev, points=pts, kit=what),)
    return (ctx.table.make(code, ev, points=pts, what=what),)
