"""Danh tính của app CHOTTO: mọi tên mà hệ điều hành, bộ cài và các app Chotto khác dùng để nhận ra nó.

Một chỗ duy nhất để tra cứu, nhất là khi hệ sinh thái có thêm app (mỗi app phải có bộ tên RIÊNG, kẻo hai app tranh nhau
thư mục dữ liệu, pipe hay ProgId).

ĐỪNG đổi giá trị nào ở đây cho bản đã phát hành: máy người dùng đang giữ dữ liệu và đăng ký theo đúng các tên này
(đổi ``DATA_DIR_NAME`` là mất cài đặt/PIN, đổi ``WIN_PROGID`` là để lại đăng ký mồ côi, đổi ``IPC_PIPE_PREFIX`` là bản
mới không nói chuyện được với agent cũ lúc cập nhật). ``tests/test_identity.py`` khóa các giá trị này.

Module này không import gì của ``chotto`` để module nào cũng dùng được mà không sinh vòng import.
Chữ hiển thị (tiêu đề cửa sổ, hộp thoại "CHOTTO") không thuộc đây.
"""
from __future__ import annotations

from typing import Final

APP_NAME: Final[str] = "CHOTTO"
DATA_DIR_NAME: Final[str] = "CHOTTO"                     # %APPDATA%\CHOTTO, LocalState\CHOTTO (MSIX), Application Support/CHOTTO

# Windows
WIN_PROGID: Final[str] = "ChottoURL"                     # ProgId http/https của bản Inno (HKCU\Software\Classes)
WIN_AGENT_EXE_STEM: Final[str] = "chottoagent"           # CHOTTOAgent.exe: bản sao exe cho StartupTask của MSIX
WIN_EXE_NAMES: Final[frozenset[str]] = frozenset({"chotto.exe", f"{WIN_AGENT_EXE_STEM}.exe"})
IPC_PIPE_PREFIX: Final[str] = "chotto-agent"             # \\.\pipe\chotto-agent-<băm thư mục dữ liệu>
# Giao thức riêng để Chotto Launcher mở app và gửi vé bản quyền (chotto/license.py). KHÔNG thêm vào core.url.SUPPORTED_SCHEMES.
LINK_SCHEME: Final[str] = "chotto-link"
# Thư mục dùng chung của mọi app Chotto (PublisherCacheFolder, khai báo trong manifest MSIX của từng app): Launcher ghi
# chứng nhận Pro ở đây, các app chỉ đọc. STORE_PUBLISHER_ID = phần sau "_" trong PackageFamilyName của bản Store.
WIN_SHARED_FOLDER: Final[str] = "ChottoShared"
WIN_STORE_PUBLISHER_ID: Final[str] = "m82x17fda62k6"

# Bộ cài (chỉ để tra cứu: Python không đọc, test so với file bộ cài)
INNO_APP_ID: Final[str] = "{7C1E4B52-5D0A-4F6B-9A83-2E4C5B9D1F70}"   # khóa Uninstall\<id>_is1 có InstallLocation
MSIX_APP_ID: Final[str] = "App"                          # <Application Id> trong AppxManifest
MSIX_STARTUP_TASK_ID: Final[str] = "ChottoAgent"

# macOS
MAC_BUNDLE_ID: Final[str] = "vn.chotto.app"
MAC_LAUNCH_AGENT_LABEL: Final[str] = "vn.chotto.agent"
MAC_KEYCHAIN_BYOK_SERVICE: Final[str] = "vn.chotto.mascot-byok"     # khóa API riêng của nhân vật (BYOK)

# Web
SITE_URL: Final[str] = "https://chotto.id.vn"
REPO_URL: Final[str] = "https://github.com/sanhkhoa57/CHOTTO"
