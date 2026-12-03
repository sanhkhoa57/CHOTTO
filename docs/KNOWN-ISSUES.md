# Lỗi đã biết, chưa sửa (ghi ngày 2026-12-04, nhánh `temp`)

Tìm được qua hai vòng soát (Codex + Playwright trên app thật). Số dòng có thể lệch khi code đổi.

## Cập nhật danh sách đen và Tầng 2.5

| # | Mức | Lỗi | Cách kiểm | Hướng sửa |
|---|---|---|---|---|
| 1 | Cao | Hai lượt cập nhật chạy cùng lúc (agent tự cập nhật + nút cập nhật trong app) dùng chung cờ `blacklist_rebuild.pending`: lượt cũ dựng xong xóa luôn cờ của lượt mới, dữ liệu mới bị bỏ sót (`chotto/tier1.py`, `update_from_sources`). | Đã tái hiện: B tải v2 và dựng hỏng, A dựng xong v1; lượt sau nhận 304, DB thiếu mục của v2. | Khóa liên tiến trình cho cả lượt cập nhật. |
| 2 | Trung bình | Nâng cấp đổi quy tắc lọc nhưng nguồn trả 304 thì DB vẫn theo quy tắc cũ. | Đã tái hiện. | Lưu phiên bản quy tắc dựng; đổi thì buộc dựng lại. |
| 3 | Trung bình | Extension: nguồn A lỗi thì dữ liệu mới đã tải của A (chưa áp dụng) bị bỏ qua, lượt vẫn ghi thành công nên chờ 24 giờ (`platforms/extension/src/updater.js`). | Đã tái hiện bằng Node. | Tính `newestStored` từ mọi bản sao được dùng, kể cả khi nguồn lỗi. |
| 4 | Trung bình | Ngưỡng trong `chotto_url_meta.json` là số nguyên khổng lồ (10^400) làm `thresholds` ném `OverflowError`; mọi link qua Tầng 2.5 ra màn "không kiểm tra được" (`chotto/ml/url_model.py`). Chỉ khi file meta bị sửa hỏng. | Đã tái hiện. | Chuẩn hóa ngưỡng trong `_load`, chỉ nhận số hữu hạn trong [0, 1]. |
| 5 | Thấp | Ghi `blacklist_update.json` thất bại thì cứ 15 phút tải lại; xóa cờ pending thất bại thì mỗi giờ dựng lại. | Đọc code. | Nhớ mốc thử trong RAM; ghi thế hệ dữ liệu đã áp dụng. |
| 6 | Thấp | Extension: cảnh báo dự phòng lỗi thì hiện `window.confirm`, mở được ngay, không có 5 giây khóa (`platforms/extension/src/content.js`). | Đọc code. | Giữ link đóng. |
| 7 | Thấp | Test `test_meta_with_wrong_types_is_ignored_not_raised` có thể trượt/qua vì lý do khác (onnxruntime không nạp được, lỗi mở session cũng ghi WARNING). | Đọc code. | Dùng session giả, kiểm đúng lỗi của trường bị sửa. |

## Lỗi từ vòng soát trước

- Mục `bit.ly` trần trong danh sách đen chặn mọi link bit.ly.
- IP mạng LAN (192.168.x) bị chấm 100 điểm.
- `ai_advice` tắt được không cần PIN khi bật Giám hộ.
- `rules.json` thiếu thương hiệu Microsoft.
- `hxxp://bad` bị hiểu thành tên miền "bad" và báo An toàn.
- Giao diện: màn cảnh báo tự cuộn ở 460×520; tab mới giữ vị trí cuộn của tab cũ; `#tbStatus` bị cắt ở 860×560; chip giữ ngôn ngữ cũ khi đổi EN/VI; ảnh hướng dẫn bản VI là tiếng Anh; dòng "Press Esc" bị cắt.

## Chưa kiểm chứng

- Bộ cài Inno/MSIX dựng mới có chạy được Tầng 2.5 không (cấu hình có lấy `chotto/data/ml`, nhưng chưa dựng lại để thử).

## Không phải lỗi

- Desktop cho "vẫn mở" sớm 250 ms: khoảng bù cố ý (`_UNLOCK_SLACK_S` trong `chotto/webhost.py`).
