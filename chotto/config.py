"""Cấu hình người dùng, bộ luật và đường dẫn dữ liệu.

Mọi giá trị đọc từ ``config.json`` đều được kiểm tra kiểu và miền giá trị: file hỏng hoặc sai
kiểu không bao giờ làm CHOTTO ngừng hoạt động, chỉ khiến khóa đó quay về mặc định.
"""
from __future__ import annotations

import contextlib
import json
import logging
import os
import re
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any, Final, Literal, TypedDict, cast

from .identity import DATA_DIR_NAME

__all__ = [
    "DEFAULTS",
    "MASCOT_DEFAULT_COLORS",
    "SETTINGS_KEYS",
    "Config",
    "RulesError",
    "atomic_write_text",
    "config_lock",
    "config_stamp",
    "data_dir",
    "file_lock",
    "friction_seconds_for",
    "load_config",
    "load_popular_domains",
    "load_rules",
    "resource_path",
    "save_config",
    "update_config",
    "validate_config",
]

_LOG = logging.getLogger(__name__)

UnknownSourcePolicy = Literal["inspect", "forward"]
UILanguage = Literal["en", "vi"]
UI_LANGUAGES: Final[tuple[str, ...]] = ("en", "vi")
MascotStartup = Literal["login", "zalo"]
MASCOT_STARTUPS: Final[tuple[str, ...]] = ("login", "zalo")   # "off" (Thủ công) đã bỏ: cấu hình cũ về "login"
MASCOT_FPS_RANGE: Final[tuple[int, int]] = (10, 240)       # số khung hình/giây của nhân vật taskbar (thanh kéo trong Cài đặt)
MASCOT_SLEEP_RANGE: Final[tuple[int, int]] = (1, 300)      # số giây mỗi giấc ngủ giữa hai lượt chạy (thanh kéo)
MASCOT_RUN_RANGE: Final[tuple[int, int]] = (1, 60)         # số giây mỗi lượt chạy (thanh kéo)
# Màu mặc định của 6 nhóm nhân vật taskbar (Tóc, Mắt, Da, Áo choàng, Váy, Giày/phụ kiện): khớp ``D.def`` của
# design/chotto_mascot_customizer.html và ``chotto/mascot/assets/palette.json`` (có test kiểm tra).
MASCOT_DEFAULT_COLORS: Final[tuple[str, ...]] = ("#3c3840", "#503065", "#f8d5c0", "#342928", "#25242b", "#bc8e3f")
_HEX_COLOR: Final[re.Pattern[str]] = re.compile(r"^#[0-9a-fA-F]{6}$")
# Tầng 2.5 (model ML): URL chỉ có host (path rỗng/"/", không query) mà model chấm ở vùng giữa [ngưỡng FPR 1%, ngưỡng FPR 0,1%):
#   "normal"     tính ml_points_moderate như URL có path
#   "soft"       tính ml_points_host_only_soft (một mình không tới WARN, cộng với dấu hiệu Tầng 2 thì có thể)
#   "strict"     không tính
#   "strict_sub" không tính nếu host có subdomain khác www; tên miền gốc và www như "normal"
HostOnlyMode = Literal["normal", "soft", "strict", "strict_sub"]
HOST_ONLY_MODES: Final[tuple[str, ...]] = ("normal", "soft", "strict", "strict_sub")
# Hỏi đáp của nhân vật: "free" (máy chủ Chotto, 3 lượt/ngày) | "byok" (khóa API riêng) | "local" (llama.cpp chạy trên máy).
MascotAIMode = Literal["free", "byok", "local"]
MASCOT_AI_MODES: Final[tuple[str, ...]] = ("free", "byok", "local")
MASCOT_BYOK_PROVIDERS: Final[tuple[str, ...]] = ("gemini", "openai", "deepseek", "custom")
# Mã model local hợp lệ (khớp ``chotto.mascot.local_ai.CATALOG``, có test kiểm tra).
MASCOT_LOCAL_MODELS: Final[tuple[str, ...]] = ("qwen2.5-0.5b", "qwen2.5-1.5b", "qwen2.5-3b", "gemma-2-2b")
_MAX_TEXT_SETTING: Final[int] = 200
_BASE_URL: Final[re.Pattern[str]] = re.compile(r"^(https://[^\s/?#]+|http://(127\.0\.0\.1|localhost|\[::1\])(:\d+)?)(/[^\s?#]*)?$")


