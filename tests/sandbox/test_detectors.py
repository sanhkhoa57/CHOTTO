"""Detector + inspector trên fixture HTML. Fetcher giả, không mạng."""
import unittest
from types import MappingProxyType

from chotto.sandbox.inspector import SandboxInspector
from chotto.sandbox.models import FetchError, FetchResult, Hop

from ._helpers import FakeFetcher, page


def run(fr: FetchResult, url: str, base: int = 30, rescore=None):  # type: ignore[no-untyped-def]
    ins = SandboxInspector(fetcher=FakeFetcher(fr), rescore=rescore)  # type: ignore[arg-type]
    try:
        return ins.inspect(url, base, "WARN" if base >= 30 else "SAFE")
    finally:
        ins.close()


def codes(v) -> set[str]:  # type: ignore[no-untyped-def]
    return {s.code for s in v.signals}


class DetectorTest(unittest.TestCase):
    def test_phish_vcb(self) -> None:
        url = "https://vcb-xacminh.top/login"
        v = run(page("phish_vcb.html", url), url, base=20)
        c = codes(v)
        for code in ("SB_PASSWORD_FORM", "SB_SENSITIVE_FIELD", "SB_FORM_EXFIL", "SB_BRAND_MISMATCH",
                     "SB_HOTLINK_BRAND", "SB_LURE_VI"):
            self.assertIn(code, c)
        self.assertEqual(v.sandbox_points, 60)  # trần
        self.assertEqual(v.final_score, 80)
        self.assertEqual(v.level, "HIGH")
        self.assertLessEqual(len(v.reasons), 3)

    def test_telegram(self) -> None:
        url = "https://ff-sukien.web.app/"
        v = run(page("telegram_form.html", url), url, base=15)
        c = codes(v)
        self.assertIn("SB_TELEGRAM_EXFIL", c)
        self.assertIn("SB_PASSWORD_FORM", c)   # nền tảng host
        self.assertIn("SB_LURE_VI", c)
        self.assertEqual(v.level, "HIGH")

    def test_official_bank_login_clean(self) -> None:
        url = "https://digibank.vietcombank.com.vn/login"
        v = run(page("clean_bank_login.html", url), url, base=10)
        self.assertEqual(codes(v), set())
        self.assertEqual(v.final_score, 10)

    def test_news_article_no_brand_mismatch(self) -> None:
        url = "https://baomoi.example.vn/canh-bao"
        v = run(page("news_article.html", url), url, base=10)
        self.assertNotIn("SB_BRAND_MISMATCH", codes(v))
        self.assertNotIn("SB_FORM_EXFIL", codes(v))
        self.assertNotIn("SB_SENSITIVE_FIELD", codes(v))
        self.assertEqual(v.level, "SAFE")

    def test_forum_login_not_flagged(self) -> None:
        url = "https://yeuxe.example.com/login"
        v = run(page("forum_login.html", url), url, base=10)
        self.assertEqual(codes(v), set())

    def test_redirect_rescored(self) -> None:
        url = "https://bit.ly/abc"
        final = "https://scam-site.top/"
        fr = page("forum_login.html", url, final_url=final,
                  hops=(Hop(url, 301, "start"), Hop(final, 200, "http")))
        v = run(fr, url, base=0, rescore=lambda u: 55 if "scam" in u else 0)
        self.assertIn("SB_REDIRECT_CROSS", codes(v))
        self.assertIn("SB_PASSWORD_FORM", codes(v))   # đã đổi tên miền
        self.assertEqual(v.redirect_score, 55)
        self.assertEqual(v.final_score, 80)

    def test_download_apk(self) -> None:
        url = "https://bit.ly/app"
        fr = FetchResult(url, "https://cdn.x.top/vneid.apk", (Hop(url, 302, "start"),), 200,
                         "application/vnd.android.package-archive")
        v = run(fr, url, base=0)
        self.assertIn("SB_DOWNLOAD", codes(v))
        self.assertGreaterEqual(v.final_score, 40)

    def test_tls_invalid(self) -> None:
        url = "https://x.example.com/"
        v = run(FetchResult(url, url, error=FetchError.TLS_ERROR, tls_ok=False), url, base=20)
        self.assertEqual(codes(v), {"SB_TLS_INVALID"})
        self.assertEqual(v.final_score, 40)

    def test_unreachable_fail_open(self) -> None:
        url = "https://x.example.com/"
        v = run(FetchResult(url, url, error=FetchError.TIMEOUT), url, base=25)
        self.assertEqual(v.final_score, 25)
        self.assertEqual(v.level, "SAFE")
        self.assertEqual(v.fetch_error, "timeout")

    def test_obfuscated_and_iframe(self) -> None:
        html = ('<html><body><iframe src="https://evil.top/x" style="position:fixed;width:100%"></iframe>'
                '<script>eval(atob("ZG9jdW1lbnQ="))</script></body></html>')
        url = "https://a.example.com/"
        fr = FetchResult(url, url, (Hop(url, 200, "start"),), 200, "text/html",
                         MappingProxyType({}), html.encode(), html)
        c = codes(run(fr, url, base=10))
        self.assertIn("SB_OBFUSCATED_JS", c)
        self.assertIn("SB_FULLPAGE_IFRAME", c)

    def test_pin_not_matching_shipping(self) -> None:
        html = ('<html><body><form action="/x"><input name="shipping_address" placeholder="Địa chỉ">'
                '</form></body></html>')
        url = "https://shop.example.com/"
        fr = FetchResult(url, url, (Hop(url, 200, "start"),), 200, "text/html", MappingProxyType({}),
                         html.encode(), html)
        self.assertNotIn("SB_SENSITIVE_FIELD", codes(run(fr, url, base=10)))

    def test_detector_crash_isolated(self) -> None:
        url = "https://vcb-xacminh.top/login"

        def boom(ctx):  # type: ignore[no-untyped-def]
            raise RuntimeError("x")
        from chotto.sandbox.detectors import DETECTORS
        ins = SandboxInspector(fetcher=FakeFetcher(page("phish_vcb.html", url)),  # type: ignore[arg-type]
                               detectors=(boom, *DETECTORS))
        v = ins.inspect(url, 20)
        ins.close()
        self.assertTrue(v.ran)
        self.assertGreater(v.sandbox_points, 0)


if __name__ == "__main__":
    unittest.main()
