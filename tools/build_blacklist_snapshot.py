"""Dựng sẵn danh sách đen để đóng vào bộ cài, cho máy cài mới chặn được ngay (không phải chờ ~1,5 phút tải + dựng).

Tải các nguồn trong ``rules.json`` y như app (``tier1.update_from_sources``, cùng luật lọc tên miền tin cậy), trong một
thư mục dữ liệu tạm, rồi chép ``blacklist.db`` + ``blacklist.fp`` vào ``build/vendor/blacklist_snapshot``. Bộ cài đóng
thư mục này vào ``chotto/data/blacklist_snapshot`` (``build_msix.py``, ``build_windows.bat``); ``tier1.Blacklist`` chép
nó sang thư mục dữ liệu ở lần chạy đầu. App vẫn tự tải bản mới sau 10 giây, bản này chỉ lấp khoảng chờ đó.

KHÔNG đặt bản này vào ``chotto/data`` của repo: file lớn (~18 MB), và test/sinh vector cần thư mục dữ liệu trống.

Một nguồn lỗi = dừng (không đóng bản thiếu nguồn). Bản dựng dưới ``--max-age-hours`` giờ trước thì dùng lại.
Dùng: python tools/build_blacklist_snapshot.py [--max-age-hours 12]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
import urllib.request
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "build" / "vendor" / "blacklist_snapshot"
MIN_ENTRIES = 100_000          # ít hơn = nguồn trả về bất thường, đừng đóng vào bộ cài
# Mức tối thiểu từng nguồn (2026-12-15: ~393k và ~16k). Nguồn trả 200 mà cụt thì app tự chặn bằng shrink guard so với danh
# sách đang có; ở đây thư mục tạm chỉ có seed nên phải tự kiểm. Nguồn mới chưa ghi ở đây: ít nhất 1 mục.
SOURCE_MIN = {"Phishing.Database": 150_000, "malware-filter phishing-filter": 4_000}
SHRINK_RATIO = 0.5             # = tier1._SHRINK_GUARD_RATIO: so với bản dựng trước
REQUIRED = ("blacklist.db", "blacklist.fp", "NOTICE.txt", "LICENSE-Phishing.Database.txt")
PHISHING_DATABASE_LICENSE = "https://raw.githubusercontent.com/Phishing-Database/Phishing.Database/master/LICENSE"
NOTICE = """CHOTTO bundled blacklist snapshot
=================================
Built {date} with tools/build_blacklist_snapshot.py ({count} entries). CHOTTO replaces it with a fresh
download shortly after the first start; it only covers the first minutes after installation.

The data in blacklist.db / blacklist.fp is a merged and filtered (domains of trusted brands, URL shorteners
and public suffixes removed; entries normalised and hashed) compilation of:

- Phishing.Database, https://github.com/Phishing-Database/Phishing.Database
  MIT License, full text in LICENSE-Phishing.Database.txt
- malware-filter phishing-filter, https://gitlab.com/malware-filter/phishing-filter
  (aggregates OpenPhish, PhishTank and IPThreat feeds)
  Creative Commons Attribution-ShareAlike 4.0, https://creativecommons.org/licenses/by-sa/4.0/