class Config(TypedDict):
    """Cấu hình người dùng đã được kiểm tra."""

    tier3_enabled: bool
    ml_enabled: bool
    ml_points_strong: int
    ml_points_moderate: int
    ml_points_host_only_soft: int
    ml_confirm_points: int
    ml_platform_rule: bool
    ml_overrides_free_hosting: bool
    ml_host_only_mode: HostOnlyMode
    ai_advice: bool
    friction_seconds: int
    tier3_timeout: float
    cache_ttl_hours: float
    log_decisions: bool
    log_retention_days: int
    unknown_source_policy: UnknownSourcePolicy
    zalo_processes: list[str]
    zalo_bundle_ids: list[str]
    browser_progid: str
    browser_command: str
    browser_bundle_id: str
    browser_pick: str
    agent_enabled: bool
    auto_update: bool
    ui_language: UILanguage
    ui_theme: Literal["light", "dark"]
    ui_tour_done: bool
    guardian_enabled: bool
    guardian_warn_policy: Literal["pin", "lock"]
    guardian_contact: str
    mascot_enabled: bool
    mascot_startup: MascotStartup
    mascot_colors: list[str]
    mascot_custom: bool
    mascot_pinned: bool
    mascot_pos: float
    mascot_fps: int
    mascot_sleep_s: int
    mascot_run_s: int
    mascot_ai_mode: MascotAIMode
    mascot_byok_provider: str
    mascot_byok_base_url: str
    mascot_byok_model: str
    mascot_local_model: str


