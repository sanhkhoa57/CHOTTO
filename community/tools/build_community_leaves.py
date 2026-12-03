"""Dựng dữ liệu lá cho community/index.html: mỗi lá = một tên miền lừa đảo đang hoạt động, gộp từ nhiều nguồn mở.

Chạy hằng ngày (GitHub Actions, .github/workflows/community-leaves.yml) để cây sống theo danh sách:
- Tên miền mới xuất hiện ở BẤT KỲ nguồn nào -> thêm lá (lá mới nằm cuối thứ tự).
- Tên miền rời MỌI nguồn (nguồn kiểm tra lại và thấy đã chết) -> lá rụng, ghi thời điểm;
  lá rụng nằm trên mặt đất 7 ngày rồi bị xóa hẳn.
- Một nguồn tải lỗi / bỗng cụt hơn nửa -> giữ nguyên tên miền cũ của nguồn đó (không rụng oan).
  Mọi nguồn cùng hỏng -> dừng, giữ nguyên dữ liệu cũ.
- Nguồn không đổi quá STALE_DAYS ngày -> đánh dấu "đứng yên" (trang hiện cảnh báo, workflow báo).
Sổ ghi giữa các lần chạy (KHÔNG đăng web): community/registry.tsv.gz (tên miền, lúc thêm, lúc rụng,
bit nguồn) và community/source-state.json (dấu vân tay + lúc đổi gần nhất của từng nguồn).

Ghi ra:
- community/community-leaves.js: số lá, số lá mới trong 24 giờ, thời điểm dựng, danh sách nguồn + tình trạng.
- community/leaves/leaves-NNN.txt.gz: tên miền đang sống, theo thứ tự thêm vào (cũ trước).
- community/leaves/fallen.json: tên miền rụng trong 7 ngày qua kèm thời điểm rụng.
Nguồn: Phishing.Database (mở) + malware-filter phishing-filter (CC BY-SA 4.0, gom OpenPhish/PhishTank/IPThreat);
trang cộng đồng ghi nguồn đầy đủ. KHÔNG dùng ChongLuaDao.

    python community/tools/build_community_leaves.py [--download]
    python community/tools/build_community_leaves.py --check     # báo nguồn đứng yên; mã lỗi 1 nếu MỌI nguồn đứng yên
"""

from __future__ import annotations

import argparse
import datetime
import gzip
import hashlib
import json
import re
import sys
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # thư mục community/


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    page: str
    credit: str = ""            # nguồn gốc dữ liệu của nguồn tổng hợp (ghi trên trang)
    commits_api: str = ""       # GitHub API: lần commit gần nhất của file -> lúc nguồn đổi thật


SOURCES = [
    Source("Phishing.Database",
           "https://raw.githubusercontent.com/Phishing-Database/Phishing.Database/master/phishing-domains-ACTIVE.txt",
           "https://github.com/Phishing-Database/Phishing.Database",
           commits_api="https://api.github.com/repos/Phishing-Database/Phishing.Database/commits"
                       "?path=phishing-domains-ACTIVE.txt&per_page=1"),
    Source("malware-filter",
           "https://malware-filter.gitlab.io/malware-filter/phishing-filter-domains.txt",
           "https://gitlab.com/malware-filter/phishing-filter",
           credit="OpenPhish · PhishTank · IPThreat"),
]
# URL cũ của Phishing.Database: app CHOTTO có thể đã tải sẵn bản này (dùng khi chạy trên máy, không --download).
LEGACY_URLS = {"Phishing.Database": ["https://raw.githubusercontent.com/mitchellkrogza/Phishing.Database/master/phishing-domains-ACTIVE.txt"]}
SHARD = 4000
FALLEN_DAYS = 7
STALE_DAYS = 3
MIN_ENTRIES = 1000
OUT_DIR = ROOT / "leaves"
REGISTRY = ROOT / "registry.tsv.gz"
STATE = ROOT / "source-state.json"
DOMAIN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}\.)+[a-z0-9-]{2,63}$")
HEADER_TIME = re.compile(r"^[#!]\s*(?:Updated|Generated|Last modified)\s*:\s*(\S+)", re.I | re.M)


def cached_source(src: Source) -> str | None:
    """Bản danh sách app CHOTTO đã tải trên máy này, tìm theo URL trong file .json đi kèm."""
    sys.path.insert(0, str(ROOT.parent))
    from chotto.config import data_dir

    urls = {src.url, *LEGACY_URLS.get(src.name, [])}
    for meta in (data_dir() / "sources").glob("*.json"):
        try:
            if json.loads(meta.read_text(encoding="utf-8")).get("url") in urls:
                return meta.with_suffix(".txt").read_text(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            continue
    return None


def http_get(url: str, timeout: int = 120) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "chotto-build"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data: bytes = response.read()
    return data.decode("utf-8", errors="replace")


def parse_time(value: str) -> int | None:
    try:
        stamp = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=datetime.UTC)
    return int(stamp.timestamp())


