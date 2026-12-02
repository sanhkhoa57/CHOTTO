"""Tải engine ``llama-server`` (llama.cpp, MIT) cho bản cài Windows, để AI Local KHÔNG tải file .exe lúc chạy.

Chính sách Microsoft Store 10.2.2 cấm app tải mã thực thi về sau khi cài: engine phải nằm sẵn trong gói. Công cụ này
tải đúng một bản ghim cố định (kiểm SHA256), giải nén vào ``build/vendor/llama_engine`` (thư mục chứa ``llama-server.exe``
+ DLL + LICENSE). PyInstaller đóng thư mục này vào ``_internal/llama_engine`` (xem ``build_windows.bat``, ``build_msix.py``);
``chotto.mascot.local_ai.server_exe`` ưu tiên bản đóng gói.

Đổi phiên bản: sửa ``BUILD`` + ``SHA256`` (lấy trường ``digest`` của asset trong API release của GitHub), chạy lại.
Dùng: python tools/fetch_llama_engine.py
"""
from __future__ import annotations

import hashlib
import os
import shutil
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from chotto.mascot.local_ai import safe_extract  # noqa: E402

BUILD = "b12900"
ASSET = f"llama-{BUILD}-bin-win-cpu-x64.zip"
SHA256 = "a42bf47b04636cc41a7bde6f3c8da2ce42435d8d8f5403123dc172aaf64316cc"
URL = f"https://github.com/ggml-org/llama.cpp/releases/download/{BUILD}/{ASSET}"
LICENSE_URL = f"https://raw.githubusercontent.com/ggml-org/llama.cpp/{BUILD}/LICENSE"

VENDOR = ROOT / "build" / "vendor"
DEST = VENDOR / "llama_engine"
EXE = "llama-server.exe"


def _download(url: str, dest: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "CHOTTO-build"})
    with urllib.request.urlopen(request, timeout=120) as response, dest.open("wb") as out:  # noqa: S310 - https cố định
        shutil.copyfileobj(response, out, 1 << 20)


def _move_dir(src: Path, dst: Path) -> None:
    """Đổi tên thư mục; Windows Defender hay khóa tạm file .exe/.dll vừa giải nén nên thử lại, cuối cùng chép."""
    for _ in range(10):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            time.sleep(1)
    shutil.copytree(src, dst)


def main() -> int:
    # Luôn giải nén lại từ gói đã kiểm SHA256 (gói được giữ làm cache): không tin file .exe/.dll đã giải nén từ trước,
    # vì chúng có thể bị sửa giữa hai lần build.
    stamp = DEST / "SOURCE.txt"
    VENDOR.mkdir(parents=True, exist_ok=True)
    archive = VENDOR / ASSET
    if not archive.is_file() or hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        print(f"Tải {URL}")
        _download(URL, archive)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != SHA256:
        archive.unlink(missing_ok=True)
        print(f"SAI SHA256: {digest} (cần {SHA256})", file=sys.stderr)
        return 1
    staging = VENDOR / "llama_engine.new"
    if staging.exists():
        shutil.rmtree(staging)                     # xóa không được thì dừng: không giải nén chồng lên file cũ
    safe_extract(archive, staging)
    exe = next(staging.rglob(EXE), None)
    if exe is None:
        print(f"Gói không có {EXE}", file=sys.stderr)
        return 1
    license_cache = VENDOR / f"llama-{BUILD}-LICENSE"
    if not license_cache.is_file():
        _download(LICENSE_URL, license_cache)
    if DEST.exists():
        shutil.rmtree(DEST)                        # bị khóa (llama-server đang chạy) thì báo lỗi, không lồng bản mới vào bản cũ
    _move_dir(exe.parent, DEST)
    shutil.rmtree(staging, ignore_errors=True)
    if not (DEST / "LICENSE").is_file():
        shutil.copy2(license_cache, DEST / "LICENSE")
    stamp.write_text(f"{ASSET}\n{SHA256}\n", "utf-8")
    size = sum(p.stat().st_size for p in DEST.rglob("*") if p.is_file())
    print(f"Xong: {DEST} ({size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
