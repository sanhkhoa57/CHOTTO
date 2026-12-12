"""Chotto Launcher with a standard resizable desktop window."""
from __future__ import annotations

import sys
import webbrowser
from pathlib import Path
from typing import Any

# Allow running both `python Launcher/main.py` and `python -m Launcher.main`
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from Launcher.backend import StoreBackend
from Launcher.license_crypto import launcher_data_dir
from Launcher.profile import ProfileStore
from Launcher.registry import launch_app, list_apps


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

    def __init__(self) -> None:
        self._backend = StoreBackend()
        self._profiles = ProfileStore()
        self._window: Any = None

    def bind_window(self, window: Any) -> None:
        self._window = window

    def _done(self, res: dict[str, Any]) -> dict[str, Any]:
        res["state"]["profile"] = self._profiles.get()
        res["apps"] = list_apps()
        return res

    def bootstrap(self) -> dict[str, Any]:
        """First paint: never waits for the Store (the page calls ``sync`` right after)."""
        return self._done({"state": self._backend.get_state()})

    def sync(self) -> dict[str, Any]:
        return self._done(self._backend.sync())

    def buy_pro(self) -> dict[str, Any]:
        return self._done(self._backend.purchase(self._window))

    def set_plan(self, use_pro: bool) -> dict[str, Any]:
        return self._done(self._backend.set_plan(bool(use_pro)))

    def save_profile(self, nickname: str, avatar: str) -> dict[str, Any]:
        res: dict[str, Any] = {"ok": True, "state": self._backend.get_state()}
        if self._profiles.save(nickname, avatar) is None:
            res.update(ok=False, error="bad_profile")
        return self._done(res)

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


def _drop_old_session() -> None:
    """Versions up to 1.0.2 signed in with Google: their saved session has no use any more."""
    try:
        (launcher_data_dir() / "session.bin").unlink(missing_ok=True)
    except OSError:
        pass


_INSTANCE_MUTEX: Any = None


def _first_instance() -> bool:
    """One Launcher per Windows session: opening it again brings the first window to the front."""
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
    _drop_old_session()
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
