# CHOTTO – hồ sơ nộp Microsoft Store (MSIX)

Đối chiếu: Microsoft Store Policies v7.20 (15/09/2026), App package requirements (24/08/2026).

## Việc chỉ bạn làm được (Partner Center)
1. **Đặt tên app** (Apps and games > New product > MSIX or PWA app). Lấy ở *Product identity*: `Package/Identity/Name`,
   `Package/Identity/Publisher`, `Package/Properties/PublisherDisplayName`, rồi dựng gói:
   `python platforms/PC/windows/build_msix.py --identity-name "<Name>" --publisher "<CN=...>" --publisher-display-name "<Tên>"`
   → nộp `dist/CHOTTO-<ver>-x64.msix` (không cần ký, Store tự ký).
2. **Chạy Windows App Certification Kit:** xem mục "Kiểm tra WACK" ở cuối file.
3. **Privacy policy URL:** `https://chotto.id.vn/privacy` (triển khai lại Vercel trước).
4. **Support contact:** `chotto.support@gmail.com` (đã thêm vào `privacy.html` mục Liên hệ).
5. **Age rating (IARC):** trả lời *có* cho "người dùng tương tác/chia sẻ nội dung" (AI chat, phòng chat cộng đồng trên web).
6. **Khai báo AI tạo sinh (11.16):** đánh dấu "uses live generative AI" trong Partner Center, mô tả có câu disclose (bản nháp dưới).
7. **Restricted capability `runFullTrust`:** dán đoạn giải thích bên dưới.
8. **Ảnh chụp màn hình:** ít nhất 1 (tối đa 10), PNG ≥ 1366x768, không chèn logo/chữ quảng cáo. Gợi ý: Tổng quan, màn hình "Khoan đã!",
   Kiểm tra link, Nhật ký, nhân vật trên taskbar. Logo vuông 300x300: `platforms/PC/windows/msix/Assets/Square310x310Logo.scale-100.png`
   (hoặc xuất lại cỡ 300 bằng `tools/make_icon.py`).
9. **Vercel:** đặt `COMMUNITY_ADMIN_KEY` (chuỗi ngẫu nhiên ≥ 24 ký tự) để xem/xóa tin bị báo cáo:
   `GET /api/community-chat?flagged` và `DELETE /api/community-chat?id=<id>` với header `Authorization: Bearer <key>`.

## Bản nháp (dán vào Partner Center)

**Short description**
Checks links from Zalo before they open and warns you about scams.

**Description**
CHOTTO checks links you click in Zalo before they open. If a link looks like phishing or a scam, CHOTTO shows a warning
screen with a short, deliberate delay so you stop and think before you continue.

How it works: CHOTTO registers as a handler for http and https links. You choose it yourself in Settings > Apps >
Default apps. CHOTTO inspects each link on your device, then opens it in your usual browser. You can switch back or
uninstall at any time.

Features: on-device link checks, an updated list of scam domains, a taskbar mascot, QR code scanning of a screen area
you select, and an optional Family Guard PIN.

Live generative AI: the mascot can answer questions with generative AI. In Free mode your typed question is sent to our
server and then to Google Gemini (fallback: DeepSeek). You can also use your own API key, or Local AI that runs fully on
your device after you download a model. AI answers can be wrong. Use "Report last AI answer" in the mascot menu or in
Settings to report a problem.

Requirements: Microsoft Edge WebView2 Runtime (included in Windows 11). An internet connection is needed for list
updates, domain-age checks and Free AI mode.

**Mô tả tiếng Việt** (manifest khai báo `vi-vn`, Partner Center sẽ yêu cầu trang giới thiệu tiếng Việt)

Mô tả ngắn: Kiểm tra link từ Zalo trước khi mở và cảnh báo bạn về lừa đảo.

Mô tả: CHOTTO kiểm tra link bạn bấm trong Zalo trước khi mở. Link có dấu hiệu lừa đảo sẽ hiện màn hình cảnh báo
với vài giây chờ có chủ đích, để bạn dừng lại suy nghĩ trước khi đi tiếp.

Cách hoạt động: CHOTTO đăng ký nhận link http và https; bạn tự chọn CHOTTO trong Cài đặt > Ứng dụng > Ứng dụng mặc
định. CHOTTO kiểm tra link ngay trên máy rồi mở bằng trình duyệt bạn hay dùng. Bạn đổi lại hoặc gỡ ứng dụng bất cứ lúc nào.

Tính năng: kiểm tra link trên máy, danh sách tên miền lừa đảo được cập nhật, nhân vật trên thanh taskbar, quét mã QR
trong vùng màn hình bạn chọn, mã PIN Bảo vệ Gia đình (tùy chọn).

AI tạo sinh trực tuyến: nhân vật có thể trả lời câu hỏi bằng AI tạo sinh. Ở chế độ Miễn phí, câu bạn gõ được gửi tới
máy chủ của chúng tôi rồi tới Google Gemini (dự phòng: DeepSeek). Bạn cũng có thể dùng khóa API riêng, hoặc AI Local
chạy hoàn toàn trên máy sau khi tải model. Câu trả lời của AI có thể sai; dùng "Báo cáo câu trả lời AI" trong menu
nhân vật hoặc trong Cài đặt để báo cáo.

