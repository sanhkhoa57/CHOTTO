"""Chotto Launcher with a standard resizable desktop window."""
from __future__ import annotations

import sys
import threading
import urllib.parse
from pathlib import Path
from typing import Any, Callable

# Allow running both `python Launcher/main.py` and `python -m Launcher.main`
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from Launcher.cloud import CloudBackend
from Launcher.license_crypto import Tier
from Launcher.registry import launch_app, list_apps, send_link


RENEW_EVERY_S = 6 * 60 * 60


def _apply_black_window_frame(window: Any) -> bool:
    """Keep this app's native Windows frame black without changing OS settings."""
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
    # Immersive dark mode, solid backdrop, black border/caption, white controls.
    accepted = True
    for attribute, color in ((20, 1), (38, 1), (34, 0x000000), (35, 0x000000), (36, 0xFFFFFF)):
        value = wintypes.DWORD(color)
        result = set_attribute(hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value))
        accepted = accepted and result == 0
    return accepted


class LauncherAPI:
    """JavaScript bridge exposed to the pywebview frontend."""

    def __init__(self, send: Callable[[str, str], bool] = send_link) -> None:
        self._backend = CloudBackend()
        self._window: Any = None
        self._send = send
        self._shared: str | None = None  # token CHOTTO last received ("" = told to drop it)
        self._share_lock = threading.Lock()

    def bind_window(self, window: Any) -> None:
        self._window = window

    def _share_license(self, state: dict[str, Any]) -> None:
        """Hand CHOTTO the current token (or tell it to drop one) whenever it changes."""
        token = state.get("last_token") if state.get("token_valid") else ""
        token = token if isinstance(token, str) else ""
        with self._share_lock:
            if token == self._shared:
                return
            command = f"sync?token={urllib.parse.quote(token, safe='')}" if token else "deactivate"
            if self._send("chotto-link", command):
                self._shared = token

    def _done(self, res: dict[str, Any]) -> dict[str, Any]:
        if isinstance(res.get("state"), dict):
            self._share_license(res["state"])
        res["apps"] = list_apps()
        return res

    def bootstrap(self) -> dict[str, Any]:
        return self._done({"state": self._backend.get_state()})

    def sync(self) -> dict[str, Any]:
        return self._done(self._backend.sync())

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

    def minimize_window(self) -> None:
        if self._window is not None:
            self._window.minimize()

    def close_window(self) -> None:
        if self._window is not None:
            self._window.destroy()


def main() -> int:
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
        background_color="#000000",
    )
    api.bind_window(window)
    closed = threading.Event()
    window.events.closed += closed.set

    def keep_token_fresh() -> None:
        # The license token lives 7 days: renew while the Launcher stays open.
        while not closed.wait(RENEW_EVERY_S):
            api.sync()

    threading.Thread(target=keep_token_fresh, daemon=True).start()

    def style_frame() -> None:
        _apply_black_window_frame(window)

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