def upstream_time(src: Source, text: str) -> int | None:
    """Lúc nguồn đổi thật: dòng 'Updated:' trong file, hoặc lần commit gần nhất trên GitHub."""
    found = HEADER_TIME.search(text[:4000])
    if found and (stamp := parse_time(found.group(1))):
        return stamp
    if src.commits_api:
        try:
            commits = json.loads(http_get(src.commits_api, timeout=30))
            return parse_time(commits[0]["commit"]["committer"]["date"])
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            return None
    return None


def fetch_source(src: Source, download: bool) -> tuple[str | None, int | None]:
    """(nội dung hoặc None nếu lỗi, lúc nguồn đổi thật hoặc None)."""
    text = None if download else cached_source(src)
    if text is None:
        try:
            print("Tải", src.url)
            text = http_get(src.url)
        except OSError as err:
            print(f"  lỗi tải {src.name}: {err}")
            return None, None
    return text, upstream_time(src, text)


def parse_domains(text: str) -> set[str]:
    out = set()
    for line in text.splitlines():
        token = line.strip().lower().split("#", 1)[0].split()
        if token and not line.lstrip().startswith(("#", "!")) and DOMAIN.match(token[0]):
            out.add(token[0])
    return out


def load_registry() -> dict[str, tuple[int, int, int]] | None:
    """tên miền -> (lúc thêm, lúc rụng hoặc 0, bit nguồn). None nếu chưa có sổ (lần chạy đầu).
    Sổ cũ 3 cột (trước khi gộp nguồn) = toàn bộ từ nguồn đầu tiên (bit 1)."""
    if not REGISTRY.exists():
        return None
    entries: dict[str, tuple[int, int, int]] = {}
    for line in gzip.decompress(REGISTRY.read_bytes()).decode("utf-8").splitlines():
        parts = line.split("\t")
        entries[parts[0]] = (int(parts[1]), int(parts[2]), int(parts[3]) if len(parts) > 3 else 1)
    return entries


def load_state() -> dict[str, dict[str, int | str]]:
    try:
        data: dict[str, dict[str, int | str]] = json.loads(STATE.read_text(encoding="utf-8"))
        return data
    except (OSError, ValueError):
        return {}


def stale_sources(state: dict[str, dict[str, int | str]], now: int) -> list[str]:
    return [s.name for s in SOURCES if now - int(state.get(s.name, {}).get("updated", now)) > STALE_DAYS * 86400]


