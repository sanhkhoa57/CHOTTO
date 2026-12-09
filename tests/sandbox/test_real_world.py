"""Báo nhầm gặp khi chạy thử với link thật trên Windows (2026-12-08), giữ lại làm hồi quy."""
import ssl
import unittest
from types import MappingProxyType
from unittest import mock

from chotto.config import load_rules
from chotto.sandbox.fetcher import SafeFetcher
from chotto.sandbox.inspector import SandboxInspector
from chotto.sandbox.models import FetchError, FetchResult, Hop
from chotto.tier2 import is_trusted

from ._helpers import FakeFetcher

_RULES = load_rules()


def _html(url: str, final: str, html: str) -> FetchResult:
    return FetchResult(url, final, (Hop(url, 302, "start"), Hop(final, 200, "http")), 200, "text/html",
                       MappingProxyType({}), html.encode(), html)


def _run(fr: FetchResult, url: str, base: int = 0, rescore=None):  # type: ignore[no-untyped-def]
    ins = SandboxInspector(fetcher=FakeFetcher(fr), rescore=rescore,  # type: ignore[arg-type]
                           is_trusted=lambda h: is_trusted(h, _RULES))
    try:
        return ins.inspect(url, base, "SAFE")
    finally:
        ins.close()


def _codes(v) -> set[str]:  # type: ignore[no-untyped-def]
    return {s.code for s in v.signals}


LOGIN = ('<html><head><title>Sign in</title></head><body><form action="/session" method="post">'
         '<input name="login"><input type="password" name="password"></form>'
         '<script>var a=eval(atob("eA=="));</script></body></html>')


class RealWorldFalsePositiveTests(unittest.TestCase):
    def test_first_party_login_on_trusted_platform_not_flagged(self) -> None:
        # github.com nằm trong PATH_PLATFORMS nhưng trang /login là của chính GitHub.
        url = "https://github.com/login"
        v = _run(_html(url, url, LOGIN), url)
        self.assertFalse(_codes(v) & {"SB_PASSWORD_FORM", "SB_OBFUSCATED_JS", "SB_FORM_EXFIL"})
        self.assertEqual(v.sandbox_points, 0)

    def test_sites_google_redirect_to_google_signin_not_flagged(self) -> None:
        url = "https://sites.google.com/view/test"
        final = "https://accounts.google.com/v3/signin/identifier"
        v = _run(_html(url, final, LOGIN), url)
        self.assertEqual(v.sandbox_points, 0)

    def test_same_login_on_subdomain_platform_still_flagged(self) -> None:
        url = "https://vcb-login.web.app/"
        v = _run(_html(url, url, LOGIN), url)
        self.assertIn("SB_PASSWORD_FORM", _codes(v))
        self.assertIn("SB_OBFUSCATED_JS", _codes(v))

    def test_app_deep_link_is_not_a_cross_site_redirect(self) -> None:
        url = "https://zalo.me/g/abc"
        fr = FetchResult(url, "zalo://zaloapp.com/qr/g/abc", (Hop(url, 302, "start"),),
                         error=FetchError.BAD_SCHEME)
        calls: list[str] = []
        v = _run(fr, url, rescore=lambda u: calls.append(u) or 50)
        self.assertNotIn("SB_REDIRECT_CROSS", _codes(v))
        self.assertEqual(calls, [])
        self.assertEqual(v.final_score, 0)

    def test_missing_intermediate_cert_is_not_tls_invalid(self) -> None:
        exc = ssl.SSLCertVerificationError(1, "certificate verify failed")
        exc.verify_code = 20
        exc.verify_message = "unable to get local issuer certificate"
        fetcher = SafeFetcher(resolver=lambda host, port: ["93.184.216.34"])  # type: ignore[call-arg]
        with mock.patch("http.client.HTTPConnection.request", side_effect=exc):
            fr = fetcher.fetch("https://bit.ly/abc")
        self.assertIs(fr.error, FetchError.CONN_ERROR)
        v = _run(fr, "https://bit.ly/abc", base=30)
        self.assertNotIn("SB_TLS_INVALID", _codes(v))
        self.assertEqual(v.final_score, 30)

    def test_expired_cert_still_tls_invalid(self) -> None:
        exc = ssl.SSLCertVerificationError(1, "certificate verify failed")
        exc.verify_code = 10
        exc.verify_message = "certificate has expired"
        fetcher = SafeFetcher(resolver=lambda host, port: ["93.184.216.34"])  # type: ignore[call-arg]
        with mock.patch("http.client.HTTPConnection.request", side_effect=exc):
            fr = fetcher.fetch("https://old.example.com/")
        self.assertIs(fr.error, FetchError.TLS_ERROR)

    def test_unicode_path_is_percent_encoded(self) -> None:
        # Location kiểu "/tin-tức mới" từng làm http.client ném UnicodeEncodeError (lộ ra khi thu 3.232 web VN)
        seen: list[str] = []

        def fake_request(self: object, method: str, path: str, *a: object, **k: object) -> None:
            seen.append(path)
            raise OSError("dừng sau khi gửi")

        fetcher = SafeFetcher(resolver=lambda host, port: ["93.184.216.34"])  # type: ignore[call-arg]
        with mock.patch("http.client.HTTPConnection.request", fake_request):
            fr = fetcher.fetch("http://example.vn/tin-tức mới?q=đà nẵng&x=%41")
        self.assertIs(fr.error, FetchError.CONN_ERROR)
        self.assertEqual(seen, ["/tin-t%E1%BB%A9c%20m%E1%BB%9Bi?q=%C4%91%C3%A0%20n%E1%BA%B5ng&x=%41"])


if __name__ == "__main__":
    unittest.main()
