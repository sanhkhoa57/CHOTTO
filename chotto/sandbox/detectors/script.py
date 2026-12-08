from __future__ import annotations

import re

from ..models import Signal
from . import DetectContext

_EXFIL = re.compile(r"api\.telegram\.org/bot|discord(?:app)?\.com/api/webhooks/", re.I)
_EVAL = re.compile(r"\beval\s*\(|new\s+Function\s*\(", re.I)
_DECODE = re.compile(r"\batob\s*\(|\bunescape\s*\(|fromCharCode\s*\(", re.I)
_BLOB = re.compile(r"[A-Za-z0-9+/=]{2048}|(?:\\x[0-9a-fA-F]{2}){512}|(?:%[0-9a-fA-F]{2}){512}")


def telegram_exfil(ctx: DetectContext) -> Signal | None:
    if ctx.page is None:
        return None
    for src in ctx.page.inline_scripts:
        m = _EXFIL.search(src)
        if m:
            return ctx.table.make("SB_TELEGRAM_EXFIL", m.group(0))
    return None


def obfuscated_js(ctx: DetectContext) -> Signal | None:
    if ctx.page is None or ctx.final_trusted:
        return None
    for src in ctx.page.inline_scripts:
        if _EVAL.search(src) and _DECODE.search(src):
            return ctx.table.make("SB_OBFUSCATED_JS", "eval+decode")
        if _BLOB.search(src):
            return ctx.table.make("SB_OBFUSCATED_JS", "blob")
    return None
