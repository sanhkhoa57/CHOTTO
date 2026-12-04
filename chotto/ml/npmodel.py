"""Chạy model ML bằng numpy thuần (không cần onnxruntime, chạy được trên Python 3.15).

File ``chotto_url_model.npz`` do ``tools/ml_export_numpy.py`` sinh từ hai file ONNX của notebook train:

* ``tree_*``: LightGBM (``TreeEnsembleClassifier`` nhị phân, ``BRANCH_LEQ``, ``post_transform = LOGISTIC``) đã trải phẳng:
  mỗi nút một chỉ số toàn cục; nút lá có ``tree_leaf = True`` và giá trị ``tree_value``.
* ``cnn_graph`` (chuỗi JSON) + ``cnn_<số>`` (tensor): đồ thị ONNX của char-CNN int8 (lượng tử hóa động). ``Graph`` là bộ
  thông dịch nhỏ cho đúng các phép có trong đồ thị đó; gặp phép lạ thì ``ValueError`` ngay lúc nạp.

Phép nguyên (``ConvInteger``, ``MatMulInteger``) tính chính xác bằng int32/int64; ``DynamicQuantizeLinear`` theo đúng công thức
ONNX (float32, làm tròn half-even, bão hòa uint8), nên kết quả khớp onnxruntime tới sai số float (test ``MlParityTest``).
"""
from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

__all__ = ["Graph", "TreeEnsemble", "load_npz"]

_F32 = np.float32


class TreeEnsemble:
    """Rừng cây LightGBM nhị phân đã trải phẳng; ``predict`` trả xác suất lớp 1."""

    def __init__(self, arrays: Mapping[str, Any]) -> None:
        self.feature = np.asarray(arrays["tree_feature"], dtype=np.int64)
        self.threshold = np.asarray(arrays["tree_threshold"], dtype=_F32)
        self.true_next = np.asarray(arrays["tree_true"], dtype=np.int64)
        self.false_next = np.asarray(arrays["tree_false"], dtype=np.int64)
        self.missing_true = np.asarray(arrays["tree_missing_true"], dtype=bool)
        self.leaf = np.asarray(arrays["tree_leaf"], dtype=bool)
        self.value = np.asarray(arrays["tree_value"], dtype=np.float64)
        self.roots = np.asarray(arrays["tree_roots"], dtype=np.int64)
        self.base = float(np.asarray(arrays["tree_base"]).reshape(-1)[0])
        size = len(self.feature)
        for name in ("threshold", "true_next", "false_next", "missing_true", "leaf", "value"):
            if len(getattr(self, name)) != size:
                raise ValueError(f"tree_{name} lệch kích thước")
        inner = ~self.leaf
        for target in (self.true_next[inner], self.false_next[inner], self.roots):
            if target.size and (target.min() < 0 or target.max() >= size):
                raise ValueError("chỉ số nút cây ngoài phạm vi")

    def raw(self, features: Sequence[float]) -> float:
        """Tổng điểm lá (logit) cho một vector feature."""
        x = np.asarray(features, dtype=_F32)
        if self.feature[~self.leaf].max(initial=-1) >= len(x):
            raise ValueError("thiếu feature cho cây")
        node = self.roots.copy()
        feat = np.where(self.leaf, 0, self.feature)
        for _ in range(4096):   # chặn vòng lặp vô hạn nếu file hỏng
            active = ~self.leaf[node]
            if not active.any():
                break
            value = x[feat[node]]
            go_true = (value <= self.threshold[node]) | (np.isnan(value) & self.missing_true[node])
            step = np.where(go_true, self.true_next[node], self.false_next[node])
            node = np.where(active, step, node)
        else:
            raise ValueError("cây không kết thúc")
        return self.base + float(self.value[node].sum())

    def predict(self, features: Sequence[float]) -> float:
        """Xác suất lớp 1 (sigmoid của logit, như ``post_transform = LOGISTIC``)."""
        z = self.raw(features)
        return float(1.0 / (1.0 + np.exp(-z))) if z >= 0 else float(np.exp(z) / (1.0 + np.exp(z)))


def _axes(value: Any) -> tuple[int, ...] | None:
    return None if value is None else tuple(int(a) for a in np.asarray(value).reshape(-1))


