"""Model LightGBM (ONNX) chấm điểm chuỗi URL, train bằng notebook ``chotto_url_train.ipynb``.

Model và feature đi thành cặp: ``chotto_url_meta.json`` ghi ``feature_version`` lúc train, phải khớp
``url_features.FEATURE_VERSION``. ``url_features.py`` là bản chép NGUYÊN VĂN từ notebook (đừng sửa tay:
lệch một dòng là model nhận feature khác lúc train mà không báo lỗi).

Fail-open: thiếu ``onnxruntime``/``numpy``, thiếu file model, meta hỏng hoặc lệch phiên bản feature thì
``score`` trả ``None`` (ghi log một lần) và CHOTTO chạy như khi chưa có model.
"""
from __future__ import annotations

import json
import logging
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


def model_dir() -> Path:
    """Thư mục chứa model: biến môi trường ``CHOTTO_ML_DIR`` nếu có, ngược lại ``chotto/data/ml``."""
    override = os.environ.get("CHOTTO_ML_DIR")
    return Path(override) if override else resource_path("data", "ml")


class UrlModel:
    """Nạp model lười ở lần chấm điểm đầu; dùng chung được giữa các luồng."""

    def __init__(self, directory: Path | None = None) -> None:
        """Args:
            directory: Thư mục chứa ``chotto_url_lgbm.onnx`` + ``chotto_url_meta.json``; ``None`` = ``model_dir()``.
        """
        self._directory = directory
        self._lock = threading.Lock()
        self._loaded = False
        self._session: Any = None
        self._np: Any = None
        self._input = "features"
        self._prob_index = 1
        self.meta: dict[str, Any] = {}

    def _load(self) -> None:
        """Mở model một lần. Lỗi nào cũng chỉ ghi log và để ``_session`` là ``None``."""
        directory = self._directory or model_dir()
        try:
            meta = json.loads((directory / META_FILE).read_text("utf-8"))
        except FileNotFoundError:
            _LOG.info("Chưa có model ML trong %s, bỏ qua bước 2", directory)
            return
        except (OSError, ValueError):
            _LOG.warning("Không đọc được %s, bỏ qua bước 2", directory / META_FILE, exc_info=True)
            return
        if not isinstance(meta, dict) or meta.get("feature_version") != url_features.FEATURE_VERSION:
            _LOG.warning("Model ML lệch phiên bản feature (meta %r, mã nguồn %r), bỏ qua bước 2",
                         meta.get("feature_version") if isinstance(meta, dict) else None, url_features.FEATURE_VERSION)
            return
        if meta.get("feature_names", url_features.FEATURE_NAMES) != url_features.FEATURE_NAMES:
            _LOG.warning("Model ML lệch danh sách feature, bỏ qua bước 2")
            return
        try:
            import numpy  # noqa: PLC0415 - phụ thuộc tùy chọn (extra "ml")
            import onnxruntime  # noqa: PLC0415
        except ImportError:
            _LOG.info("Chưa cài onnxruntime/numpy (extra \"ml\"), bỏ qua bước 2")
            return
        try:
            options = onnxruntime.SessionOptions()
            options.intra_op_num_threads = 1  # một URL mỗi lần: thêm luồng chỉ tốn thời gian khởi động
            session = onnxruntime.InferenceSession(str(directory / MODEL_FILE), options,
                                                   providers=["CPUExecutionProvider"])
        except Exception:  # noqa: BLE001 - file hỏng/thiếu không được làm hỏng thẩm định
            _LOG.warning("Không mở được %s, bỏ qua bước 2", directory / MODEL_FILE, exc_info=True)
            return
        self._np, self._session, self.meta = numpy, session, meta
        self._input = str(meta.get("onnx_input", "features"))
        self._prob_index = int(meta.get("onnx_prob_output_index", 1))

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
        """Ngưỡng chọn trên tập val lúc train, ví dụ ``{"fpr_0.01": 0.83, "fpr_0.001": 0.97}``."""
        raw = self.meta.get("thresholds", {}) if self._ensure() else {}
        return {str(k): float(v) for k, v in raw.items() if isinstance(v, (int, float))}

    def score(self, url: str) -> float | None:
        """Xác suất lừa đảo 0..1 của chuỗi URL, hoặc ``None`` khi model không dùng được. Không ném lỗi."""
        if not self._ensure():
            return None
        try:
            features = self._np.asarray([url_features.extract(url)], dtype=self._np.float32)
            output = self._session.run(None, {self._input: features})[self._prob_index]
            first = output[0]
            # Bộ chuyển ONNX có ZipMap trả list[dict]; tắt ZipMap thì trả mảng [n, 2].
            prob = first[1] if isinstance(first, Mapping) else first[-1]
            return min(1.0, max(0.0, float(prob)))
        except Exception:  # noqa: BLE001 - chấm điểm lỗi thì bỏ qua bước 2 cho link này
            _LOG.warning("Model ML lỗi khi chấm điểm, bỏ qua bước 2", exc_info=True)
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
