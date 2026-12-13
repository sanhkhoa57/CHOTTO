"""Tiến trình giao diện HTML (``main.py ui-host``): vẽ màn hình đệm và cửa sổ ứng dụng bằng pywebview.

pywebview đòi chạy trên luồng chính, mà luồng chính của agent đã thuộc về Tk (IPC, Apple Event). Vì vậy
giao diện chạy trong một tiến trình con được agent giữ sẵn (cửa sổ sau hiện trong khoảng 0,2 giây) và
nói chuyện với agent bằng từng dòng JSON:

  agent → host:  {"op": "friction", "id", "payload": {"view", "lock_s"}}
                 {"op": "update", "id", "payload": {"view", "lock_s"}}
                 {"op": "settings"}   {"op": "quit"}
  host → agent:  {"op": "ready", "pid"}
                 {"op": "decision", "id", "proceed", "dwell_ms"}
                 {"op": "settings_closed", "quit"}   (quit = vừa gỡ đăng ký trong cửa sổ: agent tắt sau khi cửa sổ đóng)
                 {"op": "config_changed"}   (cửa sổ ứng dụng vừa lưu cài đặt: agent đọc lại ngay, ví dụ nhân vật taskbar)

Chính sách an toàn: host tự kiểm lại thời gian khóa nút "vẫn mở" (không tin JavaScript), đóng cửa sổ
bằng bất kỳ cách nào đều là "không mở", và agent mất liên lạc (stdin đóng) thì host tự thoát. Mọi lỗi
của host khiến agent quay về giao diện Tk (``chotto/service/webui.py``).
"""
from __future__ import annotations

import json
import logging
import os
import secrets
import sqlite3
import sys
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, TextIO

from . import __version__, community, guardian, license, logdb, platforms
from .config import SETTINGS_KEYS, config_stamp, load_config, resource_path, update_config, validate_config
from .identity import REPO_URL, SITE_URL
from .messages import MESSAGES as _MESSAGES
from .messages import msg as _msg
from .platforms import win32_window
from .platforms import window as osw
from .core.url import SUPPORTED_SCHEMES, get_scheme
from .ml import url_model
from .tier1 import last_update_success
from .viewmodel import friction_view

if TYPE_CHECKING:
    from .engine import Engine

__all__ = ["AppApi", "FrictionApi", "Host", "run_host"]

_LOG = logging.getLogger("chotto")

BG: Final[str] = "#0c0a08"
_LIGHT_BG: Final[str] = "#fbf6f1"               # nền sáng của màn hình cảnh báo (tránh chớp đen lúc mở)
_APP_BG: Final[str] = "#f4f5f7"                 # nền cửa sổ ứng dụng = --bg của skin đang bật (zeno.css; tránh chớp màu cũ lúc mở)
_APP_BG_DARK: Final[str] = "#121214"            # như trên, chế độ tối
_APP_W: Final[int] = 1120                        # cửa sổ ứng dụng kiểu bảng điều khiển: thanh bên trái + nội dung
_APP_H: Final[int] = 740
_APP_MIN_W: Final[int] = 860                       # nhỏ nhất khi kéo giãn (điểm logic)
_APP_MIN_H: Final[int] = 560
_SITE_PAGES: Final[Mapping[str, str]] = {
    "home": f"{SITE_URL}/", "community": f"{SITE_URL}/community/",
    "privacy": f"{SITE_URL}/privacy",
    # Báo cáo câu trả lời AI không phù hợp (chính sách Store 11.16).
    "report": f"{REPO_URL}/issues/new?labels=ai-report&title=%5BAI+report%5D+",
}
_CONFIG_POLL_S: Final[float] = 1.0         # nhịp xem config.json khi có màn cảnh báo mở
_UNLOCK_SLACK_S: Final[float] = 0.25          # bù độ trễ hiển thị của đồng hồ đếm ngược phía JavaScript
_MAX_CHECK_URL: Final[int] = 4096


def _mascot_supported() -> bool:
    """Máy này hiện được nhân vật taskbar không (để cửa sổ ứng dụng báo "chỉ có trên Windows")."""
    from . import mascot

    return mascot.supported()


def _mascot_ai_state() -> dict[str, Any]:
    """Trạng thái hỏi đáp cho cửa sổ ứng dụng: chỉ ``has_api_key`` (không có khóa), preset, AI Local."""
    from .mascot import ai, local_ai

    return {"has_api_key": ai.has_api_key(), "api_key_hint": ai.api_key_hint(), "presets": {k: {"url": u, "model": m} for k, (u, m) in ai.PRESETS.items()},
            "local": local_ai.status()}


def web_root() -> Path:
    """Thư mục ``chotto/web`` (HTML, CSS, JS, font) cả khi chạy mã nguồn lẫn khi đóng gói."""
    return resource_path("web")


class Wire:
    """Đầu ghi giao thức (một dòng JSON mỗi thông điệp), an toàn giữa nhiều luồng."""

    def __init__(self, out: TextIO) -> None:
        """Ghi vào ``out`` (stdout thật của tiến trình)."""
        self._out = out
        self._lock = threading.Lock()

    def send(self, message: dict[str, Any]) -> None:
        """Gửi một thông điệp; agent đã thoát thì bỏ qua."""
        line = json.dumps(message, ensure_ascii=False)
        with self._lock:
            try:
                self._out.write(line + "\n")
                self._out.flush()
            except (OSError, ValueError):
                _LOG.info("Không gửi được thông điệp cho agent (agent đã thoát?)")


def _when_shown(window: Any, handler: Callable[[], None]) -> None:
    """Gọi ``handler`` khi cửa sổ đã hiện, kể cả khi sự kiện ``shown`` đã phát xong TRƯỚC lúc đăng ký.

    Cửa sổ tạo sau ``webview.start`` có thể hiện ngay trên luồng giao diện; nếu chỉ ``events.shown += handler`` thì
    có lúc handler không bao giờ chạy (cửa sổ cảnh báo không được căn giữa / không lấy focus). Gọi trùng thì vô hại.
    """
    window.events.shown += handler
    is_set = getattr(window.events.shown, "is_set", None)
    if callable(is_set) and is_set():
        threading.Thread(target=handler, name="chotto-shown", daemon=True).start()


