"""Gói bản quyền (Free/Pro): kiểm NGOẠI TUYẾN, và khóa tính năng Pro.

Hai nguồn, có MỘT cái hợp lệ là Pro (``is_pro``):

1. Key Pro (``key_status``): người dùng dán vào Chotto Launcher > Gói. Có chữ ký của người bán, lưu trong thư mục dùng
   chung nên mọi app Chotto trên máy cùng nhận. Mỗi key khóa vào MỘT máy (chữ ký gồm cả ``pc_code``) và có hạn (ngày
   ghi trong key); không cần máy chủ, nên không thu hồi được trước hạn và giờ lấy theo đồng hồ máy.
2. Vé đăng nhập Google (``status``), bản thử nghiệm cũ: còn nhận tới khi vé tự hết hạn (≤ 7 ngày).

Vé (token) = ``<payload b64url>.<chữ ký b64url>``, ký Ed25519 bằng khóa bí mật của máy chủ bản quyền; byte y hệt
``Launcher/license_crypto.sign_token``. Ở đây chỉ có KIỂM (khóa công khai), không ký được.

Vé hợp lệ khi: đúng chữ ký, đúng mã máy này, chưa hết hạn, đồng hồ máy không bị chỉnh lùi. Sai bất kỳ điều gì = ``free``.
Vé hỏng KHÔNG BAO GIỜ tắt bảo vệ: chỉ tính năng Pro bị khóa.

Launcher gửi vé sang bằng ``chotto-link://sync?token=…`` và gỡ bằng ``chotto-link://deactivate?mid=<mã máy>`` (``handle_link``,
gọi từ ``main.py`` TRƯỚC nhánh http/https). Vé lưu ở ``data_dir()/license.json``, KHÔNG nằm trong ``config.json``.

Tính năng Pro hiện có: Tầng 2.5 (``gate``) và nhân vật tự tạo (``custom_mascot_locked``), CHỈ trên Windows: hệ điều hành khác không bán Pro nên không khóa gì (``SOLD``).
Lõi thẩm định (``engine``…) không import module này: lớp dịch vụ/giao diện
gọi ``gate(cfg)`` trước khi dựng ``Engine`` (``tests/test_architecture.py`` khóa ranh giới này).
"""
from __future__ import annotations

import base64
import datetime
import functools
import hashlib
import hmac
import json
import logging
import os
import platform
import re
import sys
import threading
import time
import urllib.parse
import uuid
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Final, TypeVar

from .config import atomic_write_text, data_dir, file_lock, load_config
from .identity import LINK_SCHEME, WIN_SHARED_FOLDER, WIN_STORE_PUBLISHER_ID

__all__ = ["PUBLIC_KEY", "LicenseStatus", "activate_key", "check_key", "gate", "get_license_status", "handle_link", "is_pro",
           "machine_id", "ml_locked", "custom_mascot_locked", "key_status",
           "package_publisher_id", "paused", "pc_code", "remove_key", "set_plan", "shared_dir", "status", "verify"]

_LOG = logging.getLogger(__name__)

#: Khóa công khai của máy chủ bản quyền cũ (vé đăng nhập Google, Launcher tới 1.0.2).
PUBLIC_KEY: Final[str] = "_lgSAjZcRGET9ttrGF41KE9Mq7glBHK2I_eET9mKOhQ"
TIERS: Final[tuple[str, ...]] = ("free", "pro", "ultra")
PRO_TIERS: Final[frozenset[str]] = frozenset({"pro", "ultra"})
_FILE: Final[str] = "license.json"
_CLOCK_SLACK_S: Final[int] = 300            # lệch đồng hồ cho phép trước khi coi là chỉnh lùi
_SEEN_WRITE_EVERY_S: Final[int] = 3600      # ghi "lần cuối thấy" tối đa 1 lần/giờ (không ghi đĩa mỗi lần hỏi)
_MAX_TOKEN: Final[int] = 4096

