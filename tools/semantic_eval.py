#!/usr/bin/env python3
"""Bộ đánh giá "challenge set" tiếng Việt cho model ngữ nghĩa của Tầng 4 (dựng TRƯỚC khi train lại).

Không có thước đo đúng thì v3 sẽ lại trượt theo kiểu mới. Công cụ này:
  build      pages.sqlite3 (tools/collect_pages.py) -> challenge.jsonl.gz: văn bản v2, đặc trưng cấu trúc,
             nhóm/kịch bản, khử trùng gần đúng (SimHash), chia train/val/test theo CỤM + THỜI GIAN
  audit      kiểm tra đường tắt: thuộc tính phụ (ngôn ngữ, trang chủ, độ dài, số link, có form) lệch theo nhãn
  score      chấm điểm bằng model trong một thư mục (cần onnxruntime, tokenizers, numpy)
  report     chỉ số chính: TPR tại FPR = 0,5% trên trang Việt sạch, báo cáo RIÊNG từng nhóm, cả có và không gating
  build-kits dựng kits.json cho lớp kNN từ các cụm lừa đảo đã xác minh, ngưỡng cosine tự đặt theo trang sạch

Nhóm (cột group): phish:<kịch bản> | hn_article | hn_login | hn_promo | vn_page | vn_home.
Kịch bản lừa đảo được ĐOÁN bằng từ khoá (bank, game, job, invest, gov, loan, ecom, social, other): người duyệt lại
bằng `collect_pages.py label --set-group phish:<kịch bản>`.

Dữ liệu tổng hợp (LLM sinh) KHÔNG BAO GIỜ được vào tập test: build bỏ mọi dòng có source bắt đầu bằng "synth".
Chỉ thư viện chuẩn (trừ lệnh score / build-kits).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import random
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from chotto.sandbox._urlfeat import reg_of  # noqa: E402
from chotto.sandbox.semantic import dedupe, page_text, struct  # noqa: E402

TARGET_FPR = 0.005
HARD_NEG = ("hn_article", "hn_login", "hn_promo")
SCENARIOS: dict[str, tuple[str, ...]] = {
    "bank": ("vietcombank", "vcb", "techcombank", "mbbank", "bidv", "agribank", "vietinbank", "tpbank", "sacombank",
             "acb", "vpbank", "ngan hang", "internet banking", "so tai khoan", "the atm"),
    "game": ("free fire", "freefire", "kim cuong", "quan huy", "lien quan", "garena", "pubg", "nap the", "roblox",
             "skin", "vong quay"),
    "job": ("viec lam", "tuyen dung", "cong tac vien", "ctv", "lam online", "nhiem vu", "hoa hong", "viec nhe"),
    "invest": ("dau tu", "forex", "tien ao", "crypto", "bitcoin", "usdt", "loi nhuan", "chung khoan", "san giao dich"),
    "gov": ("dich vu cong", "vneid", "cong an", "phat nguoi", "nop phat", "hoan thue", "bhxh", "dinh danh", "evn"),
    "loan": ("vay", "giai ngan", "khoan vay", "tin dung", "han muc"),
    "ecom": ("shopee", "lazada", "tiki", "tri an", "don hang", "hoan tien", "giao hang"),
    "social": ("facebook", "zalo", "instagram", "tiktok", "messenger", "telegram"),
}
_VN_CHARS = set("ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ")


# --------------------------------------------------------------------------- tiện ích
def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    return "".join(c for c in s if not unicodedata.combining(c))


def guess_scenario(text: str) -> str:
    f = " " + " ".join(fold(text).split()) + " "
    best, hits = "other", 0
    for name, kws in SCENARIOS.items():
        n = sum(1 for k in kws if f" {k} " in f or (len(k) > 4 and k in f))
        if n > hits:
            best, hits = name, n
    return best


def lang_of(text: str) -> str:
    letters = [c for c in text.lower() if c.isalpha()]
    if not letters:
        return "?"
    return "vi" if sum(c in _VN_CHARS for c in letters) / len(letters) >= 0.03 else "other"


def read_jsonl(path: str | Path) -> Iterator[dict[str, Any]]:
    op = gzip.open if str(path).endswith(".gz") else open
    with op(path, "rt", encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                yield json.loads(ln)


def write_jsonl(path: str | Path, rows: Iterable[dict[str, Any]]) -> int:
    op = gzip.open if str(path).endswith(".gz") else open
    n = 0
    with op(path, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    return n


# --------------------------------------------------------------------------- build
def _is_home(url: str) -> bool:
    from urllib.parse import urlsplit
    u = urlsplit(url)
    return u.path in ("", "/", "/index.html", "/index.php", "/vi", "/vi/", "/en", "/en/") and not u.query


def make_row(url: str, final: str, label: int, source: str, ts: float, html: str, grp: str | None,
             home: int | None) -> dict[str, Any] | None:
    parts = page_text.build_parts(html)
    text = page_text.compose(parts)
    if len(text) < 40:
        return None
    group = grp or ("phish" if label == 1 else "vn_home" if home else "vn_page")
    if label == 1 and group == "phish":
        group = "phish:" + guess_scenario(text)
    low = html.lower()
    return {
        "id": hashlib.sha256(url.encode()).hexdigest()[:16], "url": url, "domain": reg_of(final or url),
        "label": label, "group": group, "source": source, "first_seen": ts, "lang": lang_of(text),
        "is_home": int(bool(home)), "text_version": page_text.TEXT_VERSION, "text": text,
        "parts": {k: getattr(parts, k) for k in page_text.SECTIONS},
        "struct_version": struct.STRUCT_VERSION, "struct": list(struct.features_from_html(html, url, final)),
        "simhash": dedupe.simhash(text),
        "attrs": {"text_len": len(text), "n_links": low.count("<a "), "has_form": int("<form" in low)},
    }


def assign_splits(rows: list[dict[str, Any]], test_frac: float, val_frac: float, seed: int,
                  max_per_cluster: int) -> None:
    """Cụm = gần trùng (SimHash) ∪ cùng tên miền (với trang lừa đảo). Mỗi nhóm: cụm MỚI NHẤT -> test, còn lại ngẫu nhiên -> val/train."""
    cl = dedupe.clusters([r["simhash"] for r in rows])
    parent = {i: c for i, c in enumerate(cl)}
    by_domain: dict[str, int] = {}
    for i, r in enumerate(rows):              # gộp cụm cùng tên miền đăng ký (CHỈ trang lừa đảo: một kit/tên miền)
        if r["label"] != 1:                   # trang sạch: nhiều bài khác nhau trên cùng một tờ báo là mẫu riêng
            continue
        d = r["domain"]
        if d in by_domain:
            a, b = parent[i], parent[by_domain[d]]
            if a != b:
                lo, hi = min(a, b), max(a, b)
                for k, v in parent.items():
                    if v == hi:
                        parent[k] = lo
        else:
            by_domain[d] = i
    for i, r in enumerate(rows):
        r["cluster"] = parent[i]
    rng = random.Random(seed)
    clusters_of: dict[str, dict[int, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        clusters_of[r["group"]][r["cluster"]].append(r)
    split_of: dict[int, str] = {}
    for _grp, cmap in sorted(clusters_of.items()):
        cids = [c for c in cmap if c not in split_of]
        cids.sort(key=lambda c: min(x["first_seen"] for x in cmap[c]))   # cũ -> mới
        n_test = max(1, round(len(cids) * test_frac)) if len(cids) >= 3 else 0
        test = set(cids[len(cids) - n_test:])
        rest = [c for c in cids if c not in test]
        rng.shuffle(rest)
        val = set(rest[: round(len(rest) * val_frac)])
        for c in cids:
            split_of[c] = "test" if c in test else "val" if c in val else "train"
    seen: Counter[int] = Counter()
    for r in sorted(rows, key=lambda x: x["first_seen"]):
        sp = split_of[r["cluster"]]
        seen[r["cluster"]] += 1
        cap = 1 if sp != "train" else max_per_cluster   # val/test: một đại diện mỗi cụm
        r["split"] = sp if seen[r["cluster"]] <= cap else "dup"


def cmd_build(a: argparse.Namespace) -> int:
    con = sqlite3.connect(f"file:{Path(a.store).resolve().as_posix()}?mode=ro", uri=True)
    cols = {r[1] for r in con.execute("PRAGMA table_info(pages)")}
    extra = ", ".join(c if c in cols else f"NULL AS {c}" for c in ("grp", "is_home"))   # kho cũ chưa có 2 cột
    rows: list[dict[str, Any]] = []
    skipped_synth = 0
    for url, final, label, source, ts, blob, grp, home in con.execute(
            f"SELECT url, final_url, label, source, fetched_at, html_gz, {extra} FROM pages "  # noqa: S608
            "WHERE html_gz IS NOT NULL AND label IN (0, 1)"):
        if home is None:
            home = int(_is_home(final or url))
        if str(source or "").startswith("synth"):
            skipped_synth += 1
            continue
        r = make_row(url, final, int(label), source or "", float(ts), gzip.decompress(blob).decode("utf-8", "replace"),
                     grp, home)
        if r is not None:
            rows.append(r)
    con.close()
    assign_splits(rows, a.test_frac, a.val_frac, a.seed, a.max_per_cluster)
    n = write_jsonl(a.out, rows)
    print(f"đã ghi {n} dòng vào {a.out} (bỏ {skipped_synth} dòng tổng hợp)")
    summary(rows)
    return 0


def summary(rows: Sequence[dict[str, Any]]) -> None:
    tab: dict[str, Counter[str]] = defaultdict(Counter)
    for r in rows:
        tab[r["group"]][r["split"]] += 1
    print(f"{'nhóm':16} {'train':>6} {'val':>6} {'test':>6} {'dup':>6}  cụm")
    for g in sorted(tab):
        nclu = len({r["cluster"] for r in rows if r["group"] == g})
        c = tab[g]
        warn = "  << dưới 50 mẫu, chưa đủ để đánh giá" if c["test"] + c["val"] + c["train"] < 50 else ""
        print(f"{g:16} {c['train']:6} {c['val']:6} {c['test']:6} {c['dup']:6}  {nclu}{warn}")


# --------------------------------------------------------------------------- audit đường tắt
def cmd_audit(a: argparse.Namespace) -> int:
    rows = [r for r in read_jsonl(a.data) if r["split"] != "dup"]
    pos = [r for r in rows if r["label"] == 1]
    neg = [r for r in rows if r["label"] == 0]
    if not pos or not neg:
        print("cần cả hai nhãn")
        return 1
    print(f"{'thuộc tính':22} {'lừa đảo':>10} {'sạch':>10}  đánh giá")
    flags = 0

    def cat(name: str, f: Any) -> None:
        nonlocal flags
        p1 = sum(1 for r in pos if f(r)) / len(pos)
        p0 = sum(1 for r in neg if f(r)) / len(neg)
        ratio = (max(p1, p0) + 1e-3) / (min(p1, p0) + 1e-3)
        bad = ratio >= 3 and abs(p1 - p0) >= 0.15
        flags += bad
        print(f"{name:22} {p1:10.1%} {p0:10.1%}  {'ĐƯỜNG TẮT: lấy mẫu lại cho cân' if bad else 'ổn'}")

    def num(name: str, f: Any) -> None:
        nonlocal flags
        x1 = [math.log1p(f(r)) for r in pos]
        x0 = [math.log1p(f(r)) for r in neg]
        m1, m0 = sum(x1) / len(x1), sum(x0) / len(x0)
        v = (sum((x - m1) ** 2 for x in x1) / len(x1) + sum((x - m0) ** 2 for x in x0) / len(x0)) / 2
        smd = (m1 - m0) / math.sqrt(v or 1e-9)
        bad = abs(smd) >= 0.8
        flags += bad
        print(f"{name + ' (log, SMD)':22} {m1:10.2f} {m0:10.2f}  SMD={smd:+.2f} "
              f"{'ĐƯỜNG TẮT: lấy mẫu lại cho cân' if bad else 'ổn'}")

    cat("tiếng Việt", lambda r: r["lang"] == "vi")
    cat("trang chủ", lambda r: r["is_home"] == 1)
    cat("có thẻ form", lambda r: r["attrs"]["has_form"] == 1)
    cat("có ô nhập", lambda r: r["struct"][0] > 0)
    num("độ dài văn bản", lambda r: r["attrs"]["text_len"])
    num("số link", lambda r: r["attrs"]["n_links"])
    hn = sum(1 for r in neg if r["group"] in HARD_NEG) / len(neg)
    print(f"\nhard negative / nhãn 0: {hn:.1%} (khuyến nghị 20–30%)"
          + ("  << thiếu" if hn < 0.2 else "  << quá nhiều" if hn > 0.35 else ""))
    print(f"{flags} thuộc tính lệch mạnh theo nhãn")
    return 0


# --------------------------------------------------------------------------- chỉ số
def threshold_at_fpr(neg_scores: Sequence[float], fpr: float) -> float:
    """Ngưỡng nhỏ nhất sao cho tỉ lệ trang sạch có điểm ≥ ngưỡng không vượt fpr."""
    s = sorted(neg_scores, reverse=True)
    k = int(math.floor(fpr * len(s)))          # số trang sạch được phép vượt
    return s[k] + 1e-9 if k < len(s) else 0.0


def average_precision(y: Sequence[int], p: Sequence[float]) -> float:
    pairs = sorted(zip(p, y, strict=True), key=lambda t: -t[0])
    tp = 0
    total = sum(y)
    ap = 0.0
    for i, (_s, lab) in enumerate(pairs, 1):
        if lab:
            tp += 1
            ap += tp / i
    return ap / total if total else float("nan")


def auc(y: Sequence[int], p: Sequence[float]) -> float:
    pos = [s for s, lab in zip(p, y, strict=True) if lab]
    neg = [s for s, lab in zip(p, y, strict=True) if not lab]
    if not pos or not neg:
        return float("nan")
    ranked = sorted([(s, 1) for s in pos] + [(s, 0) for s in neg])
    rank_sum, i = 0.0, 0
    while i < len(ranked):
        j = i
        while j < len(ranked) and ranked[j][0] == ranked[i][0]:
            j += 1
        avg = (i + j + 1) / 2
        rank_sum += avg * sum(lab for _s, lab in ranked[i:j])
        i = j
    return (rank_sum - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def is_structured(r: dict[str, Any]) -> bool:
    f = dict(zip(struct.FEATURE_NAMES, r["struct"], strict=False))
    return f.get("has_input", 0) > 0 or any(f.get(f"rule:{c}", 0) > 0 for c in struct.STRUCT_RULES)


def cmd_report(a: argparse.Namespace) -> int:
    scores = {s["id"]: s for s in read_jsonl(a.scores)}
    rows = [r for r in read_jsonl(a.data) if r["split"] in ("val", "test") and r["id"] in scores]
    for r in rows:
        r["p"] = float(scores[r["id"]]["p"])
    ref = [r["p"] for r in rows if r["split"] == a.thr_split and r["label"] == 0 and r["lang"] == "vi"
           and r["group"] in ("vn_page", "vn_home")]
    if len(ref) < 200:
        print(f"CẢNH BÁO: chỉ {len(ref)} trang Việt sạch ở tập {a.thr_split} để đặt ngưỡng; "
              f"FPR {a.fpr:.1%} cần ≥ {math.ceil(1 / a.fpr)} trang mới đo được")
    thr = threshold_at_fpr(ref, a.fpr) if ref else 0.5
    strict = max(thr, a.strict)
    test = [r for r in rows if r["split"] == "test"]
    print(f"ngưỡng (FPR {a.fpr:.1%} trên trang Việt sạch, tập {a.thr_split}): {thr:.4f}; gating strict: {strict:.4f}")
    y = [r["label"] for r in test]
    pp = [r["p"] for r in test]
    print(f"test: {len(test)} trang, AUC {auc(y, pp):.3f}, AP {average_precision(y, pp):.3f} (chỉ tham khảo)\n")

    def flagged(r: dict[str, Any], gated: bool) -> bool:
        if not gated or is_structured(r):
            return bool(r["p"] >= thr)
        return bool(r["p"] >= strict)

    print(f"{'nhóm (test)':18} {'n':>5} {'chỉ số':>8} {'thô':>8} {'gating':>8}")
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in test:
        by[r["group"]].append(r)
    result: dict[str, dict[str, float]] = {}
    for g in sorted(by, key=lambda x: (not x.startswith("phish"), x)):
        rs = by[g]
        lab = rs[0]["label"]
        raw = sum(flagged(r, False) for r in rs) / len(rs)
        gat = sum(flagged(r, True) for r in rs) / len(rs)
        result[g] = {"n": len(rs), "raw": raw, "gated": gat}
        warn = "  << < 50 mẫu" if len(rs) < 50 else ""
        print(f"{g:18} {len(rs):5} {'TPR' if lab else 'FPR':>8} {raw:8.1%} {gat:8.1%}{warn}")
    clean = [r for r in test if r["label"] == 0 and r["lang"] == "vi" and r["group"] in ("vn_page", "vn_home")]
    fpr_test = sum(flagged(r, True) for r in clean) / len(clean) if clean else float("nan")
    print(f"\nFPR có gating trên trang Việt sạch (test): {fpr_test:.2%}  (NFR-4: ≤ 0,5%)")
    if a.json_out:
        Path(a.json_out).write_text(json.dumps({"thr": thr, "strict": strict, "fpr_vn_test": fpr_test,
                                                "groups": result}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


# --------------------------------------------------------------------------- score / kits (cần model)
def _load_model(model_dir: str) -> Any:
    from chotto.sandbox.semantic import runtime
    m = runtime.load(Path(model_dir))
    if m is None:
        raise SystemExit("không nạp được model (thiếu file, lệch TEXT_VERSION, hoặc chưa cài onnxruntime/tokenizers/numpy)")
    return m


def cmd_score(a: argparse.Namespace) -> int:
    m = _load_model(a.model_dir)
    out = []
    for r in read_jsonl(a.data):
        if r["split"] == "dup":
            continue
        emb = tuple(m.encoder.embed("query: " + r["text"]))
        p = m.head.prob(emb, r["struct"] if m.head.ws else ())
        km = m.kits.nearest(emb) if m.kits is not None else None
        out.append({"id": r["id"], "p": p, "kit": km.kit if km else None, "kit_cos": km.cos if km else None})
    print(f"đã chấm {write_jsonl(a.out, out)} trang -> {a.out}")
    return 0


def cmd_build_kits(a: argparse.Namespace) -> int:
    from chotto.sandbox.semantic.kits import KitLibrary
    m = _load_model(a.model_dir)
    rows = list(read_jsonl(a.data))
    reps: dict[int, dict[str, Any]] = {}
    sizes: Counter[int] = Counter()
    for r in rows:
        if r["label"] == 1 and r["split"] in ("train", "dup") and r.get("verified", True):
            sizes[r["cluster"]] += 1
            reps.setdefault(r["cluster"], r)
    kits = [(f"{reps[c]['group'].removeprefix('phish:')}-{c}", tuple(m.encoder.embed("query: " + reps[c]["text"])))
            for c in reps if sizes[c] >= a.min_cluster]
    if not kits:
        print("không có cụm lừa đảo nào đủ lớn")
        return 1
    lib = KitLibrary(names=tuple(k for k, _ in kits), vecs=tuple(v for _, v in kits), model=m.head.model,
                     text_version=page_text.TEXT_VERSION)
    neg = [r for r in rows if r["label"] == 0 and r["split"] in ("train", "val")]
    worst = max((lib.nearest(tuple(m.encoder.embed("query: " + r["text"]))) for r in neg),
                key=lambda k: k.cos if k else -1, default=None)
    thr = max(a.min_cos, (worst.cos + 0.01) if worst else a.min_cos)
    lib = KitLibrary(lib.names, lib.vecs, thr_cos=round(thr, 4), model=lib.model, text_version=lib.text_version)
    Path(a.out).write_text(json.dumps(lib.to_json()), encoding="utf-8")
    print(f"{len(kits)} kit, ngưỡng cosine {thr:.4f} (trang sạch gần nhất: "
          f"{worst.cos if worst else float('nan'):.4f}) -> {a.out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--store", default="data/pages.sqlite3")
    b.add_argument("--out", default="challenge.jsonl.gz")
    b.add_argument("--test-frac", type=float, default=0.25)
    b.add_argument("--val-frac", type=float, default=0.15)
    b.add_argument("--max-per-cluster", type=int, default=5)
    b.add_argument("--seed", type=int, default=0)
    b.set_defaults(fn=cmd_build)
    au = sub.add_parser("audit")
    au.add_argument("--data", default="challenge.jsonl.gz")
    au.set_defaults(fn=cmd_audit)
    sc = sub.add_parser("score")
    sc.add_argument("--data", default="challenge.jsonl.gz")
    sc.add_argument("--model-dir", required=True)
    sc.add_argument("--out", default="scores.jsonl")
    sc.set_defaults(fn=cmd_score)
    rp = sub.add_parser("report")
    rp.add_argument("--data", default="challenge.jsonl.gz")
    rp.add_argument("--scores", default="scores.jsonl")
    rp.add_argument("--fpr", type=float, default=TARGET_FPR)
    rp.add_argument("--thr-split", default="val", choices=("val", "test"))
    rp.add_argument("--strict", type=float, default=0.98)
    rp.add_argument("--json-out")
    rp.set_defaults(fn=cmd_report)
    k = sub.add_parser("build-kits")
    k.add_argument("--data", default="challenge.jsonl.gz")
    k.add_argument("--model-dir", required=True)
    k.add_argument("--out", default="kits.json")
    k.add_argument("--min-cluster", type=int, default=2)
    k.add_argument("--min-cos", type=float, default=0.9)
    k.set_defaults(fn=cmd_build_kits)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    return int(a.fn(a))


if __name__ == "__main__":
    sys.exit(main())
