"""Ecosystem app catalog, Windows installation detection, and app launching."""
from __future__ import annotations

import os
import subprocess
import sys
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal

InstallStatus = Literal["installed", "dev", "coming_soon", "not_installed"]


@dataclass(frozen=True)
class AppEntry:
    """Metadata for an application in the Chotto ecosystem."""

    app_id: str
    name: str
    version_hint: str
    scheme: str
    tagline_en: str
    tagline_vi: str
    store_url: str
    dev_entry: str | None = None
    coming_soon: bool = False


ROOT_DIR: Final[Path] = Path(__file__).resolve().parents[1]

ECOSYSTEM_APPS: Final[tuple[AppEntry, ...]] = (
    AppEntry(
        app_id="chotto-link",
        name="Chotto - Hold on",
        version_hint="v1.6.1",
        scheme="chotto-link",
        tagline_en="Zalo link checkpoint with 3-tier offline/local ML risk scoring.",
        tagline_vi="Trạm kiểm soát link Zalo với 3 tầng chấm điểm rủi ro & AI cục bộ.",
        store_url="https://apps.microsoft.com/detail/9NG5N5HX0JZK",
        dev_entry="main.py",
    ),
    AppEntry(
        app_id="chotto-multitasking",
        name="Chotto Multitasking",
        version_hint="—",
        scheme="chotto-multitasking",
        tagline_en="Chotto Multitasking is planned. More details will be available later.",
        tagline_vi="Chotto Multitasking đang được lên kế hoạch. Thông tin chi tiết sẽ có sau.",
        store_url="https://apps.microsoft.com/",
        coming_soon=True,
    ),
    AppEntry(
        app_id="chotto-learning",
        name="Chotto Learning",
        version_hint="—",
        scheme="chotto-learning",
        tagline_en="Chotto Learning is planned. More details will be available later.",
        tagline_vi="Chotto Learning đang được lên kế hoạch. Thông tin chi tiết sẽ có sau.",
        store_url="https://apps.microsoft.com/",
        coming_soon=True,
    ),
)


def _has_protocol_handler(scheme: str) -> bool:
    """Check if a custom URI scheme is registered in Windows Registry."""
    if os.name != "nt" or not scheme:
        return False
    try:
        import winreg

        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(root, rf"Software\Classes\{scheme}"):
                    return True
            except OSError:
                continue
    except OSError:
        return False
    return False


def detect_status(entry: AppEntry) -> InstallStatus:
    """Detect whether an ecosystem app is installed, available in local dev, or not installed."""
    if entry.coming_soon:
        return "coming_soon"
    if _has_protocol_handler(entry.scheme):
        return "installed"
    # Running from source is opt-in: a repo checkout is not an installed app.
    if (
        entry.dev_entry
        and os.environ.get("CHOTTO_LAUNCHER_DEV") == "1"
        and not getattr(sys, "frozen", False)
        and (ROOT_DIR / entry.dev_entry).is_file()
    ):
        return "dev"
    return "not_installed"


def list_apps() -> list[dict[str, Any]]:
    """Return catalog entries enriched with live installation status."""
    items: list[dict[str, Any]] = []
    for entry in ECOSYSTEM_APPS:
        status = detect_status(entry)
        items.append(
            {
                "app_id": entry.app_id,
                "name": entry.name,
                "version_hint": entry.version_hint,
                "scheme": entry.scheme,
                "tagline_en": entry.tagline_en,
                "tagline_vi": entry.tagline_vi,
                "store_url": entry.store_url,
                "status": status,
                "coming_soon": entry.coming_soon,
            }
        )
    return items


def _find_app(app_id: str) -> AppEntry | None:
    for entry in ECOSYSTEM_APPS:
        if entry.app_id == app_id:
            return entry
    return None


def launch_app(app_id: str) -> dict[str, Any]:
    """Open an installed or local-dev ecosystem app."""
    entry = _find_app(app_id)
    if entry is None:
        return {"ok": False, "error": "Unknown app"}
    status = detect_status(entry)
    if status == "coming_soon":
        return {"ok": False, "error": "Coming soon"}
    if status == "installed" and os.name == "nt":
        os.startfile(f"{entry.scheme}://open")  # type: ignore[attr-defined]
        return {"ok": True, "launched": "protocol"}
    if status == "dev" and entry.dev_entry:
        dev_path = ROOT_DIR / entry.dev_entry
        creationflags = getattr(subprocess, "DETACHED_PROCESS", 0) if os.name == "nt" else 0
        subprocess.Popen(
            [sys.executable, str(dev_path), "--gui"],
            cwd=str(ROOT_DIR),
            creationflags=creationflags,
        )
        return {"ok": True, "launched": "dev"}
    product_id = store_product_id(entry.store_url)
    if product_id and os.name == "nt":
        try:
            os.startfile(f"ms-windows-store://pdp/?productid={product_id}")  # type: ignore[attr-defined]
            return {"ok": True, "launched": "store_app"}
        except OSError:
            pass  # Store app missing or disabled: fall back to the web page.
    webbrowser.open(entry.store_url)
    return {"ok": True, "launched": "store"}


def send_link(app_id: str, command: str) -> bool:
    """Run ``<scheme>://<command>`` in an installed (or opt-in local-dev) app, without opening its window.

    Used to hand the license token over (``sync?token=…``) or take it back (``deactivate``).
    """
    entry = _find_app(app_id)
    if entry is None:
        return False
    status = detect_status(entry)
    url = f"{entry.scheme}://{command}"
    try:
        if status == "installed" and os.name == "nt":
            os.startfile(url)  # type: ignore[attr-defined]
            return True
        if status == "dev" and entry.dev_entry:
            subprocess.Popen(
                [sys.executable, str(ROOT_DIR / entry.dev_entry), url],
                cwd=str(ROOT_DIR),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return True
    except OSError:
        return False
    return False


def store_product_id(store_url: str) -> str | None:
    """Product ID from an apps.microsoft.com/detail/<ID> link, if any."""
    prefix = "https://apps.microsoft.com/detail/"
    if not store_url.startswith(prefix):
        return None
    pid = store_url[len(prefix):].split("?")[0].strip("/")
    return pid if pid.isalnum() else None
