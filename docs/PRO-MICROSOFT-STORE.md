# Bán Pro qua Microsoft Store: việc còn lại và prompt gốc

Cập nhật: 2026-12-12. Code nằm ở nhánh `pro-microsoft-store`, **chưa gộp vào `main`**.

Muốn làm tiếp ở phiên chat mới, chỉ cần gửi: *"Đọc `docs/PRO-MICROSOFT-STORE.md` và làm tiếp phần còn lại của Chặng 4"*.

## Tóm tắt

| Chặng | Nội dung | Trạng thái |
|---|---|---|
| 1 | File chứng nhận Pro dùng chung giữa Launcher và CHOTTO | Xong, test qua hết (commit `cb675bc`) |
| 2 | Launcher mua Pro qua Microsoft Store, bỏ đăng nhập Google | Xong, chờ Store ID để mua thử thật |
| 3 | CHOTTO nhận quyền Pro và `chotto-link://open` | Xong, đã thử trên gói cài thật |
| 4 | Đóng gói, hướng dẫn thử, nộp Store | Xong phần của Claude, chờ Store ID |

## Việc của chủ app (Claude không làm thay được)

- [ ] **Tạo add-on Pro:** Partner Center > Chotto Launcher > Add-ons > loại **Durable**, thời hạn **Forever**. Gửi **Store ID** cho Claude.
- [ ] **Chọn giá bán.**
- [x] **Bản macOS:** đã chốt (2026-12-12), Pro chỉ có trên Windows. macOS, Android và tiện ích trình duyệt giữ nguyên, không khóa gì.
- [ ] **Xem lại bốn chỗ trên màn hình Launcher** (liệt kê ở Chặng 2).
- [ ] **Khi sắp mở bán:** mua thử bằng package flight và promo code. Không dùng được private audience vì Launcher đã phát hành công khai.

Chưa có Store ID thì nút mua báo "Pro chưa mở bán". Chỉ bước mua thử thật là phải chờ.

## Chặng 2: xong (2026-12-12), còn một việc chờ Store ID

- [ ] **Mua thử thật** (cần Store ID): điền `PRO_ADDON_STORE_ID` trong `Launcher/store_iap.py`.

Đã làm:

- `Launcher/store_iap.py` gọi Store thật. Đã thử trong một gói MSIX riêng với Store ID giả: hộp thoại mua của Microsoft mở đúng trên cửa sổ app, đóng lại thì app nhận "đã hủy". Đọc giá đã thử với sản phẩm có thật (CHOTTO, `₫0`).
- `Launcher/backend.py` (`StoreBackend`): có Pro thì ghi chứng nhận lúc mở Launcher và ngay sau khi mua. Lỗi hoặc mất mạng thì giữ Pro; chỉ gỡ khi Store báo không sở hữu liên tục 3 ngày.
- Bỏ đăng nhập Google, gửi vé, quản lý thiết bị, gia hạn 6 giờ/lần. Phiên Google cũ (`session.bin`) tự xóa khi mở Launcher mới.
- Màn hình: tab Gói hiện giá Store và nút "Mua Pro"; bỏ tab Thiết bị và nút Đăng xuất. Không sửa CSS.
- Bốn chỗ "chờ chốt" đã làm theo đề xuất, **chủ app chưa xác nhận**: hồ sơ mặc định tên "Khách"; thẻ Free ghi "Có sẵn trong Pro" khi đã mua; dòng "Đã mua rồi? Kiểm tra lại"; bỏ hai câu về tự gia hạn và Ed25519.

Thử giả lập (không tốn tiền, không cần Store):

```powershell
$env:CHOTTO_LAUNCHER_MOCK_STORE = "1"
.venv\Scripts\python.exe Launcher\main.py
```

Bấm "Mua Pro" là có Pro ngay. Muốn thử hoàn tiền: xóa `%LOCALAPPDATA%\ChottoLauncher\mock_store.json` rồi mở lại Launcher (vẫn ở chế độ giả lập).

## Chặng 3: xong (2026-12-12)

Thử trên hai gói MSIX cài thật, Launcher ở chế độ giả lập Store:

- Nút **Mở app** mở đúng CHOTTO bản Store.
- CHOTTO đang mở ở gói Free, mua Pro trong Launcher: CHOTTO hiện Pro khi bấm lại vào cửa sổ, nút Tầng 2.5 bật, link giả trên Google Sites từ 0 lên 60 điểm.
- Hoàn tiền: mở lại Launcher thì CHOTTO về Free, nút Tầng 2.5 khóa lại.
- Màn cảnh báo có điểm Tầng 2.5.
- Đã sửa hai chú thích trong CHOTTO (`tip.ml`, `tip.plan`, EN và VI), bỏ câu "quá 7 ngày không mở Launcher thì mất Pro".

## Chặng 4: đóng gói và phát hành

Dùng `platforms/PC/windows/build_launcher_msix.py` có sẵn, không tạo thêm `Launcher/build_msix.py` như prompt gốc.

Đã làm (2026-12-12, CHOTTO 1.6.2 và Launcher 1.1.0):

- Nâng số phiên bản, sửa mô tả gói Launcher.
- Gói ký để thử nay có đuôi `-test`, không còn ghi đè gói nộp Store. Script không dựng gói Launcher nộp Store khi thiếu Store ID.
- Viết lại `platforms/PC/windows/msix/STORE_SUBMISSION.md`: các bước phát hành, chữ dán vào Partner Center, cách mua thử, cách cài thử, lệnh WACK.
- Sửa `privacy.html` (VI và EN) và file hướng dẫn trong gói Windows.

Còn lại:

- [x] Cài thử hai gói `-test` (2026-12-12): mua giả lập trong Launcher, CHOTTO đang mở đổi sang Pro và Tầng 2.5 bật. Gói CHOTTO lúc thử đã bỏ phần nhận link http/https.
- [ ] **Chủ app chạy WACK** (cần quyền quản trị): lệnh ở cuối `STORE_SUBMISSION.md`.
- [ ] Có Store ID: điền vào `Launcher/store_iap.py`, dựng gói nộp Store, mua thử thật.
- [ ] Chụp lại ảnh giới thiệu Launcher trên Store (ảnh cũ còn màn hình đăng nhập Google).
- [ ] Gộp nhánh vào `main`. Gộp là `privacy.html` mới lên web luôn.

**Phát hành:** CHOTTO mới trước, Launcher mới sau, rồi mới dọn bản cũ (Supabase, nút tải Launcher `.exe` trên web). Từng bước ở `STORE_SUBMISSION.md`.

## Những điều đã chốt

- Pro mua một lần, dùng vĩnh viễn. Không server, không tài khoản riêng.
- Gói Free trên Windows vẫn bị khóa Tầng 2.5. Các lớp bảo vệ khác không khóa. Nền tảng khác không có gói Free/Pro.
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
