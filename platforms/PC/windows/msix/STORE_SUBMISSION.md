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
6. No account needed to check links or to buy Pro. Uninstalling from Settings > Apps removes all data.
7. Privacy policy: https://chotto.id.vn/privacy

## Đã kiểm trong repo
- Manifest: `uap3:Protocol` http/https, `desktop:StartupTask` (`CHOTTOAgent.exe`), `runFullTrust` + `internetClient`,
  phiên bản 4 số kết thúc `.0`, en-us + vi-vn (`tests/test_store_compliance.py`).
- 10.2.2: engine AI Local đóng sẵn (`tools/fetch_llama_engine.py`), bản đóng gói không tải file thực thi.
- 10.5: `privacy.html` (song ngữ). 11.16: lọc đầu vào (`speech.check_input`), lọc đầu ra (`ai.is_profane` + `#OFF`),
  báo cáo câu trả lời. 11.12: phòng chat có lọc link/từ tục, nút báo cáo, nội quy, quản trị (cần khóa ở mục 9).
- LICENSE (MIT) + THIRD_PARTY_NOTICES.txt có trong gói.

## Bản bán Pro: CHOTTO 1.6.2 + Chotto Launcher 1.1.0 (soạn 12/12/2026)

Trên Store đang có CHOTTO 1.6.1 và Launcher 1.0.2 (Pro miễn phí qua đăng nhập Google). Bản này bỏ Google: Pro là add-on
mua một lần trong Launcher.

### Các bước, làm đúng thứ tự

1. **Tạo add-on:** Partner Center > Chotto Launcher > Add-ons > Create a new add-on > **Durable**, Product lifetime
   **Forever**. Đặt giá, điền tên và mô tả (bản nháp bên dưới), Submit. Chép **Store ID** (dạng `9N...`) vào
   `PRO_ADDON_STORE_ID` trong `Launcher/store_iap.py`. Script từ chối dựng gói nộp Store khi ô này còn trống.
2. **Đưa `privacy.html` mới lên web** (trang này mô tả cả bản cũ lẫn bản mới nên đưa lên trước được).
3. **Dựng hai gói nộp Store** (không `--sign`):
   ```powershell
   .venv\Scripts\python.exe platforms\PC\windows\build_msix.py --identity-name "Kizana.CHOTTO" --publisher "CN=0E59D284-D576-4C73-8008-BBC9EFCC9654" --publisher-display-name "Kizana"
   .venv\Scripts\python.exe platforms\PC\windows\build_launcher_msix.py --identity-name "Kizana.ChottoLauncher" --publisher "CN=0E59D284-D576-4C73-8008-BBC9EFCC9654" --publisher-display-name "Kizana"
   ```
   Ra `dist\CHOTTO-1.6.2-x64.msix` và `dist\ChottoLauncher-1.1.0-x64.msix`.
4. **Mua thử thật với giá 0đ** (mục dưới).
5. **Phát hành CHOTTO 1.6.2 trước.** Bản này hiểu cả vé Google cũ lẫn chứng nhận mới.
6. **Phát hành Launcher 1.1.0 sau**, khi CHOTTO 1.6.2 đã tải được vài ngày. Làm ngược lại thì người còn giữ CHOTTO 1.6.1
   mua Pro xong vẫn bị khóa Tầng 2.5. Chọn "publish manually" để tự canh lúc phát hành.
7. **Dọn bản cũ:** tắt `FREE_PLAN_SWITCH` trên Supabase; trên `index.html` gỡ nút tải Launcher `.exe`
   (`downloads/ChottoLauncher-Setup.exe`), sửa các câu "đăng nhập Google" và "miễn phí khi thử nghiệm".

### Mua thử thật với giá 0đ

**Không dùng được "Private audience":** Microsoft không cho app đã phát hành công khai chuyển lại thành riêng tư. Launcher
1.0.2 đã công khai, nên dùng **package flight** (chỉ nhóm thử nhận gói mới, người khác vẫn nhận bản cũ).

1. Partner Center > **Engagement** > **Customer groups** > tạo nhóm "Known user group", thêm email tài khoản Microsoft của bạn.
2. Chotto Launcher > **Packages** > **New package flight**, chọn nhóm đó, tải `ChottoLauncher-1.1.0-x64.msix`, Submit.
   Làm tương tự cho CHOTTO nếu CHOTTO 1.6.2 chưa phát hành.
3. Add-on phải **phát hành xong** thì mới mua được và mới tạo được mã tặng. Từ lúc đó tới khi Launcher 1.1.0 phát hành, người
   dùng thường không có chỗ bấm mua (Launcher cũ không có nút này).
