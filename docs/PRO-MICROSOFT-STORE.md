# Bán Pro qua Microsoft Store: việc còn lại và prompt gốc

Cập nhật: 2026-12-12. Code nằm ở nhánh `pro-microsoft-store`, **chưa gộp vào `main`** vì Chặng 2 còn dở.

Muốn làm tiếp ở phiên chat mới, chỉ cần gửi: *"Đọc `docs/PRO-MICROSOFT-STORE.md` và làm tiếp Chặng 2"*.

## Tóm tắt

| Chặng | Nội dung | Trạng thái |
|---|---|---|
| 1 | File chứng nhận Pro dùng chung giữa Launcher và CHOTTO | Xong, test qua hết (commit `cb675bc`) |
| 2 | Launcher mua Pro qua Microsoft Store, bỏ đăng nhập Google | Dở: mới có một file, chưa chạy thử |
| 3 | CHOTTO nhận quyền Pro và `chotto-link://open` | Phần lớn có sẵn, còn rà lại |
| 4 | Đóng gói, hướng dẫn thử, nộp Store | Chưa làm (script đóng gói đã có) |

## Việc của chủ app (Claude không làm thay được)

- [ ] **Tạo add-on Pro:** Partner Center > Chotto Launcher > Add-ons > loại **Durable**, thời hạn **Forever**. Gửi **Store ID** cho Claude.
- [ ] **Chọn giá bán.**
- [ ] **Chốt bản macOS:** bản dựng từ code này sẽ khóa Tầng 2.5 ở gói Free, mà Mac không có Launcher để mua. Mở khóa luôn cho Mac, hay chấp nhận khóa?
- [ ] **Chốt vài chỗ trên màn hình Launcher** (đề xuất ở Chặng 2, bước 3).
- [ ] **Khi sắp mở bán:** tạo private audience và promo code 100% để mua thử thật với giá 0đ.

Chưa có Store ID thì Claude vẫn làm hết Chặng 2 bằng chế độ giả lập. Chỉ bước mua thử thật là phải chờ.

## Chặng 2: việc còn lại

Đã có: `Launcher/store_iap.py` (hỏi Store đã mua chưa, lấy giá, mở hộp thoại mua, chế độ giả lập). File này **chưa chạy thử ra kết quả lần nào, chưa có test, chưa nối vào Launcher**.

1. [ ] **Chạy thử phần gọi Store**
   - [ ] Phần chỉ đọc (`check_pro_license`, `price`) khi chạy mã nguồn.
   - [ ] Phần chỉ đọc trong một gói MSIX thử riêng. Không đụng hai app `Kizana.*` cài từ Store.
   - [ ] Hộp thoại mua thật (cần Store ID).
2. [ ] **Nối vào Launcher**
   - [ ] `backend.py`: viết `StoreBackend` thay `LocalDevBackend`. Có Pro thì ghi chứng nhận cho CHOTTO, lúc mở Launcher và ngay sau khi mua.
   - [ ] Luật thu hồi: lỗi hoặc mất mạng thì giữ Pro; chỉ gỡ khi Store báo không sở hữu liên tục 3 ngày.
   - [ ] Chế độ giả lập phải thử được cả mua lẫn thu hồi mà không phải chờ 3 ngày.
   - [ ] `main.py`: dùng `StoreBackend`, bỏ đăng nhập Google, gửi vé và quản lý thiết bị.
   - [ ] Xóa `cloud.py`, `tests/test_cloud.py`, `registry.send_link`; sửa `tests/test_license.py` vì đang dùng `cloud.py`.
   - [ ] Giữ `license_crypto.py`: test và `tools/gen_license_key.py` còn dùng.
3. [ ] **Sửa màn hình Launcher** (`web/app.js`, `web/index.html`; không đụng CSS hay bố cục)
   - [ ] Đã duyệt: bỏ bước đăng nhập Google, đổi "0đ thử nghiệm" thành giá Store, nối nút mua, ẩn nút "Chuyển về Free", tab Thiết bị và nút Đăng xuất.
   - [ ] Đã duyệt: chưa có Store ID thì nút mua báo "chưa mở bán".
   - [ ] **Chờ chốt:** dùng hồ sơ mặc định để không bắt đặt nickname trước khi mua.
   - [ ] **Chờ chốt:** khi đã có Pro, nút ở thẻ Free ghi "Có sẵn trong Pro" (khóa) thay vì ẩn hẳn.
   - [ ] **Chờ chốt:** thêm dòng nhỏ "Đã mua rồi? Kiểm tra lại".
   - [ ] **Chờ chốt:** bỏ hai câu không còn đúng: "Bản quyền tự gia hạn khi mở Launcher" và "Offline Ed25519 (1 Device)".
