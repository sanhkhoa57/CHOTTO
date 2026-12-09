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
        self.assertTrue(t.startswith("[TITLE] Vietcombank - Xác minh tài khoản [H]"))
        self.assertIn("[FORM] ", t)
        self.assertIn("Tên đăng nhập", t)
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
    def setUp(self) -> None:
        runtime.set_mode("on")

    def tearDown(self) -> None:
        runtime.set_model(None)
        runtime.set_mode("shadow")
        runtime.set_shadow_log(None)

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

    def test_gating_page_without_inputs(self) -> None:
        head = Head(w=(3.0, 3.0), b=-2.5, thr_high=0.95, thr_low=0.6, text_version=page_text.TEXT_VERSION,
                    model="fake", max_len=512)
        runtime.set_model(SemanticModel(KeywordEncoder(), head))   # p(1,0)=0.62: đủ ngưỡng thường
        # bài báo không có ô nhập, không tín hiệu luật cứng -> phải qua thr_strict (0.98) -> không cộng
        self.assertNotIn("SB_SEMANTIC", self.run_page("news_article.html", "https://bao.example.vn/a"))
        strict = Head(w=(9.0, 3.0), b=-2.5, thr_high=0.95, thr_low=0.6, text_version=page_text.TEXT_VERSION,
                      model="fake", max_len=512)
        runtime.set_model(SemanticModel(KeywordEncoder(), strict))  # p(1,0)=0.998 -> qua strict nhưng tối đa +15
        self.assertIn("SB_SEMANTIC", self.run_page("news_article.html", "https://bao.example.vn/a"))
        self.assertEqual(self.points["SB_SEMANTIC"], 15)

    def test_shadow_mode_logs_but_no_points(self) -> None:
        from chotto.sandbox.semantic.shadow import ShadowLog
        runtime.set_model(fake_model())
        runtime.set_mode("shadow")
        sl = ShadowLog(None)
        runtime.set_shadow_log(sl)
        self.assertNotIn("SB_SEMANTIC", self.run_page("phish_vcb.html", "https://vcb-xacminh.top/"))
        rows = sl.rows()
        self.assertEqual(len(rows), 1)
        self.assertNotIn("vcb-xacminh.top/", str(rows[0][1]))     # chỉ lưu hash của URL
        self.assertEqual(rows[0][8], 30)                          # điểm "lẽ ra" được cộng
        self.assertIn("SB_PASSWORD_FORM", str(rows[0][7]))

    def test_off_mode(self) -> None:
        runtime.set_model(fake_model())
        runtime.set_mode("off")
        self.assertNotIn("SB_SEMANTIC", self.run_page("phish_vcb.html", "https://vcb-xacminh.top/"))

    def test_kit_match(self) -> None:
        from chotto.sandbox.semantic.kits import KitLibrary
        lib = KitLibrary.from_json({"model": "fake", "text_version": page_text.TEXT_VERSION, "thr_cos": 0.99,
                                    "items": [{"kit": "vcb-otp", "emb": [1.0, 1.0]}]})
        head = Head(w=(0.0, 0.0), b=-5.0, thr_high=0.95, thr_low=0.6, text_version=page_text.TEXT_VERSION,
                    model="fake", max_len=512)       # head không bắt, chỉ kit bắt
        runtime.set_model(SemanticModel(KeywordEncoder(), head, lib))
        c = self.run_page("phish_vcb.html", "https://vcb-xacminh.top/")
        self.assertIn("SB_KIT_MATCH", c)
        self.assertEqual(self.points["SB_KIT_MATCH"], 30)
        self.assertNotIn("SB_SEMANTIC", c)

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