def _dyn_quant(x: Any) -> tuple[Any, Any, Any]:
    """``DynamicQuantizeLinear`` của ONNX: uint8, scale float32, zero point uint8."""
    x = np.asarray(x, dtype=_F32)
    lo = min(_F32(0.0), x.min()) if x.size else _F32(0.0)
    hi = max(_F32(0.0), x.max()) if x.size else _F32(0.0)
    scale = _F32((hi - lo) / _F32(255.0))
    if scale == 0:
        return np.zeros(x.shape, np.uint8), scale, np.uint8(0)
    zero = np.uint8(np.clip(np.rint(_F32(0.0) - lo / scale), 0, 255))
    q = np.clip(np.rint(x / scale) + _F32(zero), 0, 255).astype(np.uint8)
    return q, scale, zero


def _arr(x: Any) -> Any:
    """``np.asarray`` trả kiểu ``Any`` (stub numpy quá chặt cho bộ thông dịch có kiểu động)."""
    return np.asarray(x)


def _padded(ins: list[Any], size: int) -> list[Any]:
    """Thêm ``None`` cho các đầu vào tùy chọn bị bỏ ở cuối."""
    return ins + [None] * (size - len(ins))


def _conv_integer(x: Any, w: Any, x_zero: Any, w_zero: Any, *, attrs: Mapping[str, Any]) -> Any:
    """``ConvInteger`` 1 chiều (group 1, stride 1, dilation 1) tính bằng số nguyên."""
    if list(attrs.get("strides", [1])) != [1] or list(attrs.get("dilations", [1])) != [1] or int(attrs.get("group", 1)) != 1:
        raise ValueError("ConvInteger chỉ hỗ trợ stride/dilation/group = 1")
    pads = list(attrs.get("pads", [0, 0]))
    xs = np.asarray(x, dtype=np.int32) - np.int32(0 if x_zero is None else x_zero)
    ws = np.asarray(w, dtype=np.int32) - np.int32(0 if w_zero is None else w_zero)
    xs = np.pad(xs, ((0, 0), (0, 0), (int(pads[0]), int(pads[1]))))
    windows = sliding_window_view(xs, ws.shape[-1], axis=2)   # (n, c, l_out, k)
    n, c, l_out, k = windows.shape
    # Nhân ma trận số thực float64 (qua BLAS, nhanh gấp nhiều lần einsum số nguyên): tích và tổng ở đây đều là số nguyên
    # nhỏ hơn 2**53 nên float64 giữ chính xác tuyệt đối, đổi lại int32 không mất gì.
    cols = windows.transpose(0, 2, 1, 3).reshape(n * l_out, c * k).astype(np.float64)
    out = cols @ ws.reshape(ws.shape[0], c * k).T.astype(np.float64)
    return np.rint(out).astype(np.int32).reshape(n, l_out, -1).transpose(0, 2, 1)


def _matmul_integer(a: Any, b: Any, a_zero: Any = None, b_zero: Any = None) -> Any:
    aa = np.asarray(a, dtype=np.float64) - float(0 if a_zero is None else a_zero)
    bb = np.asarray(b, dtype=np.float64) - float(0 if b_zero is None else b_zero)
    return np.rint(aa @ bb).astype(np.int32)   # số nguyên < 2**53: float64 chính xác (xem _conv_integer)


def _slice(data: Any, starts: Any, ends: Any, axes: Any = None, steps: Any = None) -> Any:
    st, en = _axes(starts) or (), _axes(ends) or ()
    ax = _axes(axes) or tuple(range(len(st)))
    sp = _axes(steps) or (1,) * len(st)
    index: list[slice] = [slice(None)] * np.ndim(data)
    for a, s, e, p in zip(ax, st, en, sp, strict=True):
        index[a] = slice(s, e, p)
    return np.asarray(data)[tuple(index)]


_CAST: Mapping[int, Any] = {1: np.float32, 6: np.int32, 7: np.int64, 9: bool, 11: np.float64}

Op = Callable[[list[Any], Mapping[str, Any]], list[Any]]


def _one(fn: Callable[..., Any]) -> Op:
    return lambda ins, attrs: [fn(*ins)]


