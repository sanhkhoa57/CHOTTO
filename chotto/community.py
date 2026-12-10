"""Đẩy tên miền từ nhật ký lên Cây Canh Gác (chotto.id.vn/community/).

Chỉ chạy khi người dùng chọn dòng trong tab Nhật ký, bấm "Đẩy lên cây" VÀ xác nhận. Gửi đúng bốn thứ cho mỗi tên miền:
tên miền đăng ký, mã tín hiệu, điểm, thời điểm báo; kèm mã máy ẩn danh (UUID ngẫu nhiên, lưu cục bộ, đặt lại được) để
máy chủ đếm trùng và giới hạn lượt. Không gửi đường dẫn, query hay thông tin định danh. Máy chủ (``api/community-push.js``)
tự kiểm lại mọi thứ (ngưỡng điểm, định dạng, DNS). Chỉ những tên miền máy chủ NHẬN mới bị xóa khỏi nhật ký; lỗi mạng hay
máy chủ từ chối thì không xóa gì.
"""
from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Final

from . import logdb
from .config import data_dir
from .core.url import URLParseError, domain_to_ascii
from .identity import SITE_URL
from .util import is_ip

__all__ = ["PUSH_MIN_SCORE", "PushOutcome", "build_reports", "device_id", "eligible", "push", "reset_device_id"]

_LOG = logging.getLogger(__name__)

PUSH_MIN_SCORE: Final[int] = 80          # chỉ đẩy dòng điểm LỚN HƠN số này; khớp MIN_SCORE trong api/community-push.js
PUSH_MAX_DOMAINS: Final[int] = 20        # khớp MAX_REPORTS của máy chủ
DEFAULT_API: Final[str] = f"{SITE_URL}/api/community-push"
_DEVICE_FILE: Final[str] = "community_device.json"
_DOMAIN: Final[re.Pattern[str]] = re.compile(r"^(?=.{4,253}$)(?:(?!-)[a-z0-9-]{1,63}(?<!-)\.)+(?:[a-z]{2,63}|xn--[a-z0-9-]{1,59})$")

Post = Callable[[str, bytes], tuple[int, bytes]]


def effective_score(score: object, level: object) -> int:
    """Điểm dùng để xét ngưỡng: tên miền trong danh sách đen (``BLOCKED``) tính là 100."""
    if level == "BLOCKED":
        return 100
    if isinstance(score, (int, float, str)):
        try:
            return int(score)
        except ValueError:
            return 0
    return 0


def eligible(score: object, level: object) -> bool:
    """Dòng nhật ký có được đẩy lên cây không (điểm > ``PUSH_MIN_SCORE``)."""
    return effective_score(score, level) > PUSH_MIN_SCORE


def device_id() -> str:
    """Mã máy ẩn danh (UUID4 ngẫu nhiên), tạo lần đầu và lưu trong thư mục dữ liệu của CHOTTO."""
    path = data_dir() / _DEVICE_FILE
    try:
        value = str(json.loads(path.read_text("utf-8"))["id"])
        if uuid.UUID(value).version == 4:
            return value
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return reset_device_id()


def reset_device_id() -> str:
    """Đặt lại mã máy ẩn danh (máy chủ coi như một máy mới)."""
    value = str(uuid.uuid4())
    path = data_dir() / _DEVICE_FILE
    try:
        path.write_text(json.dumps({"id": value}), "utf-8")
    except OSError:
        _LOG.warning("Không lưu được mã máy ẩn danh", exc_info=True)
    return value


def _ascii_domain(host: str) -> str | None:
    """Tên miền dạng ASCII/punycode nếu hợp lệ để gửi; IP hay tên lạ thì ``None``."""
    if not host or is_ip(host):
        return None
    try:
        name = domain_to_ascii(host).lower().rstrip(".")
    except (URLParseError, ValueError):
        return None
    return name if _DOMAIN.match(name) else None


