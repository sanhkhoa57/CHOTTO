"""Bản MSIX (Microsoft Store): nhận ProgId AppX của gói, không ghi HKCU, bí danh CHOTTOAgent.exe = agent."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CHOTTO_DATA_DIR", tempfile.mkdtemp(prefix="chotto-test-"))

import main  # noqa: E402
from chotto.platforms import windows  # noqa: E402

AUMID = "CHOTTO.LinkGuard_abc123!App"


@unittest.skipUnless(sys.platform == "win32", "registry Windows")
class PackagedHandlerTests(unittest.TestCase):
    def choices(self, http: str, https: str) -> object:
        return patch.object(windows, "_user_choice_progid", side_effect=lambda s="https", strict=False: {"http": http, "https": https}[s])

    def test_packaged_needs_both_schemes_on_our_aumid(self) -> None:
        owners = {"AppXours": AUMID, "ChromeHTML": None}
        with patch.object(windows, "packaged_aumid", return_value=AUMID), \
                patch.object(windows, "_reg_read", side_effect=lambda root, path, name="", flags=0, strict=False:
                             owners.get(path.split("\\")[0])):
            with self.choices("AppXours", "AppXours"):
                self.assertTrue(windows.is_default_handler())
                self.assertFalse(windows.handler_released())
            with self.choices("ChromeHTML", "AppXours"):           # link http vẫn lọt sang Chrome: chưa bảo vệ
                self.assertFalse(windows.is_default_handler())
                self.assertFalse(windows.handler_released())     # nhưng https vẫn của CHOTTO: chưa nhả
            with self.choices("ChromeHTML", "ChromeHTML"):
                self.assertTrue(windows.handler_released())
            with self.choices(windows.PROGID, windows.PROGID):     # bản Inno cài song song không phải gói này
                self.assertFalse(windows.is_default_handler())

    def test_packaged_release_unknown_when_registry_denied(self) -> None:
        from chotto import platforms

        def denied(root: object, path: str, name: str = "", flags: int = 0, strict: bool = False) -> str | None:
            if strict:
                raise PermissionError(5, "Access is denied")
            return None

        with patch.object(windows, "packaged_aumid", return_value=AUMID), patch.object(windows, "_reg_read", denied), \
                patch.object(platforms, "_OS", windows):
            self.assertIsNone(platforms.handler_released())

    def test_unpackaged_needs_both_schemes(self) -> None:
        with patch.object(windows, "packaged_aumid", return_value=None), \
                patch.object(windows, "_progid_command", return_value='"C:\\CHOTTO.exe" "%1"'):
            with self.choices(windows.PROGID, windows.PROGID):
                self.assertTrue(windows.is_default_handler())
            with self.choices("ChromeHTML", windows.PROGID):
                self.assertFalse(windows.is_default_handler())

    def test_packaged_autostart_does_not_touch_registry(self) -> None:
        import winreg

        with patch.object(windows, "packaged_aumid", return_value=AUMID), \
                patch.object(winreg, "CreateKey", side_effect=AssertionError("không được ghi HKCU")), \
                patch.object(winreg, "OpenKey", side_effect=AssertionError("không được ghi HKCU")):
            windows.enable_autostart(["CHOTTO.exe", "agent"])
            windows.disable_autostart()

    def test_packaged_install_skips_registry_and_opens_default_apps(self) -> None:
        import winreg

        cfg: dict[str, object] = {"browser_command": '"C:\\chrome.exe" "%1"'}
        with patch.object(windows, "packaged_aumid", return_value=AUMID), \
                patch.object(windows, "_user_choice_progid", return_value=None), \
                patch.object(winreg, "CreateKey", side_effect=AssertionError("không được ghi HKCU")), \
                patch.object(os, "startfile", create=True) as start:
            windows.install(cfg)
        start.assert_called_once_with(f"ms-settings:defaultapps?registeredAUMID={AUMID}")


@unittest.skipUnless(sys.platform == "win32", "Windows")
class PackagedCallerTests(unittest.TestCase):
    def test_msix_only_flags_zalo_by_foreground(self) -> None:
        cfg = {"zalo_processes": ["zalo.exe"]}
        with patch.object(windows, "_evidence", return_value=(["svchost.exe"], "chrome.exe")), \
                patch.object(windows, "packaged_aumid", return_value=AUMID):
            self.assertIs(windows.detect_caller(cfg).from_zalo, False)           # app khác -> mở thẳng
        with patch.object(windows, "_evidence", return_value=(["svchost.exe"], "zalo.exe")), \
                patch.object(windows, "packaged_aumid", return_value=AUMID):
            self.assertIs(windows.detect_caller(cfg).from_zalo, True)


@unittest.skipUnless(sys.platform == "win32", "Windows")
class OtherChottoNotABrowserTests(unittest.TestCase):
    def test_never_forwards_to_another_chotto_install(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            other = Path(tmp) / "Kizana.CHOTTO_1.5.0.0_x64__x" / "CHOTTO.exe"
            other.parent.mkdir()
            other.write_bytes(b"")
            browser = Path(tmp) / "msedge.exe"
            browser.write_bytes(b"")
            cfg = {"browser_progid": "", "browser_command": f'"{other}" "%1"'}
            with patch.object(windows, "_user_choice_progid", return_value=None), \
                    patch.object(windows, "_start_menu_clients", return_value=iter([("Edge", f'"{browser}"')])), \
                    patch.object(windows, "_FALLBACKS", ()):
                self.assertEqual([argv[0] for argv in windows._candidates(cfg)], [str(browser)])


class StartupAliasTests(unittest.TestCase):
    def test_agent_alias_only_when_frozen_with_that_name(self) -> None:
        with patch.object(sys, "frozen", True, create=True), \
                patch.object(sys, "executable", r"C:\Program Files\WindowsApps\CHOTTO\CHOTTOAgent.exe"):
            self.assertTrue(main._is_startup_alias())
        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "executable", r"C:\x\CHOTTO.exe"):
            self.assertFalse(main._is_startup_alias())
        with patch.object(sys, "executable", r"C:\x\CHOTTOAgent.exe"):
            if not getattr(sys, "frozen", False):
                self.assertFalse(main._is_startup_alias())


if __name__ == "__main__":
    unittest.main()