This compilation is shared under CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/).
It is separate from CHOTTO's own code, which stays under the MIT License (see LICENSE).
"""


def _inputs_digest() -> str:
    """Băm những gì quyết định nội dung danh sách: đổi luật lọc/seed/định dạng thì không dùng lại bản cũ."""
    from chotto.tier1 import _FP_VERSION, _SCHEMA_VERSION

    digest = hashlib.sha256(f"{_SCHEMA_VERSION}|{_FP_VERSION}|".encode())
    for name in ("rules.json", "blacklist.seed.txt", "public_suffix_list.dat"):
        digest.update((ROOT / "chotto" / "data" / name).read_bytes())
    for module in ("tier1.py", "core/url.py", "core/psl.py", "util.py"):
        digest.update((ROOT / "chotto" / module).read_bytes())
    return digest.hexdigest()


def _validate(folder: Path) -> int:
    """Kiểm bản dựng y như ``tier1.Blacklist._install_snapshot`` sẽ kiểm lúc cài; trả về số mục.

    Raises:
        ValueError: Thiếu file, hỏng, lệch định dạng hoặc quá ít mục.
    """
    from chotto.tier1 import _SCHEMA_VERSION, Fingerprints

    missing = [n for n in REQUIRED if not (folder / n).is_file()]
    if missing:
        raise ValueError(f"thiếu {missing}")
    try:
        with closing(sqlite3.connect(folder / "blacklist.db")) as con:
            meta = {str(k): str(v) for k, v in con.execute("SELECT key, value FROM meta")}
            rows = int(con.execute("SELECT count(*) FROM bl").fetchone()[0])
    except sqlite3.Error as exc:
        raise ValueError(f"blacklist.db hỏng: {exc}") from exc
    if meta.get("schema_version") != _SCHEMA_VERSION or meta.get("entry_count") != str(rows):
        raise ValueError("blacklist.db khác định dạng hoặc lệch số mục")
    if rows < MIN_ENTRIES:
        raise ValueError(f"chỉ có {rows} mục (cần ≥ {MIN_ENTRIES})")
    if Fingerprints.load((folder / "blacklist.fp").read_bytes()).key_digest.hex() != meta.get("keys_sha256"):
        raise ValueError("blacklist.fp lệch với blacklist.db")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--max-age-hours", type=float, default=12.0, help="dùng lại bản dựng trẻ hơn số giờ này (0 = luôn dựng)")
    parser.add_argument("--allow-shrink", action="store_true", help="chấp nhận bản mới nhỏ hơn một nửa bản trước")
    args = parser.parse_args()

    DEST.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="blacklist_snapshot.", dir=DEST.parent) as work:
        os.environ["CHOTTO_DATA_DIR"] = work                 # trước khi import chotto: không đụng dữ liệu thật của máy
        sys.path.insert(0, str(ROOT))
        from chotto.config import load_rules
        from chotto.tier1 import _SNAPSHOT_DIR, update_from_sources

        if _SNAPSHOT_DIR != DEST.name:
            print(f"Tên thư mục lệch với tier1._SNAPSHOT_DIR ({_SNAPSHOT_DIR})", file=sys.stderr)
            return 1
        inputs = _inputs_digest()
        previous = 0
        try:
            previous = _validate(DEST)
            build = json.loads((DEST / "BUILD.json").read_text("utf-8"))
            age_h = (time.time() - float(build["built_at"])) / 3600
            if build.get("inputs") == inputs and 0 <= age_h < args.max_age_hours:
                print(f"Dùng lại {DEST} ({previous} mục, dựng {age_h:.1f} giờ trước)")
                return 0
        except (OSError, ValueError, KeyError, TypeError) as exc:
            if DEST.exists():
                print(f"Không dùng lại bản cũ ({exc}), dựng mới")

        errors: list[str] = []
        per_source: dict[str, int] = {}

        def log(line: str) -> None:
            print(line)
            if "[LỖI]" in line:
                errors.append(line)
            if (match := re.match(r"\s*\[OK\] (.+): (\d+) mục$", line)) is not None:
                per_source[match.group(1)] = int(match.group(2))

        rules = load_rules()
        count = update_from_sources(rules, timeout=60.0, log=log)
        names = [str(s.get("name")) for s in rules.get("blacklist_sources", []) if isinstance(s, dict)]
        short = {n: per_source.get(n, 0) for n in names if per_source.get(n, 0) < SOURCE_MIN.get(n, 1)}
        problems = []
        if errors or short:
            problems.append(f"nguồn lỗi/hụt: {errors or short}")       # nguồn trả 200 nhưng cụt cũng tính là lỗi
        if count < MIN_ENTRIES:
            problems.append(f"{count} mục (cần ≥ {MIN_ENTRIES})")
        if previous and count < SHRINK_RATIO * previous and not args.allow_shrink:
            problems.append(f"{count} mục, chưa tới {SHRINK_RATIO:.0%} bản trước ({previous}); chắc thì thêm --allow-shrink")
        if problems:
            print("Không đóng bản này: " + "; ".join(problems), file=sys.stderr)
            return 1
        staging = DEST.with_name(DEST.name + ".new")
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir()
        for name in ("blacklist.db", "blacklist.fp"):
            shutil.copy2(Path(work) / name, staging / name)
        # Đóng kèm dữ liệu = phân phối lại: MIT đòi kèm nguyên văn giấy phép, CC BY-SA đòi ghi nguồn + giấy phép + nêu thay đổi.
        try:
            request = urllib.request.Request(PHISHING_DATABASE_LICENSE, headers={"User-Agent": "CHOTTO-build"})
            with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - https cố định
                mit = response.read(64 * 1024).decode("utf-8")
        except OSError as exc:
            print(f"Không tải được giấy phép Phishing.Database: {exc}", file=sys.stderr)
            return 1
        if "MIT License" not in mit and "Permission is hereby granted" not in mit:
            print("Giấy phép Phishing.Database không còn là MIT: kiểm tra lại trước khi đóng kèm", file=sys.stderr)
            return 1
        (staging / "LICENSE-Phishing.Database.txt").write_text(mit, "utf-8")
        (staging / "NOTICE.txt").write_text(NOTICE.format(date=time.strftime("%Y-%m-%d"), count=count), "utf-8")
        (staging / "BUILD.json").write_text(json.dumps({"built_at": time.time(), "inputs": inputs, "count": count,
                                                        "sources": per_source}), "utf-8")
        try:
            _validate(staging)
        except ValueError as exc:
            print(f"Bản vừa dựng không hợp lệ: {exc}", file=sys.stderr)
            return 1
        if DEST.exists():
            shutil.rmtree(DEST)
        os.replace(staging, DEST)
    size = sum(p.stat().st_size for p in DEST.iterdir())
    print(f"Xong: {DEST} ({count} mục, {size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
