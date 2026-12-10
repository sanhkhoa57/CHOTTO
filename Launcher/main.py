"""Chotto Launcher entry point (HoYoPlay-style frameless pywebview Hub)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

# Allow running both `python Launcher/main.py` and `python -m Launcher.main`
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from Launcher.backend import LocalDevBackend
from Launcher.license_crypto import Tier
from Launcher.registry import launch_app, list_apps


class LauncherAPI:
    """JavaScript bridge exposed to the pywebview frontend."""

    def __init__(self) -> None:
        self._backend = LocalDevBackend()
        self._window: Any = None

    def bind_window(self, window: Any) -> None:
        self._window = window

    def bootstrap(self) -> dict[str, Any]:
        return {
            "state": self._backend.get_state(),
            "apps": list_apps(),
        }

    def login(self, email: str) -> dict[str, Any]:
        res = self._backend.login(email)
        res["apps"] = list_apps()
        return res

    def logout(self) -> dict[str, Any]:
        res = self._backend.logout()
        res["apps"] = list_apps()
        return res

    def set_plan(self, tier: Tier) -> dict[str, Any]:
        res = self._backend.set_plan(tier)
        res["apps"] = list_apps()
        return res

    def register_device(self) -> dict[str, Any]:
        res = self._backend.register_current_device()
        res["apps"] = list_apps()
        return res

    def remove_device(self, machine_id: str) -> dict[str, Any]:
        res = self._backend.remove_device(machine_id)
        res["apps"] = list_apps()
        return res

    def issue_token(self) -> dict[str, Any]:
        res = self._backend.issue_token()
        res["apps"] = list_apps()
        return res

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
    api = LauncherAPI()
    window = webview.create_window(
        "Chotto Launcher",
        html_path.as_uri(),
        js_api=api,
        width=1100,
        height=640,
        resizable=False,
        frameless=True,
        easy_drag=False,
        background_color="#0e0f13",
    )
    api.bind_window(window)
    webview.start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
