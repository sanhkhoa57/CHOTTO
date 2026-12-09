"""Thư viện "kit" lừa đảo: so khớp kNN trên embedding của model ngữ nghĩa.

Trang lừa đảo tiếng Việt phần lớn đến từ vài chục bộ kit, được nhân ra hàng trăm tên miền. Lưu embedding
của các mẫu ĐÃ XÁC MINH vào kits.json (cạnh encoder.onnx). Trang mới gần một kit (cosine ≥ ngưỡng) thì cộng
điểm. Có kit mới chỉ cần thêm mẫu (tools/semantic_kits.py), không phải train lại, giống cập nhật signals.json.

kits.json: {"model", "text_version", "dim", "thr_cos", "items": [{"kit": "vcb-otp", "emb": [...]}, ...]}
Embedding đã chuẩn hoá L2 (cách runtime tính), nên cosine = tích vô hướng.
"""
from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_THR_COS = 0.92


@dataclass(frozen=True, slots=True)
class KitMatch:
    kit: str
    cos: float


@dataclass(frozen=True)
class KitLibrary:
    names: tuple[str, ...]
    vecs: tuple[tuple[float, ...], ...]
    thr_cos: float = DEFAULT_THR_COS
    model: str = ""
    text_version: int = 0

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> KitLibrary:
        items = d.get("items", [])
        vecs = []
        for it in items:
            v = [float(x) for x in it["emb"]]
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            vecs.append(tuple(x / n for x in v))
        return cls(names=tuple(str(it["kit"]) for it in items), vecs=tuple(vecs),
                   thr_cos=float(d.get("thr_cos", DEFAULT_THR_COS)), model=str(d.get("model", "")),
                   text_version=int(d.get("text_version", 0)))

    @classmethod
    def load(cls, path: Path) -> KitLibrary:
        return cls.from_json(json.loads(path.read_text(encoding="utf-8")))

    def nearest(self, emb: Sequence[float]) -> KitMatch | None:
        best: KitMatch | None = None
        for name, v in zip(self.names, self.vecs, strict=True):
            cos = sum(a * b for a, b in zip(v, emb, strict=True))
            if best is None or cos > best.cos:
                best = KitMatch(name, cos)
        return best

    def match(self, emb: Sequence[float]) -> KitMatch | None:
        """Kit gần nhất nếu vượt ngưỡng, không thì None."""
        m = self.nearest(emb)
        return m if m is not None and m.cos >= self.thr_cos else None

    def to_json(self) -> dict[str, Any]:
        return {"model": self.model, "text_version": self.text_version, "dim": len(self.vecs[0]) if self.vecs else 0,
                "thr_cos": self.thr_cos,
                "items": [{"kit": n, "emb": [round(x, 6) for x in v]} for n, v in zip(self.names, self.vecs, strict=True)]}
