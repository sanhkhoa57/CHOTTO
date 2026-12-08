"""Kiểu dữ liệu dùng chung của Tầng 4 Sandbox. Tất cả bất biến (frozen)."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Literal

# Python 3.15: khi cả dự án lên 3.15 (onnxruntime có wheel cp315) thì đổi sang frozendict (PEP 814).
EMPTY_MAP: Mapping[str, str] = MappingProxyType({})


class FetchError(StrEnum):
    TIMEOUT = "timeout"
    DNS_FAIL = "dns_fail"
    BLOCKED_IP = "blocked_ip"
    BAD_URL = "bad_url"
    BAD_SCHEME = "bad_scheme"
    BAD_PORT = "bad_port"
    TOO_MANY_REDIRECTS = "too_many_redirects"
    TLS_ERROR = "tls_error"
    CONN_ERROR = "conn_error"
    HTTP_ERROR = "http_error"


@dataclass(frozen=True, slots=True)
class Hop:
    url: str
    status: int | None
    kind: Literal["start", "http", "meta", "js"]  # cách đi tới URL này
    ip: str | None = None


@dataclass(frozen=True, slots=True)
class FetchResult:
    requested_url: str
    final_url: str
    hops: tuple[Hop, ...] = ()
    status: int | None = None
    content_type: str = ""
    headers: Mapping[str, str] = EMPTY_MAP
    body: bytes = b""
    text: str | None = None
    truncated: bool = False
    tls_ok: bool | None = None
    error: FetchError | None = None
    error_detail: str = ""
    elapsed_ms: int = 0

    @property
    def ok(self) -> bool:
        return self.error is None


@dataclass(frozen=True, slots=True)
class InputModel:
    type: str = "text"
    name: str = ""
    id: str = ""
    placeholder: str = ""
    autocomplete: str = ""
    label: str = ""

    def haystack(self) -> str:
        """Mọi chuỗi mô tả ô nhập, đã fold, nối bằng khoảng trắng."""
        return " ".join((self.name, self.id, self.placeholder, self.autocomplete, self.label))


@dataclass(frozen=True, slots=True)
class FormModel:
    action: str
    method: str
    inputs: tuple[InputModel, ...] = ()


@dataclass(frozen=True, slots=True)
class IframeModel:
    src: str
    fullpage: bool


@dataclass(frozen=True, slots=True)
class PageModel:
    base_url: str
    title: str = ""
    text: str = ""
    forms: tuple[FormModel, ...] = ()
    orphan_inputs: tuple[InputModel, ...] = ()
    resources: tuple[tuple[str, str], ...] = ()  # (loại: img|css|icon|script, URL tuyệt đối)
    iframes: tuple[IframeModel, ...] = ()
    inline_scripts: tuple[str, ...] = ()
    meta_refresh: str | None = None
    favicon: str | None = None
    img_alts: tuple[str, ...] = ()

    def all_inputs(self) -> tuple[InputModel, ...]:
        out: list[InputModel] = list(self.orphan_inputs)
        for f in self.forms:
            out.extend(f.inputs)
        return tuple(out)


@dataclass(frozen=True, slots=True)
class Signal:
    code: str
    points: int
    reason: str
    evidence: str = ""
    brand: str | None = None   # thương hiệu bị giả mạo, nếu có

    def as_engine_signal(self) -> dict[str, object]:
        """Dạng dict mà engine.Result.signals dùng: {code, points, reason, brand}."""
        return {"code": self.code, "points": self.points, "reason": self.reason, "brand": self.brand or ""}


@dataclass(frozen=True, slots=True)
class SandboxVerdict:
    ran: bool
    skipped_reason: str | None
    base_score: int
    redirect_score: int | None
    sandbox_points: int
    final_score: int
    level: str
    signals: tuple[Signal, ...] = ()
    reasons: tuple[str, ...] = ()
    final_url: str | None = None
    fetch_error: str | None = None
    elapsed_ms: int = 0
    from_cache: bool = False
    engine_result: object | None = field(default=None, compare=False, repr=False)
