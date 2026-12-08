from __future__ import annotations

from collections import Counter

from .._urlfeat import reg_of
from ..models import Signal
from . import DetectContext


def brand_mismatch(ctx: DetectContext) -> Signal | None:
    b = ctx.claimed_brand
    if not b or b not in ctx.table.brand_domains:
        return None  # thương hiệu chưa có danh sách chính chủ: thà sót hơn báo nhầm
    if ctx.final_reg_domain in ctx.table.brand_domains[b]:
        return None
    if not ctx.asks_secrets:
        return None  # bài báo / trang review nhắc tên ngân hàng là bình thường
    return ctx.table.make("SB_BRAND_MISMATCH", ctx.final_reg_domain, brand=b.capitalize())


def hotlink_brand(ctx: DetectContext) -> Signal | None:
    if ctx.page is None:
        return None
    owner: dict[str, str] = {}
    for brand, doms in ctx.table.brand_domains.items():
        if brand in ctx.table.hotlink_ignore:
            continue
        for d in doms:
            owner.setdefault(d, brand)
    hits: Counter[str] = Counter()
    for kind, url in ctx.page.resources:
        if kind not in ("img", "css", "icon"):
            continue
        r = reg_of(url)
        if r != ctx.final_reg_domain and r in owner:
            hits[owner[r]] += 1
    if not hits:
        return None
    brand, n = hits.most_common(1)[0]
    if n >= 2 and ctx.final_reg_domain not in ctx.table.brand_domains.get(brand, ()):
        return ctx.table.make("SB_HOTLINK_BRAND", f"{n} tài nguyên", brand=brand.capitalize())
    return None
