"""Điều kiện nộp Microsoft Store: báo cáo câu trả lời AI (11.16), trang quyền riêng tư (10.5), giấy phép, manifest MSIX."""
import json
import os
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("CHOTTO_DATA_DIR", tempfile.mkdtemp(prefix="chotto-test-"))

from chotto import __version__  # noqa: E402
from chotto.mascot.taskbar import report_text, report_url  # noqa: E402
from chotto.webhost import _SITE_PAGES  # noqa: E402

NS = {"m": "http://schemas.microsoft.com/appx/manifest/foundation/windows10",
      "uap": "http://schemas.microsoft.com/appx/manifest/uap/windows10",
      "uap3": "http://schemas.microsoft.com/appx/manifest/uap/windows10/3",
      "desktop": "http://schemas.microsoft.com/appx/manifest/desktop/windows10",
      "rescap": "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"}


class AiReportTests(unittest.TestCase):
    def test_report_never_puts_the_conversation_in_the_url(self) -> None:
        parsed = urlparse(report_url())
        self.assertEqual((parsed.scheme, parsed.netloc), ("https", "github.com"))
        self.assertNotIn("body", parse_qs(parsed.query))      # đoạn chat chỉ vào clipboard, người dùng tự dán
        text = report_text("link này có an toàn?", "x" * 5000, "free")
        self.assertIn("link này có an toàn?", text)
        self.assertIn("AI mode: free", text)
        self.assertLess(len(text), 2000)

    def test_model_output_filter_matches_community_chat(self) -> None:
        from chotto.mascot import ai

        for name in ("api/community-chat.js", "api/mascot-chat.js"):         # ba bản phải khớp: app + hai API
            js = (ROOT / name).read_text("utf-8")
            start = js.index("+ [", js.index("const BAD_WORD")) + 2       # mảng từ, không phải lớp ký tự [\p{L}]
            block = js[start:js.index("].join('|')", start)]
            js_words = [w.replace("\\\\", "\\") for w in re.findall(r"'((?:[^'\\]|\\.)*)'", block)]
            self.assertEqual(js_words, list(ai.BAD_WORDS), name)
        self.assertTrue(ai.is_profane("Đồ ĐỊT mẹ"))
        self.assertFalse(ai.is_profane("lon nuoc nay lon, cac ban deo khau trang, Scunthorpe"))
        reply, _ = ai.finish("fuck this link")
        self.assertIn(reply, ai.OFF_REPLIES)

    def test_settings_report_page_is_https(self) -> None:
        self.assertTrue(_SITE_PAGES["report"].startswith("https://github.com/"))

    def test_report_strings_exist_in_both_languages(self) -> None:
        text = (ROOT / "chotto/web/i18n.js").read_text("utf-8")
        for key in ("buddy.report", "buddy.reportBtn", "buddy.reportHint"):
            self.assertEqual(text.count(f'"{key}":'), 2, key)


class ManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        text = (ROOT / "platforms/PC/windows/msix/AppxManifest.template.xml").read_text("utf-8")
        for key, value in (("IDENTITY_NAME", "A.B"), ("PUBLISHER", "CN=X"), ("PUBLISHER_DISPLAY_NAME", "X"),
                           ("VERSION", "1.0.0.0")):
            text = text.replace("{{" + key + "}}", value)
        self.assertNotIn("{{", text)
        self.root = ET.fromstring(text)

    def test_protocols_startup_and_capabilities(self) -> None:
        protocols = {p.get("Name") for p in self.root.iterfind(".//uap3:Protocol", NS)}
        self.assertEqual(protocols, {"http", "https", "chotto-link"})     # chotto-link: Chotto Launcher gửi vé bản quyền
        task = self.root.find(".//desktop:Extension[@Category='windows.startupTask']", NS)
        self.assertIsNotNone(task)
        assert task is not None
        self.assertEqual(task.get("Executable"), "CHOTTOAgent.exe")
        capabilities = self.root.find("m:Capabilities", NS)
        assert capabilities is not None
        caps = {c.get("Name") for c in capabilities}
        self.assertEqual(caps, {"internetClient", "runFullTrust"})

    def test_every_referenced_asset_exists(self) -> None:
        assets = ROOT / "platforms/PC/windows/msix/Assets"
        refs = set(re.findall(r'"(Assets\\[^"]+\.png)"', ET.tostring(self.root, "unicode")))
        refs |= {el.text for el in self.root.iterfind(".//m:Logo", NS) if el.text}
        self.assertTrue(refs)
        for ref in refs:
            stem = Path(ref.replace("\\", "/")).stem
            self.assertTrue(list(assets.glob(f"{stem}.scale-100.png")), ref)


class ListingFilesTests(unittest.TestCase):
    def test_license_notices_and_privacy(self) -> None:
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text("utf-8"))
        notices = (ROOT / "THIRD_PARTY_NOTICES.txt").read_text("utf-8")
        for name in ("llama.cpp", "pywebview", "zxing-cpp", "Inter", "Public Suffix List"):
            self.assertIn(name, notices)
        privacy = (ROOT / "privacy.html").read_text("utf-8")
        self.assertIn('lang="vi"', privacy)
        self.assertIn('lang="en"', privacy)
        builds = {b["src"] for b in json.loads((ROOT / "vercel.json").read_text("utf-8"))["builds"]}
        self.assertIn("privacy.html", builds)

    def test_versions_agree(self) -> None:
        pyproject = (ROOT / "pyproject.toml").read_text("utf-8")
        self.assertIn(f'version = "{__version__}"', pyproject)
        self.assertIn(f'#define AppVersion "{__version__}"', (ROOT / "platforms/PC/windows/chotto.iss").read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
