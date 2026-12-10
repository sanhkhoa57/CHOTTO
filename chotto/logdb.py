"""Nhật ký quyết định cục bộ phục vụ đo kết quả nghiên cứu.

Chỉ lưu tên miền đăng ký được (không lưu đường dẫn/tham số), điểm, mức, mã tín hiệu, quyết định và
thời gian cân nhắc. ``record`` **không bao giờ ném lỗi**: ghi nhật ký thất bại không được phép ảnh
hưởng tới quyết định mở/đóng liên kết của người dùng.
"""
from __future__ import annotations

import contextlib
import csv
import logging
import os
import sqlite3
import tempfile
import time
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Final

from .config import data_dir

if TYPE_CHECKING:
    from .engine import Result

__all__ = ["best_rows", "clear", "delete_hosts", "export_csv", "recent", "record", "summary"]

_LOG = logging.getLogger(__name__)
_SCHEMA_VERSION: Final[int] = 2
_COLUMNS: Final[tuple[str, ...]] = (
    "ts", "host", "score", "level", "tier", "decision", "dwell_ms", "source", "signals",
)


def _migrate(con: sqlite3.Connection) -> None:
    """Tạo bảng hoặc nâng cấp từ lược đồ cũ (8 cột, không có ``signals``)."""
    con.execute(
        "CREATE TABLE IF NOT EXISTS decisions (ts REAL, host TEXT, score INT, level TEXT, tier INT, "
        "decision TEXT, dwell_ms INT, source TEXT, signals TEXT DEFAULT '')"
    )
    columns = {str(row[1]) for row in con.execute("PRAGMA table_info(decisions)")}
    if "signals" not in columns:
        con.execute("ALTER TABLE decisions ADD COLUMN signals TEXT DEFAULT ''")
    con.execute("CREATE INDEX IF NOT EXISTS decisions_ts ON decisions(ts)")
    con.execute(f"PRAGMA user_version={_SCHEMA_VERSION}")


