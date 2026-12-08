"""Bảng điểm và dữ liệu tĩnh của sandbox (data/*.json). Nạp một lần, chỉ đọc."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import MappingProxyType
from collections.abc import Mapping
from typing import Any

from .models import Signal

DATA_DIR = Path(__file__).resolve().parent / "data"


@dataclass(frozen=True, slots=True)
class SignalTable:
    cap: int
    signals: Mapping[str, Mapping[str, Any]]
    lure_phrases: tuple[str, ...]
    sensitive_fields: Mapping[str, tuple[str, ...]]
    form_sinks: frozenset[str]
    download_ext: tuple[str, ...]
    download_types: frozenset[str]
    hotlink_ignore: frozenset[str]
    brand_domains: Mapping[str, frozenset[str]]

    def make(self, code: str, evidence: str = "", points: int | None = None, **fmt: object) -> Signal:
        spec = self.signals[code]
        try:
            reason = spec["reason"].format(**fmt)
        except (KeyError, IndexError):
            reason = spec["reason"]
        brand = fmt.get("brand")
        return Signal(code, int(spec["points"] if points is None else points), reason, evidence[:200],
                      str(brand) if brand else None)


@cache
def load_table(data_dir: Path = DATA_DIR) -> SignalTable:
    s = json.loads((data_dir / "signals.json").read_text(encoding="utf-8"))
    b = json.loads((data_dir / "brand_domains.json").read_text(encoding="utf-8"))
    return SignalTable(
        cap=int(s["cap"]),
        signals=MappingProxyType({k: MappingProxyType(v) for k, v in s["signals"].items()}),
        lure_phrases=tuple(s["lure_phrases"]),
        sensitive_fields=MappingProxyType({k: tuple(v) for k, v in s["sensitive_fields"].items()}),
        form_sinks=frozenset(s["form_sinks"]),
        download_ext=tuple(s["download_ext"]),
        download_types=frozenset(s["download_types"]),
        hotlink_ignore=frozenset(s["hotlink_ignore_brands"]),
        brand_domains=MappingProxyType({k: frozenset(v) for k, v in b.items() if not k.startswith("_")}),
    )