4. [ ] **Kiểm tra**
   - [ ] Viết test cho `store_iap.py` và `StoreBackend`; sửa dữ liệu mẫu trong `Launcher/tests/check_scene_browser.py`.
   - [ ] Chạy toàn bộ test và `mypy --strict main.py chotto`.
   - [ ] Mở Launcher với `CHOTTO_LAUNCHER_MOCK_STORE=1`, mua thử và xem CHOTTO có lên Pro không.

## Chặng 3: rà lại

`chotto/license.py`, `chotto-link://open`, nhãn Free/Pro và phần đăng ký cho cả bản MSIX lẫn bản cài `.exe` đều đã có.

- [ ] Thử vòng thật trên hai gói MSIX cài thật: mua ở Launcher, CHOTTO tự hiện Pro và bật được Tầng 2.5.
- [ ] Nút **Mở app** trong Launcher mở đúng CHOTTO bản Store.
- [ ] Sửa chú thích Tầng 2.5 trong CHOTTO (`tip.ml` ở `chotto/web/i18n.js`, cả EN và VI): đang ghi đăng xuất hoặc quá 7 ngày không mở Launcher thì mất Pro, không còn đúng khi mua vĩnh viễn.

## Chặng 4: đóng gói và phát hành

Dùng `platforms/PC/windows/build_launcher_msix.py` có sẵn, không tạo thêm `Launcher/build_msix.py` như prompt gốc.

- [ ] Nâng số phiên bản cả hai app. Trên Store đang là CHOTTO 1.6.1 và Launcher 1.0.2.
- [ ] Sửa mô tả gói Launcher: đang ghi "Sign in and open the Chotto apps".
- [ ] Dựng, ký thử và cài cả hai gói; viết hướng dẫn từng lệnh.
- [ ] Chạy kiểm tra WACK.
- [ ] Viết lại `platforms/PC/windows/msix/STORE_SUBMISSION.md`: bản nháp còn nói Google, "miễn phí beta" và tài khoản demo.
- [ ] Sửa `privacy.html` (VI và EN): thêm phần mua qua Microsoft Store. Phần đăng nhập Google chỉ bỏ khi đã ngừng bản cũ và xóa dữ liệu tài khoản trên Supabase.
- [ ] Gộp nhánh vào `main`.

**Phát hành theo đúng thứ tự này:**

1. **CHOTTO mới trước**, vì bản này đọc được cả vé Google cũ lẫn chứng nhận Store.
2. **Launcher mới sau.** Làm ngược lại thì người đang có Pro có thể bị rớt về Free.
3. Tắt công tắc Pro miễn phí trên Supabase (`FREE_PLAN_SWITCH`), nếu không ai giữ Launcher cũ vẫn lấy được Pro miễn phí.
4. Gỡ nút tải Launcher `.exe` trên trang web, vì bản đó không mua qua Store được.

## Những điều đã chốt

- Pro mua một lần, dùng vĩnh viễn. Không server, không tài khoản riêng.
- Gói Free vẫn bị khóa Tầng 2.5. Các lớp bảo vệ khác không khóa.
- Người đang có Pro miễn phí qua Google: để vé tự hết hạn (tối đa 7 ngày). Ai cần tri ân thì tặng promo code.
- Chấp nhận: file chứng nhận chống được chép sang máy khác, nhưng không chống được người rành kỹ thuật cố ý tự tạo file.

**Chỗ làm khác prompt gốc, đã duyệt cùng kế hoạch:**

- Prompt ghi "chưa khóa tính năng nào"; đã chốt lại là giữ khóa Tầng 2.5.
- Không dùng `AppExtensionHost`. `PublisherCacheFolders` đặt ở cấp `<Package>`, không có tiền tố `uap:`.
- Gọi Store bằng `pythonnet` (có sẵn trong gói) thay vì cài thêm `winrt` hay `winsdk`.

