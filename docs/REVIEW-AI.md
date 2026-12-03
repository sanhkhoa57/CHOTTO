# Review AI/ML cho CHOTTO và tích hợp model URL (bước 2)

> Nhánh `feat/ml-url-model` (tách từ `guardian-mode`). Model: LightGBM → ONNX, train bằng `chotto_url_train.ipynb` trên Kaggle.

## 1. Kiến trúc hiện tại

`Engine.inspect_fast` (`chotto/engine.py:263`) chạy cục bộ trong vài mili-giây:

1. Phân tích URL theo WHATWG, bóc link bọc (Zalo, Facebook, Google...) (`engine.py:276-278`).
2. **Tầng 1** – danh sách đen trên mọi mắt xích và URL nhúng (`engine.py:291`). Khớp thì `BLOCKED`, 100 điểm.
3. **Tầng 2** – heuristics: mạo danh thương hiệu, TLD rủi ro, từ khóa dụ dỗ, entropy... (`chotto/tier2.py:414-444`), tổng kẹp 0–100 (`tier2.py:447-449`).
4. **Bước 2 (mới)** – model ML và luật nền tảng (`engine.py:316`, `_step2` tại `engine.py:338`).
5. **Tầng 3** – tuổi tên miền qua RDAP/WHOIS, chỉ khi điểm nằm trong 10–50 (`engine.py:333`), chạy nền (`service/handler.py:95`).
6. Mức: `WARN` khi điểm ≥ 30, `HIGH` khi ≥ 60 (`chotto/data/rules.json:4-5`).

Engine **không gọi LLM**. "AI's Advices" là lời khuyên viết sẵn theo mã dấu hiệu (`chotto/advisor.py:21`). Vì vậy không cần tầng "chỉ gọi LLM khi không chắc".

## 2. Điểm mạnh

- Fail-safe rõ ràng: URL không phân tích được thì `WARN`, không bao giờ `SAFE` (`engine.py:94-111`). Tầng 1 và Tầng 3 lỗi thì đi tiếp, có ghi `degraded` (`engine.py:292-295`, `engine.py:387-391`).
- Bóc link bọc và chấm URL nhúng, chống chuyển hướng mở qua tên miền tin cậy (`tier2.py:470-476`).
- Tầng 3 chỉ gửi tên miền (không gửi đường dẫn) và có hạn chót 1,8 giây (`config.py:68`).
- Có bộ đo độ chính xác giữ riêng (`docs/BAO-CAO-DO-CHINH-XAC.md`) và nghiên cứu zero-day (`tools/zero_day_gap.py`).
- Danh sách đen kiểm tính toàn vẹn bằng sha256 (`chotto/tier1.py:58`, `tier1.py:145`).

## 3. Rủi ro (theo thứ tự ưu tiên)

| # | Nhóm | Rủi ro | Bằng chứng |
|---|------|--------|------------|
| 1 | Độ chính xác | Tầng 2 chỉ bắt **24,4%** link lừa đảo nhắm VN và 40,6% link toàn cầu. Phần còn lại phụ thuộc hoàn toàn vào blacklist, vốn trễ vài ngày. | `docs/BAO-CAO-DO-CHINH-XAC.md:26-27` |
| 2 | Độ chính xác | **Điểm mù tên miền tin cậy**: host thuộc `trusted_domains` (gồm `google.com`) hoặc danh sách phổ biến thì gần như không chấm điểm. Ví dụ `sites.google.com/view/hotro-gereina/` ra `SAFE`. | `tier2.py:470-484`, `rules.json:280-281` |
| 3 | Báo nhầm | Mẫu sạch dùng để đo chỉ là **trang chủ**. Link thật trong Zalo có đường dẫn và tham số, nên tỉ lệ báo nhầm thật có thể cao hơn số đã công bố. | `BAO-CAO-DO-CHINH-XAC.md:86` |
| 4 | Khả năng test / nhất quán | Luật có 3 bản (Python, JS `extension/`, Kotlin `android/`), giữ khớp bằng vector chung. Model ML hiện **chỉ có ở desktop**, nên cùng một link có thể ra kết quả khác giữa các bản. | `tests/test_parity.py`, `tools/gen_engine_vectors.py` |
| 5 | Độ chính xác (ML) | Lệch feature giữa lúc train và lúc chạy: `url_features.parse` dùng `urllib.urlsplit` (`chotto/ml/url_features.py:267`), còn engine dùng parser WHATWG. Bước 2 truyền `t2.final.href` đã chuẩn hóa nên giảm được lệch, nhưng notebook train trên chuỗi thô. | `url_features.py:261-297` |
| 6 | Hiệu năng | Phần trích feature chậm hơn cả Tầng 2: trung bình 0,51 ms, p99 2,7 ms, chủ yếu do so khớp thương hiệu gần đúng. Vẫn nằm trong ngân sách nhưng nên cache theo host nếu thêm feature. | đo ở mục 5 |
| 7 | Bảo mật | Model nạp từ `CHOTTO_ML_DIR` hoặc thư mục cài đặt. Ai ghi được thư mục đó có thể thay model và "tắt" bước 2. Không nghiêm trọng hơn việc sửa `rules.json`, nhưng nên ghi sha256 của file ONNX vào meta và kiểm tra lúc nạp. | `chotto/ml/url_model.py:53-89` |
| 8 | Báo nhầm (ML) | `platform_rule` cộng tới 60 điểm, một mình đủ đẩy lên `HIGH`. Danh sách thương hiệu và từ khóa (`url_features.py:65`, `:82`) tách riêng với `rules.json:331`, nên hai nơi có thể lệch nhau. | `url_features.py:405-422` |