DEFAULTS: Final[Config] = {
    "tier3_enabled": True,          # Bật = tra tuổi tên miền qua mạng. Tắt = AI's Advices (100% offline)
    # Tầng 2.5: model ML chạy trên máy (Desktop; cần numpy + chotto/data/ml, thiếu thì tự bỏ qua). Gộp điểm với Tầng 2 theo
    # engine.combine_ml (sàn điểm + phần bù tối đa ml_confirm_points), không cộng thẳng.
    "ml_enabled": True,
    "ml_points_strong": 45,         # Điểm AI khi model vượt ngưỡng FPR 0,1%
    "ml_points_moderate": 30,       # Điểm AI khi model vượt ngưỡng FPR 1%
    "ml_points_host_only_soft": 15,  # Chế độ "soft": điểm AI cho URL chỉ có host ở vùng giữa
    "ml_confirm_points": 12,        # Tầng 2 đã nghi ngờ thì AI chỉ cộng thêm tối đa chừng này (chống cộng trùng)
    "ml_platform_rule": True,       # Luật trang tự dựng trên nền tảng uy tín (sites.google.com, forms...)
    "ml_overrides_free_hosting": True,  # Trang trên nền tảng mà model thấy sạch (< ngưỡng FPR 1%): bỏ dấu hiệu free_hosting
    "ml_host_only_mode": "soft",    # Xem HOST_ONLY_MODES
    "ai_advice": True,              # Lời khuyên cục bộ khi Tầng 3 tắt/không khả dụng
    "friction_seconds": 5,          # Thời gian khóa nút "vẫn mở" ở mức WARN (HIGH +3s, BLOCKED +5s)
    "tier3_timeout": 1.8,           # Giây, tổng thời gian tối đa của Tầng 3
    "cache_ttl_hours": 48.0,
    "log_decisions": True,          # Nhật ký cục bộ (chỉ lưu tên miền) phục vụ đánh giá nghiên cứu
    "log_retention_days": 90,
    "unknown_source_policy": "forward",      # Mặc định CHỈ cảnh báo link từ Zalo; "inspect" = kiểm cả link không rõ nguồn
    "zalo_processes": ["zalo.exe"],
    "zalo_bundle_ids": ["com.vng.zalo"],
    "browser_progid": "",           # Windows: ProgId của trình duyệt thật (lưu lúc cài đặt)
    "browser_command": "",          # Windows: lệnh dự phòng của trình duyệt thật
    "browser_bundle_id": "",        # macOS
    "browser_pick": "",             # trình duyệt chọn trong Cài đặt ("" = tự động); Windows: tên khóa StartMenuInternet, macOS: bundle id
    "agent_enabled": True,          # Chạy nền thường trú (mở link nhanh); tắt = mỗi link một tiến trình như bản 1.0
    "auto_update": True,            # Agent tự cập nhật danh sách đen mỗi ngày (tải tăng dần theo ETag)
    "ui_language": "en",            # Ngôn ngữ giao diện (HTML và Tk dự phòng): "en" | "vi"
    "ui_theme": "light",
    "ui_tour_done": False,          # Đã xem (hoặc bỏ qua) tour hướng dẫn lần đầu của cửa sổ ứng dụng
    "guardian_enabled": False,      # Bảo vệ Gia đình. PIN và mã khôi phục KHÔNG nằm ở đây (xem chotto/guardian.py)
    "guardian_warn_policy": "pin",  # Link mức WARN khi đang giám hộ: "pin" (mở bằng PIN) | "lock" (khóa hẳn)
    "guardian_contact": "",         # Tên / SĐT người thân, hiện trên màn hình khóa
    "mascot_enabled": False,        # Nhân vật đồng hành trên thanh taskbar (Windows); người dùng tự bật
    "mascot_startup": "login",      # Khi nào nhân vật hiện: "login" (cùng agent) | "zalo" (khi Zalo mở)
    "mascot_colors": list(MASCOT_DEFAULT_COLORS),
    "mascot_custom": False,         # Dùng nhân vật tự tạo (4 ảnh trong data_dir()/mascot_custom; thiếu ảnh thì vẫn là Chotto)
    "mascot_pinned": False,         # Cố định nhân vật tại một chỗ (không chạy qua lại)
    "mascot_pos": 0.85,             # Vị trí cố định: tỉ lệ 0 (trái) .. 1 (phải) trên chiều ngang màn hình
    "mascot_fps": 60,               # Khung hình/giây của nhân vật, 10..240 (cao hơn = mượt hơn nhưng tốn CPU hơn)
    "mascot_sleep_s": 3,            # Giây ngủ giữa hai lượt chạy
    "mascot_run_s": 3,              # Giây mỗi lượt chạy
    "mascot_ai_mode": "free",       # Hỏi đáp: "free" | "byok" | "local"
    "mascot_byok_provider": "gemini",   # Nhà cung cấp của khóa riêng: gemini | openai | deepseek | custom
    "mascot_byok_base_url": "",     # Chỉ dùng khi provider = custom (OpenAI-compatible, https hoặc http://localhost)
    "mascot_byok_model": "",        # Rỗng = model mặc định của nhà cung cấp. Khóa API KHÔNG nằm ở đây (DPAPI, file riêng)
    "mascot_local_model": "qwen2.5-3b",
}

_MAX_CONTACT: Final[int] = 80

# Các khóa người dùng được xem và sửa từ cửa sổ ứng dụng / cài đặt (các khóa khác như trình duyệt đã lưu thì không).
SETTINGS_KEYS: Final[tuple[str, ...]] = (
    "agent_enabled", "tier3_enabled", "ml_enabled", "ai_advice", "browser_pick", "log_decisions", "unknown_source_policy", "friction_seconds", "ui_language", "ui_theme", "ui_tour_done",
    "guardian_enabled", "guardian_warn_policy", "guardian_contact",
    "mascot_enabled", "mascot_startup", "mascot_colors", "mascot_custom", "mascot_pinned", "mascot_pos", "mascot_fps", "mascot_sleep_s", "mascot_run_s",
    "mascot_ai_mode", "mascot_byok_provider", "mascot_byok_base_url", "mascot_byok_model", "mascot_local_model",
)

