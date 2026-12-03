"""Model ML chấm điểm chuỗi URL, train bằng notebook ``chotto_url_train*.ipynb`` trên Kaggle.

Hai dạng model, nhận theo ``chotto_url_meta.json``:

* v2: một LightGBM (ONNX) ``chotto_url_lgbm.onnx`` trên feature thủ công.
* v3 (``meta["version"] >= 3`` và có khoá ``cnn``): LightGBM + char-CNN (ONNX int8) gộp bằng
  ``p = sigmoid(w * logit(p_lgbm) + (1 - w) * z_cnn)``, ``w = meta["ensemble"]["w"]``, ``z_cnn`` là logit CNN.

Model và feature đi thành cặp: meta ghi ``feature_version`` (và ``char_version`` với v3) lúc train, phải khớp
``url_features``. ``url_features.py`` là bản chép NGUYÊN VĂN từ notebook (đừng sửa tay: lệch một dòng là
model nhận feature khác lúc train mà không báo lỗi).

Model v6 có sẵn trong ``chotto/data/ml/`` (xem ``docs/ML-MODEL.md``); muốn dùng bản khác thì thay file ở đó hoặc trỏ
``CHOTTO_ML_DIR`` tới thư mục chứa chúng.

Fail-open: thiếu ``onnxruntime``/``numpy``, thiếu file model, meta hỏng hoặc lệch phiên bản thì ``score``
trả ``None`` (ghi log một lần) và CHOTTO chạy như khi chưa có model.
"""
from __future__ import annotations

import json
import logging
import math
import os
import threading
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Final

from ..config import resource_path
from . import url_features

__all__ = ["META_FILE", "MODEL_FILE", "UrlModel", "default_model", "model_dir"]

_LOG = logging.getLogger(__name__)

MODEL_FILE: Final[str] = "chotto_url_lgbm.onnx"
META_FILE: Final[str] = "chotto_url_meta.json"
_CLIP: Final[float] = 1e-6


def model_dir() -> Path:
    """Thư mục chứa model: biến môi trường ``CHOTTO_ML_DIR`` nếu có, ngược lại ``chotto/data/ml``."""
    override = os.environ.get("CHOTTO_ML_DIR")
    return Path(override) if override else resource_path("data", "ml")


def _sigmoid(z: float) -> float:
    """Sigmoid ổn định số với ``z`` lớn."""
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


