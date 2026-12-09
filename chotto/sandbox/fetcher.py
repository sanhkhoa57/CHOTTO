"""SafeFetcher: tải trang trong điều kiện cô lập.

- Chỉ GET, http/https, cổng cho phép (mặc định 80/443).
- Không cookie, không Referer, không chạy JS, không ghi gì xuống đĩa.
- Kết nối thẳng tới IP đã kiểm (netguard), kiểm lại ở MỌI bước chuyển hướng.
- Hạn tổng cho cả chuỗi (chống slowloris), trần kích thước sau giải nén (chống bom nén).
"""
from __future__ import annotations

import http.client
import re
import socket
import ssl
import time
import unicodedata
import zlib
from collections.abc import Collection
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any
from urllib.parse import quote, urljoin, urlsplit

from . import netguard
from .models import FetchError, FetchResult, Hop

DEFAULT_UA = ("Mozilla/5.0 (Linux; Android 14; SM-A556E) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0.0.0 Mobile Safari/537.36")
TEXT_TYPES = frozenset({"text/html", "application/xhtml+xml", "text/plain", ""})
KEEP_HEADERS = ("content-type", "content-disposition", "content-length", "server", "x-powered-by", "location")

_META_REFRESH = re.compile(
    r"<meta\b[^>]{0,400}?http-equiv\s*=\s*[\"']?refresh[\"']?[^>]{0,400}?>", re.I)
_META_CONTENT = re.compile(r"content\s*=\s*([\"'])(.{0,600}?)\1", re.I)
_REFRESH_URL = re.compile(r"^\s*(\d{1,4})(?:\.\d*)?\s*[;,]?\s*(?:url\s*=\s*)?[\"']?([^\"']{1,2000})", re.I)
_JS_REDIRECT = re.compile(
    r"(?:window\.|document\.|top\.|self\.)?location(?:\.href)?\s*=\s*([\"'])([^\"'\s]{1,2000})\1"
    r"|location\.(?:replace|assign)\(\s*([\"'])([^\"'\s]{1,2000})\3\s*\)", re.I)
_CHARSET_HDR = re.compile(r"charset\s*=\s*[\"']?([\w.:-]{1,40})", re.I)
_CHARSET_META = re.compile(rb"<meta[^>]{0,200}?charset\s*=\s*[\"']?([\w.:-]{1,40})", re.I)


# X509_V_ERR_UNABLE_TO_GET_ISSUER_CERT_LOCALLY (20), X509_V_ERR_UNABLE_TO_VERIFY_LEAF_SIGNATURE (21)
_UNVERIFIABLE_CODES = frozenset({20, 21})


@dataclass(frozen=True, slots=True)
class FetchLimits:
    deadline_s: float = 6.0
    connect_timeout_s: float = 3.0
    max_hops: int = 5
    max_body: int = 2 * 1024 * 1024
    max_raw: int = 1024 * 1024 + 2 * 1024 * 1024  # byte đọc từ mạng (nén hoặc không)
    max_meta_delay_s: int = 15
    js_redirect_max_html: int = 8 * 1024        # chỉ theo JS redirect trên trang nhỏ (trang chuyển tiếp)
    # Loại nội dung được đọc body THÊM vào TEXT_TYPES. App để trống; công cụ thu dữ liệu dùng cho sitemap XML.
    extra_text_types: frozenset[str] = frozenset()


class _PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, ip: str, timeout: float) -> None:
        super().__init__(host, port, timeout=timeout)
        self._ip = ip

    def connect(self) -> None:
        self.sock = socket.create_connection((self._ip, self.port), self.timeout)


class _PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host: str, port: int, ip: str, timeout: float, context: ssl.SSLContext) -> None:
        super().__init__(host, port, timeout=timeout, context=context)
        self._ip = ip
        self._ctx = context

    def connect(self) -> None:
        sock = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._ctx.wrap_socket(sock, server_hostname=self.host)


class _Abort(Exception):
    def __init__(self, error: FetchError, detail: str = "", tls_ok: bool | None = None) -> None:
        super().__init__(detail)
        self.error, self.detail, self.tls_ok = error, detail, tls_ok


