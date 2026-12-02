"""Nhân vật tự tạo: kiểm tra + chuẩn hóa ảnh người dùng chọn (chotto/mascot/custom.py)."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from chotto.mascot import custom
from chotto.mascot.recolor import POSES, source_poses


class CustomMascotTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("CHOTTO_DATA_DIR")
        os.environ["CHOTTO_DATA_DIR"] = self._tmp.name
        self.src = Path(self._tmp.name) / "in"
        self.src.mkdir()

    def tearDown(self) -> None:
        if self._old is None:
            os.environ.pop("CHOTTO_DATA_DIR", None)
        else:
            os.environ["CHOTTO_DATA_DIR"] = self._old
        self._tmp.cleanup()

    def _sprite(self, name: str, size: tuple[int, int] = (300, 200), fmt: str = "PNG") -> Path:
        img = Image.new("RGBA", size, (0, 0, 0, 0))
        img.paste((200, 30, 30, 255), (50, 40, size[0] - 50, size[1] - 10))
        path = self.src / name
        img.save(path, fmt)
        return path

    def test_fits_into_pose_box_with_feet_on_bottom(self) -> None:
        for n in range(POSES):
            self.assertIsNone(custom.import_pose(n, self._sprite(f"{n}.png")))
        self.assertTrue(custom.complete())
        self.assertIsNotNone(custom.stamp())
        poses = custom.load_poses()
        assert poses is not None
        for n, img in enumerate(poses):
            self.assertEqual(img.size, source_poses()[n][0].size)
            box = img.getchannel("A").getbbox()
            assert box is not None
            self.assertEqual(box[3], img.height)                     # chân chạm đáy
            self.assertTrue(box[2] - box[0] == img.width or box[3] - box[1] == img.height)   # lấp kín một chiều
        self.assertTrue(all(url and url.startswith("data:image/png;base64,") for url in custom.preview_urls()))

    def test_incomplete_set_is_not_used(self) -> None:
        custom.import_pose(0, self._sprite("a.png"))
        self.assertFalse(custom.complete())
        self.assertIsNone(custom.stamp())
        self.assertIsNone(custom.load_poses())

    def test_rejects_bad_images(self) -> None:
        opaque = self.src / "opaque.png"
        Image.new("RGBA", (50, 50), (1, 2, 3, 255)).save(opaque)
        self.assertEqual(custom.import_pose(0, opaque), "no_alpha")
        clear = self.src / "clear.png"
        Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(clear)
        self.assertEqual(custom.import_pose(0, clear), "empty")
        jpg = self.src / "x.jpg"
        Image.new("RGB", (50, 50)).save(jpg, "JPEG")
        self.assertEqual(custom.import_pose(0, jpg), "bad_format")
        junk = self.src / "junk.png"
        junk.write_bytes(b"not an image")
        self.assertEqual(custom.import_pose(0, junk), "bad_format")
        self.assertEqual(custom.import_pose(9, self._sprite("b.png")), "failed")
        self.assertFalse(any(custom.preview_urls()))

    def test_webp_and_clear(self) -> None:
        self.assertIsNone(custom.import_pose(2, self._sprite("w.webp", fmt="WEBP")))
        self.assertIsNotNone(custom.preview_urls()[2])
        custom.clear()
        self.assertEqual(custom.preview_urls(), [None] * POSES)


if __name__ == "__main__":
    unittest.main()
