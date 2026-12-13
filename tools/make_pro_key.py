"""Tạo key Pro của CHOTTO (chạy trên máy người bán, không cần mạng).

    python tools/make_pro_key.py --init                  # MỘT lần duy nhất: tạo khóa ký, in khóa công khai
    python tools/make_pro_key.py "Nguyễn An, 13/12"      # tạo 1 key, ghi kèm ghi chú người mua
    python tools/make_pro_key.py "demo" -n 5             # tạo 5 key

Khóa bí mật nằm ở ``~/.chotto-license/pro_key.env`` (ngoài repo, không in ra). Ai có file này tự tạo được key Pro: hãy giữ kín
và sao lưu. Mất nó thì không tạo thêm key được, trừ khi đổi ``PRO_KEY_PUBLIC`` trong ``chotto/license.py`` (key cũ hết dùng được).
Key đã tạo được ghi vào ``~/.chotto-license/pro_keys.csv``.
"""
from __future__ import annotations

import argparse
import base64
import csv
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


def make_key(private_key_b64: str) -> str:
    """Một key mới, mã ngẫu nhiên."""
    payload = b"\x01" + secrets.token_bytes(5)
    signature = _ed25519_sign(_b64u_decode(private_key_b64), license.PRO_KEY_DOMAIN + payload)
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
    parser.add_argument("note", nargs="?", default="", help="ghi chú người mua")
    parser.add_argument("-n", type=int, default=1, help="số key cần tạo")
    parser.add_argument("--init", action="store_true", help="tạo khóa ký lần đầu")
    args = parser.parse_args(argv)
    if args.init:
        return init(folder)
    try:
        secret = (folder / "pro_key.env").read_text("utf-8").strip().removeprefix(_SECRET)
    except OSError:
        print("Chưa có khóa ký: chạy --init trước.", file=sys.stderr)
        return 2
    keys = [make_key(secret) for _ in range(args.n)]
    if not all(license.check_key(key).valid for key in keys):
        print("Khóa ký không khớp PRO_KEY_PUBLIC trong chotto/license.py: app sẽ từ chối key này.", file=sys.stderr)
        return 1
    with (folder / "pro_keys.csv").open("a", encoding="utf-8-sig" if not (folder / "pro_keys.csv").exists() else "utf-8", newline="") as file:
        csv.writer(file).writerows((time.strftime("%Y-%m-%d %H:%M"), args.note, key) for key in keys)
    print("\n".join(keys))
    return 0


if __name__ == "__main__":
    sys.exit(main())
