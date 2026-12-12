"""Chứng nhận Pro mua trên Microsoft Store: Launcher ghi (``Launcher/entitlement.py``), CHOTTO chỉ đọc (``chotto/license.py``)."""
import base64
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "platforms" / "PC" / "windows"))
os.environ.setdefault("CHOTTO_DATA_DIR", tempfile.mkdtemp(prefix="chotto-test-"))

from chotto import identity, license  # noqa: E402
from chotto.config import DEFAULTS, data_dir  # noqa: E402
from chotto.platforms import dpapi  # noqa: E402
from Launcher import entitlement as writer  # noqa: E402

WINDOWS = sys.platform == "win32"
STORE = identity.WIN_STORE_PUBLISHER_ID


def seal(**changes: Any) -> str:
    """File chứng nhận với vài trường bị đổi (None = bỏ trường đó)."""
    inner: dict[str, Any] = {"product": "chotto-pro", "mid": license.machine_id(), "source": "store", "addon": "X", "iat": 1}
    inner.update(changes)
    inner = {k: v for k, v in inner.items() if v is not None}
    data = dpapi.protect(json.dumps(inner).encode("utf-8"), license.ENTITLEMENT_ENTROPY)
    return json.dumps({"v": 1, "data": base64.b64encode(data).decode("ascii")})


