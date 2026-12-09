#!/usr/bin/env python3
"""Thu snapshot HTML để train model ngữ nghĩa của Tầng 4 (SB_SEMANTIC).

Trang lừa đảo sống rất ngắn (vài giờ), nên phải chụp NGAY khi tên miền vừa xuất hiện trong feed.
Script dùng lại DB của tools/zero_day_gap.py (đang chạy mỗi 30 phút) để biết tên miền mới, rồi tải trang
bằng SafeFetcher của sandbox (không JS, không cookie, chống SSRF).

Cách dùng (chạy từ thư mục gốc repo):
  python tools/collect_pages.py snap-phish --db zero_day.db --since-hours 2     # đặt chạy ngay sau zero_day_gap collect
  python tools/collect_pages.py snap-benign --list benign_urls.txt               # một URL mỗi dòng (web VN sạch)
  python tools/collect_pages.py snap-list --label 1 --group phish --source clv --url https://.../blacklist.txt
                                                                               # danh sách đen dạng txt/hosts (vd. ChốngLừaĐảo)
  python tools/collect_pages.py snap-sitemap --sites vn_sites.txt --per-site 10  # TRANG CON của web VN qua sitemap
  python tools/collect_pages.py snap-sitemap --sites bao.txt --path-filter "lua-dao|canh-bao" --group hn_article
  python tools/collect_pages.py snap-benign --list login_that.txt --group hn_login        # hard negative theo nhóm
  python tools/collect_pages.py snap-urlscan --domains dead.txt                  # lấy lại DOM trang đã chết từ urlscan.io
  python tools/collect_pages.py watch-ct --hours 6                               # tên miền mới có chứng chỉ chứa
                                                                               # tên thương hiệu (crt.sh) -> ứng viên
  python tools/collect_pages.py status
  python tools/collect_pages.py export --out pages_vn.jsonl.gz                   # upload lên Kaggle làm dataset

Dữ liệu nằm ở --store (mặc định data/pages.sqlite3), để NGOÀI git. Chỉ dùng thư viện chuẩn + chotto.sandbox.
Nhãn từ feed có nhiễu (trang đã bị gỡ, trang đỗ tên miền...). Notebook train sẽ lọc thêm.

Nhóm (cột grp) dùng cho bộ đánh giá tools/semantic_eval.py:
  phish            lừa đảo (kịch bản cụ thể do semantic_eval tự đoán, người duyệt lại)
  hn_article       hard negative: bài viết VỀ lừa đảo (chuyên mục cảnh báo trên báo)
  hn_login         hard negative: trang đăng nhập THẬT (ngân hàng, ví, dịch vụ công)
  hn_promo         hard negative: khuyến mãi, flash sale, sự kiện game chính chủ
  vn_page          trang con bình thường (bài báo, sản phẩm, blog, diễn đàn)
  vn_home          trang chủ
  ct_candidate     tên miền mới từ Certificate Transparency, CHƯA xác minh (label = -1, không xuất khi export)
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import random
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from collections.abc import Iterable, Sequence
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
    cols = {r[1] for r in con.execute("PRAGMA table_info(pages)")}
    if "grp" not in cols:
        con.execute("ALTER TABLE pages ADD COLUMN grp TEXT")
    if "is_home" not in cols:
        con.execute("ALTER TABLE pages ADD COLUMN is_home INTEGER")
    con.commit()
    return con


def is_home(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    return parts.path in ("", "/", "/index.html", "/index.php", "/vi", "/vi/", "/en", "/en/") and not parts.query


Item = tuple[str, int, str] | tuple[str, int, str, str | None]


def snap(con: sqlite3.Connection, fetcher: SafeFetcher, items: Iterable[Item]) -> tuple[int, int]:
    ok = fail = 0
    for it in items:
        url, label, source = it[0], it[1], it[2]
        grp = it[3] if len(it) > 3 else None
        if con.execute("SELECT 1 FROM pages WHERE url=?", (url,)).fetchone():
            continue
        r = fetcher.fetch(url)
        html = r.text or ""
        text = build_text(html) if html else ""
        good = r.error is None and r.status == 200 and len(text) >= MIN_TEXT
        if grp is None:
            grp = ("phish" if label == 1 else "vn_home" if is_home(r.final_url or url) else "vn_page")
        con.execute(
            "INSERT OR REPLACE INTO pages(url, final_url, label, source, fetched_at, status, error, text_sha, html_gz,"
            " grp, is_home) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (url, r.final_url, label, source, time.time(), r.status, r.error.value if r.error else None,
             hashlib.sha256(text.encode()).hexdigest() if good else None,
             gzip.compress(html.encode("utf-8", "replace")) if good else None, grp,
             int(is_home(r.final_url or url))))
        con.commit()
        ok += good
        fail += not good
    return ok, fail


def cmd_snap_phish(a: argparse.Namespace) -> int:
    zd = sqlite3.connect(a.db)
    since = time.time() - a.since_hours * 3600
    rows = zd.execute(
        "SELECT MIN(url), GROUP_CONCAT(source) FROM sightings "
        "WHERE first_seen >= ? AND baseline=0 GROUP BY domain ORDER BY MAX(first_seen) DESC LIMIT ?",
        (since, a.limit)).fetchall()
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
    items: list[Item] = [(u if "://" in u else "https://" + u, 0, a.source, a.group) for u in urls[: a.limit]]
    con = store_connect(Path(a.store))
    ok, fail = snap(con, SafeFetcher(limits=FetchLimits(deadline_s=a.timeout)), items)
    con.close()
    print(f"sạch: {len(items)} URL, chụp được {ok}, lỗi/trống {fail}")
    return 0


_HOST_RE = re.compile(r"^[a-z0-9.-]+\.[a-z]{2,}$")


def parse_list_lines(lines: Iterable[str]) -> list[str]:
    """Danh sách đen dạng txt: URL, tên miền trần, hoặc kiểu hosts ("0.0.0.0 ten.mien"). Trả URL, đã bỏ trùng."""
    out: list[str] = []
    seen: set[str] = set()
    for raw in lines:
        ln = raw.split("#", 1)[0].strip()
        if not ln or ln.startswith("!"):
            continue
        tok = ln.split()
        cand = tok[1] if len(tok) >= 2 and tok[0] in ("0.0.0.0", "127.0.0.1", "::") else tok[0]
        cand = cand.strip().strip("|^").lower()
        if "://" in cand:
            u = cand
        elif _HOST_RE.match(cand.split("/", 1)[0]):
            u = "http://" + cand
        else:
            continue
        host = urllib.parse.urlsplit(u).hostname or ""
        if not host or host in ("localhost", "0.0.0.0") or host in seen:
            continue
        seen.add(host)
        out.append(u)
    return out


_XML_FETCHER: list[SafeFetcher] = []


def _fetch_text(fetcher: SafeFetcher, url: str) -> str:
    """Tải robots.txt / sitemap XML / danh sách txt (fetcher của app không đọc body XML)."""
    if not _XML_FETCHER:
        _XML_FETCHER.append(SafeFetcher(limits=FetchLimits(
            deadline_s=20.0, max_body=8 * 1024 * 1024, max_raw=10 * 1024 * 1024,
            extra_text_types=frozenset({"application/xml", "text/xml", "application/rss+xml"}))))
    r = _XML_FETCHER[0].fetch(url)
    if r.error is not None or r.status != 200:
        return ""
    if r.text is not None:
        return r.text
    return r.body.decode("utf-8", "replace")


def cmd_snap_list(a: argparse.Namespace) -> int:
    fetcher = SafeFetcher(limits=FetchLimits(deadline_s=a.timeout))
    lines: list[str] = []
    if a.file:
        lines += Path(a.file).read_text(encoding="utf-8", errors="replace").splitlines()
    for u in a.url or []:
        lines += _fetch_text(SafeFetcher(limits=FetchLimits(deadline_s=30.0)), u).splitlines()
    urls = parse_list_lines(lines)
    random.Random(a.seed).shuffle(urls)          # danh sách thường xếp theo thời gian: lấy mẫu rải đều
    items: list[Item] = [(u, a.label, a.source, a.group) for u in urls[: a.limit]]
    con = store_connect(Path(a.store))
    ok, fail = snap(con, fetcher, items)
    con.close()
    print(f"{a.source}: {len(urls)} tên miền trong danh sách, thử {len(items)}, chụp được {ok}, lỗi/trống {fail}")
    return 0


_LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.I)


def parse_sitemap(xml: str) -> tuple[list[str], list[str]]:
    """(sitemap con, URL trang) từ một sitemap hoặc sitemap index."""
    locs = [x.replace("&amp;", "&") for x in _LOC.findall(xml)]
    if "<sitemapindex" in xml[:2000].lower():
        return locs, []
    return [], locs


def sitemap_pages(fetcher: SafeFetcher, site: str, max_children: int = 4, seed: int = 0) -> list[str]:
    base = site if "://" in site else "https://" + site
    base = base.rstrip("/")
    roots: list[str] = []
    for ln in _fetch_text(fetcher, base + "/robots.txt").splitlines():
        if ln.lower().startswith("sitemap:"):
            roots.append(ln.split(":", 1)[1].strip())
    roots = roots or [base + "/sitemap.xml"]
    pages: list[str] = []
    for root in roots[:3]:
        children, urls = parse_sitemap(_fetch_text(fetcher, root))
        pages += urls
        # sitemap index có thể có hàng nghìn sitemap con (theo ngày): lấy 2 cái đầu + ngẫu nhiên phần còn lại
        pick = children[:2] + random.Random(seed).sample(children[2:], max(0, min(max_children - 2, len(children) - 2)))
        for child in pick:
            pages += parse_sitemap(_fetch_text(fetcher, child))[1]
    host = urllib.parse.urlsplit(base).hostname or ""
    return [u for u in pages if (urllib.parse.urlsplit(u).hostname or "").endswith(host.removeprefix("www."))
            and not is_home(u)]


def cmd_snap_sitemap(a: argparse.Namespace) -> int:
    fetcher = SafeFetcher(limits=FetchLimits(deadline_s=a.timeout))
    sites = [ln.strip() for ln in Path(a.sites).read_text(encoding="utf-8").splitlines()
             if ln.strip() and not ln.startswith("#")]
    rng = random.Random(a.seed)
    con = store_connect(Path(a.store))
    tot_ok = tot_fail = 0
    for site in sites[: a.limit]:
        pages = sitemap_pages(fetcher, site, a.children, a.seed)
        if a.path_filter:
            rx = re.compile(a.path_filter, re.I)
            pages = [u for u in pages if rx.search(urllib.parse.urlsplit(u).path)]
        pick = rng.sample(pages, min(a.per_site, len(pages)))
        ok, fail = snap(con, fetcher, [(u, 0, f"sitemap:{site}", a.group) for u in pick])
        tot_ok, tot_fail = tot_ok + ok, tot_fail + fail
        print(f"{site}: sitemap có {len(pages)} trang con, chụp {ok}/{len(pick)}")
    con.close()
    print(f"tổng: chụp được {tot_ok}, lỗi/trống {tot_fail}")
    return 0


def _urlscan_get(url: str, key: str | None) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "chotto-research", **({"API-Key": key} if key else {})})
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - host cố định urlscan.io
        return bytes(resp.read(4 * 1024 * 1024))


def cmd_snap_urlscan(a: argparse.Namespace) -> int:
    """Trang lừa đảo chết sau vài giờ: lấy lại DOM đã được urlscan.io chụp. DOM có thể 404 nếu urlscan không lưu."""
    key = os.environ.get("URLSCAN_API_KEY")
    domains = [urllib.parse.urlsplit(u).hostname or "" for u in
               parse_list_lines(Path(a.domains).read_text(encoding="utf-8").splitlines())]
    con = store_connect(Path(a.store))
    ok = miss = 0
    for d in domains[: a.limit]:
        q = urllib.parse.quote(f"page.domain:{d}")
        try:
            res = json.loads(_urlscan_get(f"https://urlscan.io/api/v1/search/?q={q}&size=3", key))
        except Exception as exc:  # mạng, 429 hết hạn mức…
            print(f"{d}: tìm lỗi {exc}")
            miss += 1
            time.sleep(a.sleep)
            continue
        got = False
        for r in res.get("results", []):
            uuid, page_url = r.get("_id") or r.get("task", {}).get("uuid"), r.get("page", {}).get("url", "")
            if not uuid or not page_url or con.execute("SELECT 1 FROM pages WHERE url=?", (page_url,)).fetchone():
                continue
            try:
                html = _urlscan_get(f"https://urlscan.io/dom/{uuid}/", key).decode("utf-8", "replace")
            except Exception:
                continue
            text = build_text(html)
            if len(text) < MIN_TEXT:
                continue
            con.execute(
                "INSERT OR REPLACE INTO pages(url, final_url, label, source, fetched_at, status, error, text_sha,"
                " html_gz, grp, is_home) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (page_url, page_url, a.label, f"urlscan:{uuid}", time.time(), 200, None,
                 hashlib.sha256(text.encode()).hexdigest(), gzip.compress(html.encode("utf-8", "replace")),
                 a.group, int(is_home(page_url))))
            con.commit()
            got = True
            break
        ok += got
        miss += not got
        time.sleep(a.sleep)
    con.close()
    print(f"urlscan: {ok} tên miền lấy được DOM, {miss} không có")
    return 0


DEFAULT_CT_KEYWORDS = ("vcb", "vietcombank", "mbbank", "techcombank", "vietinbank", "bidv", "agribank", "tpbank",
                       "momo", "zalopay", "shopee", "lazada", "garena", "freefire", "lienquan", "nhanqua",
                       "hoantien", "dichvucong", "vneid", "evn", "viettel")


def filter_ct_rows(rows: Sequence[dict[str, object]], since: float, official: Iterable[str]) -> list[str]:
    """Tên miền từ kết quả crt.sh: chứng chỉ cấp sau `since`, bỏ tên miền chính chủ và wildcard."""
    from datetime import datetime, timezone
    off = tuple(o.lower() for o in official)
    out: list[str] = []
    for r in rows:
        try:
            nb = datetime.fromisoformat(str(r.get("not_before", ""))).replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            continue
        if nb < since:
            continue
        for name in str(r.get("name_value", "")).lower().split("\n"):
            name = name.strip().removeprefix("*.")
            if not _HOST_RE.match(name) or any(name == o or name.endswith("." + o) for o in off):
                continue
            if name not in out:
                out.append(name)
    return out


def cmd_watch_ct(a: argparse.Namespace) -> int:
    """Ứng viên từ Certificate Transparency (crt.sh). CHƯA xác minh: label -1, nhóm ct_candidate, người duyệt sau."""
    from chotto.sandbox.table import load_table
    official = [d for doms in load_table().brand_domains.values() for d in doms]
    since = time.time() - a.hours * 3600
    names: list[str] = []
    for kw in a.keywords or DEFAULT_CT_KEYWORDS:
        try:
            rows = json.loads(_urlscan_get(f"https://crt.sh/?q=%25{urllib.parse.quote(kw)}%25&output=json&"
                                           "exclude=expired&deduplicate=Y", None))
        except Exception as exc:
            print(f"crt.sh {kw}: lỗi {exc}")
            continue
        for n in filter_ct_rows(rows, since, official):
            if n not in names:
                names.append(n)
        time.sleep(a.sleep)
    con = store_connect(Path(a.store))
    ok, fail = snap(con, SafeFetcher(limits=FetchLimits(deadline_s=a.timeout)),
                    [("https://" + n, -1, "ct", "ct_candidate") for n in names[: a.limit]])
    con.close()
    print(f"CT: {len(names)} tên miền mới, chụp được {ok} (CHƯA có nhãn, cần duyệt), lỗi/trống {fail}")
    return 0


def cmd_label(a: argparse.Namespace) -> int:
    con = store_connect(Path(a.store))
    if a.set_label is not None:
        con.execute("UPDATE pages SET label=? WHERE url=?", (a.set_label, a.url))
    if a.set_group:
        con.execute("UPDATE pages SET grp=? WHERE url=?", (a.set_group, a.url))
    con.commit()
    n = con.execute("SELECT changes()").fetchone()[0]
    con.close()
    print(f"đã cập nhật {n} dòng")
    return 0


def cmd_status(a: argparse.Namespace) -> int:
    con = store_connect(Path(a.store))
    for label, name in ((1, "lừa đảo"), (0, "sạch"), (-1, "chưa nhãn")):
        total, good, uniq = con.execute(
            "SELECT COUNT(*), COUNT(html_gz), COUNT(DISTINCT text_sha) FROM pages WHERE label=?", (label,)).fetchone()
        print(f"{name:9}: {total} URL, {good} trang dùng được, {uniq} nội dung khác nhau")
    for grp, n in con.execute("SELECT COALESCE(grp, '?'), COUNT(html_gz) FROM pages GROUP BY 1 ORDER BY 2 DESC"):
        print(f"  nhóm {grp:13}: {n}")
    con.close()
    return 0


def cmd_export(a: argparse.Namespace) -> int:
    con = store_connect(Path(a.store))
    seen: set[str] = set()
    n = 0
    with gzip.open(a.out, "wt", encoding="utf-8") as f:
        for url, final, label, source, ts, sha, blob, grp, home in con.execute(
                "SELECT url, final_url, label, source, fetched_at, text_sha, html_gz, grp, is_home FROM pages "
                "WHERE html_gz IS NOT NULL AND label IN (0, 1) ORDER BY fetched_at"):
            if sha in seen:   # bỏ trang trùng nội dung (cùng một kit lừa đảo dựng nhiều tên miền)
                continue
            seen.add(sha)
            f.write(json.dumps({"url": url, "final_url": final, "label": label, "source": source,
                                "fetched_at": ts, "text_version": TEXT_VERSION,
                                "group": grp or ("phish" if label == 1 else "vn_page"), "is_home": home,
                                "html": gzip.decompress(blob).decode("utf-8", "replace")}, ensure_ascii=False) + "\n")
            n += 1
    con.close()
    print(f"đã xuất {n} trang (đã bỏ trùng) vào {a.out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default="data/pages.sqlite3")
    ap.add_argument("--log", help="nối đuôi kết quả vào file này (dùng khi chạy bằng Task Scheduler / pythonw)")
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
    b.add_argument("--group", default=None, help="hn_article | hn_login | hn_promo | vn_page | vn_home (mặc định tự đoán)")
    b.add_argument("--limit", type=int, default=20000)
    b.add_argument("--timeout", type=float, default=8.0)
    b.set_defaults(fn=cmd_snap_benign)
    sl = sub.add_parser("snap-list", help="danh sách đen dạng txt/hosts từ file hoặc URL")
    sl.add_argument("--file")
    sl.add_argument("--url", action="append")
    sl.add_argument("--label", type=int, default=1)
    sl.add_argument("--group", default="phish")
    sl.add_argument("--source", default="list")
    sl.add_argument("--limit", type=int, default=500)
    sl.add_argument("--seed", type=int, default=0)
    sl.add_argument("--timeout", type=float, default=8.0)
    sl.set_defaults(fn=cmd_snap_list)
    sm = sub.add_parser("snap-sitemap", help="trang con của web sạch qua sitemap")
    sm.add_argument("--sites", required=True)
    sm.add_argument("--per-site", type=int, default=10)
    sm.add_argument("--group", default="vn_page")
    sm.add_argument("--children", type=int, default=4, help="số sitemap con đọc mỗi site")
    sm.add_argument("--path-filter", help="regex trên đường dẫn, vd. 'lua-dao|canh-bao' để lấy bài viết về lừa đảo")
    sm.add_argument("--limit", type=int, default=500)
    sm.add_argument("--seed", type=int, default=0)
    sm.add_argument("--timeout", type=float, default=8.0)
    sm.set_defaults(fn=cmd_snap_sitemap)
    us = sub.add_parser("snap-urlscan", help="DOM của trang đã chết từ urlscan.io ($URLSCAN_API_KEY nếu có)")
    us.add_argument("--domains", required=True)
    us.add_argument("--label", type=int, default=1)
    us.add_argument("--group", default="phish")
    us.add_argument("--limit", type=int, default=200)
    us.add_argument("--sleep", type=float, default=2.0)
    us.set_defaults(fn=cmd_snap_urlscan)
    ct = sub.add_parser("watch-ct", help="tên miền mới chứa tên thương hiệu từ crt.sh (ứng viên, chưa nhãn)")
    ct.add_argument("--hours", type=float, default=6.0)
    ct.add_argument("--keywords", nargs="*")
    ct.add_argument("--limit", type=int, default=200)
    ct.add_argument("--sleep", type=float, default=3.0)
    ct.add_argument("--timeout", type=float, default=8.0)
    ct.set_defaults(fn=cmd_watch_ct)
    lb = sub.add_parser("label", help="gán nhãn/nhóm cho trang (duyệt ứng viên CT, sửa kịch bản)")
    lb.add_argument("--url", required=True)
    lb.add_argument("--set-label", type=int, choices=(0, 1, -1))
    lb.add_argument("--set-group")
    lb.set_defaults(fn=cmd_label)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    e = sub.add_parser("export")
    e.add_argument("--out", default="pages_vn.jsonl.gz")
    e.set_defaults(fn=cmd_export)
    a = ap.parse_args(argv)
    if a.log:
        Path(a.log).parent.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(a.log, "a", encoding="utf-8", errors="replace")  # noqa: SIM115
        print(time.strftime("%Y-%m-%d %H:%M:%S"), a.cmd, flush=True)
    elif hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    return int(a.fn(a))


if __name__ == "__main__":
    sys.exit(main())