Chi tiết kỹ thuật: mục "Chuyển sang bán Pro qua Microsoft Store" trong `CLAUDE.md`.

## Prompt gốc (gửi ngày 2026-12-11, nguyên văn)

````text
Bạn là **Senior Windows / Python Systems Engineer** phụ trách hoàn thiện cơ chế bản quyền **Microsoft Store In-App Purchase (Durable Add-on — mua 1 lần dùng vĩnh viễn)** cho **Chotto Launcher** và mở cổng nhận quyền Pro offline cho **CHOTTO Desktop** (cả 2 đóng gói MSIX dưới cùng một Publisher trên Microsoft Store).

---

### 1. KIẾN TRÚC CHỐT CUỐI CÙNG (0% SERVER, 100% MICROSOFT STORE + OFFLINE)
1. **Không dựng Backend Server, không Google Login, không lưu tài khoản/mật khẩu người dùng.**
2. **Bán 1 lần xài vĩnh viễn (Durable Add-on, Product lifetime = Forever)** nằm bên trong **Chotto Launcher (MSIX)** trên Microsoft Store:
   - Launcher dùng Windows Store API (`Windows.Services.Store.StoreContext`) để kiểm tra trạng thái sở hữu (`GetAppLicenseAsync()` → kiểm tra `AddOnLicenses` theo `StoreId` có `IsActive == true`) và mở hộp thoại mua hàng (`RequestPurchaseAsync(store_id)`).
   - Về sau mình có thể **ngừng bán (Stop selling / Hide)** gói Durable Add-on trên Partner Center, nhưng Microsoft Store vẫn luôn trả `IsActive == true` vĩnh viễn cho các tài khoản Microsoft đã mua trước đó — kể cả khi người dùng không update bản mới.
3. **1 gói Pro mở khóa toàn bộ app trong hệ sinh thái Chotto (hoạt động cho cả "tải app trước mua sau" lẫn "mua trước tải app sau"):**
   - Cả **Chotto Launcher** và **CHOTTO Desktop** (và các app tương lai) được đóng gói **MSIX dưới cùng 1 `Publisher`** và khai báo chung `<uap3:AppExtensionHost>` / **`PublisherCacheFolder`** (`<Extensions>` → `<uap:PublisherCacheFolders>` với thư mục dùng chung, ví dụ `ChottoShared`).
   - Khi Launcher xác nhận người dùng sở hữu Pro (`IsActive == true` từ Store API, hoặc khi bật chế độ test cục bộ `--dev-mock-store`):
     - Launcher ghi một file chứng nhận bản quyền cục bộ (ví dụ `pro_entitlement.json`) vào thư mục dùng chung `PublisherCacheFolder` (`Windows.Storage.ApplicationData.Current.GetPublisherCacheFolder("ChottoShared")` khi chạy MSIX; fallback `%LOCALAPPDATA%\ChottoShared` khi chạy dev chưa đóng gói).
     - File chứng nhận được ràng buộc theo `machine_id` (và ký/bảo vệ cục bộ bằng cơ chế chống copy sang máy khác, ví dụ Windows DPAPI `CryptProtectData` hoặc chữ ký/HMAC gắn `machine_id`, không phụ thuộc thư viện ngoài nặng).
   - **CHOTTO Desktop (và mọi app con)** luôn giữ nguyên triết lý **cô lập 100% với internet cho phần bản quyền**: chỉ đọc file chứng nhận từ `PublisherCacheFolder`, xác thực hợp lệ đúng `machine_id` là tự động lên Pro vĩnh viễn (kể cả khi rút mạng).
4. **Launcher mở CHOTTO bản Store bằng Custom Protocol URI:**
   - CHOTTO đăng ký giao thức `chotto-link://` (trong `AppxManifest.template.xml` cho MSIX và Registry HKCU cho bản cài thường).
   - Launcher bấm **Play** sẽ gọi `chotto-link://open` để mở đúng CHOTTO bản Microsoft Store mà không bị chặn quyền `WindowsApps`.

---

