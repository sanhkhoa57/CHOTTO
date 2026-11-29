"""macOS: tải lại CHOTTO.app cùng phiên bản thì xóa dữ liệu cũ; cập nhật (khác phiên bản) thì giữ."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from chotto import __version__
from chotto.platforms import selfclean


class CheckReinstallTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.data = self.tmp / "data"
        self.data.mkdir()
        (self.data / "config.json").write_text("{}", "utf-8")
        self.wiped: list[bool] = []
        patches = [
            mock.patch.object(selfclean, "enabled", return_value=True),
            mock.patch.object(selfclean, "bundle_path", return_value=self.tmp),
            mock.patch.object(selfclean, "_data_root", return_value=self.data),
            mock.patch.object(selfclean, "wipe", side_effect=lambda: self.wiped.append(True)),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def _mark(self, **values: object) -> None:
        (self.data / "install.json").write_text(json.dumps(values), "utf-8")

    def test_first_run_keeps_data_and_writes_mark(self) -> None:
        selfclean.check_reinstall()
        self.assertEqual(self.wiped, [])
        self.assertEqual(json.loads((self.data / "install.json").read_text("utf-8"))["version"], __version__)

    def test_same_bundle_keeps_data(self) -> None:
        selfclean.check_reinstall()
        selfclean.check_reinstall()
        self.assertEqual(self.wiped, [])

    def test_reinstall_same_version_wipes(self) -> None:
        self._mark(stamp=-1.0, version=__version__)
        selfclean.check_reinstall()
        self.assertEqual(self.wiped, [True])

    def test_update_other_version_keeps(self) -> None:
        self._mark(stamp=-1.0, version="0.0.1")
        selfclean.check_reinstall()
        self.assertEqual(self.wiped, [])

    def test_disabled_outside_bundle(self) -> None:
        with mock.patch.object(selfclean, "enabled", return_value=False):
            self._mark(stamp=-1.0, version=__version__)
            selfclean.check_reinstall()
        self.assertEqual(self.wiped, [])


if __name__ == "__main__":
    unittest.main()
