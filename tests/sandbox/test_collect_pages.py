"""tools/collect_pages.py với DB zero-day giả và fetcher giả. Không mạng."""
import gzip
import json
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import collect_pages  # noqa: E402

from chotto.sandbox.models import FetchError, FetchResult  # noqa: E402

PAGES = {
    "http://scam-a.top/": "<title>Vietcombank</title><p>Tài khoản của bạn bị khóa, xác minh ngay hôm nay</p>",
    # cùng một kit lừa đảo trên tên miền khác
    "http://scam-b.top/": "<title>Vietcombank</title><p>Tài khoản của bạn bị khóa, xác minh ngay hôm nay</p>",
    "http://dead.top/": "",
    "https://good.vn": "<title>Báo Tốt</title><p>Tin tức thời sự trong ngày, cập nhật liên tục mỗi giờ</p>",
}


class FakeSafeFetcher:
    def __init__(self, **kw: Any) -> None:
        pass

    def fetch(self, url: str, *, deadline: float | None = None) -> FetchResult:
        html = PAGES.get(url, "")
        if not html:
            return FetchResult(url, url, error=FetchError.TIMEOUT)
        return FetchResult(url, url, status=200, content_type="text/html", body=html.encode(), text=html)


class CollectPagesTest(unittest.TestCase):
    def test_end_to_end(self) -> None:
        orig = collect_pages.SafeFetcher
        collect_pages.SafeFetcher = FakeSafeFetcher  # type: ignore[assignment,misc]
        try:
            with tempfile.TemporaryDirectory() as d:
                db = Path(d) / "zd.db"
                con = sqlite3.connect(db)
                con.executescript("""
                    CREATE TABLE sightings(domain TEXT, source TEXT, first_seen REAL, baseline INTEGER);
                    CREATE TABLE verdicts(domain TEXT PRIMARY KEY, url TEXT, score INTEGER, level TEXT,
                                          reasons TEXT, first_seen REAL, baseline INTEGER);""")
                now = time.time()
                for dom, url, age in (("scam-a.top", "http://scam-a.top/", 600), ("scam-b.top", "scam-b.top/", 600),
                                      ("dead.top", "http://dead.top/", 600), ("old.top", "http://old.top/", 99999)):
                    con.execute("INSERT INTO verdicts VALUES(?,?,0,'SAFE','[]',?,0)", (dom, url, now - age))
                    con.execute("INSERT INTO sightings VALUES(?,?,?,0)", (dom, "ChongLuaDao", now - age))
                con.commit()
                con.close()
                lst = Path(d) / "benign.txt"
                lst.write_text("# web sạch\ngood.vn\n", encoding="utf-8")
                store = str(Path(d) / "pages.sqlite3")
                out = Path(d) / "out.jsonl.gz"
                self.assertEqual(collect_pages.main(["--store", store, "snap-phish", "--db", str(db)]), 0)
                self.assertEqual(collect_pages.main(["--store", store, "snap-benign", "--list", str(lst)]), 0)
                # chạy lại không tải lại
                self.assertEqual(collect_pages.main(["--store", store, "snap-phish", "--db", str(db)]), 0)
                self.assertEqual(collect_pages.main(["--store", store, "export", "--out", str(out)]), 0)
                rows = [json.loads(x) for x in gzip.open(out, "rt", encoding="utf-8")]
                self.assertEqual(sorted(r["label"] for r in rows), [0, 1])    # bỏ trùng kit, bỏ trang chết, bỏ cũ
                self.assertTrue(all(r["html"] for r in rows))
                self.assertEqual({r["source"] for r in rows if r["label"] == 1}, {"ChongLuaDao"})
        finally:
            collect_pages.SafeFetcher = orig  # type: ignore[misc]


if __name__ == "__main__":
    unittest.main()
