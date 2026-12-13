"""Key Pro: tạo bằng ``tools/make_pro_key.py``, người dùng dán vào Chotto Launcher, kiểm ngoại tuyến (``chotto/license.py``)."""
import contextlib
import datetime
import io
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "platforms" / "PC" / "windows"))
os.environ.setdefault("CHOTTO_DATA_DIR", tempfile.mkdtemp(prefix="chotto-test-"))

import make_pro_key  # noqa: E402
from chotto import identity, license  # noqa: E402
from chotto.config import DEFAULTS, data_dir  # noqa: E402
from Launcher.license_crypto import generate_keypair, sign_token  # noqa: E402

STORE = identity.WIN_STORE_PUBLISHER_ID
PAIR = generate_keypair()
TODAY = datetime.date.today()


def key_for(days: int = 30, code: str | None = None, private: str = PAIR.private_key_b64) -> str:
    return make_pro_key.make_key(private, code or license.pc_code(), TODAY + datetime.timedelta(days=days))


def day(offset: int) -> int:
    return int(datetime.datetime.combine(TODAY + datetime.timedelta(days=offset), datetime.time(12)).timestamp())


KEY = key_for()


class Isolated(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for patcher in (mock.patch.dict(os.environ, {"CHOTTO_DATA_DIR": tmp.name}), mock.patch.object(license, "SOLD", True),
                        mock.patch.object(license, "PRO_KEY_PUBLIC", PAIR.public_key_b64)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.path = self.dir / "ChottoShared" / "pro_key.txt"


class KeyTests(Isolated):
    def test_activate_then_remove(self) -> None:
        cfg: dict[str, Any] = dict(DEFAULTS)
        self.assertFalse(license.is_pro())
        self.assertFalse(license.gate(cfg)["ml_enabled"])
        self.assertTrue(license.activate_key(f"  {KEY}\n").valid)
        self.assertTrue(license.is_pro())
        self.assertTrue(license.gate(cfg)["ml_enabled"])
        self.assertFalse(license.custom_mascot_locked())
        state = license.state_for_ui()
        self.assertEqual((state["pro"], state["has_key"]), (True, True))
        self.assertNotIn(KEY, repr(state))
        license.remove_key()
        license.remove_key()                                         # gỡ lần nữa: không lỗi
        self.assertFalse(license.is_pro())

    def test_key_survives_chat_apps(self) -> None:
        wrapped = "\n".join(KEY[i:i + 20] for i in range(0, len(KEY), 20))
        for text in (KEY.lower(), wrapped, KEY.removeprefix("CHOTTO-"), f"\u00a0{KEY}\u00a0"):
            self.assertTrue(license.check_key(text).valid, text)

    def test_bad_keys_are_refused_and_not_stored(self) -> None:
        other = key_for(private=generate_keypair().private_key_b64)
        ticket = sign_token(user_id="u", tier="pro", machine_id=license.machine_id(), expires_at=2**40,
                            private_key_b64=PAIR.private_key_b64, issued_at=1)
        changed = KEY[:12] + ("A" if KEY[12] != "A" else "B") + KEY[13:]
        for text in ("", "CHOTTO-", "CHOTTO-" + "A" * 112, KEY[:-1], KEY + "A", other, changed, ticket, "é" * 112, "x" * 9999):
            self.assertFalse(license.activate_key(text).valid, text[:40])
            self.assertFalse(self.path.exists())
        self.assertFalse(license.check_key(None).valid)  # type: ignore[arg-type]

    def test_bad_key_keeps_the_good_one(self) -> None:
        license.activate_key(KEY)
        license.activate_key("sai")
        self.assertTrue(license.is_pro())

    def test_switching_plans_keeps_the_key(self) -> None:
        self.assertFalse(license.set_plan(False))                    # chưa có key thì không có gì để đổi
        license.activate_key(KEY)
        self.assertTrue(license.set_plan(False))
        self.assertTrue(license.ml_locked() and license.custom_mascot_locked())
        state = license.state_for_ui()
        self.assertEqual((state["pro"], state["has_key"], state["paused"]), (False, True, True))
        license.set_plan(True)
        self.assertTrue(license.is_pro())
        license.set_plan(False)
        license.remove_key()
        self.assertFalse(license.paused())

    def test_removed_key_is_removed_even_if_the_free_mark_stays(self) -> None:
        license.activate_key(KEY)
        license.set_plan(False)
        real = Path.unlink

        def unlink(path: Path, missing_ok: bool = False) -> None:
            if path.name == license.PRO_PAUSED_FILE:
                raise PermissionError("busy")
            real(path, missing_ok=missing_ok)

        with mock.patch.object(Path, "unlink", unlink), self.assertLogs("chotto.license", "WARNING"):
            license.remove_key()
        self.assertFalse(license.key_status().valid)
        license.activate_key(KEY)
        self.assertTrue(license.is_pro())

    def test_guardian_ignores_the_free_choice(self) -> None:
        license.activate_key(KEY)
        license.set_plan(False)
        with mock.patch.object(license, "load_config", return_value={**DEFAULTS, "guardian_enabled": True}):
            self.assertTrue(license.is_pro())                        # Launcher không hỏi PIN nên không được tắt Tầng 2.5
        self.assertFalse(license.is_pro())

    def test_broken_file_is_free(self) -> None:
        self.path.parent.mkdir()
        for raw in (b"", b"{}", b"\xff\xfe\x00", b" " * 9999):
            self.path.write_bytes(raw)
            self.assertFalse(license.is_pro(), raw[:10])

    def test_signature_is_checked_once_per_file(self) -> None:
        license.activate_key(KEY)
        self.assertTrue(license.is_pro())
        with mock.patch.object(license, "_ed25519_verify", side_effect=AssertionError("kiểm lại")):
            self.assertTrue(license.is_pro())

    def test_key_of_another_pc_is_refused(self) -> None:
        self.assertEqual(license.activate_key(key_for(code="0000-1111-2222-3333")).reason, "signature")
        self.assertFalse(self.path.exists())
        license.activate_key(KEY)
        license._KEY_CACHE.clear()
        with mock.patch.object(license, "machine_id", return_value="f" * 32):     # chép pro_key.txt sang máy khác
            self.assertFalse(license.is_pro())

    def test_key_runs_to_the_end_of_its_last_day(self) -> None:
        license.activate_key(KEY)
        self.assertEqual(license.key_info(), {"until": (TODAY + datetime.timedelta(days=30)).isoformat(),
                                              "days_left": 30, "expired": False, "forever": False})
        self.assertTrue(license.is_pro(day(30)))
        self.assertFalse(license.is_pro(day(31)))
        self.assertEqual(license.key_info(day(31))["expired"], True)  # type: ignore[index]

    def test_turning_the_clock_back_does_not_revive_a_key(self) -> None:
        license.activate_key(KEY)
        self.assertFalse(license.is_pro(day(31)))
        self.assertFalse(license.is_pro())                            # đã thấy ngày 31: không sống lại
        license.activate_key(KEY)
        self.assertFalse(license.is_pro())                            # nhập lại cũng không
        self.assertTrue(license.activate_key(key_for(60)).valid)      # key mới thì dùng được
        self.assertTrue(license.is_pro())

    def test_review_key_works_on_any_pc_and_never_expires(self) -> None:
        forever = datetime.date(1970, 1, 1) + datetime.timedelta(days=license.FOREVER_DAYS)
        key = make_pro_key.make_key(PAIR.private_key_b64, license.ANY_PC, forever)
        with mock.patch.object(license, "machine_id", return_value="a" * 32):
            self.assertTrue(license.activate_key(key).valid)
            self.assertTrue(license.is_pro(day(5000)))
            self.assertTrue(license.key_info()["forever"])            # type: ignore[index]

    def test_dated_key_cannot_be_for_every_pc(self) -> None:
        key = make_pro_key.make_key(PAIR.private_key_b64, license.ANY_PC, TODAY + datetime.timedelta(days=30))
        self.assertEqual(license.check_key(key).reason, "signature")

    def test_expired_key_is_not_stored(self) -> None:
        self.assertEqual(license.activate_key(key_for(-1)).reason, "expired")
        self.assertFalse(self.path.exists())

    def test_old_google_ticket_still_counts(self) -> None:
        ticket = license.LicenseStatus(True, "pro", 1, 2, "ok")
        with mock.patch.object(license, "status", return_value=ticket):
            self.assertTrue(license.is_pro())
            self.assertFalse(license.state_for_ui()["has_key"])


class AppTests(Isolated):
    def test_app_cannot_change_the_key(self) -> None:
        from chotto.webhost import AppApi                            # nhập, gỡ, đổi gói: chỉ ở Chotto Launcher

        self.assertFalse([name for name in ("activate_key", "remove_key", "set_plan") if hasattr(AppApi, name)])


class ToolTests(Isolated):
    def run_tool(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            return make_pro_key.main(list(args), self.dir), out.getvalue()

    def test_init_once_then_make_keys(self) -> None:
        code = license.pc_code()
        self.assertEqual(self.run_tool(code)[0], 2)                  # chưa có khóa ký
        status, out = self.run_tool("--init")
        self.assertEqual(status, 0)
        self.assertNotIn((self.dir / "pro_key.env").read_text("utf-8").strip().split("=", 1)[1], out)
        self.assertEqual(self.run_tool("--init")[0], 2)              # không bao giờ đè khóa cũ
        self.assertEqual(self.run_tool(code)[0], 1)                  # app đang chứa khóa công khai khác
        self.assertEqual(self.run_tool("sai-ma")[0], 2)
        with mock.patch.object(license, "PRO_KEY_PUBLIC", out.split('"')[1]):
            status, out = self.run_tool(code.lower().replace("-", ""), "An", "--days", "7")
            key = out.split()[0]
            self.assertEqual(status, 0)
            self.assertTrue(license.check_key(key).valid)
            self.assertFalse(license.check_key(key, day(8)).valid)
            status, out = self.run_tool("--review")
            self.assertEqual(status, 0)
            self.assertTrue(license.check_key(out.split()[0], day(9000)).valid)
        self.assertIn(key, (self.dir / "pro_keys.csv").read_text("utf-8-sig"))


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

    def test_no_shared_folder_outside_windows(self) -> None:
        env = {k: v for k, v in os.environ.items() if k not in ("CHOTTO_DATA_DIR", "LOCALAPPDATA")}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertIsNone(license.shared_dir())
            self.assertEqual(license.key_status().reason, "none")

    def test_tests_never_touch_the_real_folder(self) -> None:
        self.assertEqual(license.shared_dir(), data_dir() / "ChottoShared")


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

    def test_test_packages_keep_their_own_name(self) -> None:
        import build_launcher_msix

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
