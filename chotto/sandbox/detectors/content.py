from __future__ import annotations

from .._urlfeat import reg_of
from ..models import Signal
from ..text import tokens
from . import DetectContext


def lure_vi(ctx: DetectContext) -> Signal | None:
    if ctx.page is None:
        return None
    spec = ctx.table.signals["SB_LURE_VI"]
    text = " " + " ".join(tokens(ctx.page.title + " " + ctx.page.text)) + " "
    found = [p for p in ctx.table.lure_phrases if f" {p} " in text]
    if len(found) < int(spec.get("min", 2)):
        return None
    pts = spec["points_strong"] if len(found) >= int(spec.get("strong_at", 4)) else spec["points"]
    return ctx.table.make("SB_LURE_VI", ",".join(found), points=int(pts), words=", ".join(found[:3]))


def fullpage_iframe(ctx: DetectContext) -> Signal | None:
    page = ctx.page
    if page is None or len(page.text) >= 200:
        return None
    for fr in page.iframes:
        if not fr.src.startswith(("http://", "https://")):
            continue
        r = reg_of(fr.src)
        if r != ctx.final_reg_domain and (fr.fullpage or len(page.iframes) == 1):
            return ctx.table.make("SB_FULLPAGE_IFRAME", fr.src, domain=r)
    return None