class Isolated(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.dict(os.environ, {"CHOTTO_DATA_DIR": tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.path = Path(tmp.name) / "ChottoShared" / "pro_entitlement.json"

    def put(self, text: str) -> None:
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_text(text, "utf-8")


@unittest.skipUnless(WINDOWS, "DPAPI chỉ có trên Windows")
class ReadWriteTests(Isolated):
    def test_grant_then_revoke(self) -> None:
        self.assertEqual(license.get_license_status().reason, "none")
        self.assertEqual(writer.grant("store", "9ABC"), self.path)
        current = license.get_license_status()
        self.assertEqual((current.valid, current.tier, current.expires_at), (True, "pro", 0))
        self.assertTrue(license.is_pro())
        self.assertTrue(license.state_for_ui()["pro"])
        writer.revoke()
        self.assertFalse(license.is_pro())
        writer.revoke()                                              # gỡ lần nữa: không lỗi

    def test_owner_can_pause_pro(self) -> None:
        writer.grant("store", "9ABC", paused=True)
        current = license.get_license_status()
        self.assertEqual((current.valid, current.tier, current.reason), (True, "free", "paused"))
        self.assertFalse(license.is_pro())
        self.assertFalse(license.state_for_ui()["pro"])
        writer.grant("store", "9ABC")
        self.assertTrue(license.is_pro())

    def test_unlocks_tier25(self) -> None:
        cfg: dict[str, Any] = dict(DEFAULTS)
        self.assertFalse(license.gate(cfg)["ml_enabled"])
        writer.grant("store", "X")
        self.assertTrue(license.gate(cfg)["ml_enabled"])

    def test_never_expires(self) -> None:
        writer.grant("store", "X")
        self.assertTrue(license.is_pro(int(time.time()) + 50 * 365 * 86400))
        self.assertTrue(license.is_pro(0))                           # đồng hồ máy sai cũng không mất gói đã mua

    def test_file_hides_machine_id(self) -> None:
        writer.grant("store", "X")
        self.assertNotIn(license.machine_id(), self.path.read_text("utf-8"))

    def test_rejections(self) -> None:
        good = json.loads(seal())
        flipped = bytearray(base64.b64decode(good["data"]))
        flipped[-1] ^= 1
        other_salt = base64.b64encode(dpapi.protect(b"{}")).decode("ascii")      # DPAPI đúng máy nhưng khác "muối"
        cases = {
            "{hong": "malformed", "[]": "malformed", "{}": "malformed", "": "malformed",
            json.dumps({"v": 2, "data": good["data"]}): "malformed",
            json.dumps({"v": 1, "data": 5}): "malformed",
            json.dumps({"v": 1, "data": "@@"}): "malformed",
            json.dumps({"v": 1, "data": base64.b64encode(bytes(flipped)).decode("ascii")}): "sealed",
            json.dumps({"v": 1, "data": other_salt}): "sealed",
            seal(mid="0" * 32): "machine",
            seal(product="khac"): "payload",
            seal(source="free"): "payload",
            seal(source=None): "payload",
            seal(iat="1"): "payload",
            " " * 20000: "malformed",
        }
        for text, reason in cases.items():
            self.put(text)
            result = license.entitlement()
            self.assertEqual((result.valid, result.reason), (False, reason), text[:60])
            self.assertFalse(license.is_pro())

    def test_mock_only_outside_released_builds(self) -> None:
        writer.grant("mock", "X")
        self.assertTrue(license.is_pro())
        with mock.patch.object(license, "mock_allowed", return_value=False):
            self.put(seal(source="mock", iat=12345))
            self.assertEqual(license.entitlement().reason, "mock")
            with self.assertRaises(ValueError):
                writer.grant("mock", "X")
            self.put(seal(iat=123456))
            self.assertTrue(license.is_pro())

    def test_old_google_ticket_still_counts(self) -> None:
        ticket = license.LicenseStatus(True, "pro", 1, 2, "ok")
        with mock.patch.object(license, "status", return_value=ticket):
            self.assertTrue(license.is_pro())
            self.put("{hong")
            self.assertEqual(license.get_license_status(), ticket)   # chứng nhận hỏng không làm mất vé còn hạn

    def test_unchanged_file_is_not_decrypted_again(self) -> None:
        writer.grant("store", "X")
        self.assertTrue(license.is_pro())
        with mock.patch.object(dpapi, "unprotect", side_effect=AssertionError("giải mã lại")):
            self.assertTrue(license.is_pro())

    def test_reader_survives_constant_rewrites(self) -> None:
        writer.grant("store", "X")
        self.assertTrue(license.is_pro())
        stop = threading.Event()
        errors: list[BaseException] = []

        def rewrite() -> None:
            try:
                for n in range(60):
                    writer.grant("store", "X", now=n + 1)
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)
            finally:
                stop.set()

        thread = threading.Thread(target=rewrite)
        thread.start()
        lost = 0
        while not stop.is_set():
            lost += not license.is_pro()
        thread.join()
        self.assertEqual((errors, lost), ([], 0))


class PlaceTests(unittest.TestCase):
    def place(self, publisher: str | None, frozen: bool) -> str:
        env = {k: v for k, v in os.environ.items() if k != "CHOTTO_DATA_DIR"}
        env["LOCALAPPDATA"] = r"C:\L"
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(license, "package_publisher_id", return_value=publisher), \
                mock.patch.object(sys, "frozen", frozen, create=True), mock.patch.object(sys, "platform", "win32"):
            return str(license.shared_dir()).replace("/", "\\")

    def test_folder_per_kind_of_build(self) -> None:
        self.assertEqual(self.place(STORE, True), rf"C:\L\Publishers\{STORE}\ChottoShared")            # Store
        self.assertEqual(self.place("pmgj0mnyk922m", True), r"C:\L\Publishers\pmgj0mnyk922m\ChottoShared")  # gói thử
        self.assertEqual(self.place(None, True), rf"C:\L\Publishers\{STORE}\ChottoShared")             # bản cài .exe
        self.assertEqual(self.place(None, False), r"C:\L\ChottoShared")                                # mã nguồn

    def test_mock_allowed(self) -> None:
        for publisher, frozen, expected in ((STORE, True, False), (STORE, False, False), (None, True, False),
                                            ("pmgj0mnyk922m", True, True), (None, False, True)):
            with mock.patch.object(license, "package_publisher_id", return_value=publisher), \
                    mock.patch.object(sys, "frozen", frozen, create=True):
                self.assertEqual(license.mock_allowed(), expected, (publisher, frozen))

    def test_no_shared_folder_outside_windows(self) -> None:
        env = {k: v for k, v in os.environ.items() if k not in ("CHOTTO_DATA_DIR", "LOCALAPPDATA")}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertIsNone(license.shared_dir())
            self.assertEqual(license.entitlement().reason, "none")

    def test_tests_never_touch_the_real_folder(self) -> None:
        self.assertEqual(license.shared_dir(), data_dir() / "ChottoShared")

    def test_writer_asks_windows_inside_a_package(self) -> None:
        env = {k: v for k, v in os.environ.items() if k != "CHOTTO_DATA_DIR"}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(license, "package_publisher_id", return_value=STORE):
            with mock.patch.object(writer, "_winrt_folder", return_value=Path("W")):
                self.assertEqual(writer.folder(), Path("W"))
            if WINDOWS:
                with mock.patch.object(writer, "_winrt_folder", side_effect=RuntimeError("COM")), \
                        self.assertLogs(writer._LOG, "WARNING"):
                    self.assertEqual(writer.folder(), license.shared_dir())


class ManifestTests(unittest.TestCase):
    def test_store_publisher_id_matches_the_publisher(self) -> None:
        import hashlib

        digest = hashlib.sha256("CN=0E59D284-D576-4C73-8008-BBC9EFCC9654".encode("utf-16-le")).digest()[:8]
        bits = "".join(f"{byte:08b}" for byte in digest) + "0"
        alphabet = "0123456789abcdefghjkmnpqrstvwxyz"
        self.assertEqual("".join(alphabet[int(bits[i:i + 5], 2)] for i in range(0, 65, 5)), STORE)

    def test_both_packages_declare_the_shared_folder(self) -> None:
        import build_launcher_msix

        foundation = "{http://schemas.microsoft.com/appx/manifest/foundation/windows10}"
        launcher = build_launcher_msix.MANIFEST.format(name="A", publisher="CN=X", publisher_name="X", version="1.0.0.0",
                                                       exe="E")
        chotto = (ROOT / "platforms/PC/windows/msix/AppxManifest.template.xml").read_text("utf-8")
        for text in (launcher, chotto):
            root = ET.fromstring(text.split("?>", 1)[1])
            # Cấp <Package> và namespace gốc: đặt trong <Application> hay dùng uap: là MakeAppx từ chối.
            extension = root.find(f"{foundation}Extensions/{foundation}Extension")
            assert extension is not None
            self.assertEqual(extension.get("Category"), "windows.publisherCacheFolders")
            folders = [f.get("Name") for f in extension.iter(f"{foundation}Folder")]
            self.assertEqual(folders, [identity.WIN_SHARED_FOLDER])

    def test_store_package_needs_the_addon_id_and_test_packages_keep_their_own_name(self) -> None:
        import build_launcher_msix

        with mock.patch.object(build_launcher_msix.store_iap, "PRO_ADDON_STORE_ID", ""), \
                mock.patch.object(sys, "argv", ["build"]), self.assertRaisesRegex(SystemExit, "PRO_ADDON_STORE_ID"):
            build_launcher_msix.main()
        path = build_launcher_msix.common.package_path
        self.assertEqual(path("CHOTTO", "1.2.3.0", False).name, "CHOTTO-1.2.3-x64.msix")
        self.assertEqual(path("CHOTTO", "1.2.3.0", True).name, "CHOTTO-1.2.3-x64-test.msix")

    def test_launcher_versions_match(self) -> None:
        import build_launcher_msix
        from chotto import __version__
        from Launcher import registry

        iss = (ROOT / "platforms/PC/windows/launcher.iss").read_text("utf-8")
        self.assertIn(f'#define AppVersion "{build_launcher_msix.VERSION.rsplit(".", 1)[0]}"', iss)
        self.assertEqual(registry.ECOSYSTEM_APPS[0].version_hint, f"v{__version__}")


if __name__ == "__main__":
    unittest.main()
