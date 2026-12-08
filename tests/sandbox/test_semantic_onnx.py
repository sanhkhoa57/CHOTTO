"""Chạy thật OnnxEncoder + tokenizers với một model ONNX tí hon tự dựng (bỏ qua nếu thiếu thư viện)."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from chotto.sandbox.semantic import page_text, runtime

HAVE = all(importlib.util.find_spec(m) for m in ("onnxruntime", "tokenizers", "numpy", "onnx"))


def build_tiny_model(d: Path, dim: int = 4) -> None:
    import numpy as np
    import onnx
    from onnx import TensorProto, helper, numpy_helper
    from tokenizers import Tokenizer, models, pre_tokenizers

    vocab = {"[UNK]": 0, "query": 1, ":": 2, "khóa": 3, "tài": 4, "khoản": 5, "<": 6, "password": 7, ">": 8}
    tok = Tokenizer(models.WordLevel(vocab, unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    tok.save(str(d / "tokenizer.json"))
    table = np.zeros((len(vocab), dim), np.float32)
    table[vocab["khóa"], 0] = 10.0
    table[vocab["password"], 1] = 10.0
    table[0, 3] = 0.1          # [UNK] -> chiều trung tính
    graph = helper.make_graph(
        [helper.make_node("Gather", ["table", "input_ids"], ["last_hidden_state"], axis=0)],
        "tiny",
        [helper.make_tensor_value_info("input_ids", TensorProto.INT64, [1, None]),
         helper.make_tensor_value_info("attention_mask", TensorProto.INT64, [1, None])],
        [helper.make_tensor_value_info("last_hidden_state", TensorProto.FLOAT, [1, None, dim])],
        [numpy_helper.from_array(table, "table")])
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)])
    model.ir_version = 8
    onnx.save(model, str(d / "encoder.onnx"))
    (d / "head.json").write_text(json.dumps({
        "text_version": page_text.TEXT_VERSION, "model": "tiny", "max_len": 64, "dim": dim,
        "w": [8.0, 8.0, 0.0, 0.0], "b": -6.0, "thr": {"fpr_1": 0.5, "fpr_0_1": 0.9}}), encoding="utf-8")


@unittest.skipUnless(HAVE, "cần onnxruntime, tokenizers, numpy, onnx")
class OnnxRuntimeTest(unittest.TestCase):
    def test_load_and_score(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            build_tiny_model(Path(d))
            m = runtime.load(Path(d))
            assert m is not None
            e = m.encoder.embed("query: tài khoản khóa")
            self.assertAlmostEqual(sum(x * x for x in e), 1.0, places=4)   # đã chuẩn hoá L2
            hi = m.score_html("<title>Tài khoản bị khóa</title><input type=password>")
            lo = m.score_html("<p>Tin tức thời sự hôm nay</p>")
            assert hi is not None and lo is not None
            self.assertGreater(hi, 0.9)
            self.assertLess(lo, 0.1)

    def test_env_dir(self) -> None:
        import os
        with tempfile.TemporaryDirectory() as d:
            build_tiny_model(Path(d))
            old = os.environ.get("CHOTTO_SEMANTIC_DIR")
            os.environ["CHOTTO_SEMANTIC_DIR"] = d
            try:
                self.assertEqual(runtime.find_model_dir(), Path(d))
            finally:
                if old is None:
                    del os.environ["CHOTTO_SEMANTIC_DIR"]
                else:
                    os.environ["CHOTTO_SEMANTIC_DIR"] = old


if __name__ == "__main__":
    unittest.main()
