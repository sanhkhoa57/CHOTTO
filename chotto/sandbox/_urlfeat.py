"""Nạp url_features.py (dùng chung với Tầng AI) từ vị trí có trong repo.

Repo trên máy có thể để file ở chỗ khác nhau, nên thử lần lượt. Không tìm thấy thì báo lỗi rõ ràng.
"""
from __future__ import annotations

import importlib
from types import ModuleType

_CANDIDATES = ("chotto.ml.url_features", "chotto.url_features", "chotto.ai.url_features", "url_features")


def _load() -> ModuleType:
    errors = []
    for name in _CANDIDATES:
        try:
            return importlib.import_module(name)
        except ImportError as exc:  # thử chỗ tiếp theo
            errors.append(f"{name}: {exc}")
    raise ImportError("Không tìm thấy url_features.py. Đã thử: " + "; ".join(errors))


uf = _load()
registered_domain = uf.registered_domain
BRANDS: list[str] = list(uf.BRANDS)
TOKEN_ONLY_BRANDS: set[str] = set(uf.TOKEN_ONLY_BRANDS)
NO_SCORE_HOSTS: set[str] = set(uf.NO_SCORE_HOSTS)
PATH_PLATFORMS: dict[str, int] = dict(uf.PATH_PLATFORMS)
SUBDOMAIN_PLATFORMS: set[str] = set(uf.SUBDOMAIN_PLATFORMS)


def host_of(url: str) -> str:
    return str(uf.parse(url)["host"])


def reg_of(url: str) -> str:
    return str(uf.parse(url)["reg"])


def is_platform_or_shortener(url: str) -> bool:
    p = uf.parse(url)
    host = p["host"].removeprefix("www.")
    return bool(p["platform"]) or host in NO_SCORE_HOSTS
