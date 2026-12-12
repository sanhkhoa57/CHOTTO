"""Write side of the Pro entitlement shared by every Chotto app on this PC.

The Launcher writes ``pro_entitlement.json`` once the Microsoft Store says the user owns Pro (or removes it); the apps
only read it, offline (``chotto/license.py``, which also owns the file format). The content is sealed with Windows DPAPI
and bound to this PC's machine id, so a copied file is useless on another PC or Windows account.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Callable, Literal

from chotto import license as reader
from chotto.config import atomic_write_text
from chotto.identity import WIN_SHARED_FOLDER
from chotto.platforms import dpapi

_LOG = logging.getLogger(__name__)
Source = Literal["store", "mock"]


def _winrt_folder() -> Path:
    """``ApplicationData.Current.GetPublisherCacheFolder(...)``; only works inside an MSIX package."""
    import clr  # noqa: F401  (pythonnet, already shipped for pywebview)
    from System import Array, Object, Type

    def winrt(name: str) -> Any:
        return Type.GetType(f"{name}, Windows, ContentType=WindowsRuntime", True)

    data = winrt("Windows.Storage.ApplicationData")
    current = data.GetProperty("Current").GetValue(None)
    folder = data.GetMethod("GetPublisherCacheFolder").Invoke(current, Array[Object]([WIN_SHARED_FOLDER]))
    return Path(str(winrt("Windows.Storage.StorageFolder").GetProperty("Path").GetValue(folder)))


def folder() -> Path:
    """The shared folder, asked from Windows when packaged; otherwise the path the reader computes.

    Raises:
        OSError: No shared folder on this system.
    """
    if reader.package_publisher_id() is not None and not os.environ.get("CHOTTO_DATA_DIR"):
        try:
            return _winrt_folder()
        except Exception:  # noqa: BLE001 - .NET exceptions too; the computed path is the same folder
            _LOG.warning("GetPublisherCacheFolder failed, using the computed path", exc_info=True)
    path = reader.shared_dir()
    if path is None:
        raise OSError("no shared folder on this system")
    return path


def _retry(action: Callable[[], None]) -> None:
    """An app reading the file at this very moment blocks replace/delete on Windows for a few milliseconds."""
    for attempt in range(6):
        try:
            action()
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.05)


def grant(source: Source, addon_id: str, now: int | None = None, paused: bool = False) -> Path:
    """Write the Pro entitlement for this PC. ``paused``: owned, but the user chose to run the Free plan for now.

    Raises:
        OSError: Not Windows, or the file cannot be written.
        ValueError: A mock entitlement in a released build.
    """
    if source == "mock" and not reader.mock_allowed():
        raise ValueError("mock entitlement refused in a released build")
    inner = {
        "product": reader.ENTITLEMENT_PRODUCT,
        "mid": reader.machine_id(),
        "source": source,
        "addon": addon_id,
        "iat": int(time.time()) if now is None else now,
    }
    if paused:
        inner["paused"] = True
    sealed = dpapi.protect(json.dumps(inner).encode("utf-8"), reader.ENTITLEMENT_ENTROPY)
    text = json.dumps({"v": reader.ENTITLEMENT_VERSION, "data": base64.b64encode(sealed).decode("ascii")})
    path = folder() / reader.ENTITLEMENT_FILE
    _retry(lambda: atomic_write_text(path, text))
    return path


def revoke() -> None:
    """Remove the entitlement (no-op when there is none).

    Raises:
        OSError: The file exists but cannot be removed.
    """
    path = folder() / reader.ENTITLEMENT_FILE
    _retry(lambda: path.unlink(missing_ok=True))