class FrictionApi:
    """Cầu nối JavaScript của một màn hình đệm. Chỉ các phương thức không có dấu ``_`` được lộ ra JS."""

    def __init__(self, fid: int, payload: dict[str, Any], lock_s: float, wire: Wire,
                 on_done: Callable[[int], None]) -> None:
        """Tạo cầu nối cho màn hình đệm ``fid``.

        Args:
            fid: Mã màn hình đệm (do agent đặt).
            payload: ``{"view", "lock_s", "theme"}`` ban đầu.
            lock_s: Số giây khóa nút "vẫn mở".
            wire: Kênh gửi quyết định về agent.
            on_done: Gọi khi đã có quyết định (để host đóng cửa sổ).
        """
        self._fid = fid
        self._payload = payload
        self._opened = time.monotonic()
        self._unlock_at = self._opened + max(0.0, lock_s)
        self._wire = wire
        self._on_done = on_done
        self._done = False
        self._lock = threading.Lock()
        self._window: Any = None
        self._rev = 0                         # phiên bản dữ liệu hiển thị; tăng mỗi lần cập nhật (Tầng 3, Guardian)
        self._payload = {**payload, "rev": 0}

    def initial(self) -> dict[str, Any]:
        """Dữ liệu hiển thị hiện hành (JS gọi khi trang sẵn sàng)."""
        with self._lock:
            return self._payload

    def decide(self, proceed: bool, pin: str = "", rev: int = 0) -> dict[str, Any]:
        """Người dùng chọn; "vẫn mở" trước khi hết giờ khóa, bị Guardian Mode cấm, hoặc bấm trên bản hiển thị cũ
        (``rev`` khác bản hiện hành: Tầng 3/Guardian vừa đổi mà trang chưa kịp vẽ), đều bị từ chối."""
        with self._lock:
            if self._done:
                return {"ok": True}
            if proceed and rev != self._rev:
                return {"ok": False, "stale": True}
            if proceed and time.monotonic() < self._unlock_at - _UNLOCK_SLACK_S:
                return {"ok": False}
            view = self._payload.get("view", {})
        level = str(view.get("level", ""))
        used_pin = ""
        if proceed:
            cfg = load_config()
            policy = guardian.strictest(str(view.get("guardian", {}).get("policy", "allow")),
                                        guardian.open_policy(cfg, level))
            # Guardian vừa bật khi màn hình đã mở: gửi kèm phần giám hộ để trang hiện lời nhắn / hỏi PIN.
            info = guardian.screen_info(policy, cfg["guardian_contact"], str(view.get("lang") or cfg["ui_language"]))
            if policy == "deny":
                return {"ok": False, "guardian": info}
            if policy == "pin":
                if not pin:
                    return {"ok": False, "need_pin": True, "guardian": info}
                result = guardian.verify_pin(pin)               # ngoài khóa: scrypt tốn vài chục mili-giây
                if not result.ok:
                    return {"ok": False, "need_pin": True, "auth": asdict(result)}
                used_pin = str(pin)
        with self._lock:
            if self._done:
                return {"ok": True}
            if proceed and (rev != self._rev or str(self._payload.get("view", {}).get("level", "")) != level):
                return {"ok": False, "stale": True}             # dữ liệu vừa đổi trong lúc nhập PIN
            self._done = True
        self._finish(bool(proceed), used_pin, level)
        return {"ok": True}

    def copy_allowed(self) -> dict[str, Any]:
        """Được chép địa chỉ không (xét Guardian theo cấu hình hiện tại). Không được thì trả kèm bản hiển thị hiện hành
        (có phần giám hộ) để trang tự áp, phòng khi lần đẩy trước bị lỡ."""
        with self._lock:
            view = self._payload.get("view", {})
        policy = guardian.strictest(str((view.get("guardian") or {}).get("policy", "allow")),
                                    guardian.open_policy(load_config(), str(view.get("level", ""))))
        if policy == "allow":
            return {"ok": True}
        self.refresh_guardian()
        with self._lock:
            return {"ok": False, "payload": self._payload}

    def guardian_recover(self, recovery_key: str, new_pin: str) -> dict[str, Any]:
        """Quên mã PIN ngay trên màn hình cảnh báo."""
        return asdict(guardian.recover(str(recovery_key), str(new_pin)))

    def minimize(self) -> None:
        """Thu nhỏ cửa sổ."""
        if self._window is not None:
            self._window.minimize()

    def _finish(self, proceed: bool, pin: str = "", level: str = "") -> None:
        dwell_ms = int((time.monotonic() - self._opened) * 1000)
        message: dict[str, Any] = {"op": "decision", "id": self._fid, "proceed": proceed, "dwell_ms": dwell_ms}
        if level:
            message["level"] = level                            # mức người dùng thấy khi chọn: agent đối chiếu kết quả cuối
        if pin:
            message["pin"] = pin                                # chỉ đi qua đường ống nội bộ tới agent
        self._wire.send(message)
        self._on_done(self._fid)

    def _update(self, payload: dict[str, Any], lock_s: float) -> None:
        """Tầng 3 xong: thay dữ liệu và kéo dài thời gian khóa (tính từ lúc mở cửa sổ, chỉ tăng)."""
        with self._lock:
            if self._done:
                return
            guard = self._payload.get("view", {}).get("guardian")
            view = payload.get("view", {})
            if guard and not view.get("guardian"):          # Guardian đã áp lên màn hình này: bản Tầng 3 không được xóa
                view = {**view, "guardian": guard, "actions": {**view.get("actions", {}), "copyText": ""}}
            self._rev += 1
            payload = {**payload, "view": view, "theme": self._payload["theme"], "rev": self._rev}
            self._payload = payload
            self._unlock_at = max(self._unlock_at, self._opened + max(0.0, lock_s))
        self._push(payload)

    def _push(self, payload: dict[str, Any]) -> None:
        if self._window is not None:
            try:
                self._window.evaluate_js(f"window.CHOTTO && window.CHOTTO.update({json.dumps(payload)})")
            except Exception:  # noqa: BLE001 - trang chưa sẵn sàng: initial() sẽ trả dữ liệu mới
                _LOG.debug("Chưa cập nhật được màn hình đệm", exc_info=True)

    def refresh_guardian(self) -> None:
        """Guardian Mode vừa bật/chặt hơn khi màn hình đang mở: hiện lời nhắn giám hộ, bỏ nút chép địa chỉ (đường lách).

        Gộp vào bản hiển thị HIỆN HÀNH ngay trong khóa (không ghi đè bản Tầng 3 mới hơn)."""
        cfg = load_config()
        with self._lock:
            if self._done:
                return
            view = self._payload.get("view", {})
            level = str(view.get("level", ""))
            old = view.get("guardian") or {}
            policy = guardian.strictest(str(old.get("policy", "allow")), guardian.open_policy(cfg, level))
            if policy == "allow" or policy == old.get("policy"):
                return
            info = guardian.screen_info(policy, cfg["guardian_contact"], str(view.get("lang") or cfg["ui_language"]))
            self._rev += 1
            payload = {**self._payload, "rev": self._rev,
                       "view": {**view, "guardian": info, "actions": {**view.get("actions", {}), "copyText": ""}}}
            self._payload = payload
        self._push(payload)

    def _closed(self) -> None:
        """Cửa sổ bị đóng (nút X của hệ thống, Alt+F4...): luôn là "không mở"."""
        with self._lock:
            if self._done:
                return
            self._done = True
        self._finish(False)


def _settings_of(cfg: Mapping[str, Any]) -> dict[str, Any]:
    """Các khóa cài đặt mà cửa sổ ứng dụng được xem và sửa."""
    return {key: cfg[key] for key in SETTINGS_KEYS}


