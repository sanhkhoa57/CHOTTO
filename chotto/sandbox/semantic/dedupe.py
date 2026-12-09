"""Khử trùng lặp GẦN ĐÚNG bằng SimHash 64 bit trên shingle 3 từ của văn bản trang.

Một bộ kit lừa đảo thường được nhân ra hàng trăm tên miền với chữ gần như y hệt. Nếu bản sao nằm ở cả
train lẫn test thì AP bị thổi phồng. Gom các trang gần giống nhau thành CỤM (≤ MAX_DIST bit khác nhau),
rồi chia train/test theo cụm.

Đo trên trang kit giả ngân hàng (~40 từ): thêm một từ lệch 3 bit, đổi "hôm nay" -> "ngày mai" lệch 8 bit.
Mặc định gom các trang lệch ≤ 9 bit (hai mã 64 bit ngẫu nhiên lệch ≤ 9 bit với xác suất ~1e-9).
LSH: chia 64 bit thành (max_dist + 1) dải. Hai mã khác nhau ≤ max_dist bit thì chắc chắn trùng ít nhất một dải
(nguyên lý chuồng bồ câu), nên chỉ cần so các cặp trùng dải. Chỉ thư viện chuẩn.
"""
from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from collections.abc import Sequence

MAX_DIST = 9
_WORD = re.compile(r"\w+", re.UNICODE)
_TAGS = re.compile(r"\[(TITLE|H|FORM|BTN|BODY)\]")


def simhash(text: str, k: int = 3) -> int:
    words = _WORD.findall(_TAGS.sub(" ", text).lower())
    if not words:
        return 0
    grams = [" ".join(words[i:i + k]) for i in range(max(1, len(words) - k + 1))]
    acc = [0] * 64
    for g in grams:
        h = int.from_bytes(hashlib.blake2b(g.encode("utf-8"), digest_size=8).digest(), "big")
        for b in range(64):
            acc[b] += 1 if (h >> b) & 1 else -1
    return sum(1 << b for b in range(64) if acc[b] > 0)


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def clusters(hashes: Sequence[int], max_dist: int = MAX_DIST) -> list[int]:
    """Mã cụm cho từng phần tử (union-find trên các cặp gần nhau). Cụm mang chỉ số nhỏ nhất của nó."""
    parent = list(range(len(hashes)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    bands = max_dist + 1
    width = 64 // bands
    edges = [b * width for b in range(bands)] + [64]   # dải cuối lấy phần bit dư
    buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    for i, h in enumerate(hashes):
        for b in range(bands):
            lo, hi = edges[b], edges[b + 1]
            buckets[(b, (h >> lo) & ((1 << (hi - lo)) - 1))].append(i)
    for members in buckets.values():
        for x in range(1, len(members)):
            i = members[x]
            for j in members[:x]:
                if find(i) != find(j) and hamming(hashes[i], hashes[j]) <= max_dist:
                    ri, rj = find(i), find(j)
                    parent[max(ri, rj)] = min(ri, rj)
    return [find(i) for i in range(len(hashes))]
