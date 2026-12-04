"""Chuyển model ML (ONNX, từ notebook Kaggle) sang ``chotto_url_model.npz`` cho backend numpy (``chotto/ml/npmodel.py``).

Chạy MỘT LẦN mỗi khi thay model, trong môi trường tạm có onnx + onnxruntime (chưa có bản cho Python 3.15):

    uv run --no-project --python 3.14 --with onnx --with onnxruntime --with numpy \
        python tools/ml_export_numpy.py <thư mục chứa chotto_url_lgbm.onnx, chotto_url_charcnn_int8.onnx, chotto_url_meta.json>

Kết quả:
  * ``chotto/data/ml/chotto_url_model.npz`` (cây LightGBM trải phẳng + đồ thị char-CNN int8);
  * ``chotto/data/ml/chotto_url_meta.json`` (meta gốc + khóa ``numpy``: tên file và sha256);
  * ``tests/data/ml_vectors.json``: xác suất do onnxruntime tính cho các URL mẫu; ``tests/test_ml.py`` so backend numpy với nó.

Trước khi ghi, công cụ tự so backend numpy với onnxruntime trên toàn bộ URL mẫu và dừng nếu lệch.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import onnx  # type: ignore[import-not-found]
import onnxruntime  # type: ignore[import-not-found]
from onnx import numpy_helper

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from chotto.ml import npmodel, url_features  # noqa: E402

NPZ_FILE = "chotto_url_model.npz"
TOLERANCE = 1e-5
EXTRA_URLS = [
    "https://sites.google.com/view/hotro-gereina/",
    "https://sites.google.com/view/lophoc-toan-10a/home",
    "https://garena-ff-free-event.blogspot.com/",
    "https://lophoc-toan-10a.blogspot.com/",
    "https://vcb-digibanks.top/xac-nhan",
    "https://abc-shop.xyz/",
    "https://abc-shop.xyz/tai-khoan/xac-nhan",
    "https://login.account.rakuten.com/",
    "https://zalo.me/g/abc123",
    "http://volgabite.com/",
    "x.vn",
    "",
]


def export_trees(path: Path) -> dict[str, Any]:
    """Trải phẳng ``TreeEnsembleClassifier`` nhị phân thành mảng numpy."""
    graph = onnx.load(str(path)).graph
    trees = [n for n in graph.node if n.op_type == "TreeEnsembleClassifier"]
    if len(trees) != 1:
        raise SystemExit(f"{path.name}: cần đúng một TreeEnsembleClassifier")
    a = {x.name: onnx.helper.get_attribute_value(x) for x in trees[0].attribute}
    if a.get("post_transform") != b"LOGISTIC":
        raise SystemExit(f"post_transform chưa hỗ trợ: {a.get('post_transform')!r}")
    if list(a.get("classlabels_int64s", [])) != [0, 1] or set(a["class_ids"]) != {0}:
        raise SystemExit("chỉ hỗ trợ phân loại nhị phân (một lớp trọng số)")
    if a.get("base_values"):
        base = float(a["base_values"][0])
    else:
        base = 0.0
    modes = [m.decode() for m in a["nodes_modes"]]
    if set(modes) - {"LEAF", "BRANCH_LEQ"}:
        raise SystemExit(f"nodes_modes chưa hỗ trợ: {set(modes)}")
    key = {(t, n): i for i, (t, n) in enumerate(zip(a["nodes_treeids"], a["nodes_nodeids"], strict=True))}
    size = len(modes)
    leaf = np.array([m == "LEAF" for m in modes])
    true_next = np.zeros(size, np.int64)
    false_next = np.zeros(size, np.int64)
    for i, t in enumerate(a["nodes_treeids"]):
        if not leaf[i]:
            true_next[i] = key[(t, a["nodes_truenodeids"][i])]
            false_next[i] = key[(t, a["nodes_falsenodeids"][i])]
    value = np.zeros(size, np.float64)
    for t, n, w in zip(a["class_treeids"], a["class_nodeids"], a["class_weights"], strict=True):
        value[key[(t, n)]] += float(np.float32(w))
    tree_ids = sorted(set(a["nodes_treeids"]))
    roots = np.array([key[(t, 0)] for t in tree_ids], np.int64)
    missing = np.array(a.get("nodes_missing_value_tracks_true", [0] * size), dtype=bool)
    return {
        "tree_feature": np.array(a["nodes_featureids"], np.int32),
        "tree_threshold": np.array(a["nodes_values"], np.float32),
        "tree_true": true_next.astype(np.int32), "tree_false": false_next.astype(np.int32),
        "tree_missing_true": missing, "tree_leaf": leaf, "tree_value": value,
        "tree_roots": roots.astype(np.int32), "tree_base": np.array([base], np.float64),
    }


def export_graph(path: Path) -> dict[str, Any]:
    """Đồ thị char-CNN: nút + tensor (initializer và Constant)."""
    graph = onnx.load(str(path)).graph
    tensors: dict[str, np.ndarray] = {t.name: numpy_helper.to_array(t) for t in graph.initializer}
    nodes: list[dict[str, Any]] = []
    for node in graph.node:
        attrs = {x.name: onnx.helper.get_attribute_value(x) for x in node.attribute}
        if node.op_type == "Constant":
            tensors[node.output[0]] = numpy_helper.to_array(attrs["value"])
            continue
        clean: dict[str, Any] = {}
        for name, value in attrs.items():
            if isinstance(value, bytes):
                value = value.decode()
            elif isinstance(value, (list, tuple)):
                value = [v.decode() if isinstance(v, bytes) else v for v in value]
            elif not isinstance(value, (int, float, str)):
                raise SystemExit(f"thuộc tính chưa hỗ trợ: {node.op_type}.{name}")
            clean[name] = value
        nodes.append({"op": node.op_type, "inputs": list(node.input), "outputs": list(node.output), "attrs": clean})
    names = {name: f"cnn_{i}" for i, name in enumerate(tensors)}
    spec = {"inputs": [i.name for i in graph.input if i.name not in tensors], "outputs": [o.name for o in graph.output],
            "nodes": nodes, "tensors": names}
    out: dict[str, Any] = {key: tensors[name] for name, key in names.items()}
    out["cnn_graph"] = np.array(json.dumps(spec, ensure_ascii=False))
    return out


def sample_urls() -> list[str]:
    vectors = json.loads((ROOT / "tests/data/engine_vectors.json").read_text("utf-8"))["vectors"]
    seen: dict[str, None] = {}
    for url in [v["url"] for v in vectors] + EXTRA_URLS:
        seen.setdefault(url, None)
    return list(seen)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("source", type=Path, help="thư mục chứa model ONNX + chotto_url_meta.json")
    parser.add_argument("--out", type=Path, default=ROOT / "chotto/data/ml")
    parser.add_argument("--vectors", type=Path, default=ROOT / "tests/data/ml_vectors.json")
    args = parser.parse_args(argv)

    meta = json.loads((args.source / "chotto_url_meta.json").read_text("utf-8"))
    if meta.get("feature_version") != url_features.FEATURE_VERSION or meta.get("char_version") != url_features.CHAR_VERSION:
        raise SystemExit("meta lệch phiên bản với chotto/ml/url_features.py")
    lgbm_file = args.source / meta["lgbm"]["file"]
    cnn_file = args.source / meta["cnn"]["file"]
    arrays = export_trees(lgbm_file) | export_graph(cnn_file)

    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    blob = buffer.getvalue()
    trees, graph = npmodel.load_npz(io.BytesIO(blob))
    assert graph is not None

    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 1
    ort_lgbm = onnxruntime.InferenceSession(str(lgbm_file), options, providers=["CPUExecutionProvider"])
    ort_cnn = onnxruntime.InferenceSession(str(cnn_file), options, providers=["CPUExecutionProvider"])
    w = float(meta["ensemble"]["w"])
    maxlen = int(meta.get("char_maxlen", url_features.CHAR_MAXLEN))
    rows, worst = [], 0.0
    for url in sample_urls():
        feats = np.asarray([url_features.extract(url)], np.float32)
        out = ort_lgbm.run(None, {meta["lgbm"]["input"]: feats})[int(meta["lgbm"]["prob_output_index"])][0]
        p_lgbm = float(out[1] if isinstance(out, dict) else out[-1])
        chars = np.asarray([url_features.char_encode(url, maxlen)], np.int64)
        z_cnn = float(np.asarray(ort_cnn.run(None, {meta["cnn"]["input"]: chars})[0]).reshape(-1)[0])
        clipped = min(1 - 1e-6, max(1e-6, p_lgbm))
        z = w * math.log(clipped / (1 - clipped)) + (1 - w) * z_cnn
        p = 1 / (1 + math.exp(-z))
        np_lgbm = trees.predict(feats[0])
        np_cnn = float(np.asarray(graph.run({"chars": chars})[0]).reshape(-1)[0])
        worst = max(worst, abs(np_lgbm - p_lgbm), abs(np_cnn - z_cnn) / 10)
        rows.append({"url": url, "p_lgbm": round(p_lgbm, 9), "z_cnn": round(z_cnn, 7), "p": round(p, 9)})
    print(f"{len(rows)} URL, lệch lớn nhất numpy↔onnxruntime: {worst:.2e}")
    if worst > TOLERANCE:
        raise SystemExit("backend numpy lệch onnxruntime, không ghi file")

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / NPZ_FILE).write_bytes(blob)
    meta["numpy"] = {"file": NPZ_FILE, "sha256": hashlib.sha256(blob).hexdigest()}
    (args.out / "chotto_url_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", "utf-8")
    payload = {"about": "Sinh bởi tools/ml_export_numpy.py: xác suất onnxruntime của model ML, so với backend numpy.",
               "model_version": meta.get("version"), "vectors": rows}
    args.vectors.write_text(json.dumps(payload, ensure_ascii=False, indent=0) + "\n", "utf-8")
    print(f"Đã ghi {args.out / NPZ_FILE} ({len(blob) / 1e6:.2f} MB) và {args.vectors}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
