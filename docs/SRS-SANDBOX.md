# Đặc tả yêu cầu phần mềm (SRS)
## CHOTTO · Tầng 4: đọc trang trước khi cho mở link

| Mục | Nội dung |
|---|---|
| Phiên bản | 1.0 · 09/12/2026 |
| Nhánh | `feat/sandbox-layer4` |
| Tài liệu thiết kế đi kèm | `docs/SDS-SANDBOX.md` (cách làm), `docs/SEMANTIC.md` (model ngữ nghĩa) |

---

## 1. Giới thiệu

### 1.1 Mục đích
Tài liệu nêu **hệ thống phải làm gì** ở Tầng 4 của CHOTTO, và tiêu chí để biết đã làm đúng. Còn cách làm cụ thể thì nằm trong SDS.

### 1.2 Vấn đề cần giải quyết
Các tầng 1–3 chỉ đọc **chuỗi URL**: danh sách đen, model AI chấm URL, heuristics tiếng Việt, tuổi tên miền. Có ba nhóm lừa đảo mà cách này để lọt:
1. Trang lừa đảo dựng trên nền tảng uy tín (sites.google.com, *.web.app…). Model URL chỉ bắt được khoảng 15–30%.
2. Link rút gọn hoặc link mời (bit.ly, zalo.me/g/…), vì chuỗi URL không nói lên gì.
3. Tên miền mới, tên ngẫu nhiên.

Cả ba nhóm đều lộ dấu hiệu khi **đọc nội dung trang**: có form hỏi mật khẩu/OTP, giả logo ngân hàng, gửi dữ liệu về Telegram, chuyển hướng sang tên miền lạ, câu chữ dụ dỗ.

### 1.3 Phạm vi
- Tầng 4 tải trang trong môi trường cô lập, đọc nội dung tĩnh, rồi **cộng thêm điểm rủi ro** trước khi trình duyệt mở link.
- Giai đoạn 1: bản Desktop (Python). Tiện ích trình duyệt và bản có chạy JavaScript chưa thuộc phạm vi.

### 1.4 Người dùng và các bên liên quan
| Đối tượng | Nhu cầu |
|---|---|
| Người dùng phổ thông (người lớn tuổi, ít rành công nghệ) | Bấm link vẫn mượt; bị cảnh báo đúng lúc, bằng lời dễ hiểu |
| Người thân bảo hộ (chế độ Guardian) | Link nguy hiểm bị chặn hoặc báo cho họ |
| Nhóm phát triển | Bật/tắt được, debug được, đo được |

---

## 2. Mô tả tổng quát

### 2.1 Luồng sử dụng
```
Người dùng bấm link → Tầng 1–3 chấm URL → Tầng 4 đọc trang → Chotto quyết định:
  AN TOÀN: mở ngay · CẢNH BÁO: đếm ngược + lý do · NGUY HIỂM: chặn / báo người thân
```

### 2.2 Hai cách Tầng 4 đọc trang
| Thành phần | Mô tả | Trạng thái |
|---|---|---|
| Luật cứng | 14 dấu hiệu về cấu trúc trang: form mật khẩu, ô OTP/CCCD/số thẻ, gửi dữ liệu sang Telegram, tự xưng thương hiệu nhưng sai tên miền, bắt tải file .apk… | Đã xong, đang hoạt động |
| Model đọc ngữ nghĩa (`SB_SEMANTIC`) | Đọc chữ trên trang như người đọc, đoán trang có "giọng" lừa đảo không | Đã train 2 phiên bản, **chưa bật** (mục 5) |

### 2.3 Ràng buộc
- Không sửa `chotto/engine.py` và `rules.json` của các tầng cũ.
- Chạy trên Python 3.14 (onnxruntime chưa có cho 3.15).
- Phần luật cứng chỉ dùng thư viện chuẩn. Model ngữ nghĩa cần thêm `onnxruntime`, `tokenizers`, `numpy`, nhưng là tuỳ chọn.

---

## 3. Yêu cầu chức năng