# Miền giá trị hợp lệ cho các khóa số: (nhỏ nhất, lớn nhất).
_INT_RANGES: Final[dict[str, tuple[int, int]]] = {"friction_seconds": (3, 15), "log_retention_days": (1, 3650),
                                                  "mascot_fps": MASCOT_FPS_RANGE,
                                                  "ml_points_strong": (0, 100), "ml_points_moderate": (0, 100),
                                                  "ml_points_host_only_soft": (0, 100), "ml_confirm_points": (0, 100),
                                                  "mascot_sleep_s": MASCOT_SLEEP_RANGE, "mascot_run_s": MASCOT_RUN_RANGE}
_FLOAT_RANGES: Final[dict[str, tuple[float, float]]] = {
    "tier3_timeout": (0.5, 3.0), "cache_ttl_hours": (24.0, 72.0), "mascot_pos": (0.0, 1.0),
}
_EXTRA_FRICTION: Final[dict[str, int]] = {"WARN": 0, "HIGH": 3, "BLOCKED": 5}

_REQUIRED_RULE_KEYS: Final[dict[str, type]] = {
    "thresholds": dict,
    "weights": dict,
    "high_risk_tlds": list,
    "lure_keywords": list,
    "shorteners": list,
    "wrappers": list,
    "trusted_domains": list,
    "blacklist_sources": list,
    "brands": list,
    "brand_affixes": list,
    "age_curve": list,
}
_REQUIRED_THRESHOLDS: Final[tuple[str, ...]] = (
    "friction", "high", "tier3_low", "tier3_high", "entropy", "hyphens", "unwrap_depth",
)
_REQUIRED_WEIGHTS: Final[tuple[str, ...]] = (
    "typosquat", "homoglyph", "combosquat", "lure_each", "lure_cap", "high_risk_tld", "entropy",
    "hyphens", "random_digits", "raw_ip", "at_sign", "http", "idn", "shortener", "nested_redirect",
    "port", "free_hosting", "unparseable", "redirect_via_trusted", "brand_in_path",
)


class RulesError(ValueError):
    """``rules.json`` thiếu khóa hoặc sai kiểu (lỗi đóng gói, không phải lỗi người dùng)."""


def resource_path(*parts: str) -> Path:
    """Đường dẫn tới tài nguyên đóng gói kèm (hoạt động cả khi chạy script lẫn khi đóng gói PyInstaller)."""
    base = getattr(sys, "_MEIPASS", None)
    root = Path(base) / "chotto" if base else Path(__file__).resolve().parent
    return root.joinpath(*parts)


_BESIDE: list[Path | None] = []


def in_msix_package() -> bool:
    """Exe nằm trong thư mục gói MSIX (``...\\WindowsApps\\...``)."""
    return bool(getattr(sys, "frozen", False)) and "\\windowsapps\\" in str(Path(sys.executable).resolve()).lower()


def _beside_app_dir() -> Path | None:
    """Bản cài Windows (PyInstaller): ``<thư mục CHOTTO>\\data`` cạnh ``CHOTTO.exe``, để xóa thư mục app (hay gỡ cài
    đặt) là mất sạch dữ liệu, cài lại không còn gì. Thư mục cài không ghi được (vd. Program Files) thì ``None``
    (dùng ``%APPDATA%\\CHOTTO`` như cũ). macOS không dùng cách này: ghi vào trong ``CHOTTO.app`` làm hỏng chữ ký
    (dọn dữ liệu Mac ở ``chotto.platforms.selfclean``)."""
    if not _BESIDE:
        found: Path | None = None
        candidate = Path(sys.executable).resolve().parent / "data"
        # MSIX: thư mục cài (WindowsApps) chỉ đọc; %APPDATA% được gói chuyển hướng riêng, gỡ app là xóa sạch.
        if sys.platform == "win32" and getattr(sys, "frozen", False) and not in_msix_package():
            try:
                candidate.mkdir(parents=True, exist_ok=True)
                # Tên riêng theo tiến trình: launcher/agent/ui-host thử cùng lúc mà dùng chung một file thì một bên
                # xóa mất file của bên kia, rơi về %APPDATA% và đọc nhầm kho dữ liệu khác (Guardian thành "tắt").
                probe = candidate / f".write-test-{os.getpid()}"
                probe.write_bytes(b"")
                probe.unlink(missing_ok=True)
                found = candidate
            except OSError:
                found = None
        _BESIDE.append(found)
    return _BESIDE[0]


