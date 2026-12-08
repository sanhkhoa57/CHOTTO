"""Chạy model ngữ nghĩa: encoder ONNX (multilingual-e5-small) + đầu phân loại tuyến tính.

Thư mục model (do notebook chotto_page_train.ipynb xuất ra, để NGOÀI git giống model Layer 2):
    encoder.onnx      encoder int8, đầu ra last_hidden_state
    tokenizer.json    tokenizer của HuggingFace
    head.json         {"text_version", "model", "max_len", "dim", "w": [...], "b", "thr": {"fpr_1", "fpr_0_1"}, ...}

Tìm thư mục theo thứ tự: $CHOTTO_SEMANTIC_DIR → $CHOTTO_ML_DIR/semantic → chotto/data/ml/semantic.
Thiếu file hoặc thiếu thư viện (onnxruntime, tokenizers, numpy) thì trả None: sandbox chạy tiếp, không có SB_SEMANTIC.
"""
from __future__ import annotations

import importlib
import json
import logging
import math
import os
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .page_text import TEXT_VERSION, model_input

log = logging.getLogger("chotto.sandbox.semantic")
_DEFAULT_DIR = Path(__file__).resolve().parents[2] / "data" / "ml" / "semantic"


class Encoder(Protocol):
    def embed(self, text: str) -> Sequence[float]: ...


@dataclass(frozen=True, slots=True)
class Head:
    w: tuple[float, ...]
    b: float
    thr_high: float      # ngưỡng ứng với tỉ lệ báo nhầm 0,1%
    thr_low: float       # ngưỡng ứng với tỉ lệ báo nhầm 1%
    text_version: int
    model: str
    max_len: int

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> Head:
        return cls(w=tuple(float(x) for x in d["w"]), b=float(d["b"]), thr_high=float(d["thr"]["fpr_0_1"]),
                   thr_low=float(d["thr"]["fpr_1"]), text_version=int(d["text_version"]), model=str(d["model"]),
                   max_len=int(d.get("max_len", 512)))

    def prob(self, emb: Sequence[float]) -> float:
        z = self.b + sum(wi * xi for wi, xi in zip(self.w, emb, strict=True))
        return 1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, z))))


class OnnxEncoder:
    """Mean pooling + chuẩn hoá L2, đúng cách dùng của họ e5."""

    def __init__(self, model_dir: Path, max_len: int) -> None:
        ort: Any = importlib.import_module("onnxruntime")
        tokenizers: Any = importlib.import_module("tokenizers")
        self._np: Any = importlib.import_module("numpy")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        self._sess = ort.InferenceSession(str(model_dir / "encoder.onnx"), sess_options=opts,
                                          providers=["CPUExecutionProvider"])
        self._names = {i.name for i in self._sess.get_inputs()}
        self._tok = tokenizers.Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self._tok.enable_truncation(max_length=max_len)

    def embed(self, text: str) -> list[float]:
        np = self._np
        enc = self._tok.encode(text)
        ids = np.asarray([enc.ids], dtype=np.int64)
        mask = np.asarray([enc.attention_mask], dtype=np.int64)
        feeds = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self._names:
            feeds["token_type_ids"] = np.zeros_like(ids)
        hidden = self._sess.run(None, feeds)[0]                     # (1, T, D)
        m = mask[..., None].astype(np.float32)
        pooled = (hidden * m).sum(axis=1) / np.clip(m.sum(axis=1), 1e-9, None)
        pooled = pooled / np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12, None)
        return [float(x) for x in pooled[0]]


@dataclass(frozen=True)
class SemanticModel:
    encoder: Encoder
    head: Head

    def score_html(self, html: str) -> float | None:
        """Xác suất trang là lừa đảo, hoặc None nếu trang không có chữ."""
        text = model_input(html)
        if not text:
            return None
        return self.head.prob(self.encoder.embed(text))


def find_model_dir() -> Path | None:
    for cand in (os.environ.get("CHOTTO_SEMANTIC_DIR"),
                 os.path.join(os.environ["CHOTTO_ML_DIR"], "semantic") if os.environ.get("CHOTTO_ML_DIR") else None,
                 str(_DEFAULT_DIR)):
        if cand and (Path(cand) / "head.json").is_file():
            return Path(cand)
    return None


def load(model_dir: Path | None = None) -> SemanticModel | None:
    d = model_dir or find_model_dir()
    if d is None:
        return None
    try:
        head = Head.from_json(json.loads((d / "head.json").read_text(encoding="utf-8")))
        if head.text_version != TEXT_VERSION:
            log.warning("head.json text_version=%s khác page_text.py=%s, không dùng model",
                        head.text_version, TEXT_VERSION)
            return None
        return SemanticModel(OnnxEncoder(d, head.max_len), head)
    except (ImportError, OSError, ValueError, KeyError) as exc:
        log.warning("không nạp được model ngữ nghĩa: %s", exc)
        return None
    except Exception:
        log.exception("lỗi khi nạp model ngữ nghĩa")
        return None


_lock = threading.Lock()
_cached: list[SemanticModel | None] = []


def get_model() -> SemanticModel | None:
    """Nạp một lần cho cả tiến trình (thread-safe)."""
    with _lock:
        if not _cached:
            _cached.append(load())
        return _cached[0]


def set_model(model: SemanticModel | None) -> None:
    """Dùng trong test hoặc khi đổi model lúc chạy."""
    with _lock:
        _cached.clear()
        _cached.append(model)
