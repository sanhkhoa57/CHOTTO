"""Fetcher với server HTTP cục bộ. Không gọi mạng thật."""
import gzip
import threading
import unicodedata
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from chotto.sandbox.fetcher import FetchLimits, SafeFetcher
from chotto.sandbox.models import FetchError

def _cp1258(text: str) -> bytes:
    """Mã hoá như Windows: chữ có mũ/móc dựng sẵn, dấu thanh là ký tự tổ hợp."""
    out = b""
    for ch in text:
        try:
            out += ch.encode("cp1258")
        except UnicodeEncodeError:
            d = unicodedata.normalize("NFD", ch)
            base, marks = d[0], d[1:]
            for i, m in enumerate(marks):
                comp = unicodedata.normalize("NFC", base + m)
                try:
                    out += (comp + marks[:i] + marks[i + 1:]).encode("cp1258")
                    break
                except UnicodeEncodeError:
                    continue
    return out


BIG = b"<html><body>" + b"a" * (5 * 1024 * 1024) + b"</body></html>"
BOMB = gzip.compress(b"<html>" + b"\0" * (50 * 1024 * 1024))
HTML_OK = "<html><head><title>Xin chào</title></head><body>Trang thử đồng ý</body></html>".encode()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a: object) -> None:
        pass

    def _send(self, code: int, body: bytes = b"", ctype: str = "text/html; charset=utf-8",
              extra: dict[str, str] | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        host = self.headers.get("Host", "")
        p = self.path
        port = self.server.server_address[1]
        if p == "/ok":
            self._send(200, HTML_OK)
        elif p == "/headers":
            body = ("|".join(f"{k}={v}" for k, v in self.headers.items())).encode()
            self._send(200, body, "text/plain")
        elif p == "/r1":
            self._send(302, extra={"Location": "/r2"})
        elif p == "/r2":
            self._send(301, extra={"Location": f"http://b.test:{port}/ok"})
        elif p == "/loop":
            self._send(302, extra={"Location": "/loop"})
        elif p == "/to-internal":
            self._send(302, extra={"Location": f"http://internal.test:{port}/ok"})
        elif p == "/to-metadata":
            self._send(302, extra={"Location": "http://169.254.169.254/latest/meta-data/"})
        elif p == "/meta":
            self._send(200, b'<html><head><meta http-equiv="refresh" content="0; url=/ok"></head></html>')
        elif p == "/js":
            self._send(200, b'<html><script>window.location.href = "/ok";</script></html>')
        elif p == "/big":
            self._send(200, BIG)
        elif p == "/bomb":
            self._send(200, BOMB, extra={"Content-Encoding": "gzip"})
        elif p == "/gz":
            self._send(200, gzip.compress(HTML_OK), extra={"Content-Encoding": "gzip"})
        elif p == "/apk":
            self._send(200, b"PK\x03\x04" + b"x" * 1000, "application/vnd.android.package-archive")
        elif p == "/cp1258":
            self._send(200, _cp1258("<html><body>Tiếng Việt</body></html>"), "text/html; charset=windows-1258")
        elif p == "/slow":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            try:
                for _ in range(100):
                    self.wfile.write(b"a")
                    self.wfile.flush()
                    time.sleep(0.1)
            except OSError:
                pass
        else:
            self._send(404, b"no")
        _ = host


class FetcherTest(unittest.TestCase):
    srv: ThreadingHTTPServer
    port: int

    @classmethod
    def setUpClass(cls) -> None:
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        cls.srv.daemon_threads = True
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.srv.shutdown()

    def fetcher(self, **kw: object) -> SafeFetcher:
        table = {"a.test": ["127.0.0.1"], "b.test": ["127.0.0.1"], "internal.test": ["10.0.0.5"]}

        def resolver(h: str, p: int) -> list[str]:
            return table[h]
        limits = kw.pop("limits", FetchLimits(deadline_s=3))
        return SafeFetcher(resolver=resolver, allow_ips={"127.0.0.1"}, allow_ports={self.port},
                           limits=limits)  # type: ignore[arg-type]

    def url(self, path: str, host: str = "a.test") -> str:
        return f"http://{host}:{self.port}{path}"

    def test_ok(self) -> None:
        r = self.fetcher().fetch(self.url("/ok"))
        self.assertIsNone(r.error)
        self.assertEqual(r.status, 200)
        self.assertIn("Xin chào", r.text or "")

    def test_no_cookie_no_referer_mobile_ua(self) -> None:
        r = self.fetcher().fetch(self.url("/headers"))
        t = (r.text or "").lower()
        self.assertNotIn("cookie", t)
        self.assertNotIn("referer", t)
        self.assertIn("android", t)

    def test_redirect_chain_cross_domain(self) -> None:
        r = self.fetcher().fetch(self.url("/r1"))
        self.assertIsNone(r.error)
        self.assertEqual(r.final_url, self.url("/ok", "b.test"))
        self.assertEqual([h.status for h in r.hops], [302, 301, 200])

    def test_redirect_loop(self) -> None:
        r = self.fetcher().fetch(self.url("/loop"))
        self.assertIs(r.error, FetchError.TOO_MANY_REDIRECTS)
        self.assertEqual(len(r.hops), 6)

    def test_ssrf_redirect_to_internal_name(self) -> None:
        r = self.fetcher().fetch(self.url("/to-internal"))
        self.assertIs(r.error, FetchError.BLOCKED_IP)

    def test_ssrf_redirect_to_metadata_ip(self) -> None:
        r = self.fetcher().fetch(self.url("/to-metadata"))
        self.assertIn(r.error, (FetchError.BLOCKED_IP, FetchError.BAD_PORT))

    def test_bad_scheme_and_userinfo(self) -> None:
        f = self.fetcher()
        self.assertIs(f.fetch("file:///etc/passwd").error, FetchError.BAD_SCHEME)
        self.assertIs(f.fetch(f"http://u:p@a.test:{self.port}/ok").error, FetchError.BAD_URL)

    def test_port_not_allowed(self) -> None:
        self.assertIs(SafeFetcher().fetch("http://example.com:8080/").error, FetchError.BAD_PORT)

    def test_dns_rebinding_pins_first_ip(self) -> None:
        calls = {"n": 0}

        def flip(h: str, p: int) -> list[str]:
            calls["n"] += 1
            return ["127.0.0.1"] if calls["n"] == 1 else ["10.0.0.9"]
        f = SafeFetcher(resolver=flip, allow_ips={"127.0.0.1"}, allow_ports={self.port})
        r = f.fetch(self.url("/ok"))
        self.assertIsNone(r.error)
        self.assertEqual(calls["n"], 1)
        self.assertEqual(r.hops[0].ip, "127.0.0.1")

    def test_meta_refresh(self) -> None:
        r = self.fetcher().fetch(self.url("/meta"))
        self.assertEqual(r.final_url, self.url("/ok"))
        self.assertEqual(r.hops[-1].kind, "meta")

    def test_js_redirect(self) -> None:
        r = self.fetcher().fetch(self.url("/js"))
        self.assertEqual(r.final_url, self.url("/ok"))
        self.assertEqual(r.hops[-1].kind, "js")

    def test_body_cap(self) -> None:
        r = self.fetcher().fetch(self.url("/big"))
        self.assertTrue(r.truncated)
        self.assertLessEqual(len(r.body), 2 * 1024 * 1024)

    def test_gzip_bomb_capped(self) -> None:
        r = self.fetcher().fetch(self.url("/bomb"))
        self.assertTrue(r.truncated)
        self.assertLessEqual(len(r.body), 2 * 1024 * 1024)

    def test_gzip_ok(self) -> None:
        self.assertIn("Xin chào", self.fetcher().fetch(self.url("/gz")).text or "")

    def test_download_not_read(self) -> None:
        r = self.fetcher().fetch(self.url("/apk"))
        self.assertEqual(r.content_type, "application/vnd.android.package-archive")
        self.assertEqual(r.body, b"")

    def test_charset_cp1258(self) -> None:
        self.assertIn("Tiếng Việt", self.fetcher().fetch(self.url("/cp1258")).text or "")

    def test_slowloris_total_deadline(self) -> None:
        t0 = time.monotonic()
        r = self.fetcher(limits=FetchLimits(deadline_s=1.0)).fetch(self.url("/slow"))
        self.assertIs(r.error, FetchError.TIMEOUT)
        self.assertLess(time.monotonic() - t0, 2.5)


if __name__ == "__main__":
    unittest.main()
