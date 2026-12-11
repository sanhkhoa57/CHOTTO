# CHOTTO – hồ sơ nộp Microsoft Store (MSIX)

Đối chiếu: Microsoft Store Policies v7.20 (15/09/2026), App package requirements (24/08/2026).

## Việc chỉ bạn làm được (Partner Center)
1. **Đặt tên app** (Apps and games > New product > MSIX or PWA app). Lấy ở *Product identity*: `Package/Identity/Name`,
   `Package/Identity/Publisher`, `Package/Properties/PublisherDisplayName`, rồi dựng gói:
   `python platforms/PC/windows/build_msix.py --identity-name "<Name>" --publisher "<CN=...>" --publisher-display-name "<Tên>"`
   → nộp `dist/CHOTTO-<ver>-x64.msix` (không cần ký, Store tự ký).
2. **Chạy Windows App Certification Kit** trên máy (cần cài gói thử: dựng thêm `--sign`, tin cậy chứng chỉ bằng PowerShell Admin
   theo lệnh script in ra, cài .msix, rồi mở *Windows App Cert Kit* > Validate Store App).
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
6. No account needed to check links (Pro: see section "Bản 1.6.1" below). Uninstalling from Settings > Apps removes all data.
7. Privacy policy: https://chotto.id.vn/privacy

## Đã kiểm trong repo
- Manifest: `uap3:Protocol` http/https, `desktop:StartupTask` (`CHOTTOAgent.exe`), `runFullTrust` + `internetClient`,
  phiên bản 4 số kết thúc `.0`, en-us + vi-vn (`tests/test_store_compliance.py`).
- 10.2.2: engine AI Local đóng sẵn (`tools/fetch_llama_engine.py`), bản đóng gói không tải file thực thi.
- 10.5: `privacy.html` (song ngữ). 11.16: lọc đầu vào (`speech.check_input`), lọc đầu ra (`ai.is_profane` + `#OFF`),
  báo cáo câu trả lời. 11.12: phòng chat có lọc link/từ tục, nút báo cáo, nội quy, quản trị (cần khóa ở mục 9).
- LICENSE (MIT) + THIRD_PARTY_NOTICES.txt có trong gói.

## Bản 1.6.1 + Chotto Launcher (soạn 11/12/2026)

**Thứ tự bắt buộc:** CHOTTO 1.6.1 khóa Tầng 2.5 sau gói Pro, mà Pro chỉ mở được bằng Launcher. Nộp cả hai, chọn
"publish manually" cho cả hai, đợi CẢ HAI qua duyệt, phát hành Launcher trước, thấy tải được rồi mới phát hành CHOTTO.

**Trước khi nộp:** Google OAuth phải chuyển từ Testing sang Production (Google Cloud > project `chotto-517316` >
Google Auth Platform > Audience > Publish app), nếu không chỉ tài khoản thử mới đăng nhập được. Branding: Home page
`https://chotto.id.vn`, Privacy policy `https://chotto.id.vn/privacy`. Đừng tải logo lên (phải chờ xác minh thương hiệu).
Supabase gói miễn phí tự tạm dừng khi lâu không ai dùng: vào dashboard kiểm trước lúc nộp.

### CHOTTO 1.6.1

**What's new (EN)**
The on-device AI link analyzer is now part of the Pro plan. Pro is free during the beta: sign in with Google in the free
companion app Chotto Launcher. All other protection works as before without an account. Added an option to turn off
background running, a browser choice for opening links, and the Watch Tree push from the activity log.

**What's new (VI)**
Bộ phân tích link bằng AI trên máy nay thuộc gói Pro. Pro miễn phí trong thời gian thử nghiệm: đăng nhập Google trong
ứng dụng đi kèm miễn phí Chotto Launcher. Các lớp bảo vệ khác vẫn dùng như cũ, không cần tài khoản. Thêm nút tắt chạy
ngầm, chọn trình duyệt mở link, đẩy tên miền lên Cây Canh Gác từ nhật ký.

**Thêm vào ĐẦU Description (EN / VI)** (chính sách 10.2.4)
The AI link analyzer (Pro, free during the beta) requires the free app Chotto Launcher and a Google account.
Bộ phân tích AI (Pro, miễn phí trong thời gian thử nghiệm) cần ứng dụng miễn phí Chotto Launcher và tài khoản Google.