### 2. QUY TẮC BẮT BUỘC (KHÔNG ĐƯỢC VI PHẠM)
1. **BẢO TOÀN GIAO DIỆN `Launcher/web/`:** Giao diện trong `Launcher/web/` (`index.html`, `style.css`, `launcher.css`, `app.js`, `scene.js`...) đã được mình tự chỉnh theo ý — **TUYỆT ĐỐI KHÔNG thiết kế lại hay ghi đè layout/CSS**. Chỉ nối nút mua Pro / trạng thái Store / nút Play vào JS API hiện có một cách tối giản.
2. **KHÔNG LÀM HƯ LÕI CHOTTO:** Không sửa logic chống lừa đảo (Tầng 1, 2, 2.5 ML, 3), agent nền, IPC, guardian, mascot hay extension. Mọi thay đổi bên CHOTTO chỉ giới hạn ở:
   - Đọc quyền Pro offline (`chotto/license.py`).
   - Bắt nhánh `chotto-link://open` trong `main.py` (trước `SUPPORTED_SCHEMES`).
   - Khai báo `chotto-link` protocol + `PublisherCacheFolder` trong `platforms/PC/windows/msix/AppxManifest.template.xml` (và đăng ký `chotto-link` trong `chotto/platforms/windows.py` cho bản thường).
   - Hiển thị trạng thái `Free` / `Pro` trong Cài đặt CHOTTO.
3. **LẬP KẾ HOẠCH TRƯỚC — LÀM TỪNG CHẶNG:** Ở lượt đầu tiên, hãy đọc các file liên quan (`Launcher/`, `main.py`, `chotto/config.py`, `chotto/platforms/windows.py`, `platforms/PC/windows/build_msix.py`, `platforms/PC/windows/msix/AppxManifest.template.xml`, `platforms/PC/windows/msix/STORE_SUBMISSION.md`) và trình bày kế hoạch chi tiết trước khi sửa bất kỳ file nào. Chỉ code từng chặng sau khi mình duyệt.
4. **KIỂM CHỨNG ĐẦY ĐỦ:** Sau mỗi chặng bắt buộc chạy `unittest` cho cả `Launcher/tests/` và `tests/`, và `mypy --strict main.py chotto` (nếu môi trường có mypy) để đảm bảo 0 lỗi.

---

### 3. LỘ TRÌNH 4 CHẶNG CẦN TRIỂN KHAI

#### Chặng 1: Module chia sẻ quyền Pro qua `PublisherCacheFolder` (Dùng chung cho Launcher & CHOTTO)
- Tạo cơ chế đọc/ghi `pro_entitlement.json` vào `PublisherCacheFolder` (`ChottoShared`) khi chạy trong gói MSIX (dùng WinRT / `GetPublisherCacheFolder` hoặc đúng đường dẫn `%LOCALAPPDATA%\Publishers\<PublisherId>\ChottoShared`), có fallback `%LOCALAPPDATA%\ChottoShared` khi chạy chế độ dev chưa đóng gói.
- Bảo vệ file chứng nhận bằng ràng buộc `machine_id` (tái sử dụng `get_machine_id()` trong `Launcher/license_crypto.py`) + Windows DPAPI (`CryptProtectData` / `CryptUnprotectData` qua `ctypes` chuẩn Windows, 0 thư viện ngoài) hoặc chữ ký xác thực, đảm bảo không copy file sang máy khác dùng lậu được và hoạt động 100% offline.
- Tách hàm đọc thuần túy sang `chotto/license.py` (`is_pro()`, `get_license_status()`).

#### Chặng 2: Tích hợp Microsoft Store IAP (`StoreContext`) vào `Launcher/`
- Tạo module `Launcher/store_iap.py`:
  - Kiểm tra gói Durable Add-on theo `PRO_ADDON_STORE_ID` (đặt hằng số dễ thay bằng Store ID thật từ Partner Center) bằng Windows Store API (`winrt` / PowerShell-WinRT hoặc `winsdk` — hãy kiểm tra môi trường `.venv` hiện tại và chọn cách đóng gói PyInstaller MSIX ổn định nhất, không lỗi WACK).
  - Hỗ trợ `check_pro_license()`, `purchase_pro()`, và đồng bộ ngay trạng thái vào `PublisherCacheFolder` mỗi khi Launcher khởi động hoặc ngay sau khi mua thành công.
  - Hỗ trợ cờ **Dev Mock Mode** (chỉ bật qua biến môi trường `CHOTTO_LAUNCHER_MOCK_STORE=1`, mặc định tắt hoàn toàn ở bản phát hành) để mình test giả lập mua Pro / thu hồi Pro trên máy trước khi nộp Store.
