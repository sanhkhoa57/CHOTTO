"""community/tools/build_community_leaves.py: thêm lá mới, lá rụng khi tên miền rời MỌI nguồn, xóa sau 7 ngày,
gộp nhiều nguồn, một nguồn hỏng không làm rụng oan, báo nguồn đứng yên; ba cây (tràn sang cây sau khi đầy,
lá mới quay về cây trước khi có chỗ, lá cũ không đổi cây, sổ cũ chưa có cột cây), chỉ mục tìm kiếm xuyên cây."""

from __future__ import annotations

import gzip
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest import mock

TOOL = Path(__file__).resolve().parent.parent / "community" / "tools" / "build_community_leaves.py"
DAY = 86400


def load_tool(root: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location("build_community_leaves", TOOL)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    setattr(module, "ROOT", root)
    setattr(module, "OUT_DIR", root / "leaves")
    setattr(module, "REGISTRY", root / "registry.tsv.gz")
    setattr(module, "STATE", root / "source-state.json")
    return module


class CommunityLeavesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.tool = load_tool(self.root)
        self.pd, self.mf = (s.name for s in self.tool.SOURCES)
        self.base = [f"site{n:04d}.example.com" for n in range(1500)]
        self.extra = [f"mf{n:04d}.example.net" for n in range(1200)]

    def tearDown(self) -> None:
        self.dir.cleanup()

    def run_day(self, now: int, pd: list[str] | None, mf: list[str] | None = None,
                pd_time: int | None = None, mf_time: int | None = None) -> None:
        """Một lần chạy: pd/mf = danh sách của từng nguồn (None = tải lỗi); *_time = lúc nguồn tự báo đã đổi."""
        feeds = {self.pd: (pd, pd_time), self.mf: (mf, mf_time)}

        def fetch(src: object, download: bool) -> tuple[str | None, int | None]:
            domains, stamp = feeds[getattr(src, "name")]
            return (None, None) if domains is None else ("# header\n" + "\n".join(domains), stamp)

        with mock.patch.object(self.tool, "fetch_source", side_effect=fetch), \
                mock.patch.object(self.tool.time, "time", return_value=now), \
                mock.patch.object(sys, "argv", ["build"]):
            self.tool.main()

    def meta(self) -> dict[str, object]:
        text = (self.root / "community-leaves.js").read_text(encoding="utf-8")
        result: dict[str, object] = json.loads(text.split("=", 1)[1].strip().rstrip(";"))
        return result

    def sources(self) -> dict[str, dict[str, object]]:
        return {s["name"]: s for s in self.meta()["sources"]}  # type: ignore[attr-defined]

    def alive(self, tree: int = 1) -> list[str]:
        names: list[str] = []
        for pack in sorted((self.root / "leaves").glob(f"leaves-tree{tree}-*.txt.gz")):
            names += gzip.decompress(pack.read_bytes()).decode("utf-8").split("\n")
        return names

    def all_alive(self) -> list[str]:
        return [d for tree in self.tool.TREES for d in self.alive(tree)]

    def trees(self) -> dict[int, dict[str, object]]:
        return {t["id"]: t for t in self.meta()["trees"]}  # type: ignore[attr-defined]

    def registry_rows(self) -> dict[str, list[str]]:
        text = gzip.decompress((self.root / "registry.tsv.gz").read_bytes()).decode("utf-8")
        return {line.split("\t")[0]: line.split("\t") for line in text.splitlines()}

    def fallen(self) -> list[list[object]]:  # [tên miền, lúc rụng, cây]
        data = json.loads((self.root / "leaves" / "fallen.json").read_text(encoding="utf-8"))
        result: list[list[object]] = data["leaves"]
        return result

    def test_new_dead_and_purge(self) -> None:
        self.run_day(1000 * DAY, self.base)
        self.assertEqual(self.meta()["count"], 1500)
        self.assertEqual(self.meta()["fresh"], 0)  # lần đầu: không coi cả cây là "mới"

        # Ngày 2: 10 tên miền chết, 5 tên miền mới -> lá mới nằm cuối thứ tự.
        new = [f"new{n}.example.org" for n in range(5)]
        self.run_day(1001 * DAY, self.base[10:] + new)
        self.assertEqual(self.meta()["count"], 1495)
        self.assertEqual(self.meta()["fresh"], 5)
        self.assertEqual(self.alive(1)[-5:], sorted(new))
        self.assertEqual(sorted(d for d, _, _ in self.fallen()), sorted(self.base[:10]))
        self.assertTrue(all(t == 1001 * DAY and tree == 1 for _, t, tree in self.fallen()))

        # Ngày 3: lá rụng vẫn nằm đất; một lá rụng sống lại.
        self.run_day(1002 * DAY, [self.base[0]] + self.base[10:] + new)
        self.assertEqual(len(self.fallen()), 9)
        self.assertIn(self.base[0], self.alive(1))

        # Còn giữ đến sát mốc 7 ngày và xóa ngay khi đủ 7 ngày.
        self.run_day(1008 * DAY - 1, [self.base[0]] + self.base[10:] + new)
        self.assertEqual(len(self.fallen()), 9)
        self.run_day(1008 * DAY, [self.base[0]] + self.base[10:] + new)
        self.assertEqual(self.fallen(), [])

    def test_broken_source_keeps_old_data(self) -> None:
        self.run_day(DAY, self.base)
        with self.assertRaises(SystemExit):
            self.run_day(2 * DAY, self.base[:600])  # cụt hơn một nửa, nguồn kia tải lỗi -> mọi nguồn hỏng
        self.assertEqual(self.meta()["count"], 1500)
        self.assertEqual(self.fallen(), [])

    def test_merge_second_source(self) -> None:
        self.run_day(1000 * DAY, self.base)
        # Gộp nguồn thứ hai lần đầu: tên miền chỉ nó có nằm cuối cây nhưng không tính "mới 24 giờ".
        both = self.base[:50]
        self.run_day(1001 * DAY, self.base, self.extra + both)
        self.assertEqual(self.meta()["count"], 1500 + 1200)
        self.assertEqual(self.meta()["fresh"], 0)
        self.assertEqual(set(self.alive(1)[-1200:]), set(self.extra))
        # Hôm sau nguồn 2 thêm 3 tên miền thật sự mới -> tính "mới".
        later = [f"later{n}.example.net" for n in range(3)]
        self.run_day(1002 * DAY, self.base, self.extra + both + later)
        self.assertEqual(self.meta()["fresh"], 3)
        # Nguồn 2 bỏ 10 tên miền riêng của nó -> rụng; bỏ tên miền nguồn 1 vẫn có -> KHÔNG rụng.
        self.run_day(1003 * DAY, self.base, self.extra[10:] + later)
        self.assertEqual(sorted(d for d, _, _ in self.fallen()), sorted(self.extra[:10]))
        self.assertTrue(set(both) <= set(self.alive(1)))

    def test_one_broken_source_keeps_its_leaves(self) -> None:
        self.run_day(1000 * DAY, self.base)
        self.run_day(1001 * DAY, self.base, self.extra)
        self.run_day(1002 * DAY, self.base, self.extra[:100])   # nguồn 2 cụt bất thường
        self.assertEqual(self.meta()["count"], 2700)
        self.assertEqual(self.fallen(), [])
        self.assertFalse(self.sources()[self.mf]["ok"])
        self.run_day(1003 * DAY, self.base, None)                # nguồn 2 tải lỗi
        self.assertEqual(self.meta()["count"], 2700)
        self.assertEqual(self.fallen(), [])

    def test_stale_source_flagged(self) -> None:
        now = 1000 * DAY
        # Nguồn 1 tự báo đổi lần cuối 5 ngày trước -> đứng yên; nguồn 2 vừa đổi -> bình thường.
        self.run_day(now, self.base, self.extra, pd_time=now - 5 * DAY, mf_time=now - 3600)
        src = self.sources()
        self.assertTrue(src[self.pd]["stale"])
        self.assertFalse(src[self.mf]["stale"])
        with mock.patch.object(self.tool.time, "time", return_value=now):
            self.assertEqual(self.tool.check(), 0)              # còn một nguồn sống: chỉ cảnh báo
        # Không có dòng thời gian: dựa vào dấu vân tay; danh sách y hệt 4 ngày -> đứng yên.
        self.run_day(now + 4 * DAY, self.base, self.extra, pd_time=now - 5 * DAY)
        self.assertTrue(self.sources()[self.mf]["stale"])
        with mock.patch.object(self.tool.time, "time", return_value=now + 4 * DAY):
            self.assertEqual(self.tool.check(), 1)              # mọi nguồn đứng yên: báo lỗi
        # Nguồn 2 đổi nội dung -> hết đứng yên.
        self.run_day(now + 5 * DAY, self.base, self.extra[1:], pd_time=now - 5 * DAY)
        self.assertFalse(self.sources()[self.mf]["stale"])

    # ---- ba cây ----

    def test_tree_one_full_spills_to_tree_two(self) -> None:
        setattr(self.tool, "MAX_LEAVES_PER_TREE", 1000)
        self.run_day(1000 * DAY, self.base)                       # 1500 tên miền, mỗi cây tối đa 1000
        trees = self.trees()
        self.assertEqual([trees[t]["count"] for t in (1, 2, 3)], [1000, 500, 0])
        self.assertEqual([trees[t]["status"] for t in (1, 2, 3)], ["full", "accepting", "waiting"])
        self.assertEqual(self.meta()["count"], 1500)
        self.assertEqual(self.meta()["max"], 1000)
        self.assertEqual(self.alive(1), sorted(self.base)[:1000])   # lần đầu: xếp theo tên
        self.assertEqual(self.alive(2), sorted(self.base)[1000:])
        # Lá mới tiếp tục vào cây 2 (cây 1 đầy), không đụng cây 1.
        new = [f"new{n}.example.org" for n in range(40)]
        self.run_day(1001 * DAY, self.base + new)
        self.assertEqual(self.trees()[1]["count"], 1000)
        self.assertEqual(self.trees()[2]["count"], 540)
        self.assertEqual(self.alive(2)[-40:], sorted(new))
        self.assertEqual(self.fresh_by_tree(), [0, 40, 0])
        # Cây 2 cũng đầy -> tràn sang cây 3.
        more = [f"more{n}.example.org" for n in range(500)]
        self.run_day(1002 * DAY, self.base + new + more)
        self.assertEqual([self.trees()[t]["count"] for t in (1, 2, 3)], [1000, 1000, 40])
        self.assertEqual(self.trees()[3]["status"], "accepting")
        self.assertEqual(self.trees()[2]["status"], "full")

    def fresh_by_tree(self) -> list[object]:
        return [self.trees()[t]["fresh"] for t in (1, 2, 3)]

    def test_new_links_return_to_tree_one_after_it_drops(self) -> None:
        setattr(self.tool, "MAX_LEAVES_PER_TREE", 1000)
        self.run_day(1000 * DAY, self.base)
        tree_two_before = set(self.alive(2))
        dead = self.alive(1)[:20]                                  # 20 lá của cây 1 rụng
        added = [f"new{n}.example.org" for n in range(30)]
        self.run_day(1001 * DAY, [d for d in self.base if d not in dead] + added)
        # Cây 1 còn 980 chỗ trống 20: 20 tên miền mới đầu tiên (theo tên) về cây 1, 10 còn lại sang cây 2.
        self.assertEqual(self.trees()[1]["count"], 1000)
        self.assertEqual(set(self.alive(1)) - set(sorted(self.base)[:1000]), set(sorted(added)[:20]))
        self.assertEqual(set(self.alive(2)), tree_two_before | set(sorted(added)[20:]))
        self.assertTrue(tree_two_before <= set(self.alive(2)))   # lá cũ của cây 2 không bị đổi cây
        # Cây 1 rụng thêm 5 lá, cây 2 chưa đủ -> link mới chỉ về cây 1 trước, cây 2 không nhận.
        survivors = [d for d in self.base if d not in dead]
        dead2 = self.alive(1)[:5]
        snapshot2 = set(self.alive(2))
        later = [f"later{n}.example.org" for n in range(3)]
        self.run_day(1002 * DAY, [d for d in survivors + added if d not in dead2] + later)
        self.assertEqual(set(self.alive(2)), snapshot2)
        self.assertTrue(set(later) <= set(self.alive(1)))
        self.assertEqual(self.trees()[1]["count"], 998)
        self.assertEqual(self.trees()[1]["status"], "accepting")
        self.assertEqual(self.trees()[2]["status"], "idle")         # còn chỗ nhưng lá mới về cây 1 trước
        self.assertEqual({tree for _, _, tree in self.fallen()}, {1})

    def test_leaves_never_move_between_trees(self) -> None:
        setattr(self.tool, "MAX_LEAVES_PER_TREE", 1000)
        self.run_day(1000 * DAY, self.base)
        first = {d: row[4] for d, row in self.registry_rows().items()}
        self.run_day(1001 * DAY, self.base[30:] + [f"new{n}.example.org" for n in range(25)])
        for domain, row in self.registry_rows().items():
            if domain in first:
                self.assertEqual(row[4], first[domain], domain)

    def test_revived_leaf_goes_home_or_to_a_free_tree(self) -> None:
        setattr(self.tool, "MAX_LEAVES_PER_TREE", 1000)
        self.run_day(1000 * DAY, self.base)
        gone = self.alive(1)[0]
        new = ["fill.example.org"]
        self.run_day(1001 * DAY, [d for d in self.base if d != gone] + new)   # chỗ của `gone` bị lá mới lấp
        self.assertIn(new[0], self.alive(1))
        self.assertEqual([t for d, _, t in self.fallen() if d == gone], [1])
        # Hôm sau `gone` sống lại nhưng cây 1 đã đầy -> sang cây 2, giữ nguyên lúc thêm cũ.
        self.run_day(1002 * DAY, self.base + new)
        self.assertNotIn(gone, self.alive(1))
        self.assertIn(gone, self.alive(2))
        self.assertEqual(self.fallen(), [])
        self.assertEqual(self.trees()[1]["count"], 1000)

    def test_all_trees_full_skips_extra_domains_until_room(self) -> None:
        setattr(self.tool, "MAX_LEAVES_PER_TREE", 500)
        self.run_day(1000 * DAY, self.base)                        # 1500 = đầy đúng cả ba cây
        self.assertEqual([self.trees()[t]["status"] for t in (1, 2, 3)], ["full"] * 3)
        extra = [f"extra{n}.example.org" for n in range(7)]
        self.run_day(1001 * DAY, self.base + extra)
        self.assertEqual(self.meta()["count"], 1500)
        self.assertEqual(self.meta()["overflow"], 7)
        self.assertFalse(set(extra) & set(self.registry_rows()))   # chưa ghi sổ
        self.assertFalse(any(t["accepting"] for t in self.trees().values()))
        # Có chỗ trống (một lá cây 2 rụng): chỉ một tên miền thừa (theo tên) vào được, vào cây 2.
        victim = self.alive(2)[0]
        self.run_day(1002 * DAY, [d for d in self.base if d != victim] + extra)
        self.assertEqual(self.meta()["overflow"], 6)
        self.assertIn(sorted(extra)[0], self.alive(2))

    def test_revived_leaf_with_all_trees_full_is_not_shown_as_fallen(self) -> None:
        setattr(self.tool, "MAX_LEAVES_PER_TREE", 500)
        self.run_day(1000 * DAY, self.base)                        # cả ba cây đầy
        gone = self.alive(2)[0]
        filler = "fill.example.org"
        self.run_day(1001 * DAY, [d for d in self.base if d != gone] + [filler])   # chỗ trống bị lấp
        self.assertEqual([d for d, _, _ in self.fallen()], [gone])
        added = self.registry_rows()[gone][1]
        # `gone` sống lại nhưng không còn chỗ: KHÔNG còn hiện là lá rụng, không hiện ở cây nào, sổ vẫn nhớ cây cũ.
        self.run_day(1002 * DAY, self.base + [filler])
        self.assertEqual(self.meta()["overflow"], 1)
        self.assertEqual(self.fallen(), [])
        self.assertNotIn(gone, self.all_alive())
        self.run_day(1010 * DAY, self.base + [filler])              # chờ quá 7 ngày vẫn không bị xóa khỏi sổ
        self.assertIn(gone, self.registry_rows())
        self.assertEqual(self.fallen(), [])
        # Cây 2 có chỗ (filler rụng): `gone` về đúng cây 2, giữ lúc thêm cũ (không thành lá "mới").
        self.run_day(1011 * DAY, self.base)
        self.assertIn(gone, self.alive(2))
        self.assertEqual(self.registry_rows()[gone][1], added)
        self.assertEqual(self.meta()["overflow"], 0)

    def test_waiting_leaf_survives_a_broken_source(self) -> None:
        setattr(self.tool, "MAX_LEAVES_PER_TREE", 500)
        self.run_day(1000 * DAY, self.base)
        gone, filler = self.alive(2)[0], "fill.example.org"
        self.run_day(1001 * DAY, [d for d in self.base if d != gone] + [filler])
        self.run_day(1002 * DAY, self.base + [filler])                 # `gone` sống lại khi cả ba cây đầy: chờ chỗ
        waiting = self.registry_rows()[gone]
        self.assertEqual(waiting[2], str(self.tool.WAITING))
        # Nguồn duy nhất có `gone` tải lỗi, nguồn kia vẫn tốt: giữ dữ liệu cũ của nguồn lỗi, kể cả lá đang chờ.
        self.run_day(1003 * DAY, None, self.extra)
        self.assertEqual(self.registry_rows()[gone], waiting)
        self.assertEqual(self.fallen(), [])

    def test_old_registry_without_tree_column_defaults_to_tree_one(self) -> None:
        # Sổ cũ: 4 cột (tên miền, thêm, rụng, bit nguồn) và 3 cột (trước khi gộp nguồn); một lá đã rụng.
        rows = [f"{d}\t{500 * DAY}\t0\t1" for d in self.base[:1000]]
        rows += [f"{d}\t{500 * DAY}\t0" for d in self.base[1000:]]
        rows.append(f"old.example.org\t{500 * DAY}\t{999 * DAY}\t1")
        (self.root / "registry.tsv.gz").write_bytes(gzip.compress("\n".join(sorted(rows)).encode("utf-8"), 9, mtime=0))
        self.assertEqual({e[3] for e in self.tool.load_registry().values()}, {1})
        new = ["fresh.example.org"]
        self.run_day(1000 * DAY, self.base + new)
        self.assertEqual(self.trees()[1]["count"], 1501)
        self.assertEqual(self.trees()[2]["count"], 0)
        self.assertIn("fresh.example.org", self.alive(1))
        self.assertEqual([(d, tree) for d, _, tree in self.fallen()], [("old.example.org", 1)])
        # Sổ ghi lại đã có cột cây.
        rows5 = self.registry_rows()
        self.assertTrue(all(len(row) == 5 and row[4] == "1" for row in rows5.values()))
        self.assertEqual(self.tool.load_registry()["site0001.example.com"][3], 1)

    def test_find_index_points_to_tree_and_position(self) -> None:
        setattr(self.tool, "MAX_LEAVES_PER_TREE", 1000)
        self.run_day(1000 * DAY, self.base)
        for tree in (1, 2):
            names = self.alive(tree)
            for position in (1, 77, len(names)):
                domain = names[position - 1]
                pack = self.root / "leaves" / f"find-{self.tool.find_bucket(domain):03d}.txt.gz"
                lines = gzip.decompress(pack.read_bytes()).decode("utf-8").split("\n")
                self.assertIn(f"{domain}\t{tree}\t{position}", lines)
        total = sum(len(gzip.decompress(p.read_bytes()).decode("utf-8").split("\n")) if p.stat().st_size else 0
                    for p in (self.root / "leaves").glob("find-*.txt.gz"))
        self.assertEqual(total, 1500)
        self.assertEqual(self.meta()["find"], self.tool.FIND_BUCKETS)

    def test_find_bucket_matches_browser_hash(self) -> None:
        # Cùng FNV-1a 32 bit với community.js (`findBucket`): giá trị cố định để hai bên không lệch.
        self.assertEqual(self.tool.find_bucket("example.com"), 2166136261 and self._fnv("example.com") % 256)
        self.assertEqual(self.tool.find_bucket(""), 2166136261 % 256)

    @staticmethod
    def _fnv(text: str) -> int:
        h = 2166136261
        for byte in text.encode():
            h = ((h ^ byte) * 16777619) & 0xFFFFFFFF
        return h

    def test_parse_domains_skips_comments(self) -> None:
        text = "# Title: x\n! adblock comment\nGood.Example.COM\nbad_domain\nok.example.org # chú thích\n\n"
        self.assertEqual(self.tool.parse_domains(text), {"good.example.com", "ok.example.org"})


if __name__ == "__main__":
    unittest.main()