_OPS: Mapping[str, Op] = {
    "Add": _one(np.add),
    "Mul": _one(np.multiply),
    "Div": _one(np.divide),
    "Relu": _one(lambda x: np.maximum(x, np.zeros((), dtype=np.asarray(x).dtype))),
    "Greater": _one(np.greater),
    "Shape": _one(lambda x: np.asarray(np.shape(x), dtype=np.int64)),
    "Reshape": _one(lambda x, shape: np.reshape(x, tuple(int(s) for s in np.asarray(shape).reshape(-1)))),
    "Gather": lambda ins, attrs: [np.take(ins[0], np.asarray(ins[1]), axis=int(attrs.get("axis", 0)))],
    "Transpose": lambda ins, attrs: [np.transpose(ins[0], attrs.get("perm"))],
    "Unsqueeze": _one(lambda x, axes: np.expand_dims(x, _axes(axes) or ())),
    "Squeeze": _one(lambda x, axes=None: np.squeeze(x, _axes(axes))),
    "Cast": lambda ins, attrs: [np.asarray(ins[0]).astype(_CAST[int(attrs["to"])])],
    "Clip": _one(lambda x, lo=None, hi=None: np.clip(x, lo if lo is not None else -np.inf, hi if hi is not None else np.inf)
                 .astype(np.asarray(x).dtype)),
    "Concat": lambda ins, attrs: [np.concatenate(ins, axis=int(attrs["axis"]))],
    "ReduceMax": lambda ins, attrs: [_arr(ins[0]).max(axis=_axes(attrs.get("axes", ins[1] if len(ins) > 1 else None)),
                                                      keepdims=bool(attrs.get("keepdims", 1)))],
    "ReduceSum": lambda ins, attrs: [_arr(ins[0]).sum(axis=_axes(ins[1] if len(ins) > 1 else None),
                                                      keepdims=bool(attrs.get("keepdims", 1)), dtype=_arr(ins[0]).dtype)],
    "DynamicQuantizeLinear": lambda ins, attrs: list(_dyn_quant(ins[0])),
    "ConvInteger": lambda ins, attrs: [_conv_integer(*_padded(ins, 4), attrs=attrs)],
    "MatMulInteger": _one(_matmul_integer),
    "Slice": _one(_slice),
}


class Graph:
    """Bộ thông dịch đồ thị ONNX nhỏ (các phép có trong ``_OPS``)."""

    def __init__(self, spec: Mapping[str, Any], tensors: Mapping[str, Any]) -> None:
        self.inputs: list[str] = list(spec["inputs"])
        self.outputs: list[str] = list(spec["outputs"])
        self.nodes: list[dict[str, Any]] = list(spec["nodes"])
        self.tensors = {k: np.asarray(v) for k, v in tensors.items()}
        known = set(self.tensors) | set(self.inputs) | {""}
        for node in self.nodes:
            if node["op"] not in _OPS:
                raise ValueError(f"phép ONNX chưa hỗ trợ: {node['op']}")
            missing = [name for name in node["inputs"] if name not in known]
            if missing:
                raise ValueError(f"đồ thị thiếu tensor {missing}")
            known.update(node["outputs"])
        if any(name not in known for name in self.outputs):
            raise ValueError("đồ thị thiếu đầu ra")

    def run(self, feeds: Mapping[str, Any]) -> list[Any]:
        """Chạy đồ thị, trả các đầu ra theo thứ tự ``outputs``."""
        values: dict[str, Any] = dict(self.tensors)
        values.update({k: np.asarray(v) for k, v in feeds.items()})
        for node in self.nodes:
            ins = [values[name] if name else None for name in node["inputs"]]
            while ins and ins[-1] is None:
                ins.pop()
            outs = _OPS[node["op"]](ins, node.get("attrs", {}))
            for name, value in zip(node["outputs"], outs, strict=False):
                values[name] = value
        return [values[name] for name in self.outputs]


def load_npz(path: Any) -> tuple[TreeEnsemble, Graph | None]:
    """Nạp ``chotto_url_model.npz``. Ném ``ValueError``/``OSError``/``KeyError`` nếu file hỏng."""
    with np.load(path, allow_pickle=False) as data:
        arrays = {name: data[name] for name in data.files}
    trees = TreeEnsemble(arrays)
    if "cnn_graph" not in arrays:
        return trees, None
    spec = json.loads(str(arrays["cnn_graph"]))
    # Tên tensor ONNX có "/" và ":", nên trong .npz lưu theo khóa "cnn_<số>" và bảng tên nằm trong spec["tensors"].
    tensors = {name: arrays[key] for name, key in dict(spec["tensors"]).items()}
    return trees, Graph(spec, tensors)