def _blacklist_text(stamp: float | None, now: datetime | None = None, lang: str = "en") -> str:
    """Câu mô tả lần cập nhật danh sách lừa đảo gần nhất."""
    if stamp is None:
        return _msg(lang, "never")
    when = datetime.fromtimestamp(stamp)
    today = (now or datetime.now()).date()
    if when.date() == today:
        return _msg(lang, "today", time=f"{when:%H:%M}")
    if (today - when.date()).days == 1:
        return _msg(lang, "yesterday", time=f"{when:%H:%M}")
    return _msg(lang, "date", date=f"{when:%d/%m/%Y}")


def _push_message(outcome: community.PushOutcome, lang: str) -> str:
    """Câu kết quả đẩy lên cây: số tên miền đã đẩy, số bị từ chối kèm lý do, hoặc lỗi (khi đó không xóa gì)."""
    limits = {"min": community.PUSH_MIN_SCORE, "max": community.PUSH_MAX_DOMAINS}
    parts: list[str] = []
    if outcome.error is not None:
        parts.append(_msg(lang, "push_failed", reason=_msg(lang, f"push_err_{outcome.error}")))
    elif outcome.accepted:
        key = "push_done_kept" if outcome.delete_failed else "push_done"
        parts.append(_msg(lang, key, count=len(outcome.accepted)))
    if outcome.rejected:
        reasons: dict[str, list[str]] = {}
        for host, why in outcome.rejected:
            key = f"push_why_{why}" if f"push_why_{why}" in _MESSAGES["en"] else "push_why_server"
            reasons.setdefault(_msg(lang, key, **limits), []).append(host)
        text = "; ".join(f"{', '.join(hosts)} ({why})" for why, hosts in reasons.items())
        parts.append(_msg(lang, "push_rejected", count=len(outcome.rejected), reasons=text))
    return " ".join(parts)


def _pushable_hosts(recent: list[dict[str, Any]]) -> list[str]:
    """Tên miền trong ``recent`` đẩy được lên cây, xét dòng điểm CAO NHẤT của tên miền (cùng quy tắc ``build_reports``)."""
    try:
        rows = logdb.best_rows([str(r.get("host") or "") for r in recent])
    except sqlite3.Error:
        return []
    return sorted(str(r["host"]) for r in rows if community.eligible(r["score"], r["level"]))


