"""Offline Ed25519 license token signing, verification, and machine ID utilities.

Uses pure-Python RFC 8032 Ed25519 (standard library only, zero external dependencies).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import secrets
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal

Tier = Literal["free", "pro", "ultra"]
VALID_TIERS: Final[tuple[str, ...]] = ("free", "pro", "ultra")

# --- Pure-Python RFC 8032 Ed25519 ---
_Q: Final[int] = 2**255 - 19
_L: Final[int] = 2**252 + 27742317777372353535851937790883648493


def _inv(z: int) -> int:
    return pow(z, _Q - 2, _Q)


_D: Final[int] = (-121665 * _inv(121666)) % _Q
_I: Final[int] = pow(2, (_Q - 1) // 4, _Q)


def _xrecover(y: int) -> int:
    xx = (y * y - 1) * _inv(_D * y * y + 1)
    x = pow(xx, (_Q + 3) // 8, _Q)
    if (x * x - xx) % _Q != 0:
        x = (x * _I) % _Q
    if x % 2 != 0:
        x = _Q - x
    return x


_BY: Final[int] = (4 * _inv(5)) % _Q
_BX: Final[int] = _xrecover(_BY)
_B: Final[tuple[int, int, int, int]] = (_BX % _Q, _BY % _Q, 1, (_BX * _BY) % _Q)


def _edwards_add(
    p: tuple[int, int, int, int],
    q: tuple[int, int, int, int],
) -> tuple[int, int, int, int]:
    x1, y1, z1, t1 = p
    x2, y2, z2, t2 = q
    a = ((y1 - x1) * (y2 - x2)) % _Q
    b = ((y1 + x1) * (y2 + x2)) % _Q
    c = (2 * t1 * t2 * _D) % _Q
    d = (2 * z1 * z2) % _Q
    e = b - a
    f = d - c
    g = d + c
    h = b + a
    return ((e * f) % _Q, (g * h) % _Q, (f * g) % _Q, (e * h) % _Q)


def _edwards_double(p: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    x1, y1, z1, _ = p
    a = (x1 * x1) % _Q
    b = (y1 * y1) % _Q
    c = (2 * z1 * z1) % _Q
    h = a + b
    e = h - ((x1 + y1) * (x1 + y1)) % _Q
    g = a - b
    f = c + g
    return ((e * f) % _Q, (g * h) % _Q, (f * g) % _Q, (e * h) % _Q)


def _scalarmult(p: tuple[int, int, int, int], e: int) -> tuple[int, int, int, int]:
    acc: tuple[int, int, int, int] = (0, 1, 1, 0)
    cur = p
    while e > 0:
        if e & 1:
            acc = _edwards_add(acc, cur)
        cur = _edwards_double(cur)
        e >>= 1
    return acc


def _encodepoint(p: tuple[int, int, int, int]) -> bytes:
    x, y, z, _ = p
    zi = _inv(z)
    xp = (x * zi) % _Q
    yp = (y * zi) % _Q
    raw = bytearray(yp.to_bytes(32, "little"))
    if xp & 1:
        raw[31] |= 0x80
    return bytes(raw)


def _decodepoint(s: bytes) -> tuple[int, int, int, int]:
    if len(s) != 32:
        raise ValueError("Invalid point length")
    y = int.from_bytes(s, "little") & ((1 << 255) - 1)
    if y >= _Q:
        raise ValueError("Point y out of range")
    x = _xrecover(y)
    if (x & 1) != ((s[31] >> 7) & 1):
        x = _Q - x
    p = (x, y, 1, (x * y) % _Q)
    if (-x * x + y * y - 1 - _D * x * x * y * y) % _Q != 0:
        raise ValueError("Point not on curve")
    return p


def _hint(m: bytes) -> int:
    return int.from_bytes(hashlib.sha512(m).digest(), "little")


def _secret_expand(seed: bytes) -> tuple[int, bytes]:
    if len(seed) != 32:
        raise ValueError("Invalid private key length")
    h = bytearray(hashlib.sha512(seed).digest())
    h[0] &= 248
    h[31] &= 63
    h[31] |= 64
    a = int.from_bytes(h[:32], "little")
    return a, bytes(h[32:])


def _ed25519_public_from_seed(seed: bytes) -> bytes:
    a, _ = _secret_expand(seed)
    return _encodepoint(_scalarmult(_B, a))


def _ed25519_sign(seed: bytes, msg: bytes) -> bytes:
    a, prefix = _secret_expand(seed)
    pk = _encodepoint(_scalarmult(_B, a))
    r = _hint(prefix + msg) % _L
    r_enc = _encodepoint(_scalarmult(_B, r))
    s = (r + _hint(r_enc + pk + msg) * a) % _L
    return r_enc + s.to_bytes(32, "little")


def _ed25519_verify(pk: bytes, msg: bytes, sig: bytes) -> bool:
    if len(pk) != 32 or len(sig) != 64:
        return False
    try:
        a_pt = _decodepoint(pk)
        r_pt = _decodepoint(sig[:32])
    except ValueError:
        return False
    s = int.from_bytes(sig[32:], "little")
    if s >= _L:
        return False
    k = _hint(sig[:32] + pk + msg) % _L
    lhs = _scalarmult(_B, s)
    rhs = _edwards_add(r_pt, _scalarmult(a_pt, k))
    x1, y1, z1, _ = lhs
    x2, y2, z2, _ = rhs
    return (x1 * z2 - x2 * z1) % _Q == 0 and (y1 * z2 - y2 * z1) % _Q == 0


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def launcher_data_dir() -> Path:
    """Return the local data directory for Chotto Launcher."""
    override = os.environ.get("CHOTTO_LAUNCHER_DATA_DIR")
    if override:
        base = Path(override)
    elif os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        base = Path(local_app_data) / "ChottoLauncher"
    else:
        base = Path.home() / ".local" / "share" / "ChottoLauncher"
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_machine_id() -> str:
    """Return a privacy-preserving 32-char SHA-256 machine identifier."""
    raw = ""
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Cryptography",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "MachineGuid")
                if isinstance(value, str) and value.strip():
                    raw = value.strip()
        except OSError:
            raw = ""
    if not raw:
        raw = f"{platform.node()}:{uuid.getnode()}"
    return hashlib.sha256(f"chotto-machine:{raw}".encode("utf-8")).hexdigest()[:32]


@dataclass(frozen=True)
class KeyPair:
    """Base64url-encoded Ed25519 keypair."""

    private_key_b64: str
    public_key_b64: str


def generate_keypair() -> KeyPair:
    """Generate a new Ed25519 keypair."""
    seed = secrets.token_bytes(32)
    pub = _ed25519_public_from_seed(seed)
    return KeyPair(
        private_key_b64=_b64u_encode(seed),
        public_key_b64=_b64u_encode(pub),
    )


def load_or_create_dev_keys(path: Path | None = None) -> KeyPair:
    """Load or create a local Ed25519 keypair for development signing."""
    target = path or (launcher_data_dir() / "dev_keys.json")
    if target.is_file():
        try:
            data = json.loads(target.read_text("utf-8"))
            priv = data.get("private_key_b64", "")
            pub = data.get("public_key_b64", "")
            if isinstance(priv, str) and isinstance(pub, str) and priv and pub:
                return KeyPair(private_key_b64=priv, public_key_b64=pub)
        except (OSError, ValueError):
            pass
    kp = generate_keypair()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(
            {
                "private_key_b64": kp.private_key_b64,
                "public_key_b64": kp.public_key_b64,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return kp


def sign_token(
    *,
    user_id: str,
    tier: Tier,
    machine_id: str,
    expires_at: int,
    private_key_b64: str,
    issued_at: int | None = None,
) -> str:
    """Sign a license payload into `<payload_b64u>.<sig_b64u>`."""
    if tier not in VALID_TIERS:
        raise ValueError(f"Unsupported tier: {tier}")
    now = int(time.time()) if issued_at is None else issued_at
    payload = {
        "v": 1,
        "uid": user_id,
        "tier": tier,
        "mid": machine_id,
        "iat": now,
        "exp": expires_at,
    }
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = _b64u_encode(payload_bytes)
    seed = _b64u_decode(private_key_b64)
    sig_b64 = _b64u_encode(_ed25519_sign(seed, payload_b64.encode("ascii")))
    return f"{payload_b64}.{sig_b64}"


@dataclass(frozen=True)
class LicenseState:
    """Verified offline license state."""

    valid: bool
    tier: Tier
    user_id: str
    machine_id: str
    issued_at: int
    expires_at: int
    reason: str


def _invalid_state(reason: str) -> LicenseState:
    return LicenseState(
        valid=False,
        tier="free",
        user_id="",
        machine_id="",
        issued_at=0,
        expires_at=0,
        reason=reason,
    )


def verify_token(
    token: str,
    public_key_b64: str,
    *,
    machine_id: str | None = None,
    now: int | None = None,
    last_seen_ts: int = 0,
) -> LicenseState:
    """Verify an Ed25519 license token offline. Never raises on bad input."""
    if not isinstance(token, str) or not token.isascii() or len(token) > 4096:
        return _invalid_state("Malformed token")
    parts = token.split(".")
    if len(parts) != 2:
        return _invalid_state("Malformed token")
    payload_b64, sig_b64 = parts

    try:
        pub = _b64u_decode(public_key_b64)
        sig = _b64u_decode(sig_b64)
        signed = _ed25519_verify(pub, payload_b64.encode("ascii"), sig)
    except (ValueError, UnicodeError):
        return _invalid_state("Invalid signature")
    if not signed:
        return _invalid_state("Invalid signature")

    try:
        payload = json.loads(_b64u_decode(payload_b64).decode("utf-8"))
    except (ValueError, UnicodeError):
        return _invalid_state("Invalid payload")
    if not isinstance(payload, dict):
        return _invalid_state("Invalid payload")

    tier = payload.get("tier")
    uid = payload.get("uid")
    mid = payload.get("mid")
    iat = payload.get("iat")
    exp = payload.get("exp")
    if (
        tier not in VALID_TIERS
        or not isinstance(uid, str)
        or not isinstance(mid, str)
        or not isinstance(iat, int) or isinstance(iat, bool)
        or not isinstance(exp, int) or isinstance(exp, bool)
    ):
        return _invalid_state("Missing required fields")

    expected_mid = machine_id or get_machine_id()
    if mid != expected_mid:
        return _invalid_state("Machine ID mismatch")

    current_ts = int(time.time()) if now is None else now
    # Same rule as chotto/license.verify: CHOTTO refuses such a token ("clock"), so the Launcher must not call it valid.
    if current_ts < max(iat, last_seen_ts) - 300:
        return _invalid_state("System clock rollback detected")
    if exp <= current_ts:
        return _invalid_state("Token expired")

    return LicenseState(
        valid=True,
        tier=tier,
        user_id=uid,
        machine_id=mid,
        issued_at=iat,
        expires_at=exp,
        reason="ok",
    )
