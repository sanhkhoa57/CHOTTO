"""Giao diện Tkinter Dark Mode: màn hình đệm "Độ trễ có chủ ý" + cửa sổ cài đặt.

Nguyên tắc:
- Nút "vẫn mở" là ``Label`` (không nhận Enter/Space) nên không thể bấm theo phản xạ bằng bàn phím.
- Đếm ngược theo ``time.monotonic`` (không trôi khi luồng UI bận).
- Mọi chuỗi lấy từ URL đều được lọc ký tự điều khiển/đảo chiều trước khi hiển thị, và tên miền
  thật được hiển thị tách riêng để không bị che bởi subdomain dài.
- Tác vụ chậm (cập nhật danh sách đen, cài đặt) chạy trên luồng nền; luồng UI không bao giờ bị treo.
"""
from __future__ import annotations

import logging
import math
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from collections.abc import Callable, Mapping
from concurrent.futures import Future
from dataclasses import dataclass
from tkinter import filedialog, messagebox
from tkinter import font as tkfont
from typing import TYPE_CHECKING, Any, Final

from . import plain
from .identity import MAC_BUNDLE_ID
from .ui_text import lang, tr
from .util import sanitize_for_display

if TYPE_CHECKING:
    from .engine import Result

__all__ = [
    "SettingsActions",
    "enable_dpi_awareness",
    "middle_truncate",
    "native_alert",
    "show_friction",
    "show_settings",
    "tier_text",
]

_LOG = logging.getLogger(__name__)

BG: Final[str] = "#14161c"
PANEL: Final[str] = "#1d2029"
FG: Final[str] = "#e8eaf0"
MUTED: Final[str] = "#8b90a0"
ADVICE_FG: Final[str] = "#d6d9e2"
COLORS: Final[dict[str, str]] = {"WARN": "#f5a623", "HIGH": "#ff4d4f", "BLOCKED": "#ff4d4f", "SAFE": "#3ecf8e"}
_WRAP: Final[int] = 470
_URL_DISPLAY_LIMIT: Final[int] = 120
_TICK_MS: Final[int] = 200
_POLL_MS: Final[int] = 100
_OWN_BUNDLE: Final[str] = MAC_BUNDLE_ID
_DWMWA_DARK_MODE_OLD: Final[int] = 19
_DWMWA_DARK_MODE: Final[int] = 20
_DWMWA_CAPTION_COLOR: Final[int] = 35
CHECKING_TEXT: Final[str] = plain.LABELS["vi"]["checking"]
SHIELD_BG: Final[str] = "#0c0a08"


def enable_dpi_awareness() -> None:
    """Bật DPI awareness trên Windows (chữ sắc nét ở màn hình 125–200%); nền tảng khác bỏ qua."""
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            _LOG.info("Không bật được DPI awareness")


def native_alert(title: str, message: str) -> None:
    """Hộp thoại thông báo không cần Tk (dùng khi Tk hỏng); lỗi chỉ được ghi log."""
    try:
        if sys.platform == "win32":
            import ctypes

            mb_iconwarning, mb_topmost, mb_setforeground = 0x30, 0x40000, 0x10000
            ctypes.windll.user32.MessageBoxW(None, message, title, mb_iconwarning | mb_topmost | mb_setforeground)
        elif sys.platform == "darwin":
            script = f"display alert {_applescript_str(title)} message {_applescript_str(message)} as critical"
            subprocess.run(["osascript", "-e", script], capture_output=True, timeout=120, check=False)
        else:
            _LOG.error("%s: %s", title, message)
    except (OSError, AttributeError, subprocess.SubprocessError):
        _LOG.exception("Không hiển thị được thông báo hệ thống")


