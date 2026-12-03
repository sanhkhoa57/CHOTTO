"""community/tools/build_community_leaves.py: thêm lá mới, lá rụng khi tên miền rời MỌI nguồn, xóa sau 7 ngày,
gộp nhiều nguồn, một nguồn hỏng không làm rụng oan, báo nguồn đứng yên."""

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
    sys.modules[spec.name] = module  # dataclass cần module có trong sys.modules (Python 3.14)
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
        return {s["name"]: s for s in self.meta()["sources"]}  # type: ignore[union-attr]

    def alive(self) -> list[str]:
        names: list[str] = []
        for pack in sorted((self.root / "leaves").glob("leaves-*.txt.gz")):
            names += gzip.decompress(pack.read_bytes()).decode("utf-8").split("\n")
        return names

    def fallen(self) -> list[list[object]]:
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
        self.assertEqual(self.alive()[-5:], sorted(new))
        self.assertEqual(sorted(d for d, _ in self.fallen()), sorted(self.base[:10]))
        self.assertTrue(all(t == 1001 * DAY for _, t in self.fallen()))

        # Ngày 3: lá rụng vẫn nằm đất; một lá rụng sống lại.
        self.run_day(1002 * DAY, [self.base[0]] + self.base[10:] + new)
        self.assertEqual(len(self.fallen()), 9)
        self.assertIn(self.base[0], self.alive())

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
        self.assertEqual(set(self.alive()[-1200:]), set(self.extra))
        # Hôm sau nguồn 2 thêm 3 tên miền thật sự mới -> tính "mới".
        later = [f"later{n}.example.net" for n in range(3)]
        self.run_day(1002 * DAY, self.base, self.extra + both + later)
        self.assertEqual(self.meta()["fresh"], 3)
        # Nguồn 2 bỏ 10 tên miền riêng của nó -> rụng; bỏ tên miền nguồn 1 vẫn có -> KHÔNG rụng.
        self.run_day(1003 * DAY, self.base, self.extra[10:] + later)
        self.assertEqual(sorted(d for d, _ in self.fallen()), sorted(self.extra[:10]))
        self.assertTrue(set(both) <= set(self.alive()))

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

    def test_parse_domains_skips_comments(self) -> None:
        text = "# Title: x\n! adblock comment\nGood.Example.COM\nbad_domain\nok.example.org # chú thích\n\n"
        self.assertEqual(self.tool.parse_domains(text), {"good.example.com", "ok.example.org"})


if __name__ == "__main__":
    unittest.main()
