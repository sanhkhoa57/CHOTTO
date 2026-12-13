"""Tạo key Pro của CHOTTO (chạy trên máy người bán, không cần mạng).

    python tools/make_pro_key.py --init                  # MỘT lần duy nhất: tạo khóa ký, in khóa công khai
    python tools/make_pro_key.py 1A2B-3C4D-5E6F-7A8B "Nguyễn An"            # key 30 ngày cho máy có mã đó
    python tools/make_pro_key.py 1A2B-3C4D-5E6F-7A8B "Nguyễn An" --days 7

    python tools/make_pro_key.py --review            # key vĩnh viễn, MỌI máy: chỉ để đưa người duyệt Microsoft Store

Mã máy: người mua xem ở Chotto Launcher > Gói > Nhập key. Key chỉ chạy trên máy đó và hết hạn sau số ngày đã chọn.

Khóa bí mật nằm ở ``~/.chotto-license/pro_key.env`` (ngoài repo, không in ra). Ai có file này tự tạo được key Pro: hãy giữ kín
và sao lưu. Mất nó thì không tạo thêm key được, trừ khi đổi ``PRO_KEY_PUBLIC`` trong ``chotto/license.py`` (key cũ hết dùng được).
Key đã tạo được ghi vào ``~/.chotto-license/pro_keys.csv``.
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime
import re
import secrets
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from chotto import license  # noqa: E402
from Launcher.license_crypto import _b64u_decode, _ed25519_sign, generate_keypair  # noqa: E402

FOLDER = Path.home() / ".chotto-license"
_SECRET = "CHOTTO_PRO_KEY_PRIVATE="


def normalize_code(text: str) -> str:
    """Mã máy người mua gửi (có thể thiếu gạch, chữ thường) -> ``XXXX-XXXX-XXXX-XXXX``; ``""`` nếu không phải mã máy."""
    code = re.sub(r"[\s-]", "", text).upper()
    return "-".join(code[i:i + 4] for i in range(0, 16, 4)) if re.fullmatch(r"[0-9A-F]{16}", code) else ""


def make_key(private_key_b64: str, code: str, until: datetime.date) -> str:
    """Một key mới cho máy có mã ``code``, dùng được tới hết ngày ``until``."""
    days = (until - datetime.date(1970, 1, 1)).days
    payload = bytes([license.PRO_KEY_VERSION]) + days.to_bytes(2, "big") + secrets.token_bytes(3)
    signature = _ed25519_sign(_b64u_decode(private_key_b64), license.PRO_KEY_DOMAIN + payload + code.encode("ascii"))
    return license.PRO_KEY_PREFIX + base64.b32encode(payload + signature).decode("ascii")


def init(folder: Path) -> int:
    path = folder / "pro_key.env"
    if path.exists():
        print(f"{path} đã có. Tạo lại sẽ làm mọi key đã phát hết dùng được, nên dừng.", file=sys.stderr)
        return 2
    pair = generate_keypair()
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{_SECRET}{pair.private_key_b64}\n", "utf-8")
    path.chmod(0o600)
    print(f"Khóa bí mật: {path} (hãy sao lưu)\nPRO_KEY_PUBLIC = \"{pair.public_key_b64}\"")
    return 0


def main(argv: list[str] | None = None, folder: Path = FOLDER) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("code", nargs="?", default="", help="mã máy người mua gửi")
    parser.add_argument("note", nargs="?", default="", help="ghi chú người mua")
    parser.add_argument("--days", type=int, default=30, help="số ngày dùng được (mặc định 30)")
    parser.add_argument("--review", action="store_true", help="key vĩnh viễn cho mọi máy (người duyệt Store)")
    parser.add_argument("--init", action="store_true", help="tạo khóa ký lần đầu")
    args = parser.parse_args(argv)
    if args.init:
        return init(folder)
    code = license.ANY_PC if args.review else normalize_code(args.code)
    if not code or not 1 <= args.days <= 3660:
        print("Cần mã máy 16 ký tự (người mua xem ở Chotto Launcher > Gói) và số ngày từ 1 tới 3660.", file=sys.stderr)
        return 2
    try:
        secret = (folder / "pro_key.env").read_text("utf-8").strip().removeprefix(_SECRET)
    except OSError:
        print("Chưa có khóa ký: chạy --init trước.", file=sys.stderr)
        return 2
    until = datetime.date.today() + datetime.timedelta(days=args.days)
    if args.review:
        until = datetime.date(1970, 1, 1) + datetime.timedelta(days=license.FOREVER_DAYS)
        args.note = args.note or args.code or "Microsoft Store review"
    key = make_key(secret, code, until)
    if license._parse_key(key, code).reason != "ok":
        print("Khóa ký không khớp PRO_KEY_PUBLIC trong chotto/license.py: app sẽ từ chối key này.", file=sys.stderr)
        return 1
    log = folder / "pro_keys.csv"
    with log.open("a", encoding="utf-8" if log.exists() else "utf-8-sig", newline="") as file:
        csv.writer(file).writerow((time.strftime("%Y-%m-%d %H:%M"), args.note, key, code, until.isoformat()))
    print(f"{key}\n" + ("Key VĨNH VIỄN, chạy trên mọi máy: chỉ đưa người duyệt Store, đừng đăng công khai." if args.review
                      else f"Máy {code}, dùng được tới hết ngày {until:%d/%m/%Y}."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