class DecideTest(unittest.TestCase):
    def test_table(self) -> None:
        from chotto.sandbox.detectors.semantic import decide
        from chotto.sandbox.semantic.kits import KitMatch
        h = fake_model().head            # thr_low 0.6, thr_high 0.85, thr_strict 0.98
        self.assertEqual(decide(h, 0.9, None, True)[:2], ("SB_SEMANTIC", 30))   # type: ignore[index]
        self.assertEqual(decide(h, 0.7, None, True)[:2], ("SB_SEMANTIC", 15))   # type: ignore[index]
        self.assertIsNone(decide(h, 0.9, None, False))                          # không cấu trúc: cần 0.98
        self.assertEqual(decide(h, 0.99, None, False)[:2], ("SB_SEMANTIC", 15))  # type: ignore[index]
        k = KitMatch("vcb", 0.95)
        self.assertEqual(decide(h, 0.1, k, False)[:2], ("SB_KIT_MATCH", 15))    # type: ignore[index]
        self.assertEqual(decide(h, 0.9, k, True)[:2], ("SB_SEMANTIC", 30))      # không cộng dồn


class PageTextV2Test(unittest.TestCase):
    def test_roles_and_chrome_removed(self) -> None:
        html = ("<html><head><title>Ưu đãi</title></head><body>"
                "<nav><a>Trang chủ</a><a>Tin tức</a></nav>"
                "<div class='cookie-banner'>Chúng tôi dùng cookie <div>chi tiết</div></div>"
                "<h1>Nhận hoàn tiền</h1><p>Chỉ hôm nay</p>"
                "<form><input type='tel' placeholder='Số điện thoại'><input type='password' name='pw'>"
                "<input type='submit' value='Xác nhận nhận quà'></form>"
                "<footer>Bản quyền 2026</footer><p>Kết thúc</p></body></html>")
        t = page_text.build_text(html)
        self.assertEqual(t, "[TITLE] Ưu đãi [H] Nhận hoàn tiền [FORM] <tel> Số điện thoại | <password> pw "
                            "[BTN] Xác nhận nhận quà [BODY] Chỉ hôm nay Kết thúc")
        for gone in ("Trang chủ", "cookie", "chi tiết", "Bản quyền"):
            self.assertNotIn(gone, t)

    def test_talking_about_otp_vs_asking(self) -> None:
        article = page_text.build_parts("<h1>Cảnh báo</h1><p>Không bao giờ đưa mã OTP cho ai</p>")
        phish = page_text.build_parts("<h1>Xác thực</h1><input placeholder='Nhập mã OTP'>")
        self.assertNotIn("OTP", article.form)
        self.assertIn("OTP", article.body)
        self.assertIn("OTP", phish.form)

    def test_drop_body_for_augment(self) -> None:
        parts = page_text.build_parts("<title>A</title><p>thân bài</p>")
        self.assertEqual(page_text.compose(parts, drop_body=True), "[TITLE] A")


class StructTest(unittest.TestCase):
    def test_features_from_html(self) -> None:
        from chotto.sandbox.semantic import struct
        html = (FIX / "phish_vcb.html").read_text(encoding="utf-8")
        f = dict(zip(struct.FEATURE_NAMES, struct.features_from_html(html, "https://vcb-xacminh.top/"), strict=True))
        self.assertEqual(f["has_password_input"], 1.0)
        self.assertEqual(f["rule:SB_PASSWORD_FORM"], 1.0)
        news = (FIX / "news_article.html").read_text(encoding="utf-8")
        g = struct.features_from_html(news, "https://bao.example.vn/a")
        self.assertEqual(g[0], 0.0)    # không có ô nhập

    def test_head_ws_version_checked(self) -> None:
        from chotto.sandbox.semantic import struct
        d = {"text_version": page_text.TEXT_VERSION, "model": "x", "w": [0.0], "b": 0,
             "thr": {"fpr_1": 0.5, "fpr_0_1": 0.9}, "ws": [0.0] * len(struct.FEATURE_NAMES)}
        with self.assertRaises(ValueError):
            Head.from_json(d)                         # thiếu struct_version
        d["struct_version"] = struct.STRUCT_VERSION
        self.assertEqual(len(Head.from_json(d).ws), len(struct.FEATURE_NAMES))


if __name__ == "__main__":
    unittest.main()
