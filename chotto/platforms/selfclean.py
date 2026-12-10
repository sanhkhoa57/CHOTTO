"""macOS: xóa ``CHOTTO.app`` là mất sạch dữ liệu, cài lại không còn gì.

Trên Mac không có bộ gỡ cài đặt (người dùng kéo app vào Thùng rác) và không thể để dữ liệu trong ``.app`` (hỏng chữ ký),
nên dùng hai lớp:

1. **Agent canh app** (``start_watchdog``): agent chạy nền suốt; thấy ``CHOTTO.app`` biến mất liên tục ``_GONE_S`` giây
   (kéo vào Thùng rác) thì trả trình mở link về trình duyệt cũ, xóa dữ liệu + Keychain rồi thoát. Chỉ biến mất một lúc
   rồi có lại (Finder thay bằng bản mới khi cập nhật) thì không xóa.
2. **Kiểm lúc khởi động** (``check_reinstall``): app bị xóa lúc agent không chạy thì lớp 1 không thấy. Mỗi lần chạy ghi
   ``install.json`` (ngày tạo của ``CHOTTO.app`` + phiên bản). Lần sau thấy ``CHOTTO.app`` là một bản KHÁC (ngày tạo
   khác) mà CÙNG phiên bản = người dùng tải lại → xóa dữ liệu cũ. Khác phiên bản = cập nhật → giữ.

Chỉ áp dụng cho bản đóng gói (py2app); chạy mã nguồn/kiểm thử (``CHOTTO_DATA_DIR``) không làm gì.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Final

from chotto import __version__, identity
from chotto.platforms.common import OWN_BUNDLE

_LOG = logging.getLogger(__name__)
_MARK: Final[str] = "install.json"
_GONE_S: Final[float] = 20.0
_POLL_S: Final[float] = 4.0
_KEYCHAIN_SERVICE: Final[str] = identity.MAC_KEYCHAIN_BYOK_SERVICE   # cùng chotto.mascot.ai._KEYCHAIN_SERVICE


def enabled() -> bool:
    """Bản CHOTTO.app thật (không phải chạy mã nguồn, không phải kiểm thử)."""
    return sys.platform == "darwin" and bool(getattr(sys, "frozen", False)) and not os.environ.get("CHOTTO_DATA_DIR")


def bundle_path() -> Path:
    """``…/CHOTTO.app`` (``sys.executable`` = ``CHOTTO.app/Contents/MacOS/python``)."""
    return Path(sys.executable).parent.parent.parent


def _stamp(bundle: Path) -> float | None:
    try:
        info = os.stat(bundle)
    except OSError:
        return None
    return float(getattr(info, "st_birthtime", info.st_ctime))


def leftover_paths() -> list[Path]:
    """Mọi chỗ CHOTTO để lại trên Mac (dữ liệu + bộ nhớ đệm hệ thống tạo theo bundle id)."""
    lib = Path.home() / "Library"
    return [
        lib / "Application Support" / identity.DATA_DIR_NAME,
        lib / "Caches" / OWN_BUNDLE,
        lib / "WebKit" / OWN_BUNDLE,
        lib / "HTTPStorages" / OWN_BUNDLE,
        lib / "Saved Application State" / f"{OWN_BUNDLE}.savedState",
        lib / "Preferences" / f"{OWN_BUNDLE}.plist",
    ]


def wipe() -> None:
    """Xóa sạch dữ liệu + khóa API riêng trong Keychain. Lỗi từng phần thì bỏ qua (xóa được bao nhiêu hay bấy nhiêu)."""
    for path in leftover_paths():
        try:
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path, ignore_errors=True)
            elif path.exists() or path.is_symlink():
                path.unlink()
        except OSError:
            pass
    try:
        subprocess.run(["/usr/bin/security", "delete-generic-password", "-a", "chotto", "-s", _KEYCHAIN_SERVICE],
                       capture_output=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        pass


def _data_root() -> Path:
    return Path.home() / "Library" / "Application Support" / identity.DATA_DIR_NAME


def check_reinstall() -> None:
    """Gọi sớm nhất lúc khởi động (trước khi mở file dữ liệu nào). Tải lại cùng phiên bản thì xóa dữ liệu cũ."""
    if not enabled():
        return
    stamp = _stamp(bundle_path())
    if stamp is None:
        return
    mark = _data_root() / _MARK
    try:
        old = json.loads(mark.read_text("utf-8"))
    except (OSError, ValueError):
        old = None
    if isinstance(old, dict) and old.get("version") == __version__ and old.get("stamp") != stamp:
        _LOG.warning("CHOTTO.app là bản cài lại: xóa dữ liệu cũ")
        wipe()
    try:
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(json.dumps({"stamp": stamp, "version": __version__}), "utf-8")
    except OSError:
        pass


def start_watchdog() -> None:
    """Agent: canh ``CHOTTO.app``; bị xóa thì dọn sạch rồi thoát. Mã cần dùng được nạp TRƯỚC (app đã xóa thì không import được)."""
    if not enabled():
        return
    from chotto import platforms   # nạp sẵn: lúc app bị xóa không đọc được file .py nữa
    from chotto.config import load_config

    bundle = bundle_path()

    def run() -> None:
        gone_since: float | None = None
        while True:
            time.sleep(_POLL_S)
            if (bundle / "Contents" / "Info.plist").exists():
                gone_since = None
                continue
            now = time.monotonic()
            if gone_since is None:
                gone_since = now
                continue
            if now - gone_since < _GONE_S:
                continue
            _LOG.warning("CHOTTO.app đã bị xóa: trả trình mở link, xóa dữ liệu, thoát")
            for step in (lambda: platforms.uninstall(dict(load_config())), platforms.disable_autostart):
                try:
                    step()
                except Exception:  # noqa: BLE001 - app đã mất, cố được bao nhiêu hay bấy nhiêu
                    pass
            wipe()
            os._exit(0)

    threading.Thread(target=run, name="chotto-selfclean", daemon=True).start()
