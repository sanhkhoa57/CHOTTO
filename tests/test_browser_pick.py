"""Mục "Trình duyệt mở link": danh sách trình duyệt (Windows) và lựa chọn đứng đầu khi mở link."""
from __future__ import annotations

import sys
import unittest
from unittest.mock import patch

from chotto.platforms import windows


def _usable(command: str) -> list[str] | None:
    return [command.strip('"')]


@unittest.skipUnless(sys.platform == "win32", "chỉ Windows")
class WindowsBrowserListTest(unittest.TestCase):
    ENTRIES = [
        ("IEXPLORE.EXE", r'"C:\Program Files\Internet Explorer\iexplore.exe"', "Internet Explorer"),
        ("Firefox-308046B0AF4A39CB", r'"C:\Program Files\Mozilla Firefox\firefox.exe"', "Firefox"),
        ("Google Chrome", r'"C:\Users\u\AppData\Local\Google\Chrome\Application\chrome.exe"', "Google Chrome"),
        ("Google Chrome", r'"C:\Program Files\Google\Chrome\Application\chrome.exe"', "Google Chrome"),   # bản HKLM
        ("Microsoft Edge", r'"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"', "Microsoft Edge"),
    ]

    def listed(self) -> list[dict[str, str]]:
        with patch.object(windows, "_start_menu_entries", return_value=iter(self.ENTRIES)), \
                patch.object(windows, "_usable_argv", side_effect=_usable):
            return windows.list_browsers()

    def test_shows_display_names_without_internet_explorer(self) -> None:
        listed = self.listed()
        self.assertEqual([b["name"] for b in listed], ["Google Chrome", "Microsoft Edge", "Firefox"])
        self.assertEqual(listed[2]["id"], "Firefox-308046B0AF4A39CB")       # id vẫn là tên khóa để _candidates tra

    def test_same_key_in_two_hives_is_one_button(self) -> None:
        ids = [b["id"] for b in self.listed()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_pick_comes_first_case_insensitive(self) -> None:
        clients = [(name, command) for name, command, _ in self.ENTRIES]
        with patch.object(windows, "_start_menu_clients", side_effect=lambda: iter(clients)), \
                patch.object(windows, "_usable_argv", side_effect=_usable), \
                patch.object(windows, "_user_choice_progid", return_value=None), \
                patch.object(windows, "_FALLBACKS", ()):
            first = next(windows._candidates({"browser_pick": "firefox-308046b0af4a39cb"}))
            auto = next(windows._candidates({"browser_pick": ""}))
            gone = next(windows._candidates({"browser_pick": "Vivaldi"}))       # đã gỡ: lùi về tự động
            # cài đặt ghi nhớ trình duyệt mặc định thật, không lấy lựa chọn "mở link"
            install = next(windows._candidates({"browser_pick": "firefox-308046b0af4a39cb"}, pick=False))
        self.assertTrue(first[0].endswith("firefox.exe"))
        self.assertTrue(auto[0].endswith("chrome.exe"))
        self.assertEqual(gone, auto)
        self.assertEqual(install, auto)


class MacUninstallTest(unittest.TestCase):
    def test_uninstall_restores_saved_browser_not_pick(self) -> None:
        from chotto.platforms import macos

        cfg = {"browser_pick": "org.mozilla.firefox", "browser_bundle_id": "com.apple.safari"}
        with patch.object(macos, "handler_released", return_value=False), \
                patch.object(macos, "_current_default_bundle", return_value="vn.chotto.app"), \
                patch.object(macos, "_set_url_handler", return_value=True) as set_handler:
            macos.uninstall(cfg)
        set_handler.assert_called_once_with("com.apple.safari")
        self.assertEqual(next(macos._candidates(cfg)), "org.mozilla.firefox")    # mở link vẫn theo lựa chọn


if __name__ == "__main__":
    unittest.main()