def build_reports(hosts: list[str], now: float | None = None
                  ) -> tuple[list[dict[str, Any]], dict[str, str], list[tuple[str, str]]]:
    """Dựng nội dung gửi từ nhật ký cho các tên miền người dùng chọn.

    Returns:
        ``(reports, origin, skipped)``: ``reports`` = danh sách gửi đi (chỉ ``domain``, ``signals``, ``score``, ``ts``);
        ``origin`` = tên miền gửi -> tên miền trong nhật ký (để xóa đúng dòng); ``skipped`` = ``(tên miền, lý do)``
        không gửi: ``score`` (điểm ≤ ngưỡng), ``invalid`` (IP/tên lạ), ``too_many`` (quá số tên miền mỗi lần).

    Raises:
        sqlite3.Error: Không đọc được nhật ký.
    """
    stamp = int(time.time() if now is None else now)
    reports: list[dict[str, Any]] = []
    origin: dict[str, str] = {}
    skipped: list[tuple[str, str]] = []
    for row in logdb.best_rows(hosts):
        host = str(row["host"])
        name = _ascii_domain(host)
        if not eligible(row["score"], row["level"]):
            skipped.append((host, "score"))
        elif name is None or name in origin:
            skipped.append((host, "invalid"))
        elif len(reports) >= PUSH_MAX_DOMAINS:
            skipped.append((host, "too_many"))
        else:
            codes = row["signals"] if isinstance(row["signals"], list) else []
            signals = [str(s) for s in codes if re.fullmatch(r"[a-z0-9_]{1,40}", str(s))][:20]
            reports.append({"domain": name, "signals": signals,
                            "score": effective_score(row["score"], row["level"]), "ts": stamp})
            origin[name] = host
    return reports, origin, skipped


@dataclass
class PushOutcome:
    """Kết quả một lần đẩy. ``error`` khác ``None`` = không gửi được/máy chủ lỗi, KHÔNG xóa dòng nào."""

    accepted: list[str] = field(default_factory=list)                    # tên miền máy chủ nhận (đã xóa khỏi nhật ký)
    rejected: list[tuple[str, str]] = field(default_factory=list)        # (tên miền, mã lý do)
    deleted: int = 0
    error: str | None = None
    delete_failed: bool = False                                          # đã đẩy nhưng xóa nhật ký lỗi (dòng còn đó)


def _post(url: str, body: bytes, timeout: float = 20.0) -> tuple[int, bytes]:
    """POST JSON; trả ``(mã HTTP, nội dung)``. Lỗi mạng ném ``OSError``."""
    request = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "CHOTTO"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - địa chỉ cố định/cấu hình
            return int(response.status), response.read(256 * 1024)
    except urllib.error.HTTPError as exc:
        return int(exc.code), exc.read(64 * 1024)


def push(hosts: list[str], post: Post | None = None, now: float | None = None) -> PushOutcome:
    """Gửi các tên miền đủ điều kiện rồi xóa nhật ký của đúng những tên miền máy chủ đã nhận. Không ném lỗi.

    Args:
        hosts: Tên miền (như trong nhật ký) người dùng đã chọn và xác nhận.
        post: Hàm gửi (tiêm vào khi kiểm thử).
        now: Thời điểm báo (kiểm thử).
    """
    try:
        reports, origin, skipped = build_reports(hosts, now)
    except sqlite3.Error as exc:
        _LOG.warning("Không đọc được nhật ký để đẩy lên cây: %s", exc)
        return PushOutcome(error="log")
    outcome = PushOutcome(rejected=list(skipped))
    if not reports:
        return outcome
    body = json.dumps({"client": device_id(), "reports": reports}, separators=(",", ":")).encode("utf-8")
    url = os.environ.get("CHOTTO_COMMUNITY_API") or DEFAULT_API
    try:
        status, raw = (post or _post)(url, body)
        data = json.loads(raw.decode("utf-8")) if raw else {}
    except (OSError, ValueError) as exc:
        _LOG.info("Đẩy lên cây thất bại: %s", exc)
        return PushOutcome(rejected=outcome.rejected, error="network")
    if status == 429:
        return PushOutcome(rejected=outcome.rejected, error="limit")
    results = data.get("results") if isinstance(data, dict) else None
    if status != 200 or not isinstance(results, list):
        return PushOutcome(rejected=outcome.rejected, error="server")
    for item in results:
        if not isinstance(item, dict):
            continue
        name = str(item.get("domain", "")).lower()
        if name not in origin:
            continue
        if item.get("status") in ("added", "refreshed"):
            outcome.accepted.append(origin[name])
        else:
            outcome.rejected.append((origin[name], str(item.get("reason") or "server")))
    if outcome.accepted:
        try:
            outcome.deleted = logdb.delete_hosts(outcome.accepted)
        except sqlite3.Error:
            _LOG.exception("Đã đẩy lên cây nhưng không xóa được nhật ký")
            outcome.delete_failed = True
    return outcome