class UrlModel:
    """Nạp model lười ở lần chấm điểm đầu; dùng chung được giữa các luồng."""

    def __init__(self, directory: Path | None = None) -> None:
        """Args:
            directory: Thư mục chứa model + ``chotto_url_meta.json``; ``None`` = ``model_dir()``.
        """
        self._directory = directory
        self._lock = threading.Lock()
        self._loaded = False
        self._session: Any = None
        self._cnn: Any = None
        self._np: Any = None
        self._input = "features"
        self._prob_index = 1
        self._cnn_input = "chars"
        self._cnn_output: list[str] | None = None
        self._char_maxlen = url_features.CHAR_MAXLEN
        self._w = 1.0
        self.meta: dict[str, Any] = {}

    def _check_meta(self, meta: Any) -> bool:
        """``True`` nếu meta khớp mã feature đang chạy; lệch thì ghi log."""
        if not isinstance(meta, dict) or meta.get("feature_version") != url_features.FEATURE_VERSION:
            _LOG.warning("Model ML lệch phiên bản feature (meta %r, mã nguồn %r), bỏ qua Tầng 2.5",
                         meta.get("feature_version") if isinstance(meta, dict) else None, url_features.FEATURE_VERSION)
            return False
        if meta.get("feature_names", url_features.FEATURE_NAMES) != url_features.FEATURE_NAMES:
            _LOG.warning("Model ML lệch danh sách feature, bỏ qua Tầng 2.5")
            return False
        if "cnn" in meta and meta.get("char_version") != url_features.CHAR_VERSION:
            _LOG.warning("Model ML lệch cách mã hoá ký tự (meta %r, mã nguồn %r), bỏ qua Tầng 2.5",
                         meta.get("char_version"), url_features.CHAR_VERSION)
            return False
        return True

    def _load(self) -> None:
        """Mở model một lần. Lỗi nào cũng chỉ ghi log và để ``_session`` là ``None``."""
        directory = self._directory or model_dir()
        try:
            meta = json.loads((directory / META_FILE).read_text("utf-8"))
        except FileNotFoundError:
            _LOG.info("Chưa có model ML trong %s, bỏ qua Tầng 2.5", directory)
            return
        except (OSError, ValueError):
            _LOG.warning("Không đọc được %s, bỏ qua Tầng 2.5", directory / META_FILE, exc_info=True)
            return
        if not self._check_meta(meta):
            return
        try:
            import numpy  # noqa: PLC0415 - phụ thuộc tùy chọn (extra "ml")
            import onnxruntime  # noqa: PLC0415
        except ImportError:
            _LOG.info("Chưa cài onnxruntime/numpy , bỏ qua Tầng 2.5")
            return
        lgbm = meta.get("lgbm") if isinstance(meta.get("lgbm"), dict) else {}
        cnn = meta.get("cnn") if isinstance(meta.get("cnn"), dict) else None
        try:
            options = onnxruntime.SessionOptions()
            options.intra_op_num_threads = 1  # một URL mỗi lần: thêm luồng chỉ tốn thời gian khởi động

            def open_session(name: str) -> Any:
                return onnxruntime.InferenceSession(str(directory / name), options, providers=["CPUExecutionProvider"])

            session = open_session(str(lgbm.get("file", MODEL_FILE)))
            cnn_session = open_session(str(cnn["file"])) if cnn is not None else None
            w = float(meta["ensemble"]["w"]) if cnn is not None else 1.0
            if not 0.0 <= w <= 1.0:
                raise ValueError(f"ensemble w ngoài [0, 1]: {w}")
        except Exception:  # noqa: BLE001 - file hỏng/thiếu không được làm hỏng thẩm định
            _LOG.warning("Không mở được model ML trong %s, bỏ qua Tầng 2.5", directory, exc_info=True)
            return
        self._np, self._session, self._cnn, self.meta, self._w = numpy, session, cnn_session, meta, w
        self._input = str(lgbm.get("input", meta.get("onnx_input", "features")))
        self._prob_index = int(lgbm.get("prob_output_index", meta.get("onnx_prob_output_index", 1)))
        if cnn is not None:
            self._cnn_input = str(cnn.get("input", "chars"))
            self._cnn_output = [str(cnn["output"])] if cnn.get("output") else None
            self._char_maxlen = int(meta.get("char_maxlen", url_features.CHAR_MAXLEN))

    def _ensure(self) -> bool:
        """``True`` nếu model dùng được (nạp ở lần gọi đầu)."""
        if not self._loaded:
            with self._lock:
                if not self._loaded:
                    self._load()
                    self._loaded = True
        return self._session is not None

    @property
    def available(self) -> bool:
        """Model đã nạp được và dùng được."""
        return self._ensure()

    @property
    def thresholds(self) -> Mapping[str, float]:
        """Ngưỡng chọn trên tập val lúc train, ví dụ ``{"fpr_0.01": 0.72, "fpr_0.001": 0.99}``."""
        raw = self.meta.get("thresholds", {}) if self._ensure() else {}
        if not isinstance(raw, Mapping):
            return {}                # meta hỏng: không ngưỡng nào = không cộng điểm, không làm hỏng cả lượt thẩm định
        return {str(k): float(v) for k, v in raw.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)}

    def _p_lgbm(self, url: str) -> float:
        features = self._np.asarray([url_features.extract(url)], dtype=self._np.float32)
        first = self._session.run(None, {self._input: features})[self._prob_index][0]
        # Bộ chuyển ONNX có ZipMap trả list[dict]; tắt ZipMap thì trả mảng [n, 2].
        return float(first[1] if isinstance(first, Mapping) else first[-1])

    def score(self, url: str) -> float | None:
        """Xác suất lừa đảo 0..1 của chuỗi URL, hoặc ``None`` khi model không dùng được. Không ném lỗi."""
        if not self._ensure():
            return None
        try:
            p = min(1.0, max(0.0, self._p_lgbm(url)))
            if self._cnn is None:
                return p
            chars = self._np.asarray([url_features.char_encode(url, self._char_maxlen)], dtype=self._np.int64)
            z_cnn = float(self._np.asarray(self._cnn.run(self._cnn_output, {self._cnn_input: chars})[0]).reshape(-1)[0])
            p = min(1.0 - _CLIP, max(_CLIP, p))
            z = self._w * math.log(p / (1.0 - p)) + (1.0 - self._w) * z_cnn
            return _sigmoid(z)
        except Exception:  # noqa: BLE001 - chấm điểm lỗi thì bỏ qua Tầng 2.5 cho link này
            _LOG.warning("Model ML lỗi khi chấm điểm, bỏ qua Tầng 2.5", exc_info=True)
            return None


_DEFAULT: UrlModel | None = None
_DEFAULT_LOCK = threading.Lock()


def default_model() -> UrlModel:
    """Model dùng chung cho cả tiến trình (nạp một lần, kể cả khi có nhiều ``Engine``)."""
    global _DEFAULT
    with _DEFAULT_LOCK:
        if _DEFAULT is None:
            _DEFAULT = UrlModel()
        return _DEFAULT