def check() -> int:
    """Cho workflow: in cảnh báo GitHub cho từng nguồn đứng yên; trả 1 nếu MỌI nguồn đứng yên (cây đóng băng)."""
    state, now = load_state(), int(time.time())
    stale = stale_sources(state, now)
    for name in stale:
        day = datetime.datetime.fromtimestamp(int(state[name]["updated"]), datetime.UTC).date().isoformat()
        print(f"::warning title=Nguồn lá đứng yên::{name} không đổi từ {day} (quá {STALE_DAYS} ngày)")
    if stale and len(stale) == len(SOURCES):
        print("::error title=Cây cộng đồng đóng băng::Mọi nguồn đều đứng yên, cây không có lá mới/lá rụng.")
        return 1
    return 0


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):  # Windows + Python 3.14: ống dẫn mặc định cp1252, không in được tiếng Việt
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true", help="tải mới thay vì dùng bản app đã tải")
    parser.add_argument("--check", action="store_true", help="chỉ kiểm nguồn đứng yên (cho workflow)")
    args = parser.parse_args()
    if args.check:
        raise SystemExit(check())

    now = int(time.time())
    registry = load_registry()
    first_run = registry is None
    entries: dict[str, tuple[int, int, int]] = registry or {}
    state = load_state()

    present: dict[str, int] = {}          # tên miền -> bit các nguồn đang có nó hôm nay
    ok_any = False
    for i, src in enumerate(SOURCES):
        bit = 1 << i
        before = {d for d, (_, died, mask) in entries.items() if not died and mask & bit}
        text, upstream = fetch_source(src, args.download)
        domains = parse_domains(text) if text is not None else set()
        # Chặn lỗi nguồn: danh sách rỗng/cụt sẽ làm rụng cả phần cây của nguồn đó trong một đêm.
        broken = len(domains) < MIN_ENTRIES or (len(before) and len(domains) < len(before) * 0.5)
        info = dict(state.get(src.name, {}))
        if broken:
            print(f"  {src.name}: danh sách bất thường ({len(domains)} so với {len(before)}), giữ nguyên tên miền cũ.")
            domains = before
            info["ok"] = 0
        else:
            ok_any = True
            # Lần đầu nguồn này tải được (chưa có dấu vân tay): tên miền chỉ nó có được thêm vào cuối cây
            # nhưng KHÔNG tính là "lá mới 24 giờ". Sổ cũ chưa từng gộp nguồn thì không có first_run.
            if not info.get("hash") and not first_run:
                info["baseline"] = 1
            digest = hashlib.sha256("\n".join(sorted(domains)).encode("utf-8")).hexdigest()
            if info.get("hash") != digest:
                info["hash"], info["changed"] = digest, now
            info["updated"] = min(now, upstream) if upstream else int(info.get("changed", now))
            info["count"], info["ok"] = len(domains), 1
        state[src.name] = info
        for d in domains:
            present[d] = present.get(d, 0) | bit
    if not ok_any:
        raise SystemExit("Mọi nguồn đều bất thường, giữ nguyên dữ liệu cũ.")

    baseline_bits = sum(1 << i for i, s in enumerate(SOURCES) if state[s.name].pop("baseline", 0))
    for domain, mask in present.items():
        old = entries.get(domain)
        if old is None:
            # mới; tên miền chỉ có ở nguồn vừa gộp lần đầu: lùi hơn 1 ngày -> nằm cuối cây, không "mới"
            added = 0 if first_run else (now - 86401 if mask & baseline_bits == mask else now)
        else:
            added = old[0]
        entries[domain] = (added, 0, mask)  # mới, còn sống, hoặc sống lại sau khi rụng
    for domain, (added, died, mask) in list(entries.items()):
        if domain not in present and not died:
            entries[domain] = (added, now, mask)
        elif died and now - died >= FALLEN_DAYS * 86400:
            del entries[domain]

    alive = sorted((d for d, e in entries.items() if not e[1]), key=lambda d: (entries[d][0], d))
    fallen = sorted(((d, e[1]) for d, e in entries.items() if e[1]), key=lambda item: -item[1])
    new_count = sum(1 for d in alive if entries[d][0] and now - entries[d][0] <= 86400)
    stale = set(stale_sources(state, now))

    OUT_DIR.mkdir(exist_ok=True)
    for old_pack in OUT_DIR.glob("leaves-*.txt.gz"):
        old_pack.unlink()
    shards = (len(alive) + SHARD - 1) // SHARD
    for n in range(shards):
        body = "\n".join(alive[n * SHARD:(n + 1) * SHARD]).encode("utf-8")
        # mtime=0 giữ file giống hệt nhau giữa các lần dựng cùng dữ liệu.
        (OUT_DIR / f"leaves-{n:03d}.txt.gz").write_bytes(gzip.compress(body, 9, mtime=0))
    (OUT_DIR / "fallen.json").write_text(
        json.dumps({"leaves": [[d, t] for d, t in fallen]}, separators=(",", ":")), encoding="utf-8", newline="\n")
    meta = {
        "count": len(alive), "fresh": new_count, "shard": SHARD,
        "source": " · ".join(s.name for s in SOURCES), "page": SOURCES[0].page,
        "sources": [{"name": s.name, "page": s.page, "credit": s.credit, "count": int(state[s.name].get("count", 0)),
                     "updated": int(state[s.name].get("updated", now)), "stale": s.name in stale,
                     "ok": bool(state[s.name].get("ok", 0))} for s in SOURCES],
        "built": now, "date": datetime.datetime.fromtimestamp(now, datetime.UTC).date().isoformat(),
    }
    (ROOT / "community-leaves.js").write_text(
        "// Sinh bởi community/tools/build_community_leaves.py — đừng sửa tay.\n"
        f"const leafSource = {json.dumps(meta, ensure_ascii=False)};\n",
        encoding="utf-8", newline="\n")
    REGISTRY.parent.mkdir(exist_ok=True)
    rows = "\n".join(f"{d}\t{a}\t{t}\t{m}" for d, (a, t, m) in sorted(entries.items()))
    REGISTRY.write_bytes(gzip.compress(rows.encode("utf-8"), 9, mtime=0))
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(alive):,} lá sống ({new_count:,} mới), {len(fallen):,} lá rụng trong {FALLEN_DAYS} ngày, {shards} gói")
    for s in meta["sources"]:  # type: ignore[union-attr]
        day = datetime.datetime.fromtimestamp(s["updated"], datetime.UTC).date().isoformat()
        print(f"  {s['name']}: {s['count']:,} tên miền, đổi lần cuối {day}{' (ĐỨNG YÊN)' if s['stale'] else ''}")


if __name__ == "__main__":
    main()
