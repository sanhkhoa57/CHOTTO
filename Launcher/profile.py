"""Local nickname + avatar per signed-in account (kept on this PC only)."""
from __future__ import annotations

import json
import os
import secrets
import threading
from pathlib import Path
from typing import Any

from .license_crypto import launcher_data_dir

AVATARS = ("hold-on", "learning", "multitasking", "mascot", "security")
NICK_MAX = 24


class ProfileStore:
    def __init__(self, data_dir: Path | None = None) -> None:
        self._path = (data_dir or launcher_data_dir()) / "profile.json"
        self._lock = threading.Lock()

    def _load(self) -> dict[str, Any]:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def get(self, user_id: str) -> dict[str, str] | None:
        entry = self._load().get(user_id) if user_id else None
        if not isinstance(entry, dict):
            return None
        nick, avatar = entry.get("nickname"), entry.get("avatar")
        if not isinstance(nick, str) or not nick or avatar not in AVATARS:
            return None
        return {"nickname": nick, "avatar": avatar}

    def save(self, user_id: str, nickname: str, avatar: str) -> dict[str, str] | None:
        """Store a cleaned profile; return None when the input is unusable."""
        nick = " ".join(str(nickname).split())[:NICK_MAX]
        if not user_id or not nick or avatar not in AVATARS:
            return None
        with self._lock:  # read-modify-write: two quick saves must not drop each other
            data = self._load()
            data[user_id] = {"nickname": nick, "avatar": avatar}
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_name(f"profile.{os.getpid()}.{secrets.token_hex(4)}.tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self._path)
            return data[user_id]
