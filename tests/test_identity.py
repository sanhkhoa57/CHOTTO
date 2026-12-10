"""Danh tính app (``chotto/identity.py``): giá trị đã phát hành không được đổi, và phải khớp file bộ cài."""
import os
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("CHOTTO_DATA_DIR", tempfile.mkdtemp(prefix="chotto-test-"))

from chotto import identity  # noqa: E402

WIN = ROOT / "platforms" / "PC" / "windows"
NS = {"m": "http://schemas.microsoft.com/appx/manifest/foundation/windows10",
      "desktop": "http://schemas.microsoft.com/appx/manifest/desktop/windows10"}


class FrozenValuesTests(unittest.TestCase):
    def test_released_names_never_change(self) -> None:
        # Máy người dùng đang giữ dữ liệu/đăng ký theo các tên này. Muốn đổi thì phải có đường di chuyển, không sửa test.
        self.assertEqual(identity.APP_NAME, "CHOTTO")
        self.assertEqual(identity.DATA_DIR_NAME, "CHOTTO")
        self.assertEqual(identity.WIN_PROGID, "ChottoURL")
        self.assertEqual(identity.WIN_AGENT_EXE_STEM, "chottoagent")
        self.assertEqual(identity.WIN_EXE_NAMES, frozenset({"chotto.exe", "chottoagent.exe"}))
        self.assertEqual(identity.IPC_PIPE_PREFIX, "chotto-agent")
        self.assertEqual(identity.MAC_BUNDLE_ID, "vn.chotto.app")
        self.assertEqual(identity.MAC_LAUNCH_AGENT_LABEL, "vn.chotto.agent")
        self.assertEqual(identity.MAC_KEYCHAIN_BYOK_SERVICE, "vn.chotto.mascot-byok")
        self.assertEqual(identity.SITE_URL, "https://chotto.id.vn")
        self.assertEqual(identity.REPO_URL, "https://github.com/sanhkhoa57/CHOTTO")

    def test_urls_have_no_trailing_slash(self) -> None:
        # Các module ghép f"{SITE_URL}/..." nên dấu / cuối sẽ thành "//".
        for url in (identity.SITE_URL, identity.REPO_URL):
            self.assertFalse(url.endswith("/"), url)

    def test_modules_use_identity(self) -> None:
        from chotto.mascot import ai, speech, taskbar
        from chotto.platforms import common, selfclean, windows
        from chotto.service import ipc
        from chotto.webhost import _SITE_PAGES

        self.assertEqual(common.OWN_BUNDLE, identity.MAC_BUNDLE_ID)
        self.assertEqual(windows.PROGID, identity.WIN_PROGID)
        self.assertEqual(windows.APP_KEY, r"Software\Clients\StartMenuInternet\CHOTTO")
        self.assertEqual(ai._KEYCHAIN_SERVICE, selfclean._KEYCHAIN_SERVICE)   # gỡ app trên Mac phải xóa đúng mục Keychain
        self.assertEqual(speech.DEFAULT_API, "https://chotto.id.vn/api/mascot-chat")
        self.assertEqual(taskbar._REPORT_URL, "https://github.com/sanhkhoa57/CHOTTO/issues/new")
        self.assertEqual(_SITE_PAGES["privacy"], "https://chotto.id.vn/privacy")
        if sys.platform == "win32":
            address, family = ipc.endpoint(Path(tempfile.gettempdir()))
            self.assertEqual(family, "AF_PIPE")
            self.assertTrue(address.startswith(r"\\.\pipe\chotto-agent-"), address)


class InstallerFilesTests(unittest.TestCase):
    def test_inno_app_id(self) -> None:
        text = (WIN / "chotto.iss").read_text("utf-8-sig")
        # Inno viết "{{" cho một dấu "{" trong AppId.
        match = re.search(r"^AppId=\{(\{[0-9A-F-]+\})\s*$", text, re.MULTILINE)
        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual(match.group(1), identity.INNO_APP_ID)

    def test_msix_manifest(self) -> None:
        root = ET.parse(WIN / "msix" / "AppxManifest.template.xml").getroot()
        app = root.find("m:Applications/m:Application", NS)
        assert app is not None
        self.assertEqual(app.get("Id"), identity.MSIX_APP_ID)
        task_ext = app.find("m:Extensions/desktop:Extension[@Category='windows.startupTask']", NS)
        assert task_ext is not None
        self.assertEqual(Path(task_ext.get("Executable") or "").stem.lower(), identity.WIN_AGENT_EXE_STEM)
        task = task_ext.find("desktop:StartupTask", NS)
        assert task is not None
        self.assertEqual(task.get("TaskId"), identity.MSIX_STARTUP_TASK_ID)

    def test_build_msix_copies_agent_exe_with_the_same_name(self) -> None:
        text = (WIN / "build_msix.py").read_text("utf-8")
        self.assertRegex(text.lower(), re.escape(identity.WIN_AGENT_EXE_STEM) + r"\.exe")

    def test_macos_bundle_id(self) -> None:
        text = (ROOT / "platforms" / "PC" / "macos" / "macos_setup.py").read_text("utf-8")
        self.assertIn(f'"CFBundleIdentifier": "{identity.MAC_BUNDLE_ID}"', text)


if __name__ == "__main__":
    unittest.main()