class AppApi:
    """Cầu nối JavaScript của cửa sổ ứng dụng (Tổng quan, Kiểm tra link, Nhật ký, Cài đặt)."""

    def __init__(self, host: Host) -> None:
        """Gắn với ``host`` (để lấy cửa sổ khi mở hộp thoại lưu file)."""
        self._host = host
        self._engine: Engine | None = None
        self._engine_stamp: tuple[tuple[int, int] | None, bool] | None = None
        self._engine_lock = threading.Lock()
        self._push_pending: tuple[str, list[str], float] | None = None    # (mã một lần, tên miền, lúc hỏi xác nhận)
        self._push_lock = threading.Lock()          # kiểm + lấy mã một lần là MỘT bước: hai lời gọi cùng lúc không gửi hai lần

    def state(self) -> dict[str, Any]:
        """Toàn bộ dữ liệu cho cửa sổ."""
        cfg = load_config()
        recent = logdb.recent(30) if cfg["log_decisions"] else []
        return {
            "version": __version__,
            "settings": _settings_of(cfg),
            "summary": logdb.summary(7),
            "recent": recent,
            "push_min_score": community.PUSH_MIN_SCORE,          # tab Nhật ký: chỉ dòng điểm lớn hơn số này được đẩy lên cây
            "push_hosts": _pushable_hosts(recent),               # tên miền đẩy được (xét dòng điểm cao nhất, như lúc gửi)
            "default_handler": platforms.is_default_handler(),
            "browsers": platforms.list_browsers(),               # mục "Trình duyệt mở link" trong Cài đặt
            "blacklist_text": _blacklist_text(last_update_success(), lang=cfg["ui_language"]),
            "mascot_supported": _mascot_supported(),
            "ml_available": url_model.installed(),                # Tầng 2.5: bản cài có kèm model + numpy không
            "license": license.state_for_ui(),                    # gói Free/Pro; Free = Tầng 2.5 tắt và khóa nút
            "uninstall_opens_browser": sys.platform == "win32",   # Windows: gỡ mở trang Chrome trong Cài đặt
            "background_toggle": sys.platform == "win32",         # nút "Chạy ngầm": macOS luôn thường trú (app là agent)
            "mascot_ai": _mascot_ai_state(),
            # File hỏng khi đang tắt: coi như chưa có PIN để đặt lại được (đang bật thì vẫn khóa).
            "guardian": {"has_pin": guardian.has_pin() and not (guardian.is_corrupt() and not cfg["guardian_enabled"]),
                         "locked_for": guardian.lockout_remaining()},
        }

    # ---- Guardian Mode ----
    def guardian_setup(self, pin: str) -> dict[str, Any]:
        """Đặt PIN lần đầu, trả mã khôi phục (hiện một lần). Chưa bật Guardian Mode."""
        lang = load_config()["ui_language"]
        if load_config()["guardian_enabled"]:        # file PIN mất khi đang bật: không cho đặt PIN mới để vượt khóa
            return {"ok": False, "error": _msg(lang, "unknown")}
        try:
            # Ghi "đang tắt" ra đĩa TRƯỚC khi có PIN: thiếu config.json mà có PIN thì load_config coi như đang bật.
            update_config(lambda _cfg: None)
            return {"ok": True, "recovery_key": guardian.setup(str(pin), replace_corrupt=True)}
        except OSError as exc:
            _LOG.warning("Không ghi được cấu hình trước khi đặt PIN: %s", exc)
            return {"ok": False, "error": _msg(lang, "failed", error=exc)}
        except guardian.GuardianError as exc:
            _LOG.warning("Không đặt được PIN giám hộ: %s", exc)
            return {"ok": False, "error": _msg(lang, "failed", error=exc)}

    def guardian_confirm(self, pin: str) -> dict[str, Any]:
        """Người dùng đã tick "đã lưu mã khôi phục"."""
        return asdict(guardian.confirm(str(pin)))

    def guardian_change_pin(self, current: str, new_pin: str) -> dict[str, Any]:
        return asdict(guardian.change_pin(str(current), str(new_pin)))

    def guardian_recover(self, recovery_key: str, new_pin: str) -> dict[str, Any]:
        """Quên mã PIN: đặt PIN mới bằng mã khôi phục, nhận mã khôi phục mới."""
        return asdict(guardian.recover(str(recovery_key), str(new_pin)))

    @staticmethod
    def _pin_gate(pin: str) -> dict[str, Any] | None:
        """``None`` nếu PIN đúng; ngược lại là câu trả lời yêu cầu giao diện hỏi PIN."""
        if not pin:
            return {"ok": False, "need_pin": True}
        result = guardian.verify_pin(str(pin))
        return None if result.ok else {"ok": False, "need_pin": True, "auth": asdict(result)}

    # ---- hỏi đáp của nhân vật: API riêng + AI Local ----
    def byok_save_key(self, key: str) -> dict[str, Any]:
        """Mã hóa (DPAPI) và lưu khóa API riêng; rỗng = xóa. Không bao giờ trả khóa về JavaScript."""
        from .mascot import ai

        lang = load_config()["ui_language"]
        text = str(key or "").strip()
        if len(text) > 400 or any(c.isspace() or not c.isprintable() for c in text):
            return {"ok": False, "has_api_key": ai.has_api_key(), "api_key_hint": ai.api_key_hint(), "error": _msg(lang, "bad_key")}
        try:
            ai.save_api_key(text)
        except OSError as exc:
            _LOG.warning("Không lưu được khóa API: %s", exc)
            return {"ok": False, "has_api_key": ai.has_api_key(), "api_key_hint": ai.api_key_hint(),
                    "error": _msg(lang, "failed", error=exc)}
        return {"ok": True, "has_api_key": ai.has_api_key(), "api_key_hint": ai.api_key_hint()}

    def local_ai_status(self) -> dict[str, Any]:
        """Danh mục model, đã tải chưa, tiến trình tải (giao diện hỏi lại liên tục trong lúc tải)."""
        from .mascot import local_ai

        return local_ai.status()

    def local_ai_download(self, model_id: str) -> dict[str, Any]:
        """Tải engine (nếu thiếu) rồi model ``model_id`` trên luồng nền."""
        from .mascot import local_ai

        return {"ok": local_ai.DOWNLOADS.start(str(model_id)), **local_ai.status()}

    def local_ai_cancel(self) -> dict[str, Any]:
        from .mascot import local_ai

        local_ai.DOWNLOADS.cancel()
        return local_ai.status()

    def local_ai_delete(self, model_id: str) -> dict[str, Any]:
        """Xóa file model (tắt server đang dùng nó trước)."""
        from .mascot import local_ai

        try:
            ok = local_ai.delete_model(str(model_id))
        except OSError:
            _LOG.exception("Không xóa được model AI Local")
            ok = False
        return {"ok": ok, **local_ai.status()}

    def save(self, values: dict[str, Any], pin: str = "") -> dict[str, Any]:
        """Lưu ngay các khóa cài đặt được phép (giá trị sai được ``validate_config`` đưa về hợp lệ)."""
        from .service.app import save_settings

        lang = load_config()["ui_language"]
        clean = {key: values[key] for key in SETTINGS_KEYS if isinstance(values, dict) and key in values}
        if clean.get("ml_enabled") is True and license.ml_locked():
            return {"ok": False, "error": _msg(lang, "pro_only")}       # gói Free: nút Tầng 2.5 bị khóa, không bật được
        if clean.get("mascot_custom") is True and license.custom_mascot_locked():
            return {"ok": False, "error": _msg(lang, "pro_mascot")}     # gói Free: nhân vật tự tạo cũng khóa
        current = load_config()
        wanted = validate_config({**current, **clean})       # so sau khi kiểm tra: giá trị rác không được lọt chốt
        if wanted["guardian_enabled"] and not current["guardian_enabled"] and (not guardian.has_pin() or guardian.is_corrupt()):
            return {"ok": False, "need_setup": True}
        pin_ok = False
        if guardian.needs_pin(current, wanted):
            refusal = self._pin_gate(pin)
            if refusal is not None:
                return refusal
            pin_ok = True
        try:
            if not save_settings(clean, pin_verified=pin_ok):      # Guardian vừa bật ở nơi khác: hỏi PIN
                return {"ok": False, "need_pin": True}
        except OSError as exc:
            _LOG.exception("Không lưu được cấu hình")
            return {"ok": False, "error": _msg(lang, "save_failed", error=exc)}
        if wanted["agent_enabled"] != current["agent_enabled"]:
            self._apply_background(wanted["agent_enabled"])
        self._host.config_changed()
        return {"ok": True, "settings": _settings_of(load_config())}

    @staticmethod
    def _apply_background(enabled: bool) -> None:
        """Bật: đăng ký tự khởi động + chạy agent ngay. Tắt: gỡ tự khởi động (agent đang chạy tự thoát khi
        cửa sổ cài đặt đóng, xem ``run_resident``). Lỗi chỉ ghi log: cấu hình đã lưu."""
        try:
            if not enabled:
                platforms.disable_autostart()
                return
            try:
                platforms.enable_autostart()
            except Exception:  # noqa: BLE001 - lỗi ghi tự khởi động không được chặn việc chạy agent ngay bây giờ
                _LOG.exception("Không bật được tự khởi động")
            if not platforms.spawn_agent():
                _LOG.warning("Không khởi động được agent sau khi bật chạy ngầm")
        except Exception:  # noqa: BLE001 - không để lỗi hệ điều hành làm hỏng việc lưu cài đặt
            _LOG.exception("Không áp dụng được cài đặt chạy ngầm (enabled=%s)", enabled)

    def mascot_place(self, on: bool) -> None:
        """Bật/tắt chế độ "chọn vị trí" bằng file cờ (cửa sổ này có thể không cùng tiến trình với agent)."""
        from . import mascot

        mascot.set_place_flag(bool(on))

    def mascot(self) -> dict[str, Any]:
        """Sprite, mask (data URL) và tham số tô màu cho phần xem trước nhân vật (JavaScript tô màu tại chỗ)."""
        import base64

        from . import mascot

        try:
            poses = []
            for n in range(4):
                pair = {}
                for key, name in (("img", "pose"), ("mask", "mask")):
                    raw = resource_path("mascot", "assets", f"{name}_{n}.png").read_bytes()
                    pair[key] = "data:image/png;base64," + base64.b64encode(raw).decode("ascii")
                poses.append(pair)
            palette = mascot.load_palette()
        except (OSError, ValueError, KeyError):
            _LOG.exception("Không đọc được asset nhân vật")
            return {"ok": False, "supported": False}
        from .mascot import custom

        return {"ok": True, "supported": mascot.supported(), "poses": poses, "custom": custom.preview_urls(),
                "palette": {"default": list(palette.default), "pivot": list(palette.pivot),
                            "params": [list(p) for p in palette.params],
                            "swatches": [list(s) for s in palette.swatches]}}

    def mascot_custom_pick(self, pose: int) -> dict[str, Any]:
        """Chọn ảnh (đã tách nền) cho một tư thế của nhân vật tự tạo. Lỗi trả mã ``error`` để giao diện dịch."""
        from .mascot import custom

        if not isinstance(pose, int) or not 0 <= pose < 4:
            return {"ok": False, "error": "failed"}
        if license.custom_mascot_locked():
            return {"ok": False, "error": "pro_only"}
        path = self._host.ask_open_path(("Images (*.png;*.webp)",))
        if not path:
            return {"ok": False, "cancel": True}
        error = custom.import_pose(pose, path)
        if error is not None:
            return {"ok": False, "error": error}
        self._host.config_changed()
        return {"ok": True, "custom": custom.preview_urls()}

    def mascot_custom_clear(self) -> dict[str, Any]:
        """Xóa bộ ảnh tự tạo (nhân vật quay về Chotto)."""
        from .mascot import custom

        custom.clear()
        self._host.config_changed()
        return {"ok": True, "custom": custom.preview_urls()}

    # ---- Đẩy lên Cây Canh Gác ----
    def push_prepare(self, hosts: list[str]) -> dict[str, Any]:
        """Bước 1: kiểm các dòng đã chọn, trả chữ hộp xác nhận + mã một lần. CHƯA gửi gì."""
        lang = load_config()["ui_language"]
        chosen = [str(h) for h in hosts][:200] if isinstance(hosts, list) else []
        try:
            reports, _origin, _skipped = community.build_reports(chosen)
        except sqlite3.Error:
            _LOG.exception("Không đọc được nhật ký để đẩy lên cây")
            return {"ok": False, "message": _msg(lang, "push_failed", reason=_msg(lang, "push_err_log"))}
        if not reports:
            return {"ok": False, "message": _msg(lang, "push_none", min=community.PUSH_MIN_SCORE)}
        token = secrets.token_urlsafe(16)
        self._push_pending = (token, chosen, time.monotonic())
        return {"ok": True, "token": token, "count": len(reports),
                "title": _msg(lang, "push_title", count=len(reports)), "body": _msg(lang, "push_body"),
                "yes": _msg(lang, "push_yes"), "no": _msg(lang, "push_no")}

    def push_cancel(self) -> None:
        """Người dùng bấm Hủy: bỏ mã một lần (không gửi, không xóa gì)."""
        self._push_pending = None

    def push_reset_device(self) -> None:
        """Đặt lại mã máy ẩn danh dùng khi đẩy lên cây."""
        community.reset_device_id()

    def push(self, token: str, pin: str = "") -> dict[str, Any]:
        """Bước 2 (sau khi người dùng bấm "Đẩy lên"): gửi, rồi xóa nhật ký của đúng những tên miền máy chủ nhận.

        Chỉ chạy với mã một lần ``push_prepare`` vừa cấp (trong 10 phút): không qua hộp xác nhận thì không gửi.
        Bảo vệ Gia đình bật thì cần PIN như "Xóa nhật ký" (đẩy lên cây cũng xóa dòng nhật ký).
        """
        lang = load_config()["ui_language"]
        with self._push_lock:
            pending = self._push_pending
            if pending is None or not secrets.compare_digest(str(token), pending[0]) or time.monotonic() - pending[2] > 600:
                return {"ok": False, "message": _msg(lang, "unknown")}
            if load_config()["guardian_enabled"] or pin:
                refusal = self._pin_gate(pin)
                if refusal is not None:
                    return refusal                  # PIN sai/thiếu: giữ mã để nhập lại PIN
            self._push_pending = None
        outcome = community.push(pending[1])
        return {"ok": outcome.error is None and bool(outcome.accepted), "accepted": len(outcome.accepted),
                "message": _push_message(outcome, lang)}

    def check(self, url: str) -> dict[str, Any]:
        """Kiểm tra một link người dùng dán vào (không mở trang)."""
        from .engine import Engine

        lang = load_config()["ui_language"]
        text = str(url).strip()[:_MAX_CHECK_URL]
        if not text:
            return {"ok": False, "error": _msg(lang, "empty")}
        if get_scheme(text) not in SUPPORTED_SCHEMES:
            text = "https://" + text.split("://", 1)[-1]
        try:
            with self._engine_lock:
                stamp = (config_stamp(), license.is_pro())
                if self._engine is None or stamp != self._engine_stamp:      # đổi cài đặt (vd. Tầng 3) hay đổi gói thì dựng lại
                    self._engine = Engine(license.gate(load_config()))
                    self._engine_stamp = stamp
                try:
                    result = self._engine.inspect(text)
                finally:
                    self._engine.release()
                rules = self._engine.rules
        except Exception:  # noqa: BLE001 - trả lỗi về giao diện thay vì làm treo lời gọi JS
            _LOG.exception("Kiểm tra link thủ công lỗi")
            return {"ok": False, "error": _msg(lang, "check_failed")}
        if result.tier_reached == 0:
            return {"ok": False, "error": _msg(lang, "not_link")}
        if result.level == "SAFE":
            return {"ok": True, "level": "SAFE", "score": result.score, "domain": result.display_domain or result.host}
        return {"ok": True, "level": result.level, "score": result.score,
                "view": friction_view(result, False, rules, lang)}

    def action(self, name: str, pin: str = "") -> dict[str, Any]:
        """Chạy tác vụ: ``install`` | ``uninstall`` | ``update`` | ``export`` | ``clear_log`` (câu trả lời theo ``ui_language``)."""
        from .service import app as service

        lang = load_config()["ui_language"]
        pin_ok = False
        if name in ("uninstall", "clear_log") and (load_config()["guardian_enabled"] or pin):
            refusal = self._pin_gate(pin)
            if refusal is not None:
                return refusal
            pin_ok = True                 # tác vụ tự kiểm lại Guardian lúc thực hiện (trong khóa cấu hình)
        try:
            if name == "install":
                message = service.install_action(lang)
                self._host.quit_agent_on_close = False
                return {"ok": True, "message": message}
            if name == "uninstall":
                self._host.uninstall_idle.clear()      # đóng cửa sổ giữa chừng: đợi gỡ xong mới báo agent
                try:
                    message = service.uninstall_action(lang, stop_agent=False, pin_verified=pin_ok)   # tắt agent ngay = đóng luôn cửa sổ này
                    self._host.quit_agent_on_close = True
                finally:
                    self._host.uninstall_idle.set()
                return {"ok": True, "message": message}
            if name == "update":
                return {"ok": True, "message": service.update_action(lang)}
            if name == "clear_log":
                return {"ok": True, "message": service.clear_log_action(lang, pin_verified=pin_ok)}
            if name == "export":
                path = self._host.ask_save_path("chotto_log.csv")
                return {"ok": True, "message": service.export_action(path, lang) if path else ""}
        except guardian.PinRequired:                  # Guardian vừa bật ở nơi khác: hỏi PIN
            return {"ok": False, "need_pin": True}
        except Exception as exc:  # noqa: BLE001 - lỗi của tác vụ phải về được giao diện
            _LOG.exception("Tác vụ '%s' lỗi", name)
            return {"ok": False, "message": _msg(lang, "failed", error=exc)}
        return {"ok": False, "message": _msg(lang, "unknown")}

    def open_site(self, page: str) -> bool:
        """Mở một trang của Chotto (``home`` | ``community``) bằng trình duyệt thật; tên khác thì bỏ qua."""
        url = _SITE_PAGES.get(str(page))
        return url is not None and platforms.open_in_real_browser(url, load_config())

    def window(self, op: str) -> None:
        """Điều khiển cửa sổ từ thanh tiêu đề tự vẽ."""
        self._host.app_window_op(op)

    def resize_begin(self, edge: str) -> None:
        """Bắt đầu kéo giãn cửa sổ từ mép/góc ``edge`` (tổ hợp các chữ n, s, e, w)."""
        self._host.app_resize_begin(str(edge))

    def resize_move(self, dx: float, dy: float) -> None:
        """Kéo giãn tiếp: ``dx``, ``dy`` là độ dời con trỏ (điểm ảnh vật lý) từ lúc bắt đầu."""
        self._host.app_resize_move(float(dx), float(dy))