## 4. Đặt model ML ở đâu và vì sao

**Bước 2: sau Tầng 1, cộng điểm cùng Tầng 2, trước Tầng 3.**

- *Sau Tầng 1*: link đã có trong blacklist thì chặn luôn, không tốn thời gian chấm model. Model chỉ có giá trị với link **chưa ai báo cáo**, tức khoảng trống zero-day.
- *Cộng vào điểm Tầng 2*, không ghi đè: model chỉ là một dấu hiệu (`code = "ml"`) có lý do hiển thị, đi chung hệ điểm, ngưỡng và giao diện. Người dùng vẫn thấy lý do dễ hiểu từ luật.
- *Trước Tầng 3*: điểm ML đưa link ra khỏi hoặc vào vùng 10–50, nên Tầng 3 (mạng, 1,8 giây) chỉ chạy khi thật sự cần. Link ML chắc chắn là lừa đảo (≥ 50 điểm) thì không phải chờ mạng.
- Tên miền tin cậy và phổ biến **không chấm model**, trừ trang tự dựng có tên do người dựng đặt (sites.google.com/view/..., *.blogspot.com, *.github.io). Đó đúng là điểm mù số 2 và là phần model được train riêng.
- Link mã định danh trên nền tảng tin cậy (`zalo.me/g/<mã>`, `t.me/...`, form/drive theo id) và link rút gọn **không chấm model**: chuỗi không mang thông tin, model v3 chấm ~1,0 cho mọi link dạng này (chỉ là tỉ lệ nền của tập train). Tầng 2 vẫn xử lý link rút gọn như cũ.

Quy đổi điểm, cấu hình nằm trong `config.json` và không sửa `rules.json` (`chotto/config.py:81-85`):

| Điều kiện | Điểm | Khóa cấu hình |
|---|---|---|
| xác suất ≥ ngưỡng FPR 0,1% (`thresholds["fpr_0.001"]` trong meta) | +45 (một mình đủ `WARN`, thêm một dấu hiệu là `HIGH`) | `ml_points_strong` |
| xác suất ≥ ngưỡng FPR 1% | +30 (một mình chạm `WARN`) | `ml_points_moderate` |
| trang trên nền tảng, xác suất < ngưỡng FPR 1%, luật nền tảng không khớp | bỏ dấu hiệu `free_hosting` của Tầng 2 | `ml_overrides_free_hosting` |
| `platform_rule` khớp | điểm do luật trả về (25 / 35 / 60) | `ml_platform_rule` |
| tắt hẳn bước 2 | — | `ml_enabled` |

Model v3 (meta `version` 3) là LightGBM + char-CNN int8, gộp `sigmoid(w·logit(p_lgbm) + (1−w)·z_cnn)` với `w` trong meta. Cách đặt file model: `docs/ML-MODEL.md` (file model không nằm trong git).

Fail-open: thiếu `onnxruntime`/`numpy`, thiếu file, meta hỏng, lệch `feature_version`/`char_version` hoặc lệch danh sách feature thì `score` trả `None` và ghi log một lần (`url_model.py:53-89`, `url_model.py:109`). Nghiên cứu zero-day giữ nguyên số đo nhờ `ml_enabled=False` tường minh (`tools/zero_day_gap.py:228`).

## 5. Hiệu năng (1.000 URL từ `tests/data/engine_vectors.json`, Windows, Python 3.14, một luồng)

| Phần | Trung bình | p99 |
|---|---|---|
| `url_features.extract` | 0,514 ms | 2,655 ms |
| `platform_rule` | 0,027 ms | 0,081 ms |
| `model.score` (trích feature + ONNX) | _đo khi có model_ | |
| `inspect_fast`, ML tắt | 0,900 ms | 2,095 ms |
| `inspect_fast`, ML bật | _đo khi có model_ | |

Script đo: chạy `inspect_fast` lần lượt trên 1.000 URL, có một lần làm nóng trước.

## 6. Mang model sang tiện ích trình duyệt và Android (chưa làm)

- **Tiện ích (MV3)**: `onnxruntime-web` (WASM, khoảng 8 MB) chạy được trong service worker hoặc offscreen document. Cần port `url_features.py` sang JS **giống từng bit**, kèm vector kiểm thử: sinh `ml_vectors.json` (URL → 59 feature + xác suất) từ Python rồi so trong `test_parity`. Model cây nhỏ nên cũng có thể xuất LightGBM sang JSON và tự viết hàm duyệt cây, khỏi cần WASM.
- **Android**: `com.microsoft.onnxruntime:onnxruntime-android` (khoảng 5 MB mỗi ABI) hoặc tự duyệt cây trong Kotlin. Port `url_features` sang `UrlFeatures.kt` và dùng chung `ml_vectors.json` trong `ParityTest`. Thêm model vào `app/src/main/assets/` như các file dữ liệu khác.
- Cho tới khi port xong, vector chung (`engine_vectors.json`, `view_vectors.json`) được sinh với `ml_enabled=False` để ba bản vẫn khớp nhau ở phần luật.

## 7. Việc nên làm tiếp

1. Đo lại `BAO-CAO-DO-CHINH-XAC.md` với ML bật, trên **link có đường dẫn** (không chỉ trang chủ), rồi chỉnh `ml_points_*`.
2. Ghi sha256 của file ONNX vào `chotto_url_meta.json` và kiểm tra lúc nạp.
3. Dùng chung danh sách thương hiệu và từ khóa giữa `rules.json` và `url_features.py` (sinh từ một nguồn), rồi tăng `FEATURE_VERSION`.
4. Chạy đánh giá zero-day **song song** với ML bật, ghi thành cột riêng; không thay số liệu gốc.
