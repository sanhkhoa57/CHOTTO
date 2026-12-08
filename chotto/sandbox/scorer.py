"""Gộp điểm. Bất biến: sandbox chỉ NÂNG, không bao giờ hạ điểm hay mức."""
from __future__ import annotations

from collections.abc import Iterable, Mapping

from .models import Signal

# Đúng chuỗi của chotto.engine.Level. Sandbox không bao giờ tự đặt BLOCKED (dành cho blacklist).
LEVEL_ORDER: tuple[str, ...] = ("SAFE", "WARN", "HIGH", "BLOCKED")
DEFAULT_THRESHOLDS: Mapping[str, int] = {"friction": 30, "high": 60}


def level_for(score: int, thresholds: Mapping[str, int]) -> str:
    if score >= int(thresholds.get("high", 60)):
        return "HIGH"
    if score >= int(thresholds.get("friction", 30)):
        return "WARN"
    return "SAFE"


def max_level(a: str, b: str) -> str:
    ia = LEVEL_ORDER.index(a) if a in LEVEL_ORDER else 0
    ib = LEVEL_ORDER.index(b) if b in LEVEL_ORDER else 0
    return LEVEL_ORDER[max(ia, ib)]


def sandbox_points(signals: Iterable[Signal], cap: int) -> int:
    seen: set[str] = set()
    total = 0
    for s in signals:
        if s.code in seen or s.points <= 0:
            continue
        seen.add(s.code)
        total += s.points
    return min(cap, total)


def combine(base: int, redirect: int | None, points: int, *, max_score: int = 100) -> int:
    anchor = max(base, redirect or 0)
    return max(base, min(max_score, anchor + points))
