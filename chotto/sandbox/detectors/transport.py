from __future__ import annotations

from pathlib import PurePosixPath
from urllib.parse import urlsplit

from .._urlfeat import reg_of
from ..models import FetchError, Signal
from . import DetectContext


def redirect_cross(ctx: DetectContext) -> Signal | None:
    if ctx.final_reg_domain and ctx.final_reg_domain != ctx.reg_domain:
        return ctx.table.make("SB_REDIRECT_CROSS", ctx.final_url, domain=ctx.final_reg_domain)
    return None


def redirect_chain(ctx: DetectContext) -> Signal | None:
    hops = ctx.fetch.hops
    if len(hops) < 3:
        return None
    domains = {reg_of(h.url) for h in hops}
    if len(domains) >= 2:
        return ctx.table.make("SB_REDIRECT_CHAIN", " > ".join(sorted(domains))[:200], n=len(hops) - 1)
    return None


def download(ctx: DetectContext) -> Signal | None:
    f = ctx.fetch
    if f.error is not None:
        return None
    ct = f.content_type
    disp = f.headers.get("content-disposition", "").lower()
    path = urlsplit(ctx.final_url).path.lower()
    ext = PurePosixPath(path).suffix
    fname_ext = ""
    if "filename" in disp:
        fname = disp.split("filename", 1)[1].strip(' =*"\'').split('"')[0].split(";")[0]
        fname_ext = PurePosixPath(fname.removeprefix("utf-8''")).suffix
    t = ctx.table
    if ct in t.download_types or ext in t.download_ext or fname_ext in t.download_ext:
        what = fname_ext or ext or ct
        return t.make("SB_DOWNLOAD", f"{ct} {path[-80:]}", what=what)
    return None


def tls_invalid(ctx: DetectContext) -> Signal | None:
    if ctx.fetch.error is FetchError.TLS_ERROR:
        return ctx.table.make("SB_TLS_INVALID", ctx.fetch.error_detail)
    return None
