"""Cache kết quả sandbox trong SQLite. Chỉ lưu hash URL và verdict, không lưu URL rõ hay HTML."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .models import SandboxVerdict, Signal

OK_TTL_S = 30 * 60
ERROR_TTL_S = 2 * 60


def url_key(url: str) -> str:
    return hashlib.sha256(url.strip().encode("utf-8", "surrogatepass")).hexdigest()


class VerdictCache:
    def __init__(self, path: Path | str | None, *, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._con = sqlite3.connect(str(path) if path else ":memory:", check_same_thread=False)
        with self._lock:
            self._con.execute("CREATE TABLE IF NOT EXISTS sandbox_cache("
                              "url_hash TEXT PRIMARY KEY, expires_at REAL NOT NULL, verdict TEXT NOT NULL)")
            self._con.execute("DELETE FROM sandbox_cache WHERE expires_at < ?", (self._clock(),))
            self._con.commit()

    def get(self, url: str) -> SandboxVerdict | None:
        with self._lock:
            row = self._con.execute("SELECT verdict, expires_at FROM sandbox_cache WHERE url_hash=?",
                                    (url_key(url),)).fetchone()
        if row is None or row[1] < self._clock():
            return None
        try:
            return _from_json(row[0])
        except (ValueError, KeyError, TypeError):
            return None

    def put(self, url: str, v: SandboxVerdict) -> None:
        ttl = ERROR_TTL_S if v.fetch_error else OK_TTL_S
        data = asdict(v)
        data.pop("engine_result", None)
        with self._lock:
            self._con.execute("INSERT OR REPLACE INTO sandbox_cache VALUES(?,?,?)",
                              (url_key(url), self._clock() + ttl, json.dumps(data, ensure_ascii=False)))
            self._con.commit()

    def close(self) -> None:
        with self._lock:
            self._con.close()


def _from_json(raw: str) -> SandboxVerdict:
    d: dict[str, Any] = json.loads(raw)
    d["signals"] = tuple(Signal(**s) for s in d["signals"])
    d["reasons"] = tuple(d["reasons"])
    d["from_cache"] = True
    return SandboxVerdict(**d)
