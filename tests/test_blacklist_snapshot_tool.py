"""tools/build_blacklist_snapshot.py: không bao giờ đóng vào bộ cài một bản danh sách đen hỏng, cụt hoặc co lại bất thường."""
import contextlib
import importlib.util
import io
import logging
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from chotto.tier1 import Blacklist

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("build_blacklist_snapshot", ROOT / "tools" / "build_blacklist_snapshot.py")
assert _spec is not None and _spec.loader is not None
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

MIT = "MIT License\n\nPermission is hereby granted, free of charge...\n"


class SnapshotToolTests(unittest.TestCase):
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dest = Path(temp.name) / "vendor" / "blacklist_snapshot"
        response = MagicMock()
        response.__enter__.return_value.read.return_value = MIT.encode()
        for p in (patch.object(tool, "DEST", self.dest), patch.object(tool, "MIN_ENTRIES", 5),
                  patch.object(tool, "SOURCE_MIN", {"Phishing.Database": 3, "malware-filter phishing-filter": 1}),
                  patch.dict(os.environ, {}),                       # main() đặt CHOTTO_DATA_DIR
                  patch("urllib.request.urlopen", return_value=response)):
            p.start()
            self.addCleanup(p.stop)
        self.downloads = 0

    def fake_update(self, sizes):
        """Giả ``update_from_sources``: ghi log như thật và dựng danh sách trong thư mục dữ liệu tạm."""
        def run(rules, timeout, log):
            self.downloads += 1
            entries = []
            for name, size in sizes.items():
                log(f"  [OK] {name}: {size} mục")
                entries += [f"{name[:5].lower()}-{i}.example" for i in range(size)]
            return Blacklist().rebuild(entries)
        return patch("chotto.tier1.update_from_sources", side_effect=run)

    def run_tool(self, *argv):
        with patch("sys.argv", ["tool", *argv]), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            code = tool.main()
        return code, err.getvalue()

    def test_builds_valid_snapshot_and_reuses_it(self):
        with self.fake_update({"Phishing.Database": 8, "malware-filter phishing-filter": 2}):
            self.assertEqual(self.run_tool()[0], 0)
            self.assertEqual(tool._validate(self.dest), 10)
            self.assertEqual(self.run_tool()[0], 0)
        self.assertEqual(self.downloads, 1)
        for name in tool.REQUIRED:
            self.assertTrue((self.dest / name).is_file(), name)
        self.assertIn("CC BY-SA 4.0", (self.dest / "NOTICE.txt").read_text("utf-8"))

    def test_corrupt_cache_is_rebuilt_not_reused(self):
        with self.fake_update({"Phishing.Database": 8, "malware-filter phishing-filter": 2}):
            self.run_tool()
            (self.dest / "blacklist.fp").write_bytes(b"cut")
            self.assertEqual(self.run_tool()[0], 0)
        self.assertEqual(self.downloads, 2)
        self.assertEqual(tool._validate(self.dest), 10)

    def test_short_source_is_refused(self):
        with self.fake_update({"Phishing.Database": 8, "malware-filter phishing-filter": 0}):
            code, err = self.run_tool()
        self.assertEqual(code, 1)
        self.assertIn("malware-filter", err)
        self.assertFalse(self.dest.exists())

    def test_shrunk_build_is_refused_unless_allowed(self):
        with self.fake_update({"Phishing.Database": 20, "malware-filter phishing-filter": 2}):
            self.run_tool()
        with self.fake_update({"Phishing.Database": 6, "malware-filter phishing-filter": 2}):
            code, err = self.run_tool("--max-age-hours", "0")
            self.assertEqual(code, 1)
            self.assertIn("--allow-shrink", err)
            self.assertEqual(tool._validate(self.dest), 22)            # bản cũ còn nguyên
            self.assertEqual(self.run_tool("--max-age-hours", "0", "--allow-shrink")[0], 0)
        self.assertEqual(tool._validate(self.dest), 8)


if __name__ == "__main__":
    unittest.main()