_PACKAGE_STATE: list[Path | None] = []


def _package_local_state() -> Path | None:
    """MSIX: ``%LOCALAPPDATA%\\Packages\\<PackageFamilyName>\\LocalState\\CHOTTO`` (riêng của gói, gỡ là xóa).

    Không dùng ``%APPDATA%\\CHOTTO``: từ Windows 10 1903, file CÓ SẴN ở đó (bản Inno cài trước) được gói đọc/ghi thẳng,
    hai bản dùng chung dữ liệu và gỡ gói vẫn để sót lại.
    """
    if not _PACKAGE_STATE:
        found: Path | None = None
        if sys.platform == "win32" and in_msix_package():
            import ctypes
            from ctypes import wintypes

            try:
                get = ctypes.windll.kernel32.GetCurrentPackageFamilyName
                length = wintypes.UINT(0)
                get(ctypes.byref(length), None)
                buffer = ctypes.create_unicode_buffer(max(length.value, 1))
                local = os.environ.get("LOCALAPPDATA")
                if length.value and get(ctypes.byref(length), buffer) == 0 and buffer.value and local:
                    found = Path(local) / "Packages" / buffer.value / "LocalState" / DATA_DIR_NAME
            except (AttributeError, OSError):
                found = None
        _PACKAGE_STATE.append(found)
    return _PACKAGE_STATE[0]


def data_dir() -> Path:
    """Thư mục dữ liệu của người dùng (tạo nếu chưa có).

    Biến môi trường ``CHOTTO_DATA_DIR`` ghi đè vị trí (dùng cho kiểm thử, để không bao giờ chạm vào
    dữ liệu thật của người dùng trên Windows/macOS).
    """
    override = os.environ.get("CHOTTO_DATA_DIR")
    if override:                                   # trước khi dò thư mục cạnh app (dò là tạo thư mục data/)
        directory = Path(override)
    elif (beside := _beside_app_dir()) is not None:
        directory = beside
    elif (package := _package_local_state()) is not None:
        directory = package
    elif sys.platform == "win32":
        directory = Path(os.environ.get("APPDATA") or Path.home()) / DATA_DIR_NAME
    elif sys.platform == "darwin":
        directory = Path.home() / "Library" / "Application Support" / DATA_DIR_NAME
    else:
        directory = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / DATA_DIR_NAME
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def atomic_write_text(path: Path, text: str) -> None:
    """Ghi file nguyên tử: ghi ra file tạm cùng thư mục, ``fsync`` rồi ``os.replace``.

    Raises:
        OSError: Không ghi được (đĩa đầy, không có quyền).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _as_str_list(value: Any) -> list[str] | None:
    """Trả về list chuỗi không rỗng nếu ``value`` hợp lệ, ngược lại ``None``."""
    if isinstance(value, list) and value and all(isinstance(v, str) and v.strip() for v in value):
        return [v.strip() for v in value]
    return None


def _as_mascot_colors(value: Any) -> list[str] | None:
    """Đúng 6 mã ``#rrggbb`` (viết thường) hoặc ``None``."""
    if isinstance(value, list) and len(value) == len(MASCOT_DEFAULT_COLORS) and all(
            isinstance(v, str) and _HEX_COLOR.match(v) for v in value):
        return [v.lower() for v in value]
    return None


