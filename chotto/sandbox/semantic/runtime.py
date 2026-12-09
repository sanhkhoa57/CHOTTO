"""Chạy model ngữ nghĩa: encoder ONNX (multilingual-e5-small) + đầu phân loại tuyến tính.

Thư mục model (do notebook chotto_page_train.ipynb xuất ra, để NGOÀI git giống model Layer 2):
    encoder.onnx      encoder int8, đầu ra last_hidden_state
    tokenizer.json    tokenizer của HuggingFace
    head.json         {"text_version", "model", "max_len", "dim", "w": [...], "b",
                       "thr": {"fpr_1", "fpr_0_1", "strict"?},
                       "struct_version"?, "ws"?: [...]}   ws = trọng số đặc trưng cấu trúc (struct.py), tuỳ chọn
    kits.json         thư viện kit lừa đảo cho so khớp kNN (kits.py), tuỳ chọn

Chế độ (cfg "sandbox_semantic_mode", đặt qua set_mode):
    off     không chạy model
    shadow  chạy và ghi điểm vào shadow log, KHÔNG cộng điểm (mặc định: model mới phải qua shadow trước)
    on      cộng điểm SB_SEMANTIC (có gating theo cấu trúc, xem detectors/semantic.py)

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

from .kits import KitLibrary
from .page_text import TEXT_VERSION, model_input
from .shadow import ShadowLog
from .struct import FEATURE_NAMES, STRUCT_VERSION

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
    # Trang KHÔNG có ô nhập và không có tín hiệu luật cứng nào: chỉ cộng (tối đa +15) khi p rất cao.
    thr_strict: float = 0.98
    ws: tuple[float, ...] = ()   # trọng số đặc trưng cấu trúc; rỗng = head chỉ dùng embedding

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> Head:
        ws = tuple(float(x) for x in d.get("ws", ()))
        if ws:
            if int(d.get("struct_version", -1)) != STRUCT_VERSION or len(ws) != len(FEATURE_NAMES):
                raise ValueError("head.json: ws lệch struct.py (STRUCT_VERSION / số đặc trưng)")
        return cls(w=tuple(float(x) for x in d["w"]), b=float(d["b"]), thr_high=float(d["thr"]["fpr_0_1"]),
                   thr_low=float(d["thr"]["fpr_1"]), text_version=int(d["text_version"]), model=str(d["model"]),
                   max_len=int(d.get("max_len", 512)), thr_strict=float(d["thr"].get("strict", 0.98)), ws=ws)

    def prob(self, emb: Sequence[float], struct: Sequence[float] = ()) -> float:
        z = self.b + sum(wi * xi for wi, xi in zip(self.w, emb, strict=True))
        if self.ws:
            z += sum(wi * xi for wi, xi in zip(self.ws, struct, strict=True))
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


@dataclass(frozen=True, slots=True)
class Analysis:
    p: float
    emb: tuple[float, ...]


@dataclass(frozen=True)
class SemanticModel:
    encoder: Encoder
    head: Head
    kits: KitLibrary | None = None

    def analyze(self, html: str, struct: Sequence[float] = ()) -> Analysis | None:
        """Embedding (tính một lần, dùng cho cả head và kNN) + xác suất lừa đảo. None nếu trang không có chữ."""
        text = model_input(html)
        if not text:
            return None
        emb = tuple(float(x) for x in self.encoder.embed(text))
        return Analysis(self.head.prob(emb, struct), emb)

    def score_html(self, html: str, struct: Sequence[float] = ()) -> float | None:
        """Xác suất trang là lừa đảo, hoặc None nếu trang không có chữ."""
        a = self.analyze(html, struct)
        return None if a is None else a.p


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
        kits = None
        if (d / "kits.json").is_file():
            k = KitLibrary.load(d / "kits.json")
            if k.text_version == TEXT_VERSION and k.model == head.model:
                kits = k
            else:
                log.warning("kits.json lệch model/text_version, bỏ qua thư viện kit")
        return SemanticModel(OnnxEncoder(d, head.max_len), head, kits)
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


MODES = ("off", "shadow", "on")
_mode: list[str] = ["shadow"]
_shadow: list[ShadowLog | None] = [None]


def set_mode(mode: str) -> None:
    if mode not in MODES:
        log.warning("sandbox_semantic_mode=%r không hợp lệ, dùng 'shadow'", mode)
        mode = "shadow"
    _mode[0] = mode


def get_mode() -> str:
    return _mode[0]


def set_shadow_log(sl: ShadowLog | None) -> None:
    old = _shadow[0]
    _shadow[0] = sl
    if old is not None and old is not sl:
        old.close()


def get_shadow_log() -> ShadowLog | None:
    return _shadow[0]
