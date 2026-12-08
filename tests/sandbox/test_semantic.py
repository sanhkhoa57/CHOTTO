"""Model ngữ nghĩa: page_text, đầu phân loại, detector SB_SEMANTIC (encoder giả, không cần onnxruntime)."""
import json
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path

from chotto.sandbox.inspector import SandboxInspector
from chotto.sandbox.semantic import page_text, runtime
from chotto.sandbox.semantic.runtime import Head, SemanticModel

from ._helpers import FIX, FakeFetcher, page


class KeywordEncoder:
    """Encoder giả: chiều 0 = có chữ 'khóa', chiều 1 = có ô mật khẩu."""

    def embed(self, text: str) -> Sequence[float]:
        return [1.0 if "khóa" in text else 0.0, 1.0 if "<password>" in text else 0.0]


def fake_model() -> SemanticModel:
    head = Head(w=(3.0, 3.0), b=-4.0, thr_high=0.85, thr_low=0.6, text_version=page_text.TEXT_VERSION,
                model="fake", max_len=512)
    return SemanticModel(KeywordEncoder(), head)


class PageTextTest(unittest.TestCase):
    def test_sections_and_no_url(self) -> None:
        t = page_text.build_text((FIX / "phish_vcb.html").read_text(encoding="utf-8"))
        self.assertTrue(t.startswith("[TITLE] Vietcombank - Xác minh tài khoản [HEAD]"))
        self.assertIn("[FORM] Tên đăng nhập", t)
        self.assertIn("<password>", t)
        self.assertNotIn("collector.top", t)          # action của form không vào văn bản
        self.assertNotIn("vietcombank.com.vn", t)     # URL tài nguyên không vào văn bản
        self.assertLessEqual(len(t), page_text.MAX_CHARS)

    def test_scripts_ignored_and_empty(self) -> None:
        self.assertEqual(page_text.build_text("<script>var a='lừa đảo'</script><style>x{}</style>"), "")
        self.assertEqual(page_text.model_input(""), "")
        self.assertTrue(page_text.model_input("<p>xin chào</p>").startswith("query: "))

    def test_broken_html_and_nfc(self) -> None:
        import unicodedata
        t = page_text.build_text("<p>" + unicodedata.normalize("NFD", "Tiếng Việt") + "<div><<<")
        self.assertIn("Tiếng Việt", t)

    def test_long_page_clipped(self) -> None:
        self.assertLessEqual(len(page_text.build_text("<p>" + "chữ " * 100000 + "</p>")), page_text.MAX_CHARS)


class RuntimeTest(unittest.TestCase):
    def test_head_prob(self) -> None:
        m = fake_model()
        self.assertGreater(m.head.prob([1, 1]), 0.85)
        self.assertLess(m.head.prob([0, 0]), 0.1)
        with self.assertRaises(ValueError):
            m.head.prob([1.0])   # sai số chiều phải báo lỗi, không im lặng

    def test_load_missing_dir(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "head.json").write_text(json.dumps({
                "text_version": page_text.TEXT_VERSION + 1, "model": "x", "w": [0.0], "b": 0,
                "thr": {"fpr_1": 0.5, "fpr_0_1": 0.9}}), encoding="utf-8")
            self.assertIsNone(runtime.load(Path(d)))   # lệch TEXT_VERSION -> không dùng

    def test_load_without_onnx_files_is_none(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "head.json").write_text(json.dumps({
                "text_version": page_text.TEXT_VERSION, "model": "x", "w": [0.0], "b": 0,
                "thr": {"fpr_1": 0.5, "fpr_0_1": 0.9}}), encoding="utf-8")
            self.assertIsNone(runtime.load(Path(d)))   # thiếu encoder.onnx / thư viện -> None, không ném lỗi


class DetectorSemanticTest(unittest.TestCase):
    def tearDown(self) -> None:
        runtime.set_model(None)

    def run_page(self, name: str, url: str, base: int = 10) -> set[str]:
        ins = SandboxInspector(fetcher=FakeFetcher(page(name, url)))  # type: ignore[arg-type]
        try:
            v = ins.inspect(url, base)
        finally:
            ins.close()
        self.points = {s.code: s.points for s in v.signals}
        return {s.code for s in v.signals}

    def test_high(self) -> None:
        runtime.set_model(fake_model())
        self.assertIn("SB_SEMANTIC", self.run_page("phish_vcb.html", "https://vcb-xacminh.top/"))
        self.assertEqual(self.points["SB_SEMANTIC"], 30)

    def test_low_band(self) -> None:
        runtime.set_model(fake_model())
        # trang diễn đàn có ô mật khẩu nhưng không có chữ "khóa": p = sigmoid(-1) ~ 0.27 -> không tín hiệu
        self.assertNotIn("SB_SEMANTIC", self.run_page("forum_login.html", "https://yeuxe.example.com/login"))
        # bài báo có "khóa" nhưng không có ô mật khẩu: p = sigmoid(-1) -> không tín hiệu
        self.assertNotIn("SB_SEMANTIC", self.run_page("news_article.html", "https://bao.example.vn/a"))

    def test_points_low(self) -> None:
        head = Head(w=(3.0, 3.0), b=-2.5, thr_high=0.95, thr_low=0.6, text_version=page_text.TEXT_VERSION,
                    model="fake", max_len=512)
        runtime.set_model(SemanticModel(KeywordEncoder(), head))   # p(1,0)=0.62 -> mức thấp
        self.assertIn("SB_SEMANTIC", self.run_page("news_article.html", "https://bao.example.vn/a"))
        self.assertEqual(self.points["SB_SEMANTIC"], 15)

    def test_no_model_no_signal(self) -> None:
        runtime.set_model(None)
        self.assertNotIn("SB_SEMANTIC", self.run_page("phish_vcb.html", "https://vcb-xacminh.top/"))

    def test_model_crash_isolated(self) -> None:
        class Boom:
            def embed(self, text: str) -> Sequence[float]:
                raise RuntimeError("onnx hỏng")
        runtime.set_model(SemanticModel(Boom(), fake_model().head))
        c = self.run_page("phish_vcb.html", "https://vcb-xacminh.top/")
        self.assertNotIn("SB_SEMANTIC", c)
        self.assertIn("SB_PASSWORD_FORM", c)   # các detector khác vẫn chạy


if __name__ == "__main__":
    unittest.main()
