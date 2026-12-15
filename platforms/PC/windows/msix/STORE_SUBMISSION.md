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

## CHOTTO 1.6.3 (2026-12-15): danh sách đen đóng sẵn trong gói

Sửa lỗ hổng: cài mới thì ~1,5 phút đầu chưa có danh sách đen (người dùng bấm link lừa đảo `facebookpaylinks.serveuser.com`
trong Zalo đúng lúc đó, bị chấm An toàn). Gói nay kèm bản dựng sẵn (`tools/build_blacklist_snapshot.py`, +9 MB), app tự tải
bản mới sau 10 giây như cũ. Chỉ cập nhật gói, KHÔNG đổi Description, privacy, độ tuổi, khai báo dữ liệu, ghi chú duyệt.
Partner Center > CHOTTO > Start update > Packages (tải `dist/CHOTTO-1.6.3-x64.msix`, gỡ gói 1.6.2) > Store listings
(What's new, mỗi ngôn ngữ) > Submit.

**What's new**
Protection now works the moment Chotto is installed: the scam-link list ships with the app instead of downloading in
the first minutes. Chotto still downloads the latest list right after installation and every day.

Có gì mới: Chotto bảo vệ ngay khi vừa cài xong: danh sách link lừa đảo có sẵn trong ứng dụng, không phải chờ tải trong
những phút đầu. Chotto vẫn tải danh sách mới nhất ngay sau khi cài và mỗi ngày.

## Bản cập nhật Pro bằng key (CHOTTO 1.6.2 + Chotto Launcher 1.1.0, 2026-12-13)

App **không có nút mua**, chỉ có ô nhập key trong Launcher. Key bán ngoài app. KHÔNG tick "thanh toán bên thứ ba" (đây là cách
đọc chính sách của mình, chính sách 7.20 không nói gì về key bán ngoài, người duyệt vẫn có thể từ chối).

**Thứ tự:** nộp Launcher trước, được duyệt rồi mới nộp CHOTTO (người duyệt CHOTTO cần Launcher bản mới để nhập key).
Giá: 2.000đ / 30 ngày. `<KEY>` phải điền trước khi dán. Bản đã điền sẵn key nằm ở `~/.chotto-license/store_review_notes.txt` (không commit).
Repo công khai: **đừng bao giờ ghi key duyệt vào file trong repo**.

### 1. Chotto Launcher 1.1.0 (`dist/ChottoLauncher-1.1.0-x64.msix`)

**What's new**
Pro is now unlocked with a license key. No account or sign-in needed.

Có gì mới: Gói Pro nay mở bằng key. Không cần tài khoản hay đăng nhập.

**Description** (thêm vào cuối mô tả)
Chotto Pro is optional paid content, unlocked with a license key obtained from the publisher outside the app (contact
chotto.support@gmail.com). Price: 2,000 VND per 30 days, one PC per key. There is no automatic renewal. This is a trial sale running for about one week; keys already sold keep working until their expiry date.

Chotto Pro là phần trả phí tùy chọn, mở bằng key nhận từ nhà phát hành bên ngoài ứng dụng (liên hệ
chotto.support@gmail.com). Giá: 2.000đ cho 30 ngày, mỗi key dùng trên một máy. Không tự động gia hạn. Đây là đợt bán thử khoảng 1 tuần; key đã bán vẫn dùng được tới hết hạn.

**Notes for certification**
1. No account or sign-in. The app contains no purchase button and takes no payment.
2. To test Pro: open Chotto Launcher, click the user icon (top right) > Plans > "Enter key", paste the key below, press
   "Activate". The Pro card shows the current plan and "No expiry".
3. Review key (works on any PC, for certification only):
   <KEY>
4. Normal customer keys are tied to one PC (the "PC code" shown in the same dialog) and expire after 30 days.
5. "Remove key from this PC" below the plan cards returns to Free.
6. Privacy policy: https://chotto.id.vn/privacy

**runFullTrust justification**
Chotto Launcher is a packaged Win32 desktop app (Python, PyInstaller). It needs full trust to show its WebView2 window,
detect and start the other Chotto desktop apps installed on the PC, and read the Windows installation ID used to tie a
license key to one PC. No other restricted capability is used.

### 2. CHOTTO 1.6.2 (`dist/CHOTTO-1.6.2-x64.msix`)

**What's new**
- The on-device AI analyzer (Tier 2.5) and your own taskbar character are now part of Chotto Pro. All other protection
  stays free.
- Settings shows your plan and how many days your key has left.
- Choose which browser opens your links.

Có gì mới:
- Bộ phân tích AI trên máy (Tầng 2.5) và nhân vật tự tạo nay thuộc gói Chotto Pro. Các lớp bảo vệ khác vẫn miễn phí.
- Cài đặt hiện gói đang dùng và số ngày còn lại của key.
- Chọn trình duyệt dùng để mở link.

**Description** (thêm vào cuối mô tả bên dưới)
Chotto Pro (optional, paid) adds the on-device AI link analyzer and your own taskbar character. It is unlocked with a
license key entered in the Chotto Launcher app; the key is obtained from the publisher outside the app (contact
chotto.support@gmail.com). Price: 2,000 VND per 30 days, one PC per key, no automatic renewal. This is a trial sale running for about one week; keys already sold keep working until their expiry date.

Chotto Pro (tùy chọn, trả phí) thêm bộ phân tích link bằng AI trên máy và nhân vật taskbar tự tạo. Mở bằng key nhập trong
app Chotto Launcher; key nhận từ nhà phát hành bên ngoài ứng dụng (liên hệ chotto.support@gmail.com). Giá: 2.000đ cho 30
ngày, mỗi key một máy, không tự động gia hạn. Đây là đợt bán thử khoảng 1 tuần; key đã bán vẫn dùng được tới hết hạn.

**Notes for certification** (dán các mục 1-7 ở "Bản nháp" bên dưới, rồi thêm)
8. Chotto Pro: CHOTTO itself has no purchase button and no key field. Install "Chotto Launcher" from the Store
   (https://apps.microsoft.com/detail/9PD86JQTQ37C), open it, click the user icon > Plans > "Enter key" and paste:
   <KEY>
   Then reopen CHOTTO: the header shows "Pro" and Settings lets you turn on the on-device AI analyzer.
   Without a key the app is fully testable on the Free plan.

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
