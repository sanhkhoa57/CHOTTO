# CHOTTO – Việc còn phải làm

Cập nhật: 02/12/2026. Đánh dấu `[x]` khi xong.

---

## A. ĐÃ XONG (để đối chiếu, không cần làm lại)

- [x] Vercel đã triển khai, trang `https://chotto.id.vn/privacy` tải được.
- [x] Đặt `COMMUNITY_ADMIN_KEY` trên Vercel (khóa quản trị phòng chat).
- [x] Tạo email hỗ trợ `chotto.support@gmail.com`, đã ghi vào trang privacy và hồ sơ Store.
- [x] Giữ tên app trên Partner Center. Danh tính:
  - Name: `Kizana.CHOTTO`
  - Publisher: `CN=0E59D284-D576-4C73-8008-BBC9EFCC9654`
  - PublisherDisplayName: `Kizana`
- [x] Trang privacy đã soát đủ: app máy tính, Android, tiện ích trình duyệt, trang web, phòng chat.
- [x] Trong app có link "Chính sách quyền riêng tư" (Cài đặt > Quyền riêng tư).

---

## B. NỘP MICROSOFT STORE (làm theo thứ tự)

### Bước 1. Sửa app (bạn)
- [ ] Sửa những gì bạn muốn sửa trước khi nộp.
- [ ] Báo Claude khi sửa xong.

### Bước 2. Dựng gói MSIX (Claude làm, bạn chỉ cần bảo)
- [ ] Gói để NỘP (không ký):
  ```
  python platforms/PC/windows/build_msix.py --identity-name "Kizana.CHOTTO" --publisher "CN=0E59D284-D576-4C73-8008-BBC9EFCC9654" --publisher-display-name "Kizana"
  ```
  Ra file: `dist/CHOTTO-1.5.0-x64.msix`
- [ ] Gói để CÀI THỬ: cùng lệnh trên, thêm `--sign` ở cuối.

### Bước 3. Cài thử + chạy Windows App Cert Kit (bạn)
Chưa từng cài thử gói MSIX trên máy thật, nên đây là bước dễ lòi lỗi nhất. Lỗi gì thì chụp gửi Claude.
- [ ] Mở PowerShell bằng quyền Admin, chạy lệnh tin cậy chứng chỉ mà script in ra ở bước 2.
- [ ] Nhấn đúp file `.msix` (bản `--sign`) để cài.
- [ ] Thử nhanh:
  - [ ] Mở CHOTTO > Cài đặt > "Đặt làm trình mở link" > chọn CHOTTO cho HTTP và HTTPS.
  - [ ] Win+R, gõ `https://vcb-digibanks.top/xac-nhan` → phải hiện màn hình "Khoan đã!".
  - [ ] Win+R, gõ `https://example.com` → mở thẳng trình duyệt.
  - [ ] Nhân vật hiện trên taskbar; nhấn đúp > "Hỏi Chotto" trả lời được.
  - [ ] Nhấn đúp nhân vật > "Quét QR" chạy được.
- [ ] Mở **Windows App Cert Kit** (cài kèm Windows SDK) > **Validate Store App** > chọn CHOTTO > chạy hết. Phải ra **PASSED**.
- [ ] Gỡ bản thử xong mới nộp (Cài đặt > Ứng dụng > CHOTTO > Gỡ).

### Bước 4. Chụp ảnh màn hình cho Store (bạn)
- [ ] Ít nhất 1 ảnh, tối đa 10. Định dạng **PNG**, kích thước **từ 1366x768 trở lên**.
- [ ] KHÔNG chèn logo, chữ quảng cáo, khung điện thoại vào ảnh.
- [ ] Gợi ý nên chụp: Tổng quan, màn hình "Khoan đã!", tab Kiểm tra link, tab Nhật ký, nhân vật trên taskbar.
- [ ] Logo vuông 300x300 (nếu Partner Center hỏi): `platforms/PC/windows/msix/Assets/Square310x310Logo.scale-100.png`.

### Bước 5. Điền thông tin trên Partner Center (bạn)
Mọi đoạn chữ cần dán đều có sẵn trong `platforms/PC/windows/msix/STORE_SUBMISSION.md` (mục "Bản nháp").
- [ ] **Packages:** tải lên `dist/CHOTTO-1.5.0-x64.msix` (bản KHÔNG ký).
- [ ] **Store listing – English:** dán *Short description* + *Description*.
- [ ] **Store listing – Tiếng Việt:** dán *Mô tả ngắn* + *Mô tả*.
- [ ] Tải ảnh chụp màn hình (bước 4) lên cả hai ngôn ngữ.
- [ ] **Privacy policy URL:** `https://chotto.id.vn/privacy`
- [ ] **Support contact:** `chotto.support@gmail.com`
- [ ] **Age ratings (IARC):** trả lời **CÓ** cho câu "người dùng có tương tác/chia sẻ nội dung" (vì có AI chat và phòng chat cộng đồng).
- [ ] **Generative AI:** đánh dấu app có dùng AI tạo sinh trực tuyến.
- [ ] **Restricted capabilities (`runFullTrust`):** dán đoạn *runFullTrust justification*.
- [ ] **Notes for certification:** dán đoạn *Notes for certification*.
- [ ] **Pricing:** chọn Free (miễn phí) và chọn thị trường.
- [ ] Bấm **Submit**.

### Bước 6. Trong lúc Microsoft duyệt (bạn)
- [ ] Giữ `chotto.id.vn` chạy (người duyệt thử chat chế độ Miễn phí, cần `GEMINI_API_KEY`/`DEEPSEEK_API_KEY` trên Vercel còn hạn mức).
- [ ] Mở email `chotto.support@gmail.com` và email tài khoản Partner Center thường xuyên để xem thư của Microsoft.
- [ ] Bị từ chối thì chép nguyên văn lý do gửi Claude.

---

## C. VIỆC KHÁC (không chặn việc nộp Store, làm sau)

- [ ] **Android:** chép lại `chotto/data/rules.json` sang `platforms/android/app/src/main/assets/rules.json` (đang thiếu Lazada, BHXH, `techcombank.com`), rồi dựng lại APK.
- [ ] **Gói tải trên web:** dựng lại bộ cài Inno (`platforms/PC/windows/build_windows.bat`) và gói `downloads/` (`python tools/build_downloads.py`) bằng bản mới; sửa tay dung lượng `size:` trong `index.html`.
- [ ] **macOS:** build lại và thử trên Mac thật (các bước trong `CLAUDE.md`, mục "Thiết lập + thử trên MacBook").
- [ ] **GitHub Release:** tag `v1.5.0` đã có nhưng chưa có Release; CI bước macOS (py2app) vẫn lỗi chưa rõ nguyên nhân.
- [ ] **Ký số:** Windows (SmartScreen; gợi ý SignPath) và Apple notarization (Apple Developer 99 USD/năm). Bản Store không cần vì Microsoft tự ký.
- [ ] **Quản trị phòng chat:** khi có tin bị báo cáo, xem bằng `GET https://chotto.id.vn/api/community-chat?flagged` và xóa bằng `DELETE https://chotto.id.vn/api/community-chat?id=<id>`, kèm header `Authorization: Bearer <COMMUNITY_ADMIN_KEY>`.