- Cập nhật `Launcher/backend.py` và `Launcher/main.py` (giữ nguyên giao diện `Launcher/web/`, chỉ nối nút nâng cấp Pro và hiển thị trạng thái Pro/Free từ Store).
- Cập nhật `Launcher/registry.py` để phát hiện và mở CHOTTO bản MSIX qua `chotto-link://open` (kèm fallback `../main.py` lúc dev).

#### Chặng 3: Mở cổng nhận quyền & giao thức bên `CHOTTO`
- Thêm `chotto/license.py` (chỉ đọc & verify offline từ `PublisherCacheFolder`).
- Cập nhật `main.py` xử lý `chotto-link://open` (mở cửa sổ Cài đặt CHOTTO, không đi qua luồng kiểm tra link Zalo).
- Cập nhật `platforms/PC/windows/msix/AppxManifest.template.xml`:
  - Thêm `<uap3:Extension Category="windows.protocol"><uap3:Protocol Name="chotto-link" Parameters="&quot;%1&quot;">`.
  - Thêm `<uap:Extension Category="windows.publisherCacheFolders"><uap:PublisherCacheFolders><uap:Folder Name="ChottoShared" /></uap:PublisherCacheFolders></uap:Extension>`.
- Cập nhật `chotto/platforms/windows.py` đăng ký/gỡ `chotto-link` cho bản cài thường.
- Hiển thị badge `Free` / `Pro` gọn gàng trong màn hình Cài đặt của CHOTTO (chưa khóa cứng tính năng lõi Free nào, chỉ tạo sẵn hook `license.is_pro()` để mình dễ gắn vào tính năng Pro sau).

#### Chặng 4: Đóng gói `ChottoLauncher.msix` & Hướng dẫn Test 3 tầng
- Tạo `Launcher/msix/AppxManifest.template.xml` (khai báo cùng `PublisherCacheFolder` `ChottoShared`, `internetClient`, `runFullTrust`) và `Launcher/build_msix.py` (tương tự `platforms/PC/windows/build_msix.py`, hỗ trợ `--identity-name`, `--publisher`, `--publisher-display-name`, và `--sign` để test local).
- Viết unit test đầy đủ cho `chotto/license.py`, `Launcher/store_iap.py` (mock), `PublisherCacheFolder` read/write, và `chotto-link://open` trong `main.py`.
- Chạy toàn bộ test (`Launcher/tests/` và `tests/`) + cung cấp hướng dẫn từng lệnh cụ thể để mình:
  1. Build & `--sign` cả 2 gói `CHOTTO.msix` + `ChottoLauncher.msix` cùng `--publisher` để test thật trên Windows.
  2. Chạy kiểm tra WACK.
  3. Tạo Durable Add-on (Forever) + Private Audience + Promo Code 100% trên Partner Center để test mua thật với giá 0đ trước khi mở bán.

Hãy bắt đầu bằng việc đọc các file liên quan trong repo và trình bày kế hoạch kỹ thuật chi tiết cho **Chặng 1 & Chặng 2** (chưa sửa file ngay).
````

## Câu duyệt kế hoạch (nguyên văn)

````text
Kế hoạch rất ổn, mình duyệt toàn bộ để bạn bắt đầu làm từ Bước 0 -> Chặng 1 -> Chặng 2 nhé.

Chốt 2 câu hỏi của bạn:
1. Giữ nguyên khóa Tầng 2.5 cho gói Free (để Pro có giá trị rõ ràng).
2. Với người đang dùng Pro miễn phí qua Google: để vé cũ tự hết hạn đúng như cam kết thử nghiệm (ai cần tri ân mình sẽ tặng Promotional Code sau).

Bổ sung nhỏ: ở Bước 0 / Chặng 1, khi chạy trong gói MSIX bạn ưu tiên lấy đường dẫn thư mục dùng chung bằng WinRT API `ApplicationData.Current.GetPublisherCacheFolder("ChottoShared").Path` (qua `pythonnet`) nếu gọi được để tránh mọi rủi ro Windows redirect AppData.

Bắt đầu làm Bước 0 và Chặng 1 đi nhé.
````
