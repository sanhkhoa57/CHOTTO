"""Model ML chấm điểm chuỗi URL (Tầng 2.5), train bằng notebook ``chotto_url_train*.ipynb`` trên Kaggle.

Model v3 trở lên = LightGBM + char-CNN int8, gộp bằng ``p = sigmoid(w * logit(p_lgbm) + (1 - w) * z_cnn)``,
``w = meta["ensemble"]["w"]``, ``z_cnn`` là logit CNN. Chạy bằng numpy thuần (``npmodel``) từ ``chotto_url_model.npz``
do ``tools/ml_export_numpy.py`` sinh từ hai file ONNX gốc (onnxruntime chưa có bản cho Python 3.15).

Model và feature đi thành cặp: meta ghi ``feature_version`` và ``char_version`` lúc train, phải khớp ``url_features``.
``url_features.py`` là bản chép NGUYÊN VĂN từ notebook (đừng sửa tay: lệch một dòng là model nhận feature khác lúc train
mà không báo lỗi). Meta ghi sha256 của ``.npz``; file bị thay thì bỏ qua model.

Muốn dùng model khác: chạy lại công cụ chuyển đổi, hoặc trỏ ``CHOTTO_ML_DIR`` tới thư mục chứa ``.npz`` + meta.

Fail-open: thiếu ``numpy``, thiếu file, meta hỏng, sha256 lệch hoặc lệch phiên bản thì ``score`` trả ``None`` (ghi log
một lần) và CHOTTO chạy như khi chưa có model.
"""
from __future__ import annotations

import hashlib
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

__all__ = ["META_FILE", "MODEL_FILE", "UrlModel", "default_model", "installed", "model_dir", "preload"]

_LOG = logging.getLogger(__name__)

MODEL_FILE: Final[str] = "chotto_url_model.npz"
META_FILE: Final[str] = "chotto_url_meta.json"
_CLIP: Final[float] = 1e-6


def model_dir() -> Path:
    """Thư mục chứa model: biến môi trường ``CHOTTO_ML_DIR`` nếu có, ngược lại ``chotto/data/ml``."""
    override = os.environ.get("CHOTTO_ML_DIR")
    return Path(override) if override else resource_path("data", "ml")