def validate_config(raw: Mapping[str, Any]) -> Config:
    """Kiểm tra từng khóa cấu hình; khóa sai kiểu hoặc ngoài miền giá trị được thay bằng mặc định.

    Args:
        raw: Dữ liệu đọc từ ``config.json`` (hoặc dict do giao diện/kiểm thử tạo ra).

    Returns:
        ``Config`` đầy đủ mọi khóa, đúng kiểu. Khóa lạ bị bỏ qua.
    """
    cfg: dict[str, Any] = {key: (list(val) if isinstance(val, list) else val) for key, val in DEFAULTS.items()}
    for key, value in raw.items():
        if key not in DEFAULTS:
            _LOG.info("Bỏ qua khóa cấu hình không biết: %s", key)
            continue
        default = DEFAULTS[key]  # type: ignore[literal-required]
        accepted: Any = None
        if isinstance(default, bool):
            accepted = value if isinstance(value, bool) else None
        elif isinstance(default, int):
            if isinstance(value, int) and not isinstance(value, bool):
                low, high = _INT_RANGES[key]
                accepted = min(max(value, low), high)
        elif isinstance(default, float):
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                low_f, high_f = _FLOAT_RANGES[key]
                accepted = min(max(float(value), low_f), high_f)
        elif key == "mascot_colors":
            accepted = _as_mascot_colors(value)
        elif isinstance(default, list):
            accepted = _as_str_list(value)
        elif key == "unknown_source_policy":
            accepted = value if value in ("inspect", "forward") else None
        elif key == "ui_language":
            accepted = value if value in UI_LANGUAGES else None
        elif key == "ui_theme":
            accepted = value if value in ("light", "dark") else None
        elif key == "guardian_warn_policy":
            accepted = value if value in ("pin", "lock") else None
        elif key == "guardian_contact":
            if isinstance(value, str):
                accepted = "".join(c for c in value if c.isprintable()).strip()[:_MAX_CONTACT]
        elif key == "ml_host_only_mode":
            accepted = value if value in HOST_ONLY_MODES else None
        elif key == "mascot_startup":
            accepted = value if value in MASCOT_STARTUPS else None
        elif key == "mascot_ai_mode":
            accepted = value if value in MASCOT_AI_MODES else None
        elif key == "mascot_byok_provider":
            accepted = value if value in MASCOT_BYOK_PROVIDERS else None
        elif key == "mascot_local_model":
            accepted = value if value in MASCOT_LOCAL_MODELS else None
        elif key == "mascot_byok_base_url":
            if isinstance(value, str) and len(value) <= _MAX_TEXT_SETTING:
                url = value.strip().rstrip("/")
                accepted = url if not url or _BASE_URL.match(url) else None     # khóa API chỉ đi qua https (hoặc máy này)
        elif key == "mascot_byok_model":
            if isinstance(value, str) and len(value) <= _MAX_TEXT_SETTING and not any(c.isspace() for c in value.strip()):
                accepted = value.strip()
        elif isinstance(default, str):
            accepted = value if isinstance(value, str) else None
        if accepted is None:
            _LOG.warning("Giá trị cấu hình không hợp lệ cho %s: %r, dùng mặc định", key, value)
            continue
        cfg[key] = accepted
    ml_order = ("ml_points_strong", "ml_points_moderate", "ml_points_host_only_soft")
    if not cfg["ml_points_strong"] >= cfg["ml_points_moderate"] >= cfg["ml_points_host_only_soft"]:
        # model càng chắc càng phải nhiều điểm: thứ tự đảo (sửa tay config.json) thì cả ba về mặc định
        _LOG.warning("Điểm Tầng 2.5 phải giảm dần %s, dùng mặc định", ml_order)
        for key in ml_order:
            cfg[key] = DEFAULTS[key]  # type: ignore[literal-required]
    return cast(Config, cfg)


def load_config() -> Config:
    """Đọc ``config.json``; mọi lỗi (thiếu file, JSON hỏng, sai kiểu) đều quay về mặc định, không ném lỗi."""
    path = data_dir() / "config.json"
    try:
        raw = json.loads(path.read_text("utf-8"))
    except FileNotFoundError:
        return _fail_closed(validate_config({}))         # file bị xóa mà PIN còn: không được thành "tắt"
    except (OSError, ValueError):
        _LOG.exception("Không đọc được %s, dùng cấu hình mặc định", path)
        return _fail_closed(validate_config({}))
    if not isinstance(raw, dict):
        _LOG.error("%s không phải JSON object, dùng cấu hình mặc định", path)
        return _fail_closed(validate_config({}))
    cfg = validate_config(raw)
    if not isinstance(raw.get("guardian_enabled"), bool):      # thiếu khóa hay sai kiểu; chỉ ``false`` rõ ràng mới là tắt
        return _fail_closed(cfg)
    if cfg["guardian_enabled"] and raw.get("guardian_warn_policy") not in ("pin", "lock"):
        cfg["guardian_warn_policy"] = "lock"               # đang giám hộ mà chính sách hỏng: dùng mức chặt nhất
    return cfg


