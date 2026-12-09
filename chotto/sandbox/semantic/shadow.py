"""Chế độ shadow: model chạy và GHI điểm nhưng KHÔNG cộng vào quyết định.

Ghi cục bộ (SQLite trên máy người dùng, không gửi đi đâu). Không lưu URL đầy đủ hay HTML (NFR-5): chỉ hash của
URL, tên miền đăng ký của trang đích (để thu lại trang khi gán nhãn), điểm model, kit gần nhất và các mã luật
cứng. Những ca luật cứng và model bất đồng là ứng viên tốt nhất để gán nhãn cho vòng train sau.
"""
from __future__ import annotations

import hashlib
import logging
import sqlite3
import threading
import time
from collections.abc import Sequence
from pathlib import Path

log = logging.getLogger("chotto.sandbox.semantic")


class ShadowLog:
    def __init__(self, path: Path | str | None) -> None:
        self._lock = threading.Lock()
        self._con: sqlite3.Connection | None = None
        try:
            if path is not None:
                Path(path).parent.mkdir(parents=True, exist_ok=True)
            self._con = sqlite3.connect(":memory:" if path is None else str(path), check_same_thread=False)
            self._con.execute(
                "CREATE TABLE IF NOT EXISTS shadow(ts REAL, url_sha TEXT, final_domain TEXT, p REAL, "
                "kit TEXT, kit_cos REAL, structured INTEGER, rule_codes TEXT, points INTEGER, mode TEXT)")
            self._con.commit()
        except (OSError, sqlite3.Error) as exc:
            log.warning("không mở được shadow log: %s", exc)
            self._con = None

    def write(self, *, url: str, final_domain: str, p: float | None, kit: str | None, kit_cos: float | None,
              structured: bool, rule_codes: Sequence[str], points: int, mode: str) -> None:
        if self._con is None:
            return
        row = (time.time(), hashlib.sha256(url.encode("utf-8", "replace")).hexdigest()[:32], final_domain,
               p, kit, kit_cos, int(structured), ",".join(sorted(rule_codes)), points, mode)
        with self._lock:
            try:
                self._con.execute("INSERT INTO shadow VALUES (?,?,?,?,?,?,?,?,?,?)", row)
                self._con.commit()
            except sqlite3.Error as exc:
                log.warning("ghi shadow log lỗi: %s", exc)

    def rows(self) -> list[tuple[object, ...]]:
        if self._con is None:
            return []
        with self._lock:
            return list(self._con.execute("SELECT * FROM shadow ORDER BY ts"))

    def close(self) -> None:
        if self._con is not None:
            self._con.close()
            self._con = None
