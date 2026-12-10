"""Backend client interface and local development backend for Chotto Launcher."""
from __future__ import annotations

import json
import platform
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Protocol

from .license_crypto import (
    Tier,
    VALID_TIERS,
    get_machine_id,
    launcher_data_dir,
    load_or_create_dev_keys,
    sign_token,
    verify_token,
)

PLAN_DEVICE_LIMITS: Final[dict[Tier, int]] = {
    "free": 1,
    "pro": 1,
    "ultra": 1,
}

TOKEN_TTL_SECONDS: Final[int] = 30 * 24 * 60 * 60


@dataclass(frozen=True)
class DeviceRecord:
    """Registered device entry."""

    machine_id: str
    name: str
    added_at: int


class BackendClient(Protocol):
    """Pluggable backend interface (LocalDevBackend now, Cloud HTTP client later)."""

    def get_state(self) -> dict[str, Any]: ...
    def login(self, email: str) -> dict[str, Any]: ...
    def logout(self) -> dict[str, Any]: ...
    def set_plan(self, tier: Tier) -> dict[str, Any]: ...
    def register_current_device(self, name: str | None = None) -> dict[str, Any]: ...
    def remove_device(self, machine_id: str) -> dict[str, Any]: ...
    def issue_token(self) -> dict[str, Any]: ...


class LocalDevBackend:
    """Local development backend that persists state and signs real Ed25519 tokens."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self._dir = data_dir or launcher_data_dir()
        self._dir.mkdir(parents=True, exist_ok=True)
        self._state_path = self._dir / "dev_state.json"
        self._keys = load_or_create_dev_keys(self._dir / "dev_keys.json")

    def _default_state(self) -> dict[str, Any]:
        return {
            "user": None,
            "tier": "free",
            "plan_expires_at": 0,
            "devices": [],
            "last_token": "",
        }

    def _load(self) -> dict[str, Any]:
        if not self._state_path.is_file():
            return self._default_state()
        try:
            data = json.loads(self._state_path.read_text("utf-8"))
            if isinstance(data, dict):
                base = self._default_state()
                base.update(data)
                return base
        except (OSError, ValueError):
            pass
        return self._default_state()

    def _save(self, state: dict[str, Any]) -> None:
        tmp = self._state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._state_path)

    def get_state(self) -> dict[str, Any]:
        state = self._load()
        current_mid = get_machine_id()
        tier: Tier = state["tier"] if state.get("tier") in VALID_TIERS else "free"
        devices = state.get("devices", [])
        if not isinstance(devices, list):
            devices = []
        token = state.get("last_token", "")
        verified = (
            verify_token(token, self._keys.public_key_b64, machine_id=current_mid)
            if isinstance(token, str) and token
            else None
        )
        return {
            "mode": "local_dev",
            "user": state.get("user"),
            "tier": tier,
            "plan_expires_at": state.get("plan_expires_at", 0),
            "device_limit": PLAN_DEVICE_LIMITS[tier],
            "current_machine_id": current_mid,
            "current_device_name": platform.node() or "Windows PC",
            "is_current_device_registered": any(
                isinstance(d, dict) and d.get("machine_id") == current_mid for d in devices
            ),
            "devices": devices,
            "last_token": token,
            "token_valid": bool(verified and verified.valid),
            "token_reason": verified.reason if verified else "not_issued",
            "public_key_b64": self._keys.public_key_b64,
        }

    def login(self, email: str) -> dict[str, Any]:
        cleaned = email.strip()
        if not cleaned or "@" not in cleaned:
            return {"ok": False, "error": "Invalid email address", "state": self.get_state()}
        state = self._load()
        state["user"] = {"email": cleaned, "user_id": f"dev_{cleaned.split('@')[0]}"}
        self._save(state)
        return {"ok": True, "state": self.get_state()}

    def logout(self) -> dict[str, Any]:
        state = self._default_state()
        self._save(state)
        return {"ok": True, "state": self.get_state()}

    def set_plan(self, tier: Tier) -> dict[str, Any]:
        if tier not in ("free", "pro"):
            return {"ok": False, "error": "Unsupported plan tier", "state": self.get_state()}
        state = self._load()
        if not state.get("user"):
            return {"ok": False, "error": "Please sign in first", "state": self.get_state()}
        state["tier"] = tier
        state["plan_expires_at"] = 0 if tier == "free" else int(time.time()) + TOKEN_TTL_SECONDS
        state["last_token"] = ""
        self._save(state)
        if tier != "free":
            self.register_current_device()
            return self.issue_token()
        return {"ok": True, "state": self.get_state()}

    def register_current_device(self, name: str | None = None) -> dict[str, Any]:
        state = self._load()
        if not state.get("user"):
            return {"ok": False, "error": "Please sign in first", "state": self.get_state()}
        tier: Tier = state["tier"] if state.get("tier") in VALID_TIERS else "free"
        limit = PLAN_DEVICE_LIMITS[tier]
        mid = get_machine_id()
        devices: list[dict[str, Any]] = list(state.get("devices") or [])
        if any(d.get("machine_id") == mid for d in devices):
            return {"ok": True, "state": self.get_state()}
        if len(devices) >= limit:
            return {
                "ok": False,
                "error": f"Device limit reached ({len(devices)}/{limit} for {tier.upper()}). Remove a device first.",
                "state": self.get_state(),
            }
        devices.append(
            {
                "machine_id": mid,
                "name": (name or platform.node() or "Windows PC")[:48],
                "added_at": int(time.time()),
            }
        )
        state["devices"] = devices
        self._save(state)
        return {"ok": True, "state": self.get_state()}

    def remove_device(self, machine_id: str) -> dict[str, Any]:
        state = self._load()
        devices = [d for d in (state.get("devices") or []) if d.get("machine_id") != machine_id]
        state["devices"] = devices
        if machine_id == get_machine_id():
            state["last_token"] = ""
        self._save(state)
        return {"ok": True, "state": self.get_state()}

    def issue_token(self) -> dict[str, Any]:
        state = self._load()
        user = state.get("user")
        if not user:
            return {"ok": False, "error": "Please sign in first", "state": self.get_state()}
        tier: Tier = state["tier"] if state.get("tier") in VALID_TIERS else "free"
        mid = get_machine_id()
        devices = state.get("devices") or []
        if not any(d.get("machine_id") == mid for d in devices):
            reg = self.register_current_device()
            if not reg["ok"]:
                return reg
            state = self._load()
        now = int(time.time())
        exp = state.get("plan_expires_at") or (now + TOKEN_TTL_SECONDS)
        if exp <= now:
            exp = now + TOKEN_TTL_SECONDS
            state["plan_expires_at"] = exp
        token = sign_token(
            user_id=str(user.get("user_id", "dev")),
            tier=tier,
            machine_id=mid,
            expires_at=int(exp),
            private_key_b64=self._keys.private_key_b64,
            issued_at=now,
        )
        state["last_token"] = token
        self._save(state)
        return {"ok": True, "token": token, "state": self.get_state()}