def installed() -> bool:
    """Kiểm nhanh (không nạp model): có numpy và file model + meta. Dùng cho giao diện Cài đặt."""
    import importlib.util  # noqa: PLC0415

    directory = model_dir()
    return (importlib.util.find_spec("numpy") is not None
            and (directory / META_FILE).is_file() and (directory / MODEL_FILE).is_file())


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
            directory: Thư mục chứa ``chotto_url_model.npz`` + ``chotto_url_meta.json``; ``None`` = ``model_dir()``.
        """
        self._directory = directory
        self._lock = threading.Lock()
        self._loaded = False
        self._trees: Any = None
        self._cnn: Any = None
        self._np: Any = None
        self._cnn_input = "chars"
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
        """Mở model một lần. Lỗi nào cũng chỉ ghi log và để ``_trees`` là ``None``."""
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

            from . import npmodel  # noqa: PLC0415 - import numpy ở đầu module
        except ImportError:
            _LOG.info("Chưa cài numpy (extra \"ml\"), bỏ qua Tầng 2.5")
            return
        info = meta.get("numpy") if isinstance(meta.get("numpy"), dict) else {}
        try:
            blob = (directory / str(info.get("file", MODEL_FILE))).read_bytes()
            expected = str(info.get("sha256", ""))
            if not expected or hashlib.sha256(blob).hexdigest() != expected.lower():
                raise ValueError("sha256 của file model không khớp meta")
            import io  # noqa: PLC0415


            trees, cnn = npmodel.load_npz(io.BytesIO(blob))
            w = float(meta["ensemble"]["w"]) if cnn is not None else 1.0
            if not 0.0 <= w <= 1.0:
                raise ValueError(f"ensemble w ngoài [0, 1]: {w}")
            if "cnn" in meta and cnn is None:
                raise ValueError("meta có cnn nhưng file model không có")
            cuts = meta.get("thresholds")
            if not isinstance(cuts, dict) or not all(
                    isinstance(v, (int, float)) and not isinstance(v, bool) and 0.0 <= v <= 1.0 for v in cuts.values()):
                raise ValueError(f"thresholds hỏng: {cuts!r}")
            cnn_meta = meta.get("cnn") if isinstance(meta.get("cnn"), dict) else {}
            cnn_input = str(cnn_meta.get("input", "chars"))
            char_maxlen = int(meta.get("char_maxlen", url_features.CHAR_MAXLEN))
            if not 1 <= char_maxlen <= 4096:
                raise ValueError(f"char_maxlen ngoài [1, 4096]: {char_maxlen}")
        except FileNotFoundError:
            _LOG.info("Chưa có file model ML trong %s, bỏ qua Tầng 2.5", directory)
            return
        except Exception:  # noqa: BLE001 - file hỏng/thiếu không được làm hỏng thẩm định
            _LOG.warning("Không mở được model ML trong %s, bỏ qua Tầng 2.5", directory, exc_info=True)
            return
        self._np, self._trees, self._cnn, self.meta, self._w = numpy, trees, cnn, meta, w
        self._cnn_input, self._char_maxlen = cnn_input, char_maxlen

    def _ensure(self) -> bool:
        """``True`` nếu model dùng được (nạp ở lần gọi đầu)."""
        if not self._loaded:
            with self._lock:
                if not self._loaded:
                    self._load()
                    self._loaded = True
        return self._trees is not None

    @property
    def available(self) -> bool:
        """Model đã nạp được và dùng được."""
        return self._ensure()

    @property
    def thresholds(self) -> Mapping[str, float]:
        """Ngưỡng chọn trên tập val lúc train, ví dụ ``{"fpr_0.01": 0.83, "fpr_0.001": 0.99}``."""
        raw = self.meta.get("thresholds", {}) if self._ensure() else {}
        return {str(k): float(v) for k, v in raw.items() if isinstance(v, (int, float))}

    def _p_lgbm(self, url: str) -> float:
        return float(self._trees.predict(url_features.extract(url)))

    def _z_cnn(self, url: str) -> float:
        chars = self._np.asarray([url_features.char_encode(url, self._char_maxlen)], dtype=self._np.int64)
        return float(self._np.asarray(self._cnn.run({self._cnn_input: chars})[0]).reshape(-1)[0])

    def score(self, url: str) -> float | None:
        """Xác suất lừa đảo 0..1 của chuỗi URL, hoặc ``None`` khi model không dùng được. Không ném lỗi."""
        if not self._ensure():
            return None
        try:
            p = min(1.0, max(0.0, self._p_lgbm(url)))
            if self._cnn is None:
                return p
            z_cnn = self._z_cnn(url)
            p = min(1.0 - _CLIP, max(_CLIP, p))
            z = self._w * math.log(p / (1.0 - p)) + (1.0 - self._w) * z_cnn
            return _sigmoid(z)
        except Exception:  # noqa: BLE001 - chấm điểm lỗi thì bỏ qua Tầng 2.5 cho link này
            _LOG.warning("Model ML lỗi khi chấm điểm, bỏ qua Tầng 2.5", exc_info=True)
            return None


def preload(enabled: bool) -> None:
    """Gọi ở LUỒNG CHÍNH, trước khi mở giao diện (WebView2/Tk), ở mọi tiến trình có thể chấm link.

    Nạp numpy (DLL ``_multiarray_umath`` + OpenBLAS) lần đầu trong luồng phụ đúng lúc WebView2 đang dựng
    cửa sổ làm cả tiến trình treo (kẹt khóa bộ nạp DLL của Windows). Nên numpy luôn được nạp ở đây khi bản
    cài có model, kể cả khi Tầng 2.5 đang tắt (người dùng có thể bật lại lúc app đang chạy). Model thì nạp
    ở luồng nền khi Tầng 2.5 bật, để link đầu tiên không phải chờ. Không ném lỗi.
    """
    if not installed():
        return
    try:
        import numpy  # noqa: F401, PLC0415 - chỉ cần nạp DLL sớm
    except Exception:  # noqa: BLE001 - fail-open: Tầng 2.5 tự bỏ qua sau
        _LOG.info("Không nạp sẵn được numpy, Tầng 2.5 sẽ bỏ qua", exc_info=True)
        return
    if enabled:
        threading.Thread(target=lambda: default_model().available, name="chotto-ml-preload", daemon=True).start()


_DEFAULT: UrlModel | None = None
_DEFAULT_LOCK = threading.Lock()


def default_model() -> UrlModel:
    """Model dùng chung cho cả tiến trình (nạp một lần, kể cả khi có nhiều ``Engine``)."""
    global _DEFAULT
    with _DEFAULT_LOCK:
        if _DEFAULT is None:
            _DEFAULT = UrlModel()
        return _DEFAULT