class Host:
    """Vòng đời các cửa sổ pywebview trong tiến trình giao diện."""

    def __init__(self, wire: Wire, webview: Any, read_line: Callable[[], str]) -> None:
        """Tạo host.

        Args:
            wire: Kênh gửi về agent.
            webview: Mô-đun ``webview`` (tiêm vào để kiểm thử).
            read_line: Đọc một dòng từ agent (rỗng = agent đã đóng kết nối).
        """
        self._wire = wire
        self._webview = webview
        self._read_line = read_line
        self.quit_agent_on_close = False     # vừa gỡ đăng ký trong cửa sổ ứng dụng: đóng cửa sổ thì agent tắt
        self.uninstall_idle = threading.Event()   # xóa trong lúc tác vụ gỡ đăng ký đang chạy
        self.uninstall_idle.set()
        self._frictions: dict[int, tuple[Any, FrictionApi]] = {}
        self._app_window: Any = None
        self._app_maximized = False
        self._faded_out = False           # cửa sổ đang mờ hẳn vì thu nhỏ xuống thanh tác vụ
        self._normal_rect: tuple[int, int, int, int] | None = None
        self._anim_busy = False
        self._resize: tuple[int, set[str], tuple[int, int, int, int], float] | None = None
        self._keeper: Any = None
        self._lock = threading.Lock()
        self._watching = False               # luồng theo dõi config.json đang chạy (chỉ khi có màn cảnh báo mở)

    def _watch_config(self) -> None:
        """Có màn cảnh báo mở thì xem ``config.json`` mỗi giây: cửa sổ cài đặt ở tiến trình khác bật Guardian Mode thì
        màn cảnh báo cũng áp ngay (ẩn nút chép địa chỉ, hỏi PIN)."""
        stamp = config_stamp()
        while True:
            time.sleep(_CONFIG_POLL_S)
            with self._lock:
                apis = [api for _window, api in self._frictions.values()]
                if not apis:
                    self._watching = False
                    return
            now = config_stamp()
            if now != stamp:
                stamp = now
                for api in apis:
                    api.refresh_guardian()

    # ---- màn hình đệm ----
    def _friction_height(self) -> int:
        try:
            screen_h = int(self._webview.screens[0].height)
        except Exception:  # noqa: BLE001 - không đọc được màn hình: dùng cỡ an toàn
            screen_h = 900
        return max(560, min(740, screen_h - 80))

    def _centered(self, width: int, height: int) -> dict[str, int]:
        """``x``/``y`` để cửa sổ ``width`` x ``height`` nằm giữa màn hình chính (không chỉ vị trí thì Windows xếp vào góc)."""
        try:
            screen = self._webview.screens[0]
            return {"x": max(0, (int(screen.width) - width) // 2), "y": max(0, (int(screen.height) - height) // 2)}
        except Exception:  # noqa: BLE001 - không đọc được màn hình: để hệ điều hành tự đặt
            return {}

    def open_friction(self, fid: int, payload: dict[str, Any]) -> None:
        """Mở màn hình đệm ``fid``."""
        theme = load_config()["ui_theme"]
        payload = {**payload, "theme": theme}
        api = FrictionApi(fid, payload, float(payload.get("lock_s", 0)), self._wire, self._close_friction)
        height = self._friction_height()
        window = self._webview.create_window(
            _msg(str(payload.get("view", {}).get("lang", "en")), "friction_title"),
            url=str(web_root() / "friction.html"), js_api=api,
            width=620, height=height, min_size=(460, 520), frameless=True, easy_drag=False,
            on_top=True, background_color=BG if theme == "dark" else _LIGHT_BG,
            text_select=True, **self._centered(620, height))
        api._window = window  # noqa: SLF001 - cùng mô-đun
        osw.reload_on_show(window, str(web_root() / "friction.html"))
        with self._lock:
            self._frictions[fid] = (window, api)
            start_watch, self._watching = not self._watching, True
        if start_watch:
            threading.Thread(target=self._watch_config, name="chotto-config-watch", daemon=True).start()
        window.events.closed += lambda: self._on_friction_closed(fid)
        _when_shown(window, lambda: osw.center_on_screen(window, 620, 740))
        _when_shown(window, lambda: osw.activate(window))
        if osw.REFOCUS_ON_LOAD:
            window.events.loaded += lambda: osw.activate(window)             # trang tải xong: lấy focus lần nữa để Esc dùng được ngay

    def _on_friction_closed(self, fid: int) -> None:
        with self._lock:
            entry = self._frictions.pop(fid, None)
        if entry is not None:
            entry[1]._closed()  # noqa: SLF001

    def _close_friction(self, fid: int) -> None:
        with self._lock:
            entry = self._frictions.pop(fid, None)
        if entry is not None:
            try:
                entry[0].destroy()
            except Exception:  # noqa: BLE001 - cửa sổ đã đóng
                _LOG.debug("Cửa sổ đệm đã đóng", exc_info=True)

    def update_friction(self, fid: int, payload: dict[str, Any]) -> None:
        """Cập nhật màn hình đệm đang mở."""
        with self._lock:
            entry = self._frictions.get(fid)
        if entry is not None:
            entry[1]._update(payload, float(payload.get("lock_s", 0)))  # noqa: SLF001

    # ---- cửa sổ ứng dụng ----
    def open_settings(self) -> None:
        """Mở (hoặc đưa lên trước) cửa sổ ứng dụng."""
        if self._app_window is not None:
            try:
                self._app_window.restore()
                self._app_window.show()
                osw.activate(self._app_window)
                self._reveal_if_faded()
                return
            except Exception:  # noqa: BLE001 - cửa sổ cũ hỏng: tạo cửa sổ mới
                self._app_window = None
        theme = load_config()["ui_theme"]
        window = self._webview.create_window(
            "Chotto", url=str(web_root() / "app.html"), js_api=AppApi(self), width=_APP_W, height=_APP_H,
            min_size=(_APP_MIN_W, _APP_MIN_H), frameless=True, easy_drag=False,
            background_color=_APP_BG_DARK if theme == "dark" else _APP_BG, text_select=True,
            hidden=osw.HIDE_UNTIL_LOADED, **self._centered(_APP_W, _APP_H))   # Windows: ẩn hẳn tới khi trang tải xong (không nháy)
        self._app_window = window
        osw.show_in_dock(True, None if getattr(sys, "frozen", False) else str(web_root().parent.parent / "assets" / "logo.png"))
        osw.reload_on_show(window, str(web_root() / "app.html"))
        window.events.closed += self._on_settings_closed
        _when_shown(window, lambda: osw.center_on_screen(window, _APP_W, _APP_H))
        _when_shown(window, lambda: osw.activate(window))
        window.events.shown += lambda: osw.enable_snap(window)
        window.events.shown += lambda: osw.set_icon(window, str(web_root().parent.parent / "platforms" / "PC" / "windows" / "chotto.ico"))
        opened = threading.Event()

        def reveal() -> None:
            if not opened.is_set():
                opened.set()
                osw.fade(window, 0, 0, 0)                                   # trong suốt hoàn toàn TRƯỚC khi hiện, để không nháy
                try:
                    window.show()
                except Exception:  # noqa: BLE001 - cửa sổ đã đóng
                    return
                osw.activate(window)
                osw.fade(window, 0, 255, 220)

        window.events.loaded += lambda: threading.Timer(0.12, reveal).start()
        threading.Timer(2.5, reveal).start()                             # phòng khi sự kiện loaded không đến
        self._app_maximized = False
        self._faded_out = False
        self._normal_rect = None
        window.events.maximized += lambda: setattr(self, "_app_maximized", True)
        # Khôi phục sau khi thu nhỏ xuống thanh tác vụ không có nghĩa là hết phóng to kiểu tự vẽ (còn _normal_rect).
        window.events.restored += self._on_app_restored

    def _on_app_restored(self) -> None:
        """Cửa sổ được khôi phục (từ thanh tác vụ hoặc từ phóng to của hệ điều hành)."""
        self._app_maximized = self._normal_rect is not None
        self._reveal_if_faded()

    def _reveal_if_faded(self) -> None:
        """Hiện dần lại cửa sổ đã mờ hẳn khi thu nhỏ (gọi ở mọi đường mở lại để không bao giờ kẹt trong suốt)."""
        window = self._app_window
        if window is None or not self._faded_out:
            return
        self._faded_out = False
        threading.Thread(target=osw.fade, args=(window, 0, 255, 200), name="chotto-reveal", daemon=True).start()

    def config_changed(self) -> None:
        """Báo agent đọc lại cấu hình ngay (không chờ lần kiểm tra định kỳ); màn cảnh báo đang mở áp Guardian mới."""
        self._wire.send({"op": "config_changed"})
        with self._lock:
            apis = [api for _window, api in self._frictions.values()]
        for api in apis:
            api.refresh_guardian()

    def _on_settings_closed(self) -> None:
        self._app_window = None
        osw.show_in_dock(False)
        from . import mascot

        mascot.set_place_flag(False)                 # đóng cửa sổ ứng dụng = hết chế độ chọn vị trí
        if self.quit_agent_on_close or not self.uninstall_idle.is_set():
            # Có thể phải chờ gỡ xong / người dùng trả lời hộp thoại macOS: không giữ luồng sự kiện của pywebview.
            threading.Thread(target=lambda: self._wire.send({"op": "settings_closed", "quit": self._quit_after_uninstall()}),
                             name="chotto-settings-closed", daemon=True).start()
        else:
            self._wire.send({"op": "settings_closed", "quit": False})

    def _quit_after_uninstall(self) -> bool:
        """Agent có nên tắt khi cửa sổ ứng dụng đóng: chỉ khi đã gỡ đăng ký VÀ CHOTTO thật sự hết là trình mở link.

        macOS hỏi người dùng có đổi trình duyệt không (trả lời có thể đến sau khi cửa sổ đóng): ``finish_uninstall`` chờ,
        họ từ chối thì giữ agent và bật lại tự khởi động, không thì link từ Zalo mất bảo vệ.
        """
        self.uninstall_idle.wait(60)
        if not self.quit_agent_on_close:
            return False
        from .service.app import finish_uninstall

        quit_now = finish_uninstall()
        if not quit_now:
            self.quit_agent_on_close = False
        return quit_now

    def app_window_op(self, op: str) -> None:
        """Thu nhỏ / phóng to / đóng cửa sổ ứng dụng."""
        window = self._app_window
        if window is None:
            return
        if op == "minimize":
            self._faded_out = True
            osw.fade(window, 255, 0, 140)          # mờ dần rồi mới thu xuống thanh tác vụ; mở lại sẽ hiện dần
            window.minimize()
        elif op == "toggle_maximize":
            if not self._animate_maximize(window):       # không làm được hiệu ứng thì dùng phóng to/thu nhỏ của hệ điều hành
                if self._app_maximized:       # ``window.maximized`` của pywebview chỉ là tham số khởi tạo, không theo dõi trạng thái
                    window.restore()
                else:
                    window.maximize()
        elif op == "close":
            osw.fade(window, 255, 0, 150)
            window.destroy()

    def _animate_maximize(self, window: Any) -> bool:
        """Phóng to / thu nhỏ có hiệu ứng chuyển dần (Windows). ``False`` nếu không làm được (người gọi dùng cách thường).

        Cửa sổ không viền không có hiệu ứng của hệ điều hành, nên ta tự dời/giãn cửa sổ giữa kích thước thường và
        vùng làm việc của màn hình (không che thanh tác vụ). Không dùng WindowState, nên bấm lần nữa là về đúng kích thước cũ.
        """
        if not osw.CUSTOM_FRAME or self._anim_busy:
            return self._anim_busy
        try:
            hwnd = win32_window.native_hwnd(window)
            current = win32_window.window_rect(hwnd)
            if self._app_maximized and self._normal_rect is None:
                return False                              # đã phóng to bằng hệ điều hành (vd. Win+Up): để nó tự khôi phục
            if self._app_maximized:
                target = self._normal_rect
            else:
                target = win32_window.monitor_work_rect(hwnd)
                if target is not None:
                    self._normal_rect = current
            if target is None:
                return False
        except Exception:  # noqa: BLE001 - hiệu ứng chỉ là phần thêm
            _LOG.debug("Không dựng được hiệu ứng phóng to", exc_info=True)
            return False
        going_up = not self._app_maximized
        self._app_maximized = going_up
        if not going_up:
            self._normal_rect = None
        self._anim_busy = True

        def run() -> None:
            try:
                steps, duration = 14, 0.16
                for i in range(1, steps + 1):
                    k = 1 - (1 - i / steps) ** 3                      # ease-out cubic
                    l, t, r, b = (round(a + (z - a) * k) for a, z in zip(current, target))
                    win32_window.set_window_rect(hwnd, (l, t, r, b))
                    time.sleep(duration / steps)
            except Exception:  # noqa: BLE001
                _LOG.debug("Hiệu ứng phóng to bị gián đoạn", exc_info=True)
            finally:
                self._anim_busy = False

        threading.Thread(target=run, name="chotto-anim", daemon=True).start()
        return True

    def app_resize_begin(self, edge: str) -> None:
        """Cửa sổ không viền của WinForms không có mép để kéo, nên giao diện tự vẽ mép và gọi vào đây."""
        self._resize = None
        window = self._app_window
        if window is None or self._app_maximized or not osw.CUSTOM_FRAME:
            return
        try:
            hwnd = win32_window.native_hwnd(window)
            self._resize = (hwnd, set(edge) & set("nsew"), win32_window.window_rect(hwnd),
                            win32_window.window_dpi_scale(hwnd))
        except Exception:  # noqa: BLE001 - chỉ là tiện ích kéo giãn
            _LOG.debug("Không bắt đầu được kéo giãn", exc_info=True)

    def app_resize_move(self, dx: float, dy: float) -> None:
        """Áp kích thước mới trong lúc kéo giãn (không nhỏ hơn kích thước tối thiểu)."""
        state = self._resize
        if state is None:
            return
        hwnd, edges, (left, top, right, bottom), scale = state
        min_w, min_h = round(_APP_MIN_W * scale), round(_APP_MIN_H * scale)
        if "e" in edges:
            right = max(right + round(dx), left + min_w)
        if "w" in edges:
            left = min(left + round(dx), right - min_w)
        if "s" in edges:
            bottom = max(bottom + round(dy), top + min_h)
        if "n" in edges:
            top = min(top + round(dy), bottom - min_h)
        try:
            win32_window.set_window_rect(hwnd, (left, top, right, bottom))
        except Exception:  # noqa: BLE001
            _LOG.debug("Không kéo giãn được", exc_info=True)

    def ask_save_path(self, filename: str) -> str:
        """Hộp thoại lưu file của hệ thống; rỗng nếu người dùng hủy."""
        window = self._app_window
        if window is None:
            return ""
        dialog = getattr(getattr(self._webview, "FileDialog", None), "SAVE", None) or self._webview.SAVE_DIALOG
        chosen = window.create_file_dialog(dialog, save_filename=filename, file_types=("CSV (*.csv)",))
        if isinstance(chosen, (list, tuple)):
            chosen = chosen[0] if chosen else ""
        return str(chosen or "")

    def ask_open_path(self, file_types: tuple[str, ...]) -> str:
        """Hộp thoại mở file của hệ thống; rỗng nếu người dùng hủy."""
        window = self._app_window
        if window is None:
            return ""
        dialog = getattr(getattr(self._webview, "FileDialog", None), "OPEN", None) or self._webview.OPEN_DIALOG
        chosen = window.create_file_dialog(dialog, allow_multiple=False, file_types=file_types)
        if isinstance(chosen, (list, tuple)):
            chosen = chosen[0] if chosen else ""
        return str(chosen or "")

    # ---- vòng đời ----
    def quit(self) -> None:
        """Đóng mọi cửa sổ (đóng cửa sổ đệm = "không mở") rồi thoát vòng lặp pywebview."""
        with self._lock:
            frictions = list(self._frictions.items())
            self._frictions.clear()
        for _, (window, api) in frictions:
            api._closed()  # noqa: SLF001
            try:
                window.destroy()
            except Exception:  # noqa: BLE001
                _LOG.debug("Cửa sổ đệm đã đóng", exc_info=True)
        for window in (self._app_window, self._keeper):
            if window is not None:
                try:
                    window.destroy()
                except Exception:  # noqa: BLE001
                    _LOG.debug("Cửa sổ đã đóng", exc_info=True)

    def dispatch(self, message: dict[str, Any]) -> bool:
        """Xử lý một thông điệp từ agent; ``False`` khi phải thoát."""
        op = message.get("op")
        if op == "friction":
            fid = int(message["id"])
            try:
                self.open_friction(fid, dict(message["payload"]))
            except Exception:
                # Không trả lời thì agent chờ mãi (hàng đợi link kẹt): báo lỗi để agent lùi về Tk.
                self._wire.send({"op": "friction_failed", "id": fid})
                raise
        elif op == "update":
            self.update_friction(int(message["id"]), dict(message["payload"]))
        elif op == "settings":
            self.open_settings()
        elif op == "quit":
            return False
        else:
            _LOG.warning("Thông điệp không hiểu: %s", op)
        return True

    def serve(self) -> None:
        """Thân luồng phục vụ (pywebview gọi sau khi khởi động GUI): đọc lệnh đến khi agent đóng kết nối."""
        self._wire.send({"op": "ready", "pid": os.getpid()})
        try:
            while True:
                line = self._read_line()
                if not line:
                    break
                try:
                    message = json.loads(line)
                    if not isinstance(message, dict):
                        raise ValueError("không phải object")
                    if not self.dispatch(message):
                        break
                except (ValueError, KeyError, TypeError):
                    _LOG.exception("Thông điệp hỏng từ agent")
                except Exception:  # noqa: BLE001 - một cửa sổ lỗi không được làm chết host
                    _LOG.exception("Host xử lý thông điệp lỗi")
        finally:
            self.quit()

    def run(self) -> int:
        """Khởi động pywebview trên luồng chính (chặn đến khi thoát)."""
        self._keeper = self._webview.create_window("Chotto", html="<title>Chotto</title>", hidden=True,
                                                   background_color=BG)
        osw.show_in_dock(False)                  # macOS: chỉ có icon Dock khi cửa sổ ứng dụng mở (open_settings)
        self._webview.start(self.serve, private_mode=True)
        return 0


def _edge_chromium_available() -> bool:
    """pywebview trên Windows sẽ dùng Edge WebView2 (không phải MSHTML). Lỗi khi dò thì coi như có (để pywebview tự báo)."""
    try:
        from webview.platforms import winforms
    except Exception:  # noqa: BLE001 - dò không được: để webview.start tự xử lý như trước
        return True
    return str(getattr(winforms, "renderer", "edgechromium")) == "edgechromium"


def run_host() -> int:
    """Điểm vào của ``main.py ui-host``.

    Returns:
        0 khi thoát bình thường; 3 khi không có pywebview hoặc không dựng được GUI.
    """
    proto_out = sys.stdout
    sys.stdout = sys.stderr                     # thư viện in ra stdout không được làm hỏng giao thức
    for stream in (sys.stdin, proto_out):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass
    if proto_out is None or sys.stdin is None:
        return 3
    try:
        import webview
    except ImportError:
        _LOG.warning("Không có pywebview: agent dùng giao diện Tk")
        return 3
    if sys.platform == "win32" and not _edge_chromium_available():
        # Windows 10 thiếu WebView2: pywebview tự lùi về MSHTML (IE), không chạy nổi giao diện này -> agent dùng Tk.
        _LOG.warning("Không có Microsoft Edge WebView2: agent dùng giao diện Tk")
        return 3
    url_model.preload(license.gate(load_config())["ml_enabled"])       # numpy phải nạp ở luồng chính, trước WebView2 (xem preload)
    host = Host(Wire(proto_out), webview, sys.stdin.readline)
    try:
        return host.run()
    except Exception:  # noqa: BLE001 - agent sẽ thấy stdout đóng và quay về Tk
        _LOG.exception("Không chạy được giao diện HTML")
        return 3
