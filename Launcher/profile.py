"""Local nickname + avatar (kept on this PC only)."""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from typing import Any

from .license_crypto import launcher_data_dir

AVATARS = ("hold-on", "learning", "multitasking", "mascot", "security")
NICK_MAX = 24
_KEY = "local"


class ProfileStore:
    def __init__(self, data_dir: Path | None = None) -> None:
        self._path = (data_dir or launcher_data_dir()) / "profile.json"

    def _load(self) -> dict[str, Any]:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def get(self) -> dict[str, str] | None:
        data = self._load()
        # Versions up to 1.0.2 kept one profile per Google account: carry the latest one over.
        entry = data.get(_KEY) or next(reversed(data.values()), None)
        if not isinstance(entry, dict):
            return None
        nick, avatar = entry.get("nickname"), entry.get("avatar")
        if not isinstance(nick, str) or not nick or avatar not in AVATARS:
            return None
        return {"nickname": nick, "avatar": avatar}

    def save(self, nickname: str, avatar: str) -> dict[str, str] | None:
        """Store a cleaned profile; return None when the input is unusable."""
        nick = " ".join(str(nickname).split())[:NICK_MAX]
        if not nick or avatar not in AVATARS:
            return None
        entry = {"nickname": nick, "avatar": avatar}
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_name(f"profile.{os.getpid()}.{secrets.token_hex(4)}.tmp")
        tmp.write_text(json.dumps({_KEY: entry}, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._path)
        return entry