@contextlib.contextmanager
def _connect(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Mở ``decisions.db`` (WAL, timeout ngắn) và luôn đóng kết nối.

    Raises:
        sqlite3.Error: Không mở được cơ sở dữ liệu.
    """
    con = sqlite3.connect(path or (data_dir() / "decisions.db"), timeout=0.5)
    try:
        con.execute("PRAGMA journal_mode=WAL")
        # Lược đồ đã mới nhất thì không ghi gì (mỗi lần đọc không giành khóa ghi với agent đang ghi quyết định).
        if int(con.execute("PRAGMA user_version").fetchone()[0]) != _SCHEMA_VERSION:
            with con:
                _migrate(con)
        yield con
    finally:
        con.close()


def record(result: Result, decision: str, dwell_ms: int, source: str, retention_days: int = 90) -> bool:
    """Ghi một quyết định; dọn bản ghi cũ hơn ``retention_days``.

    Args:
        result: Kết quả thẩm định.
        decision: ``auto_open`` | ``proceed`` | ``cancel`` | ``ui_failed``.
        dwell_ms: Thời gian người dùng cân nhắc (ms).
        source: ``desktop`` | ``extension``.
        retention_days: Số ngày lưu giữ.

    Returns:
        ``True`` nếu ghi thành công. Mọi lỗi được ghi vào log và trả ``False``.
    """
    try:
        now = time.time()
        codes = ",".join(sorted({str(s.get("code", "")) for s in result.signals if s.get("code")}))
        with _connect() as con, con:
            con.execute(
                "INSERT INTO decisions (ts, host, score, level, tier, decision, dwell_ms, source, signals) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (now, result.display_domain or result.host, int(result.score), str(result.level),
                 int(result.tier_reached), decision, int(dwell_ms), source, codes),
            )
            con.execute("DELETE FROM decisions WHERE ts < ?", (now - max(1, retention_days) * 86400,))
    except (sqlite3.Error, OSError, ValueError, TypeError):
        _LOG.exception("Không ghi được nhật ký quyết định")
        return False
    return True


def summary(days: int = 7, now: float | None = None) -> dict[str, int]:
    """Số liệu cho màn hình Tổng quan trong ``days`` ngày gần nhất (chỉ nguồn Desktop).

    Returns:
        ``total`` (mọi link đã kiểm tra), ``safe`` (mở ngay), ``warned`` (đã hiện màn hình đệm),
        ``closed`` (người dùng bấm "Đóng"), ``blocked`` (nằm trong danh sách đen). Lỗi đọc ⇒ toàn số 0.
    """
    counts = {"total": 0, "safe": 0, "warned": 0, "closed": 0, "blocked": 0}
    since = (time.time() if now is None else now) - max(1, days) * 86400
    try:
        with _connect() as con:
            rows = con.execute("SELECT level, decision FROM decisions WHERE ts >= ? AND source = 'desktop'",
                               (since,)).fetchall()
    except (sqlite3.Error, OSError):
        _LOG.exception("Không đọc được nhật ký quyết định")
        return counts
    for level, decision in rows:
        counts["total"] += 1
        if decision == "auto_open":
            counts["safe"] += 1
        else:
            counts["warned"] += 1
        if decision == "cancel":
            counts["closed"] += 1
        if level == "BLOCKED":
            counts["blocked"] += 1
    return counts


def recent(limit: int = 30) -> list[dict[str, object]]:
    """Các quyết định mới nhất (mới trước): ``ts``, ``host``, ``score``, ``level``, ``decision``. Lỗi ⇒ ``[]``."""
    try:
        with _connect() as con:
            rows = con.execute("SELECT ts, host, score, level, decision FROM decisions ORDER BY ts DESC LIMIT ?",
                               (max(1, limit),)).fetchall()
    except (sqlite3.Error, OSError):
        _LOG.exception("Không đọc được nhật ký quyết định")
        return []
    return [{"ts": float(ts), "host": str(host), "score": int(score), "level": str(level), "decision": str(decision)}
            for ts, host, score, level, decision in rows]


def best_rows(hosts: list[str]) -> list[dict[str, object]]:
    """Dòng điểm cao nhất của từng tên miền trong ``hosts``: ``host``, ``score``, ``level``, ``signals`` (list mã).

    Raises:
        sqlite3.Error: Không đọc được nhật ký.
    """
    wanted = sorted({str(h) for h in hosts if h})
    if not wanted:
        return []
    marks = ",".join("?" * len(wanted))
    with _connect() as con:
        rows = con.execute(
            f"SELECT host, score, level, signals FROM decisions WHERE host IN ({marks}) "     # noqa: S608 - chỉ dấu ?
            "ORDER BY CASE level WHEN 'BLOCKED' THEN 1 ELSE 0 END DESC, score DESC, ts DESC", wanted).fetchall()
    best: dict[str, dict[str, object]] = {}
    for host, score, level, signals in rows:
        best.setdefault(str(host), {"host": str(host), "score": int(score), "level": str(level),
                                    "signals": [s for s in str(signals or "").split(",") if s]})
    return list(best.values())


def delete_hosts(hosts: list[str]) -> int:
    """Xóa MỌI dòng nhật ký của đúng các tên miền ``hosts`` (dòng của tên miền khác giữ nguyên).

    Returns:
        Số dòng đã xóa.

    Raises:
        sqlite3.Error: Không xóa được.
    """
    wanted = sorted({str(h) for h in hosts if h})
    if not wanted:
        return 0
    marks = ",".join("?" * len(wanted))
    with _connect() as con, con:
        return int(con.execute(f"DELETE FROM decisions WHERE host IN ({marks})", wanted).rowcount)   # noqa: S608


def clear() -> int:
    """Xóa toàn bộ nhật ký quyết định.

    Returns:
        Số dòng đã xóa.

    Raises:
        sqlite3.Error: Không xóa được.
    """
    with _connect() as con, con:
        count = int(con.execute("SELECT COUNT(*) FROM decisions").fetchone()[0])
        con.execute("DELETE FROM decisions")
    return count


def export_csv(path: str | Path) -> int:
    """Xuất nhật ký ra CSV (UTF-8 có BOM để Excel hiển thị đúng tiếng Việt, thời gian ISO 8601).

    Args:
        path: File CSV đích.

    Returns:
        Số dòng đã xuất.

    Raises:
        OSError: Không ghi được file đích.
        sqlite3.Error: Không đọc được nhật ký.
    """
    with _connect() as con:
        rows = con.execute(f"SELECT {', '.join(_COLUMNS)} FROM decisions ORDER BY ts").fetchall()
    # Ghi file tạm rồi thay: đích là hard link tới file khác thì chỉ cắt liên kết, không ghi xuyên vào file kia.
    # mkstemp tạo file MỚI tên ngẫu nhiên (O_EXCL): không thể là một liên kết đặt sẵn, hai lần xuất không giẫm nhau.
    target = Path(path)
    fd, temp_name = tempfile.mkstemp(prefix=".chotto-export-", suffix=".tmp", dir=target.parent)
    temp = Path(temp_name)
    try:
        with open(fd, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(_COLUMNS)
            for row in rows:
                stamp = datetime.fromtimestamp(float(row[0]), tz=timezone.utc).isoformat(timespec="seconds")
                writer.writerow((stamp, *row[1:]))
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    return len(rows)