class SafeFetcher:
    def __init__(self, *, user_agent: str = DEFAULT_UA, limits: FetchLimits | None = None,
                 resolver: netguard.Resolver = netguard.system_resolver,
                 allow_ips: Collection[str] = (), allow_ports: Collection[int] = (80, 443),
                 ssl_context: ssl.SSLContext | None = None) -> None:
        self.user_agent = user_agent
        self.limits = limits or FetchLimits()
        self.resolver = resolver
        self.allow_ips = frozenset(allow_ips)
        self.allow_ports = frozenset(allow_ports)
        self.ssl_context = ssl_context or ssl.create_default_context()

    # ------------------------------------------------------------------ công khai
    def fetch(self, url: str, *, deadline: float | None = None) -> FetchResult:
        t0 = time.monotonic()
        deadline = deadline if deadline is not None else t0 + self.limits.deadline_s
        hops: list[Hop] = []
        current = url
        via = "start"
        tls_ok: bool | None = None
        for _ in range(self.limits.max_hops + 1):
            try:
                hop, resp_info = self._one(current, deadline, via)
            except _Abort as ab:
                return FetchResult(url, current, tuple(hops), error=ab.error, error_detail=ab.detail[:200],
                                   tls_ok=ab.tls_ok, elapsed_ms=_ms(t0))
            hops.append(hop)
            tls_ok = resp_info["tls_ok"]
            nxt, kind = self._next_hop(current, resp_info)
            if nxt is None:
                return FetchResult(
                    requested_url=url, final_url=current, hops=tuple(hops), status=resp_info["status"],
                    content_type=resp_info["ctype"], headers=MappingProxyType(resp_info["headers"]),
                    body=resp_info["body"], text=resp_info["text"], truncated=resp_info["truncated"],
                    tls_ok=tls_ok, elapsed_ms=_ms(t0))
            current, via = nxt, kind
        return FetchResult(url, current, tuple(hops), tls_ok=tls_ok, error=FetchError.TOO_MANY_REDIRECTS,
                           elapsed_ms=_ms(t0))

    # ------------------------------------------------------------------ nội bộ
    def _one(self, url: str, deadline: float, via: str) -> tuple[Hop, dict[str, Any]]:
        try:
            sp = urlsplit(url)
            scheme = sp.scheme.lower()
            host = (sp.hostname or "").rstrip(".")
            port = sp.port or (443 if scheme == "https" else 80)
        except ValueError as exc:
            raise _Abort(FetchError.BAD_URL, str(exc)) from exc
        if scheme not in ("http", "https"):
            raise _Abort(FetchError.BAD_SCHEME, scheme)
        if not host or sp.username or sp.password:
            raise _Abort(FetchError.BAD_URL, "thiếu host hoặc có userinfo")
        if port not in self.allow_ports:
            raise _Abort(FetchError.BAD_PORT, str(port))
        try:
            host_idna = host.encode("idna").decode("ascii") if not host.isascii() else host
        except UnicodeError as exc:
            raise _Abort(FetchError.BAD_URL, "IDN lỗi") from exc
        try:
            ip = netguard.resolve_public(host_idna, port, resolver=self.resolver, allow_ips=self.allow_ips)
        except netguard.BlockedAddress as exc:
            raise _Abort(FetchError.BLOCKED_IP, str(exc)) from exc
        except (netguard.ResolveError, OSError) as exc:
            raise _Abort(FetchError.DNS_FAIL, str(exc)) from exc

        timeout = max(0.05, min(self.limits.connect_timeout_s, deadline - time.monotonic()))
        if timeout <= 0.05 and time.monotonic() >= deadline:
            raise _Abort(FetchError.TIMEOUT, "hết thời gian trước khi kết nối")
        conn: http.client.HTTPConnection
        if scheme == "https":
            conn = _PinnedHTTPS(host_idna, port, ip, timeout, self.ssl_context)
        else:
            conn = _PinnedHTTP(host_idna, port, ip, timeout)
        path = sp.path or "/"
        if sp.query:
            path += "?" + sp.query
        # URL/Location có ký tự Unicode hoặc khoảng trắng: mã hoá %XX (giữ nguyên %XX đã có)
        path = quote(path, safe="/?&=%:;@+$,!~*'()[]-._")
        headers = {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.5",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "close",
        }
        try:
            conn.request("GET", path, headers=headers)
            resp = conn.getresponse()
            info = self._read(resp, deadline, conn)
        except ssl.SSLCertVerificationError as exc:
            if exc.verify_code in _UNVERIFIABLE_CODES:
                # Máy thiếu chứng chỉ trung gian/gốc (trình duyệt tự tải qua AIA, Python thì không):
                # không kết luận được là chứng chỉ sai, nên fail-open như lỗi kết nối.
                raise _Abort(FetchError.CONN_ERROR, f"tls_unverifiable: {exc.verify_message}") from exc
            raise _Abort(FetchError.TLS_ERROR, exc.verify_message or str(exc), tls_ok=False) from exc
        except ssl.SSLError as exc:
            raise _Abort(FetchError.TLS_ERROR, str(exc), tls_ok=False) from exc
        except TimeoutError as exc:
            raise _Abort(FetchError.TIMEOUT, str(exc)) from exc
        except (OSError, http.client.HTTPException) as exc:
            raise _Abort(FetchError.CONN_ERROR, f"{type(exc).__name__}: {exc}") from exc
        finally:
            conn.close()
        info["tls_ok"] = True if scheme == "https" else None
        return Hop(url, info["status"], via, ip), info  # type: ignore[arg-type]

    def _read(self, resp: http.client.HTTPResponse, deadline: float,
              conn: http.client.HTTPConnection) -> dict[str, Any]:
        hdrs = {k.lower(): v for k, v in resp.getheaders() if k.lower() in KEEP_HEADERS}
        raw_ct = hdrs.get("content-type", "")
        ctype = raw_ct.split(";", 1)[0].strip().lower()
        disposition = hdrs.get("content-disposition", "").lower()
        info: dict[str, Any] = {"status": resp.status, "headers": hdrs, "ctype": ctype, "body": b"", "text": None,
                      "truncated": False}
        if (300 <= resp.status < 400 or (ctype not in TEXT_TYPES and ctype not in self.limits.extra_text_types)
                or "attachment" in disposition):
            return info  # chuyển hướng / file: không đọc body
        enc = (resp.getheader("Content-Encoding") or "").lower().strip()
        dec = None
        if enc == "gzip":
            dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
        elif enc == "deflate":
            dec = zlib.decompressobj()
        elif enc not in ("", "identity"):
            return info  # mã hoá lạ (br, zstd): không đọc
        out = bytearray()
        raw_total = 0
        lim = self.limits
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("vượt hạn tổng khi đọc body")
            if conn.sock is not None:
                conn.sock.settimeout(max(0.05, min(remaining, lim.connect_timeout_s)))
            chunk = resp.read1(65536) if hasattr(resp, "read1") else resp.read(65536)
            if not chunk:
                break
            raw_total += len(chunk)
            if dec is not None:
                try:
                    piece = dec.decompress(chunk, lim.max_body - len(out) + 1)
                except zlib.error:
                    break
            else:
                piece = chunk
            out += piece
            if len(out) > lim.max_body or raw_total > lim.max_raw:
                del out[lim.max_body:]
                info["truncated"] = True
                break
        body = bytes(out)
        if ctype == "":
            head = body[:512].lstrip().lower()
            if not (head.startswith(b"<!doctype html") or b"<html" in head or b"<head" in head):
                info["ctype"] = "application/octet-stream"
                return info
            info["ctype"] = "text/html"
        info["body"] = body
        info["text"] = _decode(body, raw_ct)
        return info

    def _next_hop(self, current: str, info: dict[str, Any]) -> tuple[str | None, str]:
        status = info["status"]
        if 300 <= status < 400 and status != 304:
            loc = info["headers"].get("location")
            return (urljoin(current, loc.strip()), "http") if loc else (None, "http")
        text = info["text"]
        if not text or info["ctype"] not in ("text/html", "application/xhtml+xml"):
            return None, "http"
        head = text[:65536]
        m = _META_REFRESH.search(head)
        if m:
            c = _META_CONTENT.search(m.group(0))
            if c:
                r = _REFRESH_URL.match(c.group(2))
                if r and int(r.group(1)) <= self.limits.max_meta_delay_s and r.group(2).strip():
                    return urljoin(current, r.group(2).strip()), "meta"
        if len(info["body"]) <= self.limits.js_redirect_max_html:
            j = _JS_REDIRECT.search(text)
            if j:
                target = j.group(2) or j.group(4)
                if target and not target.lower().startswith(("javascript:", "#")):
                    return urljoin(current, target), "js"
        return None, "http"


def _decode(body: bytes, content_type: str) -> str:
    candidates: list[str] = []
    m = _CHARSET_HDR.search(content_type)
    if m:
        candidates.append(m.group(1))
    m2 = _CHARSET_META.search(body[:4096])
    if m2:
        candidates.append(m2.group(1).decode("ascii", "ignore"))
    candidates += ["utf-8", "cp1258"]
    for cs in candidates:
        try:
            return unicodedata.normalize("NFC", body.decode(cs))  # cp1258 dùng dấu tổ hợp
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("latin-1", errors="replace")


def _ms(t0: float) -> int:
    return int((time.monotonic() - t0) * 1000)