| ID | Yêu cầu | Trạng thái |
|---|---|---|
| FR-1 | Chỉ chạy khi người dùng bấm link, và bỏ qua link thuộc tên miền tin cậy, link đã bị chặn | Đạt |
| FR-2 | Theo chuyển hướng HTTP 3xx, `<meta refresh>`, JS redirect đơn giản, tối đa 5 bước | Đạt |
| FR-3 | Khi trang đích khác tên miền, chấm lại tên miền đích bằng các tầng cũ | Đạt |
| FR-4 | Nhận diện 15 loại tín hiệu (mỗi loại có mã, điểm, lý do tiếng Việt) | Đạt |
| FR-5 | Chỉ cộng điểm, tối đa +60, không bao giờ hạ mức cảnh báo của tầng trước | Đạt |
| FR-6 | Link đang AN TOÀN: chờ Tầng 4 xong mới tự mở. Link đã bị cảnh báo: Tầng 4 chạy nền, chỉ được nâng mức | Đạt |
| FR-7 | Ghi nhớ kết quả theo URL: 30 phút nếu đọc được trang, 2 phút nếu lỗi | Đạt |
| FR-8 | Có lệnh debug: `python -m chotto.sandbox inspect <url> [--base-score N] [--json]` | Đạt |
| FR-9 | Mọi lý do `SB_*` có bản tiếng Anh trong giao diện | Đạt |
| FR-10 | Bật/tắt toàn bộ Tầng 4 bằng cấu hình `sandbox_enabled` | Đạt |
| FR-11 | Model ngữ nghĩa: chấm xác suất lừa đảo từ chữ trên trang (không dùng URL), +15 hoặc +30 theo ngưỡng | Có code, chưa bật |
| FR-12 | Thiếu model hoặc thư viện thì app vẫn chạy bình thường, chỉ bỏ qua model | Đạt |
| FR-13 | Có công cụ thu trang sạch / lừa đảo để train model (`tools/collect_pages.py`) | Đạt |

---

## 4. Yêu cầu phi chức năng

| ID | Yêu cầu | Mục tiêu | Trạng thái |
|---|---|---|---|
| NFR-1 | Độ trễ | Hạn cứng 6 s; trung vị ≤ 2 s | Có hạn cứng; chưa đo trung vị trên link thật |
| NFR-2 | An toàn của chính sandbox | Không chạy JS, không gửi cookie, không ghi trang xuống đĩa; chống SSRF và DNS rebinding; giới hạn 2 MB, chống bom gzip | Đạt, có test |
| NFR-3 | Không phá luồng cũ | Lỗi bất kỳ (mạng, trang lạ, model lỗi) thì giữ nguyên kết quả cũ (fail-open) | Đạt, có test |
| NFR-4 | Báo nhầm mới | ≤ 0,5% trên web sạch | Luật cứng: 0 báo nhầm trên các web lớn đã thử (Google, Facebook, Shopee, VnExpress, Vietcombank…). Model v2: 0/532 trang chủ web Việt |
| NFR-5 | Riêng tư | Bộ nhớ đệm chỉ lưu hash của URL, không lưu nội dung trang | Đạt |
| NFR-6 | Chất lượng mã | `mypy --strict` sạch, có unit test cho mọi thành phần | Đạt (358 test qua) |
| NFR-7 | Bảo trì | Điểm từng tín hiệu nằm trong `signals.json`, chỉnh không cần sửa code | Đạt |

---

## 5. Yêu cầu riêng cho model đọc ngữ nghĩa

### 5.1 Tiêu chí để được bật trong app
| ID | Tiêu chí | v1 | v2 |
|---|---|---|---|
| ML-1 | Báo nhầm trên trang Việt sạch ≤ 0,5% | Không đạt (gần như mọi trang Việt ≈ 0,99) | **Đạt** (0/532) |
| ML-2 | Bắt được trang lừa đảo tiếng Việt mẫu (VCB giả, nhận quà game) | Đạt | **Không đạt** (0,80 và 0,55, đều thấp) |
| ML-3 | Không báo động bài báo cảnh báo lừa đảo, trang bán hàng | Không đạt | **Không đạt** (0,975 và 0,90) |
| ML-4 | AP trên tập test chung ≥ 0,9 | Đạt (0,945) | Đạt (0,935) |
| ML-5 | Độ trễ đủ nằm trong hạn 6 s | Đạt (116 ms trên CPU Kaggle) | Đạt (174 ms) |

**Kết luận:** v2 chưa đạt ML-2 và ML-3, nên model **chưa được bật**. Nguyên nhân là thiếu trang lừa đảo tiếng Việt thật để model học.

### 5.2 Yêu cầu dữ liệu cho lần train tiếp
- Có trang lừa đảo **tiếng Việt** thật, thu ngay khi tên miền vừa xuất hiện trên feed (trang lừa đảo thường chỉ sống vài giờ).
- Có trang Việt sạch dạng trang con (bài báo, trang sản phẩm, trang đăng nhập thật), không chỉ trang chủ.

---

## 6. Tiêu chí nghiệm thu
1. Toàn bộ test trong `tests/` qua (hiện tại: 358 qua, 8 bỏ qua).
2. Chạy thử link thật của các web lớn: không bị cộng điểm sai.
3. Trang lừa đảo mẫu (giả Vietcombank, form gửi Telegram, file .apk) bị nâng mức cảnh báo.
4. Tắt `sandbox_enabled` thì app chạy y như trước khi có Tầng 4.
5. Model ngữ nghĩa chỉ được bật khi đạt đủ ML-1 đến ML-5.
