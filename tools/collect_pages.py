#!/usr/bin/env python3
"""Thu snapshot HTML để train model ngữ nghĩa của Tầng 4 (SB_SEMANTIC).

Trang lừa đảo sống rất ngắn (vài giờ), nên phải chụp NGAY khi tên miền vừa xuất hiện trong feed.
Script dùng lại DB của tools/zero_day_gap.py (đang chạy mỗi 30 phút) để biết tên miền mới, rồi tải trang
bằng SafeFetcher của sandbox (không JS, không cookie, chống SSRF).

Cách dùng (chạy từ thư mục gốc repo):
  python tools/collect_pages.py snap-phish --db zero_day.db --since-hours 2     # đặt chạy ngay sau zero_day_gap collect
  python tools/collect_pages.py snap-benign --list benign_urls.txt               # một URL mỗi dòng (web VN sạch)
  python tools/collect_pages.py status
  python tools/collect_pages.py export --out pages_vn.jsonl.gz                   # upload lên Kaggle làm dataset

Dữ liệu nằm ở --store (mặc định data/pages.sqlite3), để NGOÀI git. Chỉ dùng thư viện chuẩn + chotto.sandbox.
Nhãn từ feed có nhiễu (trang đã bị gỡ, trang đỗ tên miền...). Notebook train sẽ lọc thêm.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sqlite3
import sys
import time
from collections.abc import Iterable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from chotto.sandbox.fetcher import FetchLimits, SafeFetcher  # noqa: E402
from chotto.sandbox.semantic.page_text import TEXT_VERSION, build_text  # noqa: E402

MIN_TEXT = 40


def store_connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS pages(
            url TEXT PRIMARY KEY, final_url TEXT, label INTEGER, source TEXT, fetched_at REAL,
            status INTEGER, error TEXT, text_sha TEXT, html_gz BLOB);
        CREATE INDEX IF NOT EXISTS ix_label ON pages(label);
        """
    )
    return con


def snap(con: sqlite3.Connection, fetcher: SafeFetcher, items: Iterable[tuple[str, int, str]]) -> tuple[int, int]:
    ok = fail = 0
    for url, label, source in items:
        if con.execute("SELECT 1 FROM pages WHERE url=?", (url,)).fetchone():
            continue
        r = fetcher.fetch(url)
        html = r.text or ""
        text = build_text(html) if html else ""
        good = r.error is None and r.status == 200 and len(text) >= MIN_TEXT
        con.execute(
            "INSERT OR REPLACE INTO pages VALUES(?,?,?,?,?,?,?,?,?)",
            (url, r.final_url, label, source, time.time(), r.status, r.error.value if r.error else None,
             hashlib.sha256(text.encode()).hexdigest() if good else None,
             gzip.compress(html.encode("utf-8", "replace")) if good else None))
        con.commit()
        ok += good
        fail += not good
    return ok, fail


def cmd_snap_phish(a: argparse.Namespace) -> int:
    zd = sqlite3.connect(a.db)
    since = time.time() - a.since_hours * 3600
    rows = zd.execute(
        "SELECT v.url, GROUP_CONCAT(s.source) FROM verdicts v JOIN sightings s ON s.domain=v.domain "
        "WHERE v.first_seen >= ? AND v.baseline=0 GROUP BY v.domain LIMIT ?", (since, a.limit)).fetchall()
    zd.close()
    items = []
    for url, sources in rows:
        u = url if "://" in url else "http://" + url
        items.append((u, 1, sources or ""))
    con = store_connect(Path(a.store))
    ok, fail = snap(con, SafeFetcher(limits=FetchLimits(deadline_s=a.timeout)), items)
    con.close()
    print(f"lừa đảo: {len(items)} URL mới, chụp được {ok}, lỗi/trống {fail}")
    return 0


def cmd_snap_benign(a: argparse.Namespace) -> int:
    urls = [ln.strip() for ln in Path(a.list).read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")]
    items = [(u if "://" in u else "https://" + u, 0, a.source) for u in urls[: a.limit]]
    con = store_connect(Path(a.store))
    ok, fail = snap(con, SafeFetcher(limits=FetchLimits(deadline_s=a.timeout)), items)
    con.close()
    print(f"sạch: {len(items)} URL, chụp được {ok}, lỗi/trống {fail}")
    return 0


def cmd_status(a: argparse.Namespace) -> int:
    con = store_connect(Path(a.store))
    for label, name in ((1, "lừa đảo"), (0, "sạch")):
        total, good, uniq = con.execute(
            "SELECT COUNT(*), COUNT(html_gz), COUNT(DISTINCT text_sha) FROM pages WHERE label=?", (label,)).fetchone()
        print(f"{name:8}: {total} URL, {good} trang dùng được, {uniq} nội dung khác nhau")
    con.close()
    return 0


def cmd_export(a: argparse.Namespace) -> int:
    con = store_connect(Path(a.store))
    seen: set[str] = set()
    n = 0
    with gzip.open(a.out, "wt", encoding="utf-8") as f:
        for url, final, label, source, ts, sha, blob in con.execute(
                "SELECT url, final_url, label, source, fetched_at, text_sha, html_gz FROM pages "
                "WHERE html_gz IS NOT NULL ORDER BY fetched_at"):
            if sha in seen:   # bỏ trang trùng nội dung (cùng một kit lừa đảo dựng nhiều tên miền)
                continue
            seen.add(sha)
            f.write(json.dumps({"url": url, "final_url": final, "label": label, "source": source,
                                "fetched_at": ts, "text_version": TEXT_VERSION,
                                "html": gzip.decompress(blob).decode("utf-8", "replace")}, ensure_ascii=False) + "\n")
            n += 1
    con.close()
    print(f"đã xuất {n} trang (đã bỏ trùng) vào {a.out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default="data/pages.sqlite3")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("snap-phish")
    p.add_argument("--db", default="zero_day.db")
    p.add_argument("--since-hours", type=float, default=2.0)
    p.add_argument("--limit", type=int, default=500)
    p.add_argument("--timeout", type=float, default=8.0)
    p.set_defaults(fn=cmd_snap_phish)
    b = sub.add_parser("snap-benign")
    b.add_argument("--list", required=True)
    b.add_argument("--source", default="benign-list")
    b.add_argument("--limit", type=int, default=20000)
    b.add_argument("--timeout", type=float, default=8.0)
    b.set_defaults(fn=cmd_snap_benign)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    e = sub.add_parser("export")
    e.add_argument("--out", default="pages_vn.jsonl.gz")
    e.set_defaults(fn=cmd_export)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    return int(a.fn(a))


if __name__ == "__main__":
    sys.exit(main())