def _fail_closed(cfg: Config) -> Config:
    """Cấu hình hỏng không được tắt Bảo vệ Gia đình: còn file PIN (``guardian.bin``) thì coi như đang bật."""
    if cfg["guardian_enabled"] or not (data_dir() / "guardian.bin").exists():
        return cfg
    from . import guardian                    # trễ: guardian nhập config

    if guardian.has_pin():                    # PIN đã xác nhận (hay file hỏng); đặt dở chưa xác nhận thì không tính
        _LOG.warning("Cấu hình hỏng nhưng đã có PIN giám hộ: giữ Bảo vệ Gia đình BẬT, link WARN khóa hẳn")
        cfg["guardian_enabled"] = True
        cfg["guardian_warn_policy"] = "lock"     # không tin được lựa chọn cũ: dùng mức chặt nhất
    return cfg


def config_stamp() -> tuple[int, int] | None:
    """(mtime_ns, kích thước) của ``config.json``, ``None`` nếu chưa có: so hai lần đọc để biết file đã đổi chưa."""
    try:
        info = os.stat(data_dir() / "config.json")
    except OSError:
        return None
    return info.st_mtime_ns, info.st_size


@contextlib.contextmanager
def file_lock(path: Path, timeout: float = 10.0) -> Iterator[None]:
    """Khóa độc quyền liên tiến trình dựa trên file (``msvcrt`` trên Windows, ``fcntl`` trên POSIX).

    Raises:
        TimeoutError: Không lấy được khóa trong ``timeout`` giây (là ``OSError``).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with _CONFIG_THREAD_LOCK, open(path, "a+b") as handle:
        deadline = time.monotonic() + timeout
        while True:
            try:
                if sys.platform == "win32":
                    import msvcrt

                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Không lấy được khóa {path}") from None
                time.sleep(0.05)
        try:
            yield
        finally:
            if sys.platform == "win32":
                import msvcrt

                handle.seek(0)
                with contextlib.suppress(OSError):
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


_CONFIG_THREAD_LOCK = threading.RLock()   # RLock: update_config lồng nhau trong cùng luồng không tự khóa chết


def config_lock() -> contextlib.AbstractContextManager[None]:
    """Khóa của ``config.json``: giữ trong lúc vừa kiểm Guardian vừa làm việc nó cho phép (không ai bật/tắt xen giữa).

    Không lồng: đang giữ thì không gọi ``update_config`` (khóa file của hệ điều hành không cho cùng tiến trình lấy lại).
    """
    return file_lock(data_dir() / "config.json.lock")


def update_config(change: Callable[[dict[str, Any]], bool | None]) -> bool:
    """Đọc cấu hình mới nhất, cho ``change`` sửa tại chỗ rồi ghi, tất cả dưới MỘT khóa liên tiến trình.

    Mọi nơi ghi ``config.json`` (cửa sổ cài đặt HTML/Tk, nhân vật, cài đặt) phải đi qua đây: đọc-kiểm-ghi rời rạc
    thì bản chụp cũ của nơi này có thể ghi đè thay đổi của nơi khác (vd. tắt lại Guardian Mode vừa bật).

    Returns:
        ``False`` nếu ``change`` trả ``False`` (không ghi gì), ngược lại ``True``.

    Raises:
        OSError: Không lấy được khóa hoặc không ghi được.
    """
    with config_lock():
        cfg: dict[str, Any] = dict(load_config())
        if change(cfg) is False:
            return False
        save_config(cfg)
        return True


def save_config(cfg: Mapping[str, Any]) -> None:
    """Kiểm tra rồi ghi nguyên tử cấu hình ra ``config.json``.

    Raises:
        OSError: Không ghi được file.
    """
    clean = validate_config(cfg)
    atomic_write_text(data_dir() / "config.json", json.dumps(clean, ensure_ascii=False, indent=2))


def friction_seconds_for(level: str, base_seconds: int) -> int:
    """Thời gian khóa nút "vẫn mở" theo mức rủi ro: WARN = cơ sở, HIGH +3 giây, BLOCKED +5 giây."""
    return base_seconds + _EXTRA_FRICTION.get(level, 0)


def _valid_age_curve(curve: list[Any]) -> bool:
    """``age_curve`` là ≥ 2 điểm ``[ngày, điểm]`` với số ngày tăng ngặt, bắt đầu từ 0."""
    if len(curve) < 2:
        return False
    previous = -1.0
    for knot in curve:
        if not (isinstance(knot, list) and len(knot) == 2
                and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in knot)):
            return False
        if float(knot[0]) <= previous:
            return False
        previous = float(knot[0])
    return float(curve[0][0]) == 0.0


def load_popular_domains() -> frozenset[str]:
    """Tên miền .vn phổ biến đóng gói kèm (``data/popular_vn.txt``); file thiếu/hỏng cho tập rỗng.

    Mỗi dòng: ``tên_miền`` hoặc ``tên_miền<TAB>hạng``; dòng bắt đầu bằng ``#`` là chú thích.
    """
    path = resource_path("data", "popular_vn.txt")
    try:
        text = path.read_text("utf-8")
    except (OSError, UnicodeDecodeError):
        _LOG.warning("Không đọc được %s, bỏ qua danh sách tên miền phổ biến", path, exc_info=True)
        return frozenset()
    domains = set()
    for line in text.splitlines():
        domain = line.split("\t", 1)[0].strip().lower()
        if domain and not domain.startswith("#") and "." in domain:
            domains.add(domain)
    return frozenset(domains)


def load_rules() -> dict[str, Any]:
    """Đọc và kiểm tra ``rules.json`` đóng gói kèm, kèm ``popular_domains`` (frozenset) từ ``popular_vn.txt``.

    Raises:
        RulesError: File thiếu, hỏng, thiếu khóa bắt buộc hoặc sai kiểu.
    """
    path = resource_path("data", "rules.json")
    try:
        rules = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError) as exc:
        raise RulesError(f"Không đọc được {path}: {exc}") from exc
    if not isinstance(rules, dict):
        raise RulesError("rules.json phải là JSON object")
    for key, expected in _REQUIRED_RULE_KEYS.items():
        if not isinstance(rules.get(key), expected):
            raise RulesError(f"rules.json thiếu hoặc sai kiểu khóa '{key}'")
    for key in _REQUIRED_THRESHOLDS:
        if not isinstance(rules["thresholds"].get(key), (int, float)):
            raise RulesError(f"rules.json thiếu ngưỡng thresholds.{key}")
    for key in _REQUIRED_WEIGHTS:
        if not isinstance(rules["weights"].get(key), (int, float)):
            raise RulesError(f"rules.json thiếu trọng số weights.{key}")
    for brand in rules["brands"]:
        if not (
            isinstance(brand, dict)
            and isinstance(brand.get("name"), str)
            and _as_str_list(brand.get("keywords")) is not None
            and _as_str_list(brand.get("domains")) is not None
        ):
            raise RulesError(f"Thương hiệu không hợp lệ trong rules.json: {brand!r}")
    for wrapper in rules["wrappers"]:
        if not (isinstance(wrapper, dict) and isinstance(wrapper.get("host"), str)
                and isinstance(wrapper.get("path"), str)):
            raise RulesError(f"Wrapper không hợp lệ trong rules.json: {wrapper!r}")
    if not _valid_age_curve(rules["age_curve"]):
        raise RulesError("rules.json: age_curve phải là các điểm [ngày, điểm] tăng dần, bắt đầu từ ngày 0")
    rules["popular_domains"] = load_popular_domains()
    return rules
