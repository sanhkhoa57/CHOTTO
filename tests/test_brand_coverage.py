"""Thương hiệu hay bị giả mạo ở Việt Nam: trang chính thức SAFE, hàng nhái bị cảnh báo (Tầng 3 tắt, không cần mạng)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHOTTO_DATA_DIR", tempfile.mkdtemp(prefix="chotto-test-"))

from chotto.config import validate_config  # noqa: E402
from chotto.engine import Engine  # noqa: E402

OFFICIAL = ("https://techcombank.com/", "https://www.lazada.vn/", "https://tracuu.baohiemxahoi.gov.vn/",
            "https://vietcombank.com.vn/", "https://momo.vn/", "https://dichvucong.gov.vn/")
FAKE = ("https://techcombank-xacthuc.top/", "https://lazada-quatang.store/", "https://bhxh-tracuu.info/",
        "https://vietcombank.com.vn@evil-login.top/", "https://zalo-me.top/xac-minh")


class BrandCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = Engine(validate_config({"tier3_enabled": False, "ml_enabled": False}))

    def test_official_sites_are_safe(self) -> None:
        for url in OFFICIAL:
            with self.subTest(url=url):
                self.assertEqual(self.engine.inspect(url).level, "SAFE")

    def test_lookalikes_are_flagged(self) -> None:
        for url in FAKE:
            with self.subTest(url=url):
                self.assertNotEqual(self.engine.inspect(url).level, "SAFE")


if __name__ == "__main__":
    unittest.main()