**Thêm vào Notes for certification**
9. Pro plan: install "Chotto Launcher" (submitted by us at the same time), sign in with any Google account (or the demo
   account below), open Plans > "Switch to Pro". CHOTTO's header then shows "Pro" and Settings > Tier 2.5 can be turned
   on. No payment is involved. Without signing in, CHOTTO shows "Free" and everything except Tier 2.5 works.
   Demo account: <email> / <mật khẩu>

### Chotto Launcher (sản phẩm MỚI)

Dựng sau khi đã đặt tên và lấy Product identity:
`.venv\Scripts\python.exe platforms\PC\windows\build_launcher_msix.py --identity-name "<Name>" --publisher "CN=0E59D284-D576-4C73-8008-BBC9EFCC9654" --publisher-display-name "Kizana"`
→ nộp `dist/ChottoLauncher-1.0.3-x64.msix` (không `--sign`; kiểm Publisher khớp trang Product identity).

**Short description**
Companion app for Chotto: sign in, manage your plan and open your Chotto apps.

**Description (EN)**
Requires a Google account to sign in. Chotto Launcher is the companion app for "Chotto - Hold on". Sign in with Google
to switch between the Free and Pro plans (Pro is free during the beta), see which PC holds your plan, and open or get
the Chotto app. The Launcher passes a signed license to Chotto on the same PC; Chotto checks it offline. One account
works on one PC at a time. When you sign in to Windows, the Launcher renews your license once in the background, without
opening a window (turn it off in Task Manager > Startup apps).

**Description (VI)**
Cần tài khoản Google để đăng nhập. Chotto Launcher là ứng dụng đi kèm "Chotto - Hold on". Đăng nhập Google để chọn gói
Free hoặc Pro (Pro miễn phí trong thời gian thử nghiệm), xem máy nào đang giữ gói, mở hoặc tải ứng dụng Chotto. Launcher
chuyển bản quyền có chữ ký cho Chotto trên cùng máy; Chotto tự kiểm khi không có mạng. Một tài khoản dùng trên một máy.
Khi bạn đăng nhập Windows, Launcher gia hạn bản quyền một lần ở chế độ nền, không mở cửa sổ (tắt được ở Task Manager >
Ứng dụng khởi động).

**runFullTrust justification**
Chotto Launcher is a packaged Win32 desktop app (Python, PyInstaller). It runs full-trust to show its WebView2 window,
receive the Google sign-in result on a 127.0.0.1 loopback port, protect the session with Windows DPAPI, read the machine
ID used to bind a license to one PC, and hand the license to the Chotto app through its registered protocol. A declared
startup task (ChottoLauncherRenew.exe, a copy of the main exe) renews the 7-day license once at sign-in without a window
and exits.

**Notes for certification**
1. Click the account button, "Sign in with Google". The system browser opens; use any Google account or the demo account
   below, then return to the Launcher. Pick a nickname and avatar (stored on the PC only).
2. Plans: switch between Free and Pro. No payment, no trial.
3. Devices: shows this PC. "Remove" asks for confirmation (limited to 2 changes per 30 days).
4. "Chotto - Hold on" opens or links to its Store page. The Pro features need Chotto 1.6.1, submitted at the same time.
5. "Chotto Learning" and "Chotto Multitasking" are labelled as planned; they are not part of this product yet.
6. Startup task "Chotto Launcher (license renewal)": after the first launch it runs once at each Windows sign-in, shows no
   window, renews the license (only when signed in) and exits within seconds. It can be turned off in Settings > Apps >
   Startup or Task Manager > Startup apps.
7. Account deletion: email chotto.support@gmail.com. Privacy policy: https://chotto.id.vn/privacy
   Demo account: <email> / <mật khẩu>

**Khác:** Privacy policy URL `https://chotto.id.vn/privacy`; support `chotto.support@gmail.com`; khai CÓ thu thập thông
tin cá nhân; logo vuông 300x300: thu nhỏ `Launcher/web/assets/chotto-app-icon.png`; ảnh chụp ≥ 1366x768.
