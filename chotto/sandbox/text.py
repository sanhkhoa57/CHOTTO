"""Chuẩn hoá chữ: thường hoá, bỏ dấu tiếng Việt (đ → d), gom khoảng trắng."""
from __future__ import annotations

import re
import unicodedata

_WS = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def fold(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "d")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return _WS.sub(" ", s.lower()).strip()


def tokens(folded: str) -> list[str]:
    return [t for t in _NON_ALNUM.split(folded) if t]


def squash(folded: str) -> str:
    return _NON_ALNUM.sub("", folded)