Yêu cầu: Microsoft Edge WebView2 Runtime (có sẵn trên Windows 11). Cần Internet để cập nhật danh sách, tra tuổi tên
miền và dùng chế độ AI Miễn phí.

**runFullTrust justification**
CHOTTO is a packaged Win32 desktop app (Python, PyInstaller). It runs as a full-trust process to receive http/https
links declared in the manifest and forward them to the browser the user chose, to run a background agent started by its
declared startup task, to capture a user-selected screen area for QR scanning, to draw the taskbar mascot as an overlay
window, and to launch the bundled llama-server process for the optional on-device AI. These functions are not available
to a sandboxed app. No other restricted capability is used.

**Notes for certification**
1. Open CHOTTO (the first-run tour can be skipped), go to Settings and press "Set as link handler". In the Default apps
   page that opens, set CHOTTO for HTTP and HTTPS.
2. CHOTTO only warns about links coming from Zalo; links from any other source open straight in the browser, by design.
   Zalo is not needed for testing: in CHOTTO Settings turn ON "Unknown sources", press Win+D to show the desktop, then press
   Win+R and run `https://vcb-digibanks.top/xac-nhan` (a harmless test address that matches a bank-phishing pattern).
   Expected: the "Hold on" warning screen; "Open anyway" unlocks after a countdown. `https://example.com` opens straight in
   the default browser.
3. The "Check" tab tests a link without opening it.
4. Mascot: double-click it > "Ask Chotto" (Free mode: 3 questions per day, needs chotto.id.vn online). After one answer,
   right-click the mascot > "Report last AI answer…" shows the report flow (copies the Q&A and opens our GitHub issue page).
5. QR: right-click the mascot > "Scan QR" and drag over any QR code.
6. No account needed to check links. Uninstalling from Settings > Apps removes all data.
7. Privacy policy: https://chotto.id.vn/privacy

## Đã kiểm trong repo
- Manifest: `uap3:Protocol` http/https, `desktop:StartupTask` (`CHOTTOAgent.exe`), `runFullTrust` + `internetClient`,
  phiên bản 4 số kết thúc `.0`, en-us + vi-vn (`tests/test_store_compliance.py`).
- 10.2.2: engine AI Local đóng sẵn (`tools/fetch_llama_engine.py`), bản đóng gói không tải file thực thi.
- 10.5: `privacy.html` (song ngữ). 11.16: lọc đầu vào (`speech.check_input`), lọc đầu ra (`ai.is_profane` + `#OFF`),
  báo cáo câu trả lời. 11.12: phòng chat có lọc link/từ tục, nút báo cáo, nội quy, quản trị (cần khóa ở mục 9).
- LICENSE (MIT) + THIRD_PARTY_NOTICES.txt có trong gói.

## Cài thử trên máy này (không cần Store)

Chạy trong PowerShell thường, ở thư mục gốc của repo. Hai gói thử tên `CHOTTO.Test` và `Chotto.Launcher.Test`, cài song song
với bản Store.

```powershell
# 1. Dựng và ký (ra dist\CHOTTO-1.6.2-x64-test.msix và dist\ChottoLauncher-1.1.0-x64-test.msix)
.venv\Scripts\python.exe platforms\PC\windows\build_msix.py --identity-name CHOTTO.Test --sign
.venv\Scripts\python.exe platforms\PC\windows\build_launcher_msix.py --sign

# 2. Cài (máy khác thì phải tin cậy chứng chỉ trước, script dựng có in lệnh)
Add-AppxPackage dist\CHOTTO-1.6.2-x64-test.msix
Add-AppxPackage dist\ChottoLauncher-1.1.0-x64-test.msix

# 3. Thử xong thì dọn
'CHOTTO.Test', 'Chotto.Launcher.Test' | ForEach-Object { Get-AppxPackage $_ } | Remove-AppxPackage
```

Cài lại cùng số phiên bản thì gỡ gói thử trước (lỗi `0x80073CFB`). Khi cả hai CHOTTO cùng có trên máy, Windows có thể hỏi mở
bằng app nào lúc bấm "Mở app".

## Kiểm tra WACK

Mở PowerShell bằng **Run as administrator** (WACK đòi quyền này), ở thư mục gốc của repo. Mỗi gói khoảng vài phút, đừng dùng
máy trong lúc chạy vì WACK tự mở và tắt app.

```powershell
$wack = "${env:ProgramFiles(x86)}\Windows Kits\10\App Certification Kit\appcert.exe"
& $wack reset
& $wack test -appxpackagepath "$PWD\dist\ChottoLauncher-1.1.0-x64-test.msix" -reportoutputpath "$PWD\build\wack-launcher.xml"
& $wack reset
& $wack test -appxpackagepath "$PWD\dist\CHOTTO-1.6.2-x64-test.msix" -reportoutputpath "$PWD\build\wack-chotto.xml"
Select-String 'OVERALL_RESULT="\w+"' build\wack-*.xml | ForEach-Object { $_.Matches.Value }
```
