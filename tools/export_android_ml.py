#!/usr/bin/env python3
"""Chuyển model Tầng 2.5 (``chotto/data/ml/chotto_url_model.npz``) sang định dạng nhị phân đơn giản cho Android
và sinh dữ liệu đối chiếu cho ``platforms/android`` (``MlParityTest``).

Đầu ra:
  * ``platforms/android/app/src/main/assets/ml/chotto_url_model.bin`` + ``chotto_url_meta.json``
  * ``tests/data/ml_features.json``: feature, mã ký tự, luật nền tảng của từng URL trong ``ml_vectors.json``
  * ``tests/data/engine_ml_vectors.json``: kết quả engine Python khi BẬT Tầng 2.5 (Tầng 3 tắt, Tầng 1 = danh sách khởi tạo)

Định dạng ``.bin`` (little-endian), Kotlin đọc ở ``UrlModel.kt``:
  "CHML", int32 version=1
  cây:  int32 n; int32 feature[n]; float32 threshold[n]; int32 true[n]; int32 false[n]; uint8 flags[n] (bit0 lá,
        bit1 thiếu giá trị đi nhánh đúng); float64 value[n]; int32 nRoots; int32 roots[nRoots]; float64 base
  CNN:  float32 embScale; int32 embZero; int32 vocab; int32 dim; uint8 emb[vocab*dim]
        int32 nConv; mỗi conv: int32 k, padL, padR, outCh; float32 scale; int32 zero; int8 w[outCh*dim*k]; float32 bias[outCh]
        fc1, fc2: int32 in, out; float32 scale; int32 zero; int8 w[in*out] (hàng = đầu vào); float32 bias[out]

CNN được đọc theo đúng kiến trúc của đồ thị ONNX hiện tại; đồ thị khác (train lại với kiến trúc khác) thì công cụ
dừng với lỗi thay vì xuất ra file sai.

Dùng: python tools/export_android_ml.py
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import sys
import tempfile
from pathlib import Path
from typing import Any, Final

import numpy as np

ROOT: Final[Path] = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

ML_DIR: Final[Path] = ROOT / "chotto" / "data" / "ml"
ASSETS: Final[Path] = ROOT / "platforms" / "android" / "app" / "src" / "main" / "assets" / "ml"
FEATURES_OUT: Final[Path] = ROOT / "tests" / "data" / "ml_features.json"
ENGINE_OUT: Final[Path] = ROOT / "tests" / "data" / "engine_ml_vectors.json"


def _cnn_layers(arrays: dict[str, Any]) -> dict[str, Any]:
    """Tách tham số CNN từ đồ thị, kiểm đúng kiến trúc Embedding → 5 ConvInteger → max/mean → fc1 → fc2."""
    spec = json.loads(str(arrays["cnn_graph"]))
    t = {name: arrays[key] for name, key in dict(spec["tensors"]).items()}
    nodes = spec["nodes"]
    convs = [n for n in nodes if n["op"] == "ConvInteger"]
    mats = [n for n in nodes if n["op"] == "MatMulInteger"]
    ops = {n["op"] for n in nodes}
    expected_ops = {"Shape", "Reshape", "Gather", "Mul", "Greater", "Transpose", "Unsqueeze", "ConvInteger", "Cast",
                    "ReduceSum", "Clip", "Add", "Relu", "Slice", "ReduceMax", "Div", "Concat", "DynamicQuantizeLinear",
                    "MatMulInteger", "Squeeze"}
    if ops != expected_ops or len(convs) != 5 or len(mats) != 2 or spec["inputs"] != ["chars"]:
        raise SystemExit(f"Kiến trúc CNN khác bản Android hỗ trợ: {sorted(ops)}")
    concat = next(n for n in nodes if n["op"] == "Concat")
    if len(concat["inputs"]) != 10:
        raise SystemExit("Concat phải gồm max + mean của 5 conv")
    emb_q = t["emb.weight_quantized"]
    layers: dict[str, Any] = {"emb_scale": float(t["emb.weight_scale"]), "emb_zero": int(t["emb.weight_zero_point"]),
                              "emb": emb_q.astype(np.uint8), "convs": []}
    for i, node in enumerate(convs):
        x, w_name, xz, wz = node["inputs"]
        if xz != "emb.weight_zero_point" or w_name != f"convs.{i}.weight_quantized":
            raise SystemExit(f"ConvInteger {i} có đầu vào lạ: {node['inputs']}")
        a = node["attrs"]
        if list(a.get("strides", [1])) != [1] or list(a.get("dilations", [1])) != [1] or int(a.get("group", 1)) != 1:
            raise SystemExit("ConvInteger chỉ hỗ trợ stride/dilation/group = 1")
        w = t[w_name]
        layers["convs"].append({"k": int(w.shape[2]), "pads": [int(p) for p in a["pads"]],
                                "scale": float(t[f"convs.{i}.weight_scale"]), "zero": int(t[wz]),
                                "w": w.astype(np.int8), "bias": t[f"convs.{i}.bias"].astype(np.float32)})
    for name, node in zip(("fc1", "fc2"), mats, strict=True):
        w = t[f"{name}.weight_Transposed_quantized"]
        if node["inputs"][1] != f"{name}.weight_Transposed_quantized":
            raise SystemExit(f"MatMulInteger {name} có đầu vào lạ")
        layers[name] = {"scale": float(t[f"{name}.weight_Transposed_scale"]),
                        "zero": int(t[f"{name}.weight_Transposed_zero_point"]),
                        "w": w.astype(np.int8), "bias": t[f"{name}.bias"].astype(np.float32)}
    if layers["fc1"]["w"].shape[0] != 2 * sum(c["w"].shape[0] for c in layers["convs"]):
        raise SystemExit("fc1 không khớp số kênh conv")
    return layers


def export_model() -> dict[str, Any]:
    """Ghi ``.bin`` + meta vào assets Android. Trả meta đã ghi."""
    meta = json.loads((ML_DIR / "chotto_url_meta.json").read_text("utf-8"))
    blob = (ML_DIR / meta["numpy"]["file"]).read_bytes()
    if hashlib.sha256(blob).hexdigest() != meta["numpy"]["sha256"]:
        raise SystemExit("sha256 của .npz không khớp meta")
    with np.load(ML_DIR / meta["numpy"]["file"], allow_pickle=False) as data:
        arrays = {name: data[name] for name in data.files}
    out = bytearray(b"CHML") + struct.pack("<i", 1)
    n = len(arrays["tree_feature"])
    flags = arrays["tree_leaf"].astype(np.uint8) | (arrays["tree_missing_true"].astype(np.uint8) << 1)
    out += struct.pack("<i", n)
    for arr, dtype in ((arrays["tree_feature"], "<i4"), (arrays["tree_threshold"], "<f4"), (arrays["tree_true"], "<i4"),
                       (arrays["tree_false"], "<i4"), (flags, "u1"), (arrays["tree_value"], "<f8")):
        out += np.ascontiguousarray(arr, dtype=dtype).tobytes()
    roots = arrays["tree_roots"]
    out += struct.pack("<i", len(roots)) + np.ascontiguousarray(roots, dtype="<i4").tobytes()
    out += struct.pack("<d", float(np.asarray(arrays["tree_base"]).reshape(-1)[0]))
    cnn = _cnn_layers(arrays)
    vocab, dim = cnn["emb"].shape
    out += struct.pack("<fiii", cnn["emb_scale"], cnn["emb_zero"], vocab, dim) + cnn["emb"].tobytes()
    out += struct.pack("<i", len(cnn["convs"]))
    for c in cnn["convs"]:
        out_ch, in_ch, k = c["w"].shape
        if in_ch != dim:
            raise SystemExit("conv không khớp số chiều embedding")
        out += struct.pack("<iiiifi", k, c["pads"][0], c["pads"][1], out_ch, c["scale"], c["zero"])
        out += c["w"].tobytes() + c["bias"].astype("<f4").tobytes()
    for name in ("fc1", "fc2"):
        layer = cnn[name]
        rows, cols = layer["w"].shape
        out += struct.pack("<iifi", rows, cols, layer["scale"], layer["zero"])
        out += layer["w"].tobytes() + layer["bias"].astype("<f4").tobytes()
    ASSETS.mkdir(parents=True, exist_ok=True)
    (ASSETS / "chotto_url_model.bin").write_bytes(bytes(out))
    android_meta = {
        "about": "Sinh bởi tools/export_android_ml.py từ chotto/data/ml (đừng sửa tay).",
        "version": meta["version"], "feature_version": meta["feature_version"], "char_version": meta["char_version"],
        "char_maxlen": meta["char_maxlen"], "w": meta["ensemble"]["w"], "thresholds": meta["thresholds"],
        "sha256": hashlib.sha256(bytes(out)).hexdigest(),
    }
    (ASSETS / "chotto_url_meta.json").write_text(json.dumps(android_meta, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"Đã ghi {ASSETS / 'chotto_url_model.bin'} ({len(out)} byte)")
    return android_meta


def export_features() -> None:
    """Feature + mã ký tự + luật nền tảng cho mọi URL của ``ml_vectors.json`` (để so từng số với Kotlin)."""
    from chotto.ml import url_features as f

    urls = [row["url"] for row in json.loads((ROOT / "tests/data/ml_vectors.json").read_text("utf-8"))["vectors"]]
    rows = []
    for url in urls:
        p = f.parse(url)
        rule = f.platform_rule(url)
        rows.append({
            "url": url, "features": f.extract(url), "chars": f.char_encode(url),
            "host": p["host"], "reg": p["reg"], "path": p["path"], "query": p["query"],
            "platform_kind": p["platform_kind"], "platform": p["platform"], "tenant": p["tenant"],
            "applicable": f.model_applicable(url), "rule": None if rule is None else [rule[0], rule[1]],
        })
    payload = {"about": "Sinh bởi tools/export_android_ml.py từ chotto/ml/url_features.py.",
               "feature_version": f.FEATURE_VERSION, "char_version": f.CHAR_VERSION, "rows": rows}
    FEATURES_OUT.write_text(json.dumps(payload, ensure_ascii=False) + "\n", "utf-8")
    print(f"Đã ghi {len(rows)} dòng vào {FEATURES_OUT}")


def export_engine_vectors() -> None:
    """Kết quả engine Python khi BẬT Tầng 2.5, trên cùng tập URL với ``engine_vectors.json`` + ``ml_vectors.json``."""
    with tempfile.TemporaryDirectory(prefix="chotto-vectors-") as data_dir:
        os.environ["CHOTTO_DATA_DIR"] = data_dir
        from chotto.config import DEFAULTS, load_rules
        from chotto.engine import Engine
        from gen_engine_vectors import vector

        engine = Engine(dict(DEFAULTS, tier3_enabled=False, ai_advice=True, ml_enabled=True), rules=load_rules())
        old = json.loads((ROOT / "tests/data/engine_vectors.json").read_text("utf-8"))["vectors"]
        ml = json.loads((ROOT / "tests/data/ml_vectors.json").read_text("utf-8"))["vectors"]
        urls = list(dict.fromkeys([v["url"] for v in old] + [v["url"] for v in ml] + [
            "https://sites.google.com/view/hotro-gereina/",
            "https://sites.google.com/view/vietcombank-xacminh/",
            "https://docs.google.com/forms/d/e/1FAIpQLSf-dangnhap-nhanqua/viewform",
            "https://vcb-login.github.io/",
            "https://momo-nhanqua.web.app/",
            "https://my-portfolio.github.io/",
            "https://zalo.me/g/abc123",
            "https://vcb-digibanks.top/xac-nhan",
        ]))
        vectors = []
        for url in urls:
            row = vector(engine, url)
            result = engine.inspect(url)
            row["ml_raw"] = next((int(s.get("raw", 0)) for s in result.signals if s["code"] == "ml"), 0)
            vectors.append(row)
        engine.release()
    payload = {"about": "Sinh bởi tools/export_android_ml.py; Tầng 2.5 BẬT, Tầng 3 tắt, Tầng 1 = danh sách đen khởi tạo.",
               "vectors": vectors}
    ENGINE_OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=0) + "\n", "utf-8")
    with_ml = sum(1 for v in vectors if any(s[0] == "ml" for s in v["signals"]))
    with_rule = sum(1 for v in vectors if any(s[0] == "platform_abuse" for s in v["signals"]))
    print(f"Đã ghi {len(vectors)} vector vào {ENGINE_OUT} ({with_ml} có điểm AI, {with_rule} có luật nền tảng)")


def main() -> int:
    export_model()
    export_features()
    export_engine_vectors()
    return 0


if __name__ == "__main__":
    sys.exit(main())