# --- Ed25519 (RFC 8032), chỉ phần KIỂM, chép từ Launcher/license_crypto.py --------------------------------------
_Q: Final[int] = 2**255 - 19
_L: Final[int] = 2**252 + 27742317777372353535851937790883648493
_D: Final[int] = (-121665 * pow(121666, _Q - 2, _Q)) % _Q
_I: Final[int] = pow(2, (_Q - 1) // 4, _Q)
_Point = tuple[int, int, int, int]


def _xrecover(y: int) -> int:
    xx = (y * y - 1) * pow(_D * y * y + 1, _Q - 2, _Q)
    x = pow(xx, (_Q + 3) // 8, _Q)
    if (x * x - xx) % _Q != 0:
        x = (x * _I) % _Q
    return _Q - x if x % 2 else x


_BY: Final[int] = (4 * pow(5, _Q - 2, _Q)) % _Q
_BX: Final[int] = _xrecover(_BY)
_B: Final[_Point] = (_BX, _BY, 1, (_BX * _BY) % _Q)


def _add(p: _Point, q: _Point) -> _Point:
    x1, y1, z1, t1 = p
    x2, y2, z2, t2 = q
    a = ((y1 - x1) * (y2 - x2)) % _Q
    b = ((y1 + x1) * (y2 + x2)) % _Q
    c = (2 * t1 * t2 * _D) % _Q
    d = (2 * z1 * z2) % _Q
    e, f, g, h = b - a, d - c, d + c, b + a
    return (e * f) % _Q, (g * h) % _Q, (f * g) % _Q, (e * h) % _Q


def _mul(p: _Point, e: int) -> _Point:
    acc: _Point = (0, 1, 1, 0)
    while e > 0:
        if e & 1:
            acc = _add(acc, p)
        p = _add(p, p)
        e >>= 1
    return acc


def _decode(s: bytes) -> _Point:
    if len(s) != 32:
        raise ValueError("độ dài điểm sai")
    y = int.from_bytes(s, "little") & ((1 << 255) - 1)
    if y >= _Q:
        raise ValueError("y ngoài miền")
    x = _xrecover(y)
    if (x & 1) != ((s[31] >> 7) & 1):
        x = _Q - x
    if (-x * x + y * y - 1 - _D * x * x * y * y) % _Q != 0:
        raise ValueError("điểm không nằm trên đường cong")
    return x, y, 1, (x * y) % _Q


def _ed25519_verify(pk: bytes, msg: bytes, sig: bytes) -> bool:
    if len(pk) != 32 or len(sig) != 64:
        return False
    try:
        a_pt, r_pt = _decode(pk), _decode(sig[:32])
    except ValueError:
        return False
    s = int.from_bytes(sig[32:], "little")
    if s >= _L:
        return False
    k = int.from_bytes(hashlib.sha512(sig[:32] + pk + msg).digest(), "little") % _L
    x1, y1, z1, _ = _mul(_B, s)
    x2, y2, z2, _ = _add(r_pt, _mul(a_pt, k))
    return (x1 * z2 - x2 * z1) % _Q == 0 and (y1 * z2 - y2 * z1) % _Q == 0


def _b64u(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# --- mã máy --------------------------------------------------------------------------------------------------------
def machine_id() -> str:
    """Mã máy 32 ký tự hex, Y HỆT ``Launcher/license_crypto.get_machine_id`` (băm MachineGuid, không gửi đi đâu)."""
    raw = ""
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
                value, _ = winreg.QueryValueEx(key, "MachineGuid")
                if isinstance(value, str) and value.strip():
                    raw = value.strip()
        except OSError:
            raw = ""
    if not raw:
        raw = f"{platform.node()}:{uuid.getnode()}"
    return hashlib.sha256(f"chotto-machine:{raw}".encode("utf-8")).hexdigest()[:32]


# --- kiểm vé -------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class LicenseStatus:
    """Kết quả kiểm vé. ``tier`` luôn là ``free`` khi ``valid`` sai."""

    valid: bool
    tier: str
    issued_at: int
    expires_at: int
    reason: str            # ok | none | malformed | signature | payload | machine | expired | clock | stale


_NONE = LicenseStatus(False, "free", 0, 0, "none")
_PERMANENT: Final[frozenset[str]] = frozenset({"malformed", "signature", "payload", "machine"})   # không đổi theo thời gian


def verify(token: str, *, mid: str | None = None, now: int | None = None, last_seen: int = 0,
           public_key: str | None = None) -> LicenseStatus:
    """Kiểm vé ngoại tuyến (``public_key`` = ``PUBLIC_KEY`` khi bỏ trống). Không ném lỗi."""
    public_key = PUBLIC_KEY if public_key is None else public_key
    def bad(reason: str) -> LicenseStatus:
        return LicenseStatus(False, "free", 0, 0, reason)

    if not isinstance(token, str) or not token or len(token) > _MAX_TOKEN or token.count(".") != 1:
        return bad("malformed")
    payload_b64, sig_b64 = token.split(".")
    try:
        ok = _ed25519_verify(_b64u(public_key), payload_b64.encode("ascii"), _b64u(sig_b64))
    except (ValueError, UnicodeEncodeError):
        ok = False
    if not ok:
        return bad("signature")
    try:
        payload = json.loads(_b64u(payload_b64).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return bad("payload")
    if not isinstance(payload, dict):
        return bad("payload")
    tier, iat, exp, token_mid = payload.get("tier"), payload.get("iat"), payload.get("exp"), payload.get("mid")
    if tier not in TIERS or not isinstance(token_mid, str) or not all(
            isinstance(v, int) and not isinstance(v, bool) for v in (iat, exp)):
        return bad("payload")
    assert isinstance(iat, int) and isinstance(exp, int) and isinstance(tier, str)
    if token_mid != (mid or machine_id()):
        return bad("machine")
    current = int(time.time()) if now is None else now
    if current < max(iat, last_seen) - _CLOCK_SLACK_S:
        return bad("clock")
    if exp <= current:
        return bad("expired")
    return LicenseStatus(True, tier, iat, exp, "ok")


# --- lưu trữ -------------------------------------------------------------------------------------------------------
_LOCK = threading.Lock()
_CACHE: dict[str, Any] = {}       # {"stamp": (mtime_ns, size) | None, "data": dict}


def _path() -> Any:
    return data_dir() / _FILE


def _read(fresh: bool = False) -> dict[str, Any]:
    """Nội dung ``license.json`` (đọc lại khi file đổi, hoặc luôn đọc lại khi ``fresh``). Lỗi/thiếu file = ``{}``."""
    path = _path()
    try:
        info = os.stat(path)
        stamp: tuple[int, int] | None = (info.st_mtime_ns, info.st_size)
    except OSError:
        stamp = None
    with _LOCK:
        if not fresh and _CACHE.get("stamp") == stamp and "data" in _CACHE:
            return dict(_CACHE["data"])
        data: Any = {}
        if stamp is not None:
            try:
                data = json.loads(path.read_text("utf-8"))
            except (OSError, ValueError):
                _LOG.warning("license.json hỏng, coi như gói Free")
                data = {}
        if not isinstance(data, dict):
            data = {}
        if _CACHE.get("data") != data:
            _CACHE["checked"] = None
        _CACHE.update(stamp=stamp, data=data)
        return dict(data)


def _write(data: Mapping[str, Any]) -> None:
    atomic_write_text(_path(), json.dumps(dict(data)))


def _locked() -> Any:
    """Khóa liên tiến trình cho mọi lượt đọc-sửa-ghi ``license.json`` (agent, ui-host, launcher chạy song song)."""
    return file_lock(data_dir() / "license.lock")


def _rank(tier: str) -> int:
    return TIERS.index(tier) if tier in TIERS else 0


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def status(now: int | None = None) -> LicenseStatus:
    """Vé đăng nhập Google của máy này (xem ``get_license_status`` cho gói hiện hành). Chỉ kiểm chữ ký lại khi file đổi."""
    data = _read()
    token = data.get("token")
    if not isinstance(token, str) or not token:
        return _NONE
    current = int(time.time()) if now is None else now
    last_seen = _int(data.get("last_seen"))
    with _LOCK:
        cached = _CACHE.get("checked")
    if isinstance(cached, LicenseStatus) and cached.reason in _PERMANENT:
        return cached                                  # vé này không bao giờ hợp lệ: khỏi kiểm chữ ký mỗi lần hỏi
    if isinstance(cached, LicenseStatus) and cached.valid:
        # Chữ ký + mã máy đã kiểm cho đúng vé này; chỉ còn hạn và đồng hồ đổi theo thời gian.
        if current < max(cached.issued_at, last_seen) - _CLOCK_SLACK_S:
            result = LicenseStatus(False, "free", 0, 0, "clock")
        elif cached.expires_at <= current:
            result = LicenseStatus(False, "free", 0, 0, "expired")
        else:
            result = cached
    else:
        result = verify(token, now=current, last_seen=last_seen)
        if result.valid or result.reason in _PERMANENT:
            with _LOCK:
                _CACHE["checked"] = result
    if result.valid and result.issued_at < _int(data.get("min_iat")):
        return LicenseStatus(False, "free", 0, 0, "stale")   # vé cũ bị chép tay đè vào license.json
    if result.valid and current > last_seen + _SEEN_WRITE_EVERY_S:
        _touch_last_seen(token, current)
    return result


def _touch_last_seen(token: str, current: int) -> None:
    """Ghi "lần cuối thấy" (chống chỉnh lùi đồng hồ để giữ vé quá hạn), KHÔNG đè vé mới do tiến trình khác vừa lưu."""
    try:
        with _locked():
            data = _read(fresh=True)
            if data.get("token") != token or _int(data.get("last_seen")) >= current:
                return
            _write({**data, "last_seen": current})
    except OSError:
        _LOG.debug("Không ghi được last_seen", exc_info=True)


# --- key Pro ---------------------------------------------------------------------------------------------------------
# Key = "CHOTTO-" + base32(payload 6 byte + chữ ký Ed25519 64 byte); payload = 1 byte phiên bản + 2 byte ngày hết hạn (số ngày
# kể từ 1970-01-01) + 3 byte mã key. Mã máy KHÔNG nằm trong key nhưng nằm trong phần được ký, nên key đem sang máy khác là sai
# chữ ký. Người bán ký bằng tools/make_pro_key.py. File lưu chính cái key, mỗi tiến trình tự kiểm lại chữ ký.
PRO_KEY_PUBLIC: Final[str] = "9ZUNwhdHuS-f4IWZ6SWoC80U9jTmwKYHeSlGeOVPkGI"
PRO_KEY_PREFIX: Final[str] = "CHOTTO-"
PRO_KEY_DOMAIN: Final[bytes] = b"chotto-pro-key-v2:"      # chữ ký của vé (token) không dùng làm key được và ngược lại
PRO_KEY_VERSION: Final[int] = 2
# Key cho người duyệt Microsoft Store (mã máy của họ không biết trước): ký với "*" thay mã máy và không có hạn. Chỉ loại
# không hạn mới được bỏ khóa máy. Ai có key này cũng dùng được Pro: chỉ dán vào "Notes for certification", đừng đăng.
ANY_PC: Final[str] = "*"
FOREVER_DAYS: Final[int] = 0xFFFF
PRO_KEY_FILE: Final[str] = "pro_key.txt"
PRO_SEEN_FILE: Final[str] = "pro_seen"                   # "<mã key> <ngày muộn nhất đã thấy>": chỉnh lùi đồng hồ không kéo dài hạn
_EPOCH: Final[datetime.date] = datetime.date(1970, 1, 1)
PRO_PAUSED_FILE: Final[str] = "pro_paused"               # có file này = đã có key nhưng đang chọn dùng gói Free
_PRO_KEY_LEN: Final[int] = 112                            # 70 byte = đúng 112 ký tự base32, không có "="
_KEY_CACHE: dict[str, Any] = {}      # {"key": (đường dẫn, mtime_ns, size), "parsed": _ParsedKey}


def pc_code() -> str:
    """Mã máy người mua gửi cho người bán (16 ký tự đầu của ``machine_id``, dạng ``XXXX-XXXX-XXXX-XXXX``)."""
    code = machine_id()[:16].upper()
    return "-".join(code[i:i + 4] for i in range(0, 16, 4))


@dataclass(frozen=True)
class _ParsedKey:
    """Phần không đổi theo thời gian của một key: đúng/sai, mã key, ngày dùng được cuối cùng."""

    reason: str            # ok | malformed | signature
    key_id: str = ""
    until: datetime.date = _EPOCH


def _parse_key(text: str, code: str) -> _ParsedKey:
    """Đọc và kiểm chữ ký một key cho máy có mã ``code``."""
    if not isinstance(text, str) or len(text) > _MAX_TOKEN:
        return _ParsedKey("malformed")
    body = re.sub(r"[\s-]", "", text).upper().removeprefix("CHOTTO")      # byte đầu < 8 nên thân key luôn bắt đầu bằng "A"
    try:
        raw = base64.b32decode(body) if len(body) == _PRO_KEY_LEN else b""
    except ValueError:
        raw = b""
    if len(raw) != 70 or raw[0] != PRO_KEY_VERSION:
        return _ParsedKey("malformed")
    days = int.from_bytes(raw[1:3], "big")
    codes = (code, ANY_PC) if days == FOREVER_DAYS else (code,)
    if not any(_ed25519_verify(_b64u(PRO_KEY_PUBLIC), PRO_KEY_DOMAIN + raw[:6] + c.encode("ascii"), raw[6:]) for c in codes):
        return _ParsedKey("signature")                                     # key tự chế, hoặc key của máy khác
    return _ParsedKey("ok", raw[:6].hex(), _EPOCH + datetime.timedelta(days=days))


def _seen_day(key_id: str) -> datetime.date:
    """Ngày muộn nhất đã thấy khi dùng key này (``_EPOCH`` nếu chưa ghi). Ghi theo key: key mới bắt đầu lại từ đầu."""
    folder = shared_dir()
    if folder is None:
        return _EPOCH
    try:
        saved_id, day = (folder / PRO_SEEN_FILE).read_text("utf-8").split()
        return _EPOCH + datetime.timedelta(days=int(day)) if saved_id == key_id else _EPOCH
    except (OSError, ValueError, OverflowError):
        return _EPOCH


def _today(key_id: str, now: int | None) -> datetime.date:
    return max(datetime.date.fromtimestamp(time.time() if now is None else now), _seen_day(key_id))


def _judge(parsed: _ParsedKey, now: int | None) -> LicenseStatus:
    """``expires_at`` = 0 giờ ngày kế tiếp ngày dùng được cuối cùng (giờ máy)."""
    if parsed.reason != "ok":
        return LicenseStatus(False, "free", 0, 0, parsed.reason)
    end = int(time.mktime((parsed.until + datetime.timedelta(days=1)).timetuple()))
    if _today(parsed.key_id, now) > parsed.until:
        return LicenseStatus(False, "free", 0, end, "expired")
    return LicenseStatus(True, "pro", 0, end, "ok")


def check_key(text: str, now: int | None = None) -> LicenseStatus:
    """Kiểm một key người dùng dán cho máy này (bỏ qua khoảng trắng, gạch nối, hoa thường). Không cần mạng, không ném lỗi."""
    return _judge(_parse_key(text, pc_code()), now)


@functools.lru_cache(maxsize=1)
def package_publisher_id() -> str | None:
    """Mã nhà phát hành của gói MSIX đang chạy (phần sau ``_`` trong PackageFamilyName); ``None`` nếu không chạy trong gói."""
    if sys.platform != "win32":
        return None
    import ctypes

    try:
        get = ctypes.windll.kernel32.GetCurrentPackageFamilyName
        length = ctypes.c_uint32(0)
        get(ctypes.byref(length), None)
        buffer = ctypes.create_unicode_buffer(max(length.value, 1))
        if not length.value or get(ctypes.byref(length), buffer) != 0:
            return None
        return buffer.value.rpartition("_")[2] or None
    except (AttributeError, OSError):
        return None


def shared_dir() -> Path | None:
    """Thư mục dùng chung của các app Chotto (không tạo); ``None`` ngoài Windows.

    Trong gói MSIX đây chính là ``ApplicationData.GetPublisherCacheFolder(WIN_SHARED_FOLDER)``. Tự ghép đường dẫn thay vì
    gọi WinRT: nạp pythonnet mất ~0,6 giây cho mỗi lần bấm link. Đã đo trên gói thật (2026-12-11): hai cách ra cùng một
    thư mục và Windows không chuyển hướng đọc/ghi ở đây.
    """
    override = os.environ.get("CHOTTO_DATA_DIR")
    if override:                                   # kiểm thử: không bao giờ đụng key thật của người dùng
        return Path(override) / WIN_SHARED_FOLDER
    local = os.environ.get("LOCALAPPDATA")
    if sys.platform != "win32" or not local:
        return None
    publisher = package_publisher_id()
    if publisher is None and getattr(sys, "frozen", False):
        publisher = WIN_STORE_PUBLISHER_ID         # bản cài .exe dùng chung chỗ với bản Store
    if publisher is None:
        return Path(local) / WIN_SHARED_FOLDER     # chạy mã nguồn
    return Path(local) / "Publishers" / publisher / WIN_SHARED_FOLDER


def _retry(action: Callable[[], None]) -> None:
    """Tiến trình khác đang đọc file đúng lúc này thì Windows chặn thay/xóa trong vài mili giây."""
    for attempt in range(6):
        try:
            action()
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.05)


def activate_key(text: str) -> LicenseStatus:
    """Kiểm rồi lưu key cho mọi app Chotto trên máy này. Key sai thì không ghi gì.

    Raises:
        OSError: Không ghi được file, hoặc không phải Windows.
    """
    result = check_key(text)
    if result.valid:
        folder = shared_dir()
        if folder is None:
            raise OSError("không có thư mục dùng chung trên hệ điều hành này")
        path = folder / PRO_KEY_FILE
        _retry(lambda: atomic_write_text(path, text.strip()))
        _retry(lambda: (folder / PRO_PAUSED_FILE).unlink(missing_ok=True))       # vừa nhập key là muốn dùng Pro
    return result


def paused() -> bool:
    """Người dùng có đang chọn gói Free trong Chotto Launcher dù máy đã có key Pro không."""
    folder = shared_dir()
    return folder is not None and (folder / PRO_PAUSED_FILE).exists()


def set_plan(use_pro: bool) -> bool:
    """Máy đã có key: chọn dùng Pro hay Free cho mọi app Chotto (key vẫn giữ). ``False`` nếu chưa có key.

    Raises:
        OSError: Không ghi được lựa chọn.
    """
    folder = shared_dir()
    if folder is None or not key_status().valid:
        return False
    path = folder / PRO_PAUSED_FILE
    if use_pro:
        _retry(lambda: path.unlink(missing_ok=True))
    else:
        _retry(lambda: atomic_write_text(path, "1"))
    return True


def remove_key() -> None:
    """Gỡ key khỏi máy này (không có thì thôi).

    Raises:
        OSError: File còn đó mà không xóa được.
    """
    folder = shared_dir()
    if folder is not None:
        path = folder / PRO_KEY_FILE
        _retry(lambda: path.unlink(missing_ok=True))
        try:
            _retry(lambda: (folder / PRO_PAUSED_FILE).unlink(missing_ok=True))
        except OSError:                            # key đã gỡ xong; dấu "chọn Free" còn sót thì lần nhập key sau xóa
            _LOG.warning("Chưa xóa được %s", PRO_PAUSED_FILE, exc_info=True)


def key_status(now: int | None = None) -> LicenseStatus:
    """Key đang lưu trên máy. Rẻ: chỉ kiểm lại chữ ký khi file đổi, hạn thì xét mỗi lần."""
    folder = shared_dir()
    if folder is None:
        return _NONE
    path = folder / PRO_KEY_FILE
    try:
        info = os.stat(path)
    except OSError:
        return _NONE
    stamp = (str(path), info.st_mtime_ns, info.st_size)
    with _LOCK:
        cached = _KEY_CACHE.get("parsed") if _KEY_CACHE.get("key") == stamp else None
    if not isinstance(cached, _ParsedKey):
        if info.st_size > _MAX_TOKEN:
            return LicenseStatus(False, "free", 0, 0, "malformed")
        try:
            cached = _parse_key(path.read_text("utf-8"), pc_code())
        except UnicodeDecodeError:
            return LicenseStatus(False, "free", 0, 0, "malformed")
        except OSError:                            # app khác đang thay file đúng lúc này: giữ kết quả cũ, lượt sau đọc lại
            old = _KEY_CACHE.get("parsed")
            same_file = _KEY_CACHE.get("key", ("",))[0] == str(path)
            return _judge(old, now) if same_file and isinstance(old, _ParsedKey) else _NONE
        with _LOCK:
            _KEY_CACHE.update(key=stamp, parsed=cached)
        if cached.reason != "ok":
            _LOG.info("Key Pro đã lưu không dùng được: %s", cached.reason)
    result = _judge(cached, now)
    if cached.reason == "ok":
        _remember_day(folder, cached.key_id, now)
    return result


def _remember_day(folder: Path, key_id: str, now: int | None) -> None:
    today = _today(key_id, now)
    if today <= _seen_day(key_id):
        return
    try:
        atomic_write_text(folder / PRO_SEEN_FILE, f"{key_id} {(today - _EPOCH).days}")
    except OSError:
        _LOG.debug("Không ghi được %s", PRO_SEEN_FILE, exc_info=True)


def key_info(now: int | None = None) -> dict[str, Any] | None:
    """Hạn của key đang lưu, cho giao diện: ngày dùng được cuối cùng, số ngày còn lại. ``None`` nếu không có key đúng."""
    status_now = key_status(now)
    if not status_now.expires_at:
        return None
    until = datetime.date.fromtimestamp(status_now.expires_at - 1)
    today = datetime.date.fromtimestamp(time.time() if now is None else now)
    return {"until": until.isoformat(), "days_left": max(0, (until - today).days),
            "expired": not status_now.valid, "forever": (until - _EPOCH).days == FOREVER_DAYS}


# --- gói hiện hành -------------------------------------------------------------------------------------------------
def get_license_status(now: int | None = None) -> LicenseStatus:
    """Gói hiện hành: key Pro trước, không có thì tới vé đăng nhập Google còn hạn.

    Chọn Free trong Launcher không cần PIN, nên khi Bảo vệ Gia đình đang bật thì lựa chọn đó không có tác dụng:
    Tầng 2.5 không được tắt lén.
    """
    key = key_status(now)
    if not key.valid:
        return status(now)
    if paused() and not load_config()["guardian_enabled"]:
        return LicenseStatus(True, "free", 0, 0, "paused")
    return key


def is_pro(now: int | None = None) -> bool:
    """Máy này đang có gói Pro (hoặc cao hơn) hợp lệ."""
    current = get_license_status(now)
    return current.valid and current.tier in PRO_TIERS


#: Có bán gói Pro trên hệ điều hành này không. Pro chỉ có cho Windows; nơi khác mọi tính năng mở sẵn (chốt 2026-12-12).
SOLD: bool = sys.platform == "win32"


def ml_locked() -> bool:
    """Tầng 2.5 có đang bị khóa vì gói Free không."""
    return SOLD and not is_pro()


def custom_mascot_locked() -> bool:
    """Nhân vật tự tạo (Cài đặt > Nhân vật) có đang bị khóa vì gói Free không."""
    return ml_locked()


_C = TypeVar("_C", bound=Mapping[str, Any])


def gate(cfg: _C) -> _C:
    """Cấu hình thực sự dùng để thẩm định: gói Free thì TẮT Tầng 2.5 (không ghi gì xuống ``config.json``)."""
    if cfg.get("ml_enabled") and ml_locked():
        changed = dict(cfg)
        changed["ml_enabled"] = False
        return changed  # type: ignore[return-value]
    return cfg


def state_for_ui() -> dict[str, Any]:
    """Dữ liệu gói cho cửa sổ ứng dụng."""
    current = get_license_status()
    pro = current.valid and current.tier in PRO_TIERS
    return {**asdict(current), "pro": pro, "sold": SOLD, "ml_locked": ml_locked(),
            "mascot_locked": custom_mascot_locked(), "has_key": key_status().valid, "paused": paused(), "key": key_info()}


# --- chotto-link:// ------------------------------------------------------------------------------------------------
def store(token: str, now: int | None = None) -> LicenseStatus:
    """Lưu vé mới nếu hợp lệ cho máy này và không cũ hơn vé đã có (chống gửi lại vé Pro cũ sau khi hạ gói)."""
    current = int(time.time()) if now is None else now
    with _locked():
        data = _read(fresh=True)
        result = verify(token, now=current, last_seen=_int(data.get("last_seen")))
        if not result.valid:
            return result
        floor = _int(data.get("min_iat"))
        old = data.get("token")
        if result.issued_at < floor:
            return LicenseStatus(False, "free", 0, 0, "stale")
        if result.issued_at == floor and isinstance(old, str) and old and old != token:
            # Hai vé cùng giây: không biết vé nào mới hơn, chọn gói THẤP hơn (gửi lại vé Pro cũ sau khi hạ gói
            # không lách được). Launcher đợi sang giây mới sau khi đổi gói nên vé nâng gói thật luôn mới hơn.
            stored = verify(old, now=current, last_seen=_int(data.get("last_seen")))
            if _rank(result.tier) > _rank(stored.tier if stored.valid else "free"):
                return LicenseStatus(False, "free", 0, 0, "stale")
        _write({"token": token, "min_iat": result.issued_at,
                "last_seen": max(current, _int(data.get("last_seen")))})
    return result


def deactivate(now: int | None = None) -> None:
    """Bỏ vé (đăng xuất, gỡ máy): về Free. Nâng mốc ``min_iat`` để vé đang có (và vé cũ hơn) không dùng lại được."""
    current = int(time.time()) if now is None else now
    with _locked():
        data = _read(fresh=True)
        old = data.get("token")
        dropped = verify(old, now=current).issued_at if isinstance(old, str) and old else 0
        # Vé đăng nhập lại ngay sau đó (giờ máy chủ có thể chậm hơn chút) vẫn nhận: chỉ chặn tới trước 5 phút,
        # và chặn hẳn vé vừa bỏ (cùng mọi vé cũ hơn nó).
        floor = max(current - _CLOCK_SLACK_S, dropped + 1 if dropped else 0, _int(data.get("min_iat")))
        _write({"token": "", "min_iat": floor, "last_seen": max(current, _int(data.get("last_seen")))})


def parse_link(url: str) -> tuple[str, dict[str, str]]:
    """``chotto-link://sync/?token=x`` → (``"sync"``, ``{"token": "x"}``). Lệnh lạ trả ``("", {})``."""
    parts = urllib.parse.urlsplit(url.strip())
    if parts.scheme.lower() != LINK_SCHEME:
        return "", {}
    action = (parts.netloc or parts.path.strip("/")).lower()
    query = {k: v[0] for k, v in urllib.parse.parse_qs(parts.query).items() if v}
    return action, query


def handle_link(url: str) -> tuple[int, bool]:
    """Thực thi ``chotto-link://…``. Trả (mã thoát, có mở cửa sổ ứng dụng không).

    ``open`` = mở CHOTTO; ``sync?token=`` = nhận vé; ``deactivate`` = bỏ vé. Không ghi vé vào log.
    """
    action, query = parse_link(url)
    if action == "open":
        return 0, True
    if action == "sync":
        result = store(query.get("token", ""))
        _LOG.info("Nhận vé bản quyền: %s (gói %s)", result.reason, result.tier)
        return (0 if result.valid else 1), False
    if action == "deactivate":
        # Trang web nào cũng mở được chotto-link://deactivate: chỉ Launcher (biết mã máy, trang web thì không) mới bỏ vé được.
        if not hmac.compare_digest(query.get("mid", ""), machine_id()):
            _LOG.info("Bỏ qua lệnh bỏ vé không kèm đúng mã máy")
            return 1, False
        deactivate()
        _LOG.info("Đã bỏ vé bản quyền: về gói Free")
        return 0, False
    _LOG.info("Lệnh %s:// không biết: %r", LINK_SCHEME, action[:20])
    return 2, False