def _applescript_str(text: str) -> str:
    """Chuỗi AppleScript an toàn (escape ``\\`` và ``"``)."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def middle_truncate(text: str, limit: int) -> str:
    """Cắt giữa chuỗi dài (giữ đầu và cuối) để phần tên miền cuối không bị che."""
    if len(text) <= limit:
        return text
    head = (limit - 1) * 2 // 3
    tail = limit - 1 - head
    return text[:head] + "…" + text[-tail:]


def _pick_family(root: tk.Misc, preferred: tuple[str, ...], fallback: str) -> str:
    """Chọn font đầu tiên có trên máy."""
    try:
        available = set(tkfont.families(root))
    except tk.TclError:
        return fallback
    return next((family for family in preferred if family in available), fallback)


def _fonts(root: tk.Misc) -> tuple[str, str]:
    """(font giao diện, font đơn cách) phù hợp nền tảng và hiển thị đủ dấu tiếng Việt."""
    if sys.platform == "win32":
        return _pick_family(root, ("Segoe UI",), "TkDefaultFont"), _pick_family(root, ("Consolas",), "TkFixedFont")
    if sys.platform == "darwin":
        return (_pick_family(root, ("Helvetica Neue", "Helvetica"), "TkDefaultFont"),
                _pick_family(root, ("Menlo", "Monaco"), "TkFixedFont"))
    return (_pick_family(root, ("Noto Sans", "DejaVu Sans"), "TkDefaultFont"),
            _pick_family(root, ("Noto Sans Mono", "DejaVu Sans Mono"), "TkFixedFont"))


def _bring_to_front(window: tk.Toplevel | tk.Tk) -> None:
    """Đưa cửa sổ lên trên cùng và lấy focus (macOS: kích hoạt ứng dụng LSUIElement)."""
    window.lift()
    window.attributes("-topmost", True)
    window.focus_force()
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        try:
            subprocess.Popen(["osascript", "-e", f'tell application id "{_OWN_BUNDLE}" to activate'],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            _LOG.info("Không kích hoạt được ứng dụng trên macOS")


def tier_text(result: Result) -> str:
    """Mô tả tầng đã phát hiện rủi ro."""
    tier = result.tier_reached
    if tier == 0:
        return "Không phân tích được liên kết"
    if tier == 1:
        return "Tầng 1 – Danh sách đen lừa đảo"
    if tier == 3 and result.domain_age_days is not None:
        return "Tầng 3 – Tuổi tên miền (sau khi chấm điểm ở Tầng 2)"
    if tier == 3:
        return "Tầng 2 – Phân tích tên miền (Tầng 3 đã thử nhưng không tra được)"
    return "Tầng 2 – Phân tích tên miền"


def _set_dark_title_bar(window: tk.Toplevel | tk.Tk) -> None:
    """Thanh tiêu đề tối trên Windows 10 (1809+) và 11 cho hợp với nền tối; nền tảng khác bỏ qua.

    Không bao giờ ném lỗi: Windows cũ không hỗ trợ thì giữ thanh tiêu đề mặc định.
    """
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
        set_attribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        set_attribute.restype = ctypes.c_long
        enabled = ctypes.c_int(1)
        # 20 = DWMWA_USE_IMMERSIVE_DARK_MODE (Windows 10 20H1+), 19 = cùng thuộc tính trên 1809–1909.
        for attribute in (_DWMWA_DARK_MODE, _DWMWA_DARK_MODE_OLD):
            if set_attribute(hwnd, attribute, ctypes.byref(enabled), ctypes.sizeof(enabled)) == 0:
                break
        red, green, blue = (int(BG[i:i + 2], 16) for i in (1, 3, 5))
        caption = wintypes.DWORD(red | green << 8 | blue << 16)      # COLORREF 0x00BBGGRR
        set_attribute(hwnd, _DWMWA_CAPTION_COLOR, ctypes.byref(caption), ctypes.sizeof(caption))  # Windows 11
        # Ép Windows vẽ lại khung cửa sổ ngay (nếu không, thanh tiêu đề chỉ đổi màu sau khi mất/nhận focus).
        swp_flags = 0x0001 | 0x0002 | 0x0004 | 0x0020          # NOSIZE | NOMOVE | NOZORDER | FRAMECHANGED
        ctypes.windll.user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, swp_flags)
    except (AttributeError, OSError, tk.TclError):
        _LOG.info("Không đặt được thanh tiêu đề tối", exc_info=True)


def show_friction(root: tk.Tk, result: Result, seconds_for: Callable[[str], int],
                  pending: Future[Result] | None = None,
                  guard_of: Callable[[str, str], dict[str, str] | None] | None = None,
                  on_pin: Callable[[str], None] | None = None) -> tuple[bool, int, Result]:
    """Hiển thị màn hình đệm (đường lùi của giao diện HTML) và chờ người dùng quyết định.

    Cùng cấu trúc và cùng chữ với giao diện HTML: ``chotto.shield.shield_view`` rồi ``chotto.ui_shield.Shield``.

    Args:
        root: Cửa sổ gốc Tk (có thể đang ẩn).
        result: Kết quả thẩm định (sơ bộ nếu ``pending`` khác ``None``).
        seconds_for: Thời gian khóa nút "vẫn mở" theo mức rủi ro.
        guard_of: ``(mức rủi ro, ngôn ngữ)`` → phần Guardian (``guardian.screen_info``), ``None`` = không giám hộ.
        on_pin: Nhận PIN giám hộ khi người dùng được phép mở bằng PIN.
        pending: Kết quả cuối của Tầng 3 đang chạy nền. Khi xong, màn hình được cập nhật tại chỗ;
            nếu mức rủi ro tăng, thời gian khóa được kéo dài tính từ lúc mở cửa sổ.

    Returns:
        (người dùng chọn mở, thời gian cân nhắc tính bằng ms, kết quả đang hiển thị lúc quyết định).

    Raises:
        tk.TclError: Không dựng được cửa sổ (người gọi phải xử lý theo chính sách fail-safe).
    """
    from .config import load_rules
    from .shield import shield_view
    from .viewmodel import tier_breakdown
    from .ui_shield import Shield

    language = lang()
    rules = load_rules()
    ui_font, mono_font = _fonts(root)
    top = tk.Toplevel(root)
    top.title("CHOTTO")
    top.configure(bg=SHIELD_BG)
    top.resizable(False, False)
    state: dict[str, Any] = {"open": False, "result": result, "pending": pending}
    started = time.monotonic()
    unlock = {"at": started + max(0, seconds_for(result.level))}

    def finish(open_it: bool) -> None:
        state["open"] = open_it
        if top.winfo_exists():
            top.destroy()

    def view_of(item: Result, checking: bool) -> dict[str, Any]:
        view = {**shield_view(item, checking, rules, language), "tiers": tier_breakdown(item, language)}
        info = guard_of(item.level, language) if guard_of is not None else None
        if info is not None:
            view["guardian"] = info
            view["actions"] = {**view["actions"], "copyText": ""}
        return view

    def proceed() -> None:
        before = state["result"].level
        check_pending()                              # Tầng 3 vừa xong mà màn hình chưa kịp cập nhật?
        level = state["result"].level
        if level != before:                          # mức đổi: người dùng chưa thấy, bấm lại trên màn hình mới
            tick()                                   # chạy lại đồng hồ khóa theo mức mới
            return
        if time.monotonic() < unlock["at"]:
            return
        info = guard_of(level, language) if guard_of is not None else None
        if info is None:
            finish(True)
            return
        if info["policy"] != "pin":
            return
        from .ui_guardian import ask_pin

        pin = ask_pin(top, tr("pin.open", language))
        if pin is None or not top.winfo_exists():
            return
        check_pending()                              # Tầng 3 có thể xong trong lúc nhập PIN
        if state["result"].level != level:           # mức đổi: không mở, người dùng xét lại trên màn hình mới
            tick()
            return
        if on_pin is not None:
            on_pin(pin)
            finish(True)

    shield = Shield(top, ui_font, mono_font, lambda: finish(False), proceed)
    if guard_of is not None:
        # Guardian có thể vừa bật sau khi màn hình mở: xét lại theo cấu hình hiện tại lúc bấm chép.
        shield.copy_allowed = lambda: guard_of(state["result"].level, language) is None
    shield.render(view_of(result, pending is not None), reserve=pending is not None)

    def check_pending() -> None:
        future: Future[Result] | None = state["pending"]
        if future is None or not future.done():
            return
        state["pending"] = None
        try:
            final = future.result()
        except Exception:  # noqa: BLE001 - Tầng 3 lỗi: giữ nguyên kết quả đang hiển thị
            _LOG.exception("Tầng 3 nền lỗi, giữ kết quả sơ bộ")
            shield.render(view_of(state["result"], False), reserve=True)
            return
        state["result"] = final
        unlock["at"] = max(unlock["at"], started + max(0, seconds_for(final.level)))
        shield.render(view_of(final, False), reserve=True)

    def tick() -> None:
        if not top.winfo_exists():
            return
        check_pending()
        remaining = unlock["at"] - time.monotonic()
        shield.set_lock(remaining, unlock["at"] - started)
        if remaining > 0 or state["pending"] is not None:
            top.after(_TICK_MS, tick)

    tick()
    top.protocol("WM_DELETE_WINDOW", lambda: finish(False))
    top.bind("<Escape>", lambda _e: finish(False))
    top.update_idletasks()
    width, height = top.winfo_reqwidth(), top.winfo_reqheight()
    top.geometry(f"+{(top.winfo_screenwidth() - width) // 2}+{(top.winfo_screenheight() - height) // 3}")
    _set_dark_title_bar(top)
    _bring_to_front(top)
    shield.back.focus_set()
    root.wait_window(top)
    return bool(state["open"]), int((time.monotonic() - started) * 1000), state["result"]


@dataclass(frozen=True)
class SettingsActions:
    """Các tác vụ của cửa sổ cài đặt; mỗi hàm trả về thông báo theo ``ui_language`` và có thể ném lỗi."""

    install: Callable[[], str]
    uninstall: Callable[[bool], str]          # nhận "đã kiểm đúng PIN giám hộ"
    update_blacklist: Callable[[], str]
    export_log: Callable[[str], str]


def show_settings(root: tk.Tk | tk.Toplevel, cfg: Mapping[str, Any], on_save: Callable[[dict[str, Any], bool], bool | None],
                  actions: SettingsActions, on_close: Callable[[], None] | None = None) -> None:
    """Dựng cửa sổ cài đặt trên ``root``.

    Args:
        root: Cửa sổ chứa giao diện cài đặt (cửa sổ gốc ẩn hoặc một ``Toplevel``), sẽ được hiện ra.
        cfg: Cấu hình hiện tại.
        on_save: Hàm lưu ``(các khóa đã sửa, đã kiểm đúng PIN)``; trả ``False`` nếu từ chối (cần PIN); có thể ném ``OSError``.
        actions: Các tác vụ nút bấm, chạy trên luồng nền.
        on_close: Gọi khi người dùng đóng cửa sổ; mặc định hủy ``root`` (thoát chương trình).
    """
    if cfg.get("guardian_enabled"):                # cửa sổ này tắt được bảo vệ: đang giám hộ thì phải có PIN
        from .ui_guardian import ask_pin

        parent = root if isinstance(root, tk.Toplevel) else tk.Toplevel(root)
        parent.withdraw()
        pin = ask_pin(parent, tr("pin.settings"))
        if parent is not root:
            parent.destroy()
        if pin is None:
            (on_close or root.destroy)()
            return
    ui_font, _ = _fonts(root)
    language = lang()
    working = dict(cfg)
    root.deiconify()
    root.title(tr("settings.title", language))
    root.configure(bg=BG)
    root.protocol("WM_DELETE_WINDOW", on_close or root.destroy)
    frame = tk.Frame(root, bg=BG, padx=24, pady=20)
    frame.pack()
    tk.Label(frame, text="CHOTTO", bg=BG, fg="#f5a623", font=(ui_font, 20, "bold")).pack(anchor="w")
    tk.Label(frame, text=tr("settings.tagline", language), bg=BG, fg=MUTED,
             font=(ui_font, 10)).pack(anchor="w", pady=(0, 12))

    from . import license

    ml_locked = not license.is_pro()                    # gói Free: Tầng 2.5 tắt, ô bị khóa
    var_ml = tk.BooleanVar(value=bool(working["ml_enabled"]) and not ml_locked)
    var_tier3 = tk.BooleanVar(value=bool(working["tier3_enabled"]))
    var_advice = tk.BooleanVar(value=bool(working["ai_advice"]))
    var_log = tk.BooleanVar(value=bool(working["log_decisions"]))
    var_unknown = tk.BooleanVar(value=working["unknown_source_policy"] == "inspect")
    var_seconds = tk.IntVar(value=int(working["friction_seconds"]))

    def checkbox(text: str, variable: tk.BooleanVar) -> tk.Checkbutton:
        return tk.Checkbutton(frame, text=text, variable=variable, bg=BG, fg=FG, selectcolor=PANEL,
                              activebackground=BG, activeforeground=FG, anchor="w", font=(ui_font, 10))

    ml_box = checkbox(tr("set.mlPro" if ml_locked else "set.ml", language), var_ml)
    ml_box.pack(fill="x")
    if ml_locked:
        ml_box.configure(state="disabled")
    checkbox(tr("set.tier3", language), var_tier3).pack(fill="x")
    checkbox(tr("set.advice", language), var_advice).pack(fill="x")
    checkbox(tr("set.unknown", language), var_unknown).pack(fill="x")
    checkbox(tr("set.log", language), var_log).pack(fill="x")
    row = tk.Frame(frame, bg=BG)
    row.pack(fill="x", pady=6)
    tk.Label(row, text=tr("set.seconds", language), bg=BG, fg=FG, font=(ui_font, 10)).pack(side="left")
    tk.Spinbox(row, from_=3, to=15, width=4, textvariable=var_seconds).pack(side="left", padx=8)

    status = tk.Label(frame, text="", bg=BG, fg=MUTED, wraplength=_WRAP, justify="left", font=(ui_font, 10))
    results: queue.Queue[tuple[str, str | None, Exception | None]] = queue.Queue()
    buttons: list[tk.Button] = []

    def set_busy(busy: bool) -> None:
        for button in buttons:
            button.config(state="disabled" if busy else "normal")

    def save() -> None:
        try:
            seconds = max(3, min(15, int(var_seconds.get())))
        except (tk.TclError, ValueError):
            status.config(text=tr("set.secondsBad", language))
            return
        var_seconds.set(seconds)
        # Chỉ gửi đúng các khóa cửa sổ này sửa: gửi cả bản chụp lúc mở là ghi đè Guardian Mode / nhân vật vừa đổi ở nơi khác.
        edited: dict[str, Any] = {"tier3_enabled": var_tier3.get(), "ai_advice": var_advice.get(),
                                  "log_decisions": var_log.get(),
                                  "unknown_source_policy": "inspect" if var_unknown.get() else "forward",
                                  "friction_seconds": seconds}
        if not ml_locked:                                # khóa thì giữ nguyên lựa chọn cũ của người dùng
            edited["ml_enabled"] = var_ml.get()
        working.update(edited)
        from . import guardian
        from .config import load_config, validate_config

        live = load_config()
        verified = False
        if guardian.needs_pin(live, validate_config({**live, **edited})):     # xét theo cấu hình HIỆN TẠI trên đĩa
            from .ui_guardian import ask_pin

            if ask_pin(root, tr("pin.weaken", language)) is None:
                return
            verified = True
        try:
            saved = on_save(edited, verified)
        except OSError as exc:
            _LOG.exception("Không lưu được cấu hình")
            messagebox.showerror("CHOTTO", tr("set.saveFailed", language, error=exc), parent=root)
            return
        status.config(text=tr("set.saved" if saved is not False else "set.needPin", language))

    def poll() -> None:
        try:
            name, message, error = results.get_nowait()
        except queue.Empty:
            root.after(_POLL_MS, poll)
            return
        set_busy(False)
        if error is not None:
            messagebox.showerror("CHOTTO", f"{name}: {error}", parent=root)
            status.config(text="")
        else:
            status.config(text=message or tr("done", language))

    def run_in_background(name: str, job: Callable[[], str]) -> None:
        def worker() -> None:
            try:
                results.put((name, job(), None))
            except Exception as exc:  # noqa: BLE001 - lỗi của tác vụ nền phải về được giao diện
                _LOG.exception("Tác vụ '%s' lỗi", name)
                results.put((name, None, exc))

        set_busy(True)
        status.config(text=tr("busy", language))
        threading.Thread(target=worker, name=f"chotto-settings-{name}", daemon=True).start()
        root.after(_POLL_MS, poll)

    def on_install() -> None:
        run_in_background(tr("act.install", language), actions.install)

    def on_uninstall() -> None:
        if not messagebox.askyesno("CHOTTO", tr("uninstall.confirm", language), parent=root):
            return
        from .config import load_config

        verified = False
        if load_config()["guardian_enabled"]:          # xét SAU hộp xác nhận; tác vụ còn tự kiểm lại lúc gỡ (trong khóa)
            from .ui_guardian import ask_pin

            if ask_pin(root, tr("pin.uninstall", language)) is None:
                return
            verified = True
        run_in_background(tr("act.uninstall", language), lambda: actions.uninstall(verified))

    def on_update() -> None:
        run_in_background(tr("act.update", language), actions.update_blacklist)

    def on_export() -> None:
        path = filedialog.asksaveasfilename(parent=root, title=tr("act.exportTitle", language), defaultextension=".csv",
                                            initialfile="chotto_log.csv", filetypes=[("CSV", "*.csv")])
        if path:
            run_in_background(tr("act.exportTitle", language), lambda: actions.export_log(path))

    bar = tk.Frame(frame, bg=BG)
    bar.pack(fill="x", pady=(10, 0))
    for label, command in ((tr("act.install", language), on_install), (tr("act.uninstall", language), on_uninstall),
                           (tr("act.update", language), on_update), (tr("act.export", language), on_export)):
        button = tk.Button(bar, text=label, command=command)
        button.pack(side="left", padx=(0, 6))
        buttons.append(button)
    save_button = tk.Button(frame, text=tr("set.save", language), command=save)
    save_button.pack(anchor="e", pady=(12, 0))
    status.pack(fill="x", pady=(8, 0))
    _set_dark_title_bar(root)
