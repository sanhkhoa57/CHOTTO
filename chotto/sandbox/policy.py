"""Khi nào chạy sandbox. Trả về lý do BỎ QUA, hoặc None nếu nên chạy."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from urllib.parse import urlsplit

from ._urlfeat import host_of, is_platform_or_shortener, reg_of

DEFAULT_MIN_SCORE = 10


def skip_reason(url: str, score: int, level: str, *, thresholds: Mapping[str, int],
                is_trusted: Callable[[str], bool], enabled: bool = True,
                min_score: int = DEFAULT_MIN_SCORE) -> str | None:
    if not enabled:
        return "disabled"
    try:
        scheme = urlsplit(url).scheme.lower()
    except ValueError:
        return "bad_url"
    if scheme not in ("http", "https"):
        return "bad_scheme"
    platform = is_platform_or_shortener(url)
    # Nền tảng host (sites.google.com...) KHÔNG bao giờ được coi là tin cậy, dù google.com có trong danh sách.
    if not platform and (is_trusted(host_of(url)) or is_trusted(reg_of(url))):
        return "trusted"
    if level == "BLOCKED" or score >= int(thresholds.get("high", 60)):
        return "already_blocked"
    if platform:
        return None
    if score >= min_score:
        return None
    return "below_grey"
