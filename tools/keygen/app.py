"""Cửa sổ tạo key Pro cho người bán: nhập mã máy -> ra key.

Bộ cài KHÔNG chứa khóa ký. Lần đầu người bán chọn file ``pro_key.env``; khóa được mã hóa DPAPI ở
``%APPDATA%\\ChottoKeygen\\secret.bin`` (chỉ tài khoản Windows đó giải được). Ai có file khóa đều tạo được key không giới hạn.
"""
from __future__ import annotations

import base64
import csv
import datetime
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import webview  # noqa: E402

from chotto import license  # noqa: E402
from chotto.platforms import dpapi  # noqa: E402
from tools.make_pro_key import _SECRET, FOLDER, make_key, normalize_code  # noqa: E402

STORE = Path(os.environ.get("APPDATA", str(Path.home()))) / "ChottoKeygen" / "secret.bin"
_ENTROPY = b"CHOTTO keygen v1"
# Bản đóng gói: ui.html + logo.png nằm trong _internal/ui
UI = Path(getattr(sys, "_MEIPASS", "")) / "ui" if getattr(sys, "frozen", False) else Path(__file__).resolve().parent


def check_secret(text: str) -> str:
    """Nội dung ``pro_key.env`` -> khóa bí mật; ``""`` nếu không khớp khóa công khai trong app."""
    secret = text.strip().removeprefix(_SECRET)
    probe = "0000-0000-0000-0000"
    try:
        key = make_key(secret, probe, datetime.date.today())
        return secret if license._parse_key(key, probe).reason == "ok" else ""
    except Exception:  # file bất kỳ người dùng chọn: sai định dạng nào cũng chỉ là "không đúng khóa"
        return ""


def create(secret: str, code: str, note: str, days: int, folder: Path = FOLDER) -> tuple[str, datetime.date]:
    """Tạo key cho máy ``code`` (đã chuẩn hóa) và ghi vào sổ ``pro_keys.csv``."""
    until = datetime.date.today() + datetime.timedelta(days=days)
    key = make_key(secret, code, until)
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / "pro_keys.csv"
    with log.open("a", encoding="utf-8" if log.exists() else "utf-8-sig", newline="") as file:
        csv.writer(file).writerow((time.strftime("%Y-%m-%d %H:%M"), note, key, code, until.isoformat()))
    return key, until


def load_secret() -> str:
    try:
        return check_secret(dpapi.unprotect(STORE.read_bytes(), _ENTROPY).decode("utf-8"))
    except (OSError, UnicodeDecodeError):
        return ""


def import_secret(path: Path) -> str:
    """Đọc file khóa người bán chọn, lưu bản mã hóa; ``""`` nếu không đúng khóa của CHOTTO."""
    try:
        secret = check_secret(path.read_text("utf-8"))
        if secret:
            STORE.parent.mkdir(parents=True, exist_ok=True)
            STORE.write_bytes(dpapi.protect(secret.encode("utf-8"), _ENTROPY))
    except (OSError, UnicodeDecodeError):
        return ""
    return secret


class Api:
    """Cầu nối cho ui.html. Khóa bí mật chỉ ở phía Python, không bao giờ gửi sang trang."""

    def __init__(self) -> None:
        self._secret = load_secret()

    def state(self) -> dict[str, object]:
        return {"ready": bool(self._secret)}

    def pick(self) -> dict[str, object]:
        paths = webview.windows[0].create_file_dialog(webview.FileDialog.OPEN,
                                                      file_types=("Khóa ký (*.env)", "Tất cả (*.*)"))
        if not paths:
            return {"ready": bool(self._secret)}
        secret = import_secret(Path(paths[0]))
        if not secret:
            return {"ready": bool(self._secret), "error": "File này không phải khóa ký của CHOTTO."}
        self._secret = secret
        return {"ready": True}

    def create(self, code: str, note: str, days: int) -> dict[str, object]:
        code = normalize_code(str(code))
        if not self._secret or not code or not isinstance(days, int) or not 1 <= days <= 366:
            return {"error": "Kiểm tra lại mã máy và số ngày."}
        try:
            key, until = create(self._secret, code, str(note).strip(), days)
        except OSError:
            return {"error": "Không ghi được sổ key. Đóng file pro_keys.csv rồi thử lại."}
        return {"key": key, "code": code, "until": f"{until:%d/%m/%Y}"}


def page() -> str:
    logo = base64.b64encode((UI / "logo.png").read_bytes()).decode("ascii")
    return (UI / "ui.html").read_text("utf-8").replace("__LOGO__", "data:image/png;base64," + logo)


def main() -> None:
    webview.create_window("CHOTTO Keygen", html=page(), js_api=Api(), width=480, height=780, min_size=(420, 560),
                          background_color="#f4f5f7")
    webview.start()


if __name__ == "__main__":
    main()
