"""Dựng dữ liệu lá cho community/index.html: mỗi lá = một tên miền lừa đảo đang hoạt động, gộp từ nhiều nguồn mở.

Chạy hằng ngày (GitHub Actions, .github/workflows/community-leaves.yml) để cây sống theo danh sách:
- Tên miền mới xuất hiện ở BẤT KỲ nguồn nào -> thêm lá (lá mới nằm cuối thứ tự).
- Tên miền rời MỌI nguồn (nguồn kiểm tra lại và thấy đã chết) -> lá rụng, ghi thời điểm;
  lá rụng nằm trên mặt đất 7 ngày rồi bị xóa hẳn.
- Một nguồn tải lỗi / bỗng cụt hơn nửa -> giữ nguyên tên miền cũ của nguồn đó (không rụng oan).
  Mọi nguồn cùng hỏng -> dừng, giữ nguyên dữ liệu cũ.
- Nguồn không đổi quá STALE_DAYS ngày -> đánh dấu "đứng yên" (trang hiện cảnh báo, workflow báo).
Sổ ghi giữa các lần chạy (KHÔNG đăng web): community/registry.tsv.gz (tên miền, lúc thêm, lúc rụng,
bit nguồn, cây) và community/source-state.json (dấu vân tay + lúc đổi gần nhất của từng nguồn).

Ba cây (Sheet 1-3), mỗi cây tối đa MAX_LEAVES_PER_TREE lá sống:
- Lá đang sống giữ NGUYÊN cây của nó, không bao giờ chuyển cây.
- Tên miền mới tinh vào cây đầu tiên (1 -> 2 -> 3) còn dưới mức tối đa. Cây 1 đầy thì lá mới tràn sang cây 2;
  sau đó cây 1 rụng bớt lá xuống dưới mức tối đa thì lá mới lại về cây 1 trước.
- Cả ba cây đầy: tên miền thừa chưa được ghi sổ, lần chạy sau thử lại (báo trong meta `overflow`). Lá rụng sống lại
  lúc đó thì giữ trong sổ ở trạng thái chờ chỗ (cột rụng = WAITING), không hiện ở đâu, có chỗ thì về cây cũ.
- Sổ cũ chưa có cột cây: mọi tên miền mặc định thuộc cây 1.

Ghi ra:
- community/community-leaves.js: tổng số lá, số lá mới trong 24 giờ, thống kê từng cây (`trees`), thời điểm dựng,
  danh sách nguồn + tình trạng.
- community/leaves/leaves-treeT-NNN.txt.gz: tên miền đang sống của cây T, theo thứ tự thêm vào (cũ trước).
- community/leaves/find-BBB.txt.gz: chỉ mục tìm tên miền xuyên cây (dòng `tên miền<TAB>cây<TAB>số thứ tự trong cây`),
  chia theo FIND_BUCKETS ô băm `find_bucket`; trang tải đúng một ô khi người dùng tìm.
- community/leaves/fallen.json: tên miền rụng trong 7 ngày qua kèm thời điểm rụng và cây: [tên miền, lúc, cây].
- community/leaves/promoted.json: lá xanh (người dùng đẩy lên, api/community-push.js) nay đã có trong nguồn công khai.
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
from typing import Any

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
MAX_LEAVES_PER_TREE = 1_000_000
TREES = (1, 2, 3)
FIND_BUCKETS = 256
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


Entry = tuple[int, int, int, int]  # (lúc thêm, lúc rụng hoặc 0, bit nguồn, cây)
WAITING = -1                       # cột "lúc rụng": lá rụng đã sống lại nhưng cả ba cây đầy, chờ chỗ


def load_registry() -> dict[str, Entry] | None:
    """tên miền -> (lúc thêm, lúc rụng hoặc 0, bit nguồn, cây). None nếu chưa có sổ (lần chạy đầu).
    Sổ cũ 3 cột (trước khi gộp nguồn) = toàn bộ từ nguồn đầu tiên (bit 1); sổ chưa có cột cây (hoặc cột
    không hợp lệ) = cây 1."""
    if not REGISTRY.exists():
        return None
    entries: dict[str, Entry] = {}
    for line in gzip.decompress(REGISTRY.read_bytes()).decode("utf-8").splitlines():
        parts = line.split("\t")
        tree = int(parts[4]) if len(parts) > 4 and parts[4].isdigit() else 1
        entries[parts[0]] = (int(parts[1]), int(parts[2]), int(parts[3]) if len(parts) > 3 else 1,
                             tree if tree in TREES else 1)
    return entries


def first_open_tree(counts: dict[int, int]) -> int | None:
    """Cây đầu tiên (1 -> 3) còn dưới mức tối đa; None nếu cả ba đầy."""
    return next((t for t in TREES if counts[t] < MAX_LEAVES_PER_TREE), None)


def counts_of(alive_by_tree: dict[int, list[str]]) -> dict[int, int]:
    return {t: len(names) for t, names in alive_by_tree.items()}


def find_bucket(domain: str) -> int:
    """Ô chỉ mục tìm kiếm của một tên miền: FNV-1a 32 bit trên byte UTF-8, lấy dư (trang web tính y hệt)."""
    h = 2166136261
    for byte in domain.encode("utf-8"):
        h = ((h ^ byte) * 16777619) & 0xFFFFFFFF
    return h % FIND_BUCKETS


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


PUSH_API = "https://chotto.id.vn/api/community-push"


def promoted_blue(alive: set[str], text: str) -> list[str]:
    """Lá xanh (người dùng CHOTTO đẩy lên) mà nay đã có trong nguồn công khai: trang chỉ hiện chúng như lá thường."""
    data = json.loads(text)
    blue = {e["domain"] for e in data.get("leaves", []) if isinstance(e, dict) and isinstance(e.get("domain"), str)}
    return sorted(blue & alive)


def write_promoted(alive: set[str]) -> None:
    """Ghi leaves/promoted.json; không tải được danh sách lá xanh thì giữ file cũ (lá xanh tự rụng sau 2 ngày)."""
    try:
        promoted = promoted_blue(alive, http_get(PUSH_API, timeout=30))
    except (OSError, ValueError, AttributeError) as exc:
        print(f"  Lá xanh: không tải được danh sách ({exc}), giữ promoted.json cũ.")
        return
    (OUT_DIR / "promoted.json").write_text(json.dumps({"domains": promoted}, separators=(",", ":")),
                                           encoding="utf-8", newline="\n")
    print(f"  Lá xanh: {len(promoted)} tên miền đã có trong nguồn công khai.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true", help="tải mới thay vì dùng bản app đã tải")
    parser.add_argument("--check", action="store_true", help="chỉ kiểm nguồn đứng yên (cho workflow)")
    args = parser.parse_args()
    if args.check:
        raise SystemExit(check())

    now = int(time.time())
    registry = load_registry()
    first_run = registry is None
    entries: dict[str, Entry] = registry or {}
    state = load_state()

    present: dict[str, int] = {}          # tên miền -> bit các nguồn đang có nó hôm nay
    ok_any = False
    for i, src in enumerate(SOURCES):
        bit = 1 << i
        # cả lá đang chờ chỗ (WAITING): nguồn tạm lỗi thì nó vẫn được giữ, không bị coi là rời nguồn
        before = {d for d, (_, died, mask, _tree) in entries.items() if died <= 0 and mask & bit}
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
    # Số lá sống của từng cây SAU đợt rụng này: lá cũ còn trong nguồn giữ nguyên cây của nó.
    counts = {t: 0 for t in TREES}
    for domain in present:
        old = entries.get(domain)
        if old and not old[1]:
            counts[old[3]] += 1
            entries[domain] = (old[0], 0, present[domain], old[3])   # còn sống: giữ cây
    newcomers: list[str] = []
    for domain in sorted(present):       # thứ tự tên: kết quả không phụ thuộc thứ tự nguồn
        old = entries.get(domain)
        if old is None:
            newcomers.append(domain)
        elif old[1]:                      # lá rụng sống lại (hoặc đang chờ chỗ): về cây cũ nếu còn chỗ, hết chỗ thì xếp như tên miền mới
            if counts[old[3]] < MAX_LEAVES_PER_TREE:
                counts[old[3]] += 1
                entries[domain] = (old[0], 0, present[domain], old[3])
            else:
                newcomers.append(domain)
    overflow = 0
    for domain in newcomers:
        tree = first_open_tree(counts)
        if tree is None:                 # cả ba cây đầy: lần sau thử lại
            overflow += 1
            old = entries.get(domain)
            if old is not None:          # lá rụng vừa sống lại: giữ cây + lúc thêm cũ, nhưng không còn hiện là "đã rụng"
                entries[domain] = (old[0], WAITING, present[domain], old[3])
            continue
        counts[tree] += 1
        old = entries.get(domain)
        if old is not None:
            added = old[0]
        else:
            # mới; tên miền chỉ có ở nguồn vừa gộp lần đầu: lùi hơn 1 ngày -> nằm cuối cây, không "mới"
            mask = present[domain]
            added = 0 if first_run else (now - 86401 if mask & baseline_bits == mask else now)
        entries[domain] = (added, 0, present[domain], tree)
    if overflow:
        print(f"  CẢNH BÁO: cả {len(TREES)} cây đã đầy {MAX_LEAVES_PER_TREE:,} lá, {overflow:,} tên miền chưa có chỗ.")
    for domain, (added, died, mask, tree) in list(entries.items()):
        if domain not in present and died <= 0:      # đang sống hoặc đang chờ chỗ mà rời mọi nguồn: rụng
            entries[domain] = (added, now, mask, tree)
        elif died > 0 and now - died >= FALLEN_DAYS * 86400:
            del entries[domain]

    alive_by_tree = {t: sorted((d for d, e in entries.items() if not e[1] and e[3] == t),
                               key=lambda d: (entries[d][0], d)) for t in TREES}
    fallen = sorted(((d, e[1], e[3]) for d, e in entries.items() if e[1] > 0), key=lambda item: -item[1])
    fresh_by_tree = {t: sum(1 for d in names if entries[d][0] and now - entries[d][0] <= 86400)
                     for t, names in alive_by_tree.items()}
    total_alive = sum(len(names) for names in alive_by_tree.values())
    new_count = sum(fresh_by_tree.values())
    stale = set(stale_sources(state, now))

    OUT_DIR.mkdir(exist_ok=True)
    for old_pack in [*OUT_DIR.glob("leaves-*.txt.gz"), *OUT_DIR.glob("find-*.txt.gz")]:
        old_pack.unlink()
    shards_by_tree: dict[int, int] = {}
    buckets: list[list[str]] = [[] for _ in range(FIND_BUCKETS)]
    for tree, names in alive_by_tree.items():
        shards_by_tree[tree] = (len(names) + SHARD - 1) // SHARD
        for n in range(shards_by_tree[tree]):
            body = "\n".join(names[n * SHARD:(n + 1) * SHARD]).encode("utf-8")
            # mtime=0 giữ file giống hệt nhau giữa các lần dựng cùng dữ liệu.
            (OUT_DIR / f"leaves-tree{tree}-{n:03d}.txt.gz").write_bytes(gzip.compress(body, 9, mtime=0))
        for position, domain in enumerate(names, 1):
            buckets[find_bucket(domain)].append(f"{domain}\t{tree}\t{position}")
    for b, lines in enumerate(buckets):
        (OUT_DIR / f"find-{b:03d}.txt.gz").write_bytes(gzip.compress("\n".join(lines).encode("utf-8"), 9, mtime=0))
    (OUT_DIR / "fallen.json").write_text(
        json.dumps({"leaves": [[d, t, tree] for d, t, tree in fallen]}, separators=(",", ":")), encoding="utf-8", newline="\n")
    if args.download:                      # chỉ khi chạy trực tuyến (workflow); chạy trên máy thì giữ file cũ
        write_promoted({d for names in alive_by_tree.values() for d in names})
    receiving = first_open_tree(counts_of(alive_by_tree))
    trees_meta = []
    for tree, names in alive_by_tree.items():
        if len(names) >= MAX_LEAVES_PER_TREE:
            status = "full"
        elif tree == receiving:
            status = "accepting"
        else:
            status = "waiting" if not names else "idle"   # trống chờ cây trước đầy / có lá nhưng chưa nhận lá mới
        trees_meta.append({"id": tree, "count": len(names), "fresh": fresh_by_tree[tree], "shards": shards_by_tree[tree],
                           "accepting": tree == receiving, "status": status})
    meta: dict[str, Any] = {
        "count": total_alive, "fresh": new_count, "shard": SHARD, "max": MAX_LEAVES_PER_TREE, "find": FIND_BUCKETS,
        "trees": trees_meta, "overflow": overflow,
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
    rows = "\n".join(f"{d}\t{a}\t{t}\t{m}\t{tree}" for d, (a, t, m, tree) in sorted(entries.items()))
    REGISTRY.write_bytes(gzip.compress(rows.encode("utf-8"), 9, mtime=0))
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"{total_alive:,} lá sống ({new_count:,} mới), {len(fallen):,} lá rụng trong {FALLEN_DAYS} ngày")
    for item in trees_meta:
        print(f"  Cây {item['id']}: {item['count']:,}/{MAX_LEAVES_PER_TREE:,} lá, {item['fresh']:,} mới, "
              f"{item['shards']} gói, {item['status']}")
    for s in meta["sources"]:
        day = datetime.datetime.fromtimestamp(s["updated"], datetime.UTC).date().isoformat()
        print(f"  {s['name']}: {s['count']:,} tên miền, đổi lần cuối {day}{' (ĐỨNG YÊN)' if s['stale'] else ''}")


if __name__ == "__main__":
    main()