4. Chotto Launcher > add-on Pro > **Promotional codes** > tạo mã (mỗi sản phẩm tối đa 1.600 mã trong 6 tháng).
5. Trên máy thử, đăng nhập Microsoft Store bằng tài khoản ở bước 1, cập nhật Launcher, mở bình thường (KHÔNG "Run as
   administrator": Store từ chối mua hàng trong app chạy quyền quản trị).
6. Đổi mã tại `https://redeem.microsoft.com`, mở lại Launcher: phải hiện Pro, CHOTTO cũng hiện Pro.
7. Thử cả nút **Mua Pro**: hộp thoại của Microsoft hiện đúng giá; đóng lại thì vẫn ở gói cũ, không báo lỗi.

### Add-on Pro

- **Title:** Chotto Pro
- **Description (EN):** One-time purchase, yours forever. Unlocks the on-device AI link analyzer (Tier 2.5) in Chotto - Hold
  on and Pro features in future Chotto apps, on any PC where you use the same Microsoft account.
- **Description (VI):** Mua một lần, dùng vĩnh viễn. Mở khóa bộ phân tích link bằng AI trên máy (Tầng 2.5) trong Chotto - Hold
  on và tính năng Pro của các app Chotto sau này, trên mọi máy dùng cùng tài khoản Microsoft.

### CHOTTO 1.6.2

**What's new (EN)**
Pro is now a one-time purchase in the companion app Chotto Launcher. No Google sign-in, no separate account. Pro unlocks the
on-device AI link analyzer; all other protection stays free. If you had Pro during the beta, it ends within 7 days.

**What's new (VI)**
Pro nay mua một lần trong ứng dụng đi kèm Chotto Launcher, không cần đăng nhập Google hay tài khoản riêng. Pro mở khóa bộ phân
tích link bằng AI trên máy; các lớp bảo vệ khác vẫn miễn phí. Gói Pro thử nghiệm sẽ hết hạn trong vòng 7 ngày.

**Thay câu nói về Pro ở ĐẦU Description (EN / VI)**
The on-device AI link analyzer is part of Chotto Pro, a one-time purchase in the separate free app Chotto Launcher. All other
protection is free.
Bộ phân tích link bằng AI trên máy thuộc gói Chotto Pro, mua một lần trong ứng dụng miễn phí Chotto Launcher. Các lớp bảo vệ
khác đều miễn phí.

**Notes for certification** (thay mục 9 cũ, xóa tài khoản demo)
9. Pro plan: sold as a durable add-on of our other app, "Chotto Launcher" (Plans > "Buy Pro"). Without it CHOTTO shows "Free"
   and everything except Settings > Tier 2.5 works. No account is needed. After buying, click the CHOTTO window: the header
   shows "Pro" and Tier 2.5 can be turned on. The plan is read from a local file in the publisher cache folder "ChottoShared".

### Chotto Launcher 1.1.0

**What's new (EN)**
Buy Chotto Pro once through the Microsoft Store and keep it forever. Google sign-in and device management are gone.

**What's new (VI)**
Mua Chotto Pro một lần qua Microsoft Store, dùng vĩnh viễn. Bỏ đăng nhập Google và phần quản lý thiết bị.

**Short description**
Companion app for Chotto: get Chotto Pro and open your Chotto apps.

**Description (EN)**
Chotto Launcher is the companion app for "Chotto - Hold on". Open or get the Chotto app, see your plan, and buy Chotto Pro.
Pro is an optional one-time in-app purchase handled by the Microsoft Store. It unlocks the on-device AI link analyzer in Chotto
on any PC where you use the same Microsoft account. Once unlocked, Chotto checks the plan on your PC and works offline. No
separate account is needed.

**Description (VI)**
Chotto Launcher là ứng dụng đi kèm "Chotto - Hold on": mở hoặc tải Chotto, xem gói đang dùng và mua Chotto Pro. Pro là gói mua
một lần, không bắt buộc, thanh toán qua Microsoft Store. Pro mở khóa bộ phân tích link bằng AI trên máy trong Chotto, trên mọi
máy dùng cùng tài khoản Microsoft. Đã mở khóa thì Chotto tự kiểm gói ngay trên máy, không cần mạng. Không cần tài khoản riêng.

**runFullTrust justification**
Chotto Launcher is a packaged Win32 desktop app (Python, PyInstaller). It runs full-trust to show its WebView2 window, call the
Microsoft Store purchase API with that window as the owner, protect the Pro certificate file with Windows DPAPI, read the
machine ID that binds the file to one PC, and open the Chotto app through its registered protocol.

**Notes for certification**
1. No sign-in. "Edit profile" sets a nickname and avatar stored on the PC only.
2. Plans > "Buy Pro" opens the Microsoft Store purchase dialog for our durable add-on "Chotto Pro". After the purchase the plan
   shows "Pro". "Already bought it? Check again" asks the Store again (restore).
3. "Chotto - Hold on" opens the Chotto app, or its Store page when it is not installed. Pro needs Chotto 1.6.2 or later.
4. "Chotto Learning" and "Chotto Multitasking" are labelled as planned; they are not part of this product yet.
5. Privacy policy: https://chotto.id.vn/privacy

**Khác:** chụp lại ảnh giới thiệu (ảnh cũ trong `dist/store/launcher-*` còn màn hình Google và tab Thiết bị). Trả lời lại câu
hỏi về dữ liệu cá nhân: bản 1.1.0 không thu thập; vẫn giữ Privacy policy URL. Support `chotto.support@gmail.com`.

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

# 3. Bật Store giả lập (bấm "Mua Pro" là có ngay, không tốn tiền), rồi mở Launcher từ Start
[Environment]::SetEnvironmentVariable('CHOTTO_LAUNCHER_MOCK_STORE', '1', 'User')

# 4. Thử xong thì dọn
[Environment]::SetEnvironmentVariable('CHOTTO_LAUNCHER_MOCK_STORE', $null, 'User')
'CHOTTO.Test', 'Chotto.Launcher.Test' | ForEach-Object { Get-AppxPackage $_ } | Remove-AppxPackage
Remove-Item "$env:LOCALAPPDATA\ChottoLauncher\mock_store.json" -ErrorAction SilentlyContinue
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
