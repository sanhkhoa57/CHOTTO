"""Chotto Launcher with a standard resizable desktop window."""
from __future__ import annotations

import sys
import threading
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any, Callable

# Allow running both `python Launcher/main.py` and `python -m Launcher.main`
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from Launcher.cloud import CloudBackend
from Launcher.license_crypto import Tier, get_machine_id
from Launcher.profile import ProfileStore
from Launcher.registry import launch_app, list_apps, send_link


RENEW_EVERY_S = 6 * 60 * 60
PRIVACY_URL = "https://chotto.id.vn/privacy"


def _apply_window_frame(window: Any) -> bool:
    """Match this app's native Windows frame to the light theme without changing OS settings."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    native = window.native
    if native is None:
        return False
    hwnd = native.Handle.ToInt64()
    set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
    set_attribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    set_attribute.restype = ctypes.c_long
    # Light mode, solid backdrop, light border/caption (#eef1f4, COLORREF = 0x00BBGGRR), dark text.
    accepted = True
    for attribute, color in ((20, 0), (38, 1), (34, 0xF4F1EE), (35, 0xF4F1EE), (36, 0x261E1B)):
        value = wintypes.DWORD(color)
        result = set_attribute(hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value))
        accepted = accepted and result == 0
    return accepted


class LauncherAPI:
    """JavaScript bridge exposed to the pywebview frontend."""

    def __init__(self, send: Callable[[str, str], bool] = send_link) -> None:
        self._backend = CloudBackend()
        self._profiles = ProfileStore()
        self._window: Any = None
        self._send = send
        self._shared: str | None = None  # token CHOTTO last received ("" = told to drop it)
        self._share_lock = threading.Lock()

    def bind_window(self, window: Any) -> None:
        self._window = window

    def _share_license(self, state: dict[str, Any], force: bool = False) -> None:
        """Hand CHOTTO the current token (or tell it to drop one) whenever it changes.

        ``send`` only knows the handler was started, not that CHOTTO kept the token, so ``force`` (the periodic
        renewal) hands it over again even when unchanged. ``deactivate`` carries this PC's machine id: CHOTTO
        ignores a bare one, which any web page could open.
        """
        token = state.get("last_token") if state.get("token_valid") else ""
        token = token if isinstance(token, str) else ""
        with self._share_lock:
            if token == self._shared and not force:
                return
            if token:
                command = f"sync?token={urllib.parse.quote(token, safe='')}"
            else:
                mid = state.get("current_machine_id") or get_machine_id()
                command = f"deactivate?mid={urllib.parse.quote(str(mid), safe='')}"
            if self._send("chotto-link", command):
                self._shared = token

    def _user_id(self, state: dict[str, Any]) -> str:
        user = state.get("user")
        if not isinstance(user, dict):
            return ""
        return str(user.get("user_id") or user.get("email") or "")

    def _done(self, res: dict[str, Any], share: bool = True, force: bool = False) -> dict[str, Any]:
        state = res.get("state")
        if isinstance(state, dict):
            if share:
                self._share_license(state, force)
            state["profile"] = self._profiles.get(self._user_id(state))
        res["apps"] = list_apps()
        return res

    def save_profile(self, nickname: str, avatar: str) -> dict[str, Any]:
        state = self._backend.get_state()
        uid = self._user_id(state)
        if not uid:
            return self._done({"ok": False, "error": "not_signed_in", "state": state})
        if self._profiles.save(uid, nickname, avatar) is None:
            return self._done({"ok": False, "error": "bad_profile", "state": state})
        return self._done({"ok": True, "state": state})

    def bootstrap(self) -> dict[str, Any]:
        state = self._backend.get_state()
        # Signed in: the page calls sync() right after and hands over the fresh token (one CHOTTO launch, not two).
        return self._done({"state": state}, share=not state.get("user"))

    def sync(self) -> dict[str, Any]:
        return self._done(self._backend.sync())

    def renew(self) -> dict[str, Any]:
        """Periodic renewal: new token, handed to CHOTTO again even if a hand-over looked done."""
        return self._done(self._backend.sync(), force=True)

    def login(self) -> dict[str, Any]:
        return self._done(self._backend.login())

    def logout(self) -> dict[str, Any]:
        return self._done(self._backend.logout())

    def set_plan(self, tier: Tier) -> dict[str, Any]:
        return self._done(self._backend.set_plan(tier))

    def register_device(self) -> dict[str, Any]:
        return self._done(self._backend.register_current_device())

    def remove_device(self, machine_id: str) -> dict[str, Any]:
        return self._done(self._backend.remove_device(machine_id))

    def issue_token(self) -> dict[str, Any]:
        return self._done(self._backend.issue_token())

    def launch_app(self, app_id: str) -> dict[str, Any]:
        return launch_app(app_id)

    def open_privacy(self) -> None:
        webbrowser.open(PRIVACY_URL)

    def minimize_window(self) -> None:
        if self._window is not None:
            self._window.minimize()

    def close_window(self) -> None:
        if self._window is not None:
            self._window.destroy()


_INSTANCE_MUTEX: Any = None


def _first_instance() -> bool:
    """One Launcher per Windows session: two would rotate the same refresh token and sign each other out."""
    global _INSTANCE_MUTEX
    if sys.platform != "win32":
        return True
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    _INSTANCE_MUTEX = kernel32.CreateMutexW(None, False, "Local\\ChottoLauncher.Instance")
    if not _INSTANCE_MUTEX:
        return True  # cannot tell: better to open than to refuse
    if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
        return True
    hwnd = ctypes.windll.user32.FindWindowW(None, "Chotto Launcher")
    if hwnd:
        ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        ctypes.windll.user32.SetForegroundWindow(hwnd)
    return False


def main() -> int:
    if not _first_instance():
        return 0
    try:
        import webview
    except ImportError:
        print(
            "pywebview is required to run Chotto Launcher UI. Install with: pip install pywebview",
            file=sys.stderr,
        )
        return 1

    html_path = Path(__file__).resolve().parent / "web" / "index.html"
    icon_path = html_path.parent / "assets" / "launcher.ico"
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Chotto.Security.Launcher")
    api = LauncherAPI()
    window = webview.create_window(
        "Chotto Launcher",
        html_path.as_uri(),
        js_api=api,
        width=960,
        height=700,
        resizable=True,
        min_size=(760, 560),
        frameless=False,
        easy_drag=False,
        background_color="#EEF1F4",
    )
    api.bind_window(window)
    closed = threading.Event()
    window.events.closed += closed.set

    def keep_token_fresh() -> None:
        # The license token lives 7 days: renew while the Launcher stays open.
        while not closed.wait(RENEW_EVERY_S):
            api.renew()

    threading.Thread(target=keep_token_fresh, daemon=True).start()

    def style_frame() -> None:
        _apply_window_frame(window)

    def prepare_window() -> None:
        style_frame()
        if sys.platform == "win32" and icon_path.is_file():
            from System.Drawing import Icon
            window.native.Icon = Icon(str(icon_path))

    window.events.before_show += prepare_window
    window.events.restored += style_frame
    webview.start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
