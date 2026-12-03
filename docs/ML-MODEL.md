# Model ML của Tầng 2.5

**Model v6 đã có sẵn trong nhánh** (`chotto/data/ml/`: `chotto_url_lgbm.onnx`, `chotto_url_charcnn_int8.onnx`,
`chotto_url_meta.json`, tổng ~14,8 MB). Checkout xong chỉ cần cài extra `ml` (bước 1) là chạy; không phải giải nén gì thêm.
`.gitignore` chỉ mở đúng ba file này; model khác sinh từ notebook thì không commit.
Thiếu model hoặc thiếu `onnxruntime` thì CHOTTO vẫn chạy bình thường, chỉ bỏ qua Tầng 2.5 (fail-open).

## 1. Cài phụ thuộc

```powershell
pip install -e ".[ml]"
```

Extra `ml` gồm `onnxruntime` và `numpy`.

## 2. Lấy model (chỉ khi muốn thay bản khác)

Bản đang dùng: **v6** (notebook Kaggle `chotto_url_train_v6.ipynb`, meta `version: 6`, `char_version: 2`, `w = 0.4`,
ngưỡng FPR 1% = 0,828, FPR 0,1% = 0,991). Sau khi notebook chạy xong, tải `chotto_url_model.zip` (thư mục `model/`) trong Output.
Từ v3 trở đi cần ba file:

| File | Kích thước | Nội dung |
|---|---|---|
| `chotto_url_lgbm.onnx` | ~14,5 MB | LightGBM trên 59 feature thủ công |
| `chotto_url_charcnn_int8.onnx` | ~0,3 MB | char-CNN đã lượng tử hoá int8 |
| `chotto_url_meta.json` | ~2 KB | phiên bản feature/ký tự, trọng số gộp `w`, ngưỡng FPR 1% và 0,1% |

Bản v2 chỉ cần `chotto_url_lgbm.onnx` và `chotto_url_meta.json`. Loader nhận mọi meta có khoá `cnn` (v3 trở lên) là bản gộp
LightGBM + char-CNN; không có `cnn` thì là v2.

## 3. Đặt model (chỉ khi muốn thay bản khác)

Chọn một trong hai cách:

- Chép ba file vào `chotto/data/ml/`.
- Để model ở thư mục khác và đặt biến môi trường `CHOTTO_ML_DIR` trỏ tới thư mục đó:

  ```powershell
  $env:CHOTTO_ML_DIR = "C:\models\chotto-v6"
  ```

## 4. Kiểm tra

```powershell
python -m unittest tests.test_ml -v
```

Khi có model và đã cài extra `ml`, nhóm `RealModelTest` sẽ chạy thay vì bị bỏ qua.

## Lưu ý khi cập nhật model

`chotto/ml/url_features.py` phải là bản chép **nguyên văn** từ `model/url_features.py` của đúng lần train đó.
Meta ghi `feature_version` và `char_version`; nếu lệch với mã nguồn, loader ghi cảnh báo và bỏ qua model.

v6 dùng `CHAR_VERSION = 2` (bỏ `www.` đầu, luôn có `/` sau host) và thêm `NO_SCORE_HOSTS` / `model_applicable`: link mã định danh
và link rút gọn (`zalo.me/g/...`, `t.me/...`, `wa.me/...`, `bit.ly/...`) không được chấm. Đặt model v6 cạnh `url_features.py` của v3
(hoặc ngược lại) thì loader thấy lệch `char_version` và bỏ qua Tầng 2.5.

## Cách model cộng điểm (cấu hình)

| Khoá | Mặc định | Ý nghĩa |
|---|---|---|
| `ml_points_strong` | 45 | Điểm model ≥ ngưỡng FPR 0,1% |
| `ml_points_moderate` | 30 | Điểm model trong [ngưỡng 1%, ngưỡng 0,1%), URL có path/query |
| `ml_host_only_mode` | `"soft"` | URL chỉ có host ở vùng giữa: `normal` (+30), `soft` (+`ml_points_host_only_soft`), `strict` (+0), `strict_sub` (+0 khi có subdomain khác www, còn lại +30) |
| `ml_points_host_only_soft` | 15 | Một mình không tới WARN (30); cộng với một dấu hiệu Tầng 2 thì có thể |

Lý do có `ml_host_only_mode`: URL chỉ có host là dạng model đoán kém nhất. Ở chế độ `normal`, v6 báo nhầm mới 5,8% top 10k toàn cầu
(25,9% với host có subdomain) và 20,3% web VN ít nổi tiếng. `soft` giữ được gần hết phần bù mà vẫn dưới 1,5%.

## KPI v6 trong CHOTTO (đo ngày 2026-12-03, Tầng 3 tắt)

"Báo nhầm mới" = link sạch mà CHOTTO không ML để dưới WARN nhưng CHOTTO + model đẩy lên ≥ WARN.
"Phần bù" = trong các link lừa đảo CHOTTO không ML để dưới WARN, tỉ lệ CHOTTO + model đẩy lên ≥ WARN.

| Chỉ số | normal | **soft (mặc định)** | strict | strict_sub | KPI |
|---|---|---|---|---|---|
| Báo nhầm mới, top 10k toàn cầu (8.328) | 5,8% | **0,9%** | 0,4% | 0,7% | ≤ 1,5% |
| — trong đó host có subdomain | 25,9% | **3,4%** | 2,0% | 2,0% | ≤ 5% |
| — tên miền gốc | 0,7% | **0,3%** | 0,0% | 0,7% | ≤ 0,5–1% |
| Báo nhầm mới, web VN holdout (1.561) | 20,3% | **0,7%** | 0,3% | 6,9% | ≤ 1,5% |
| Zero-day (18.471): tổng bắt được (không ML: 43,2%) | 55,3% | **53,1%** | 47,3% | 52,5% | ≥ 50% |
| Zero-day: phần bù | 24,6% | **20,8%** | 10,6% | 19,7% | lớn nhất |
| Zero-day có blacklist (không ML: 46,9%) | 57,0% | **55,1%** | 49,6% | 54,6% | |
| Lừa đảo VN chỉ tên miền `http://host/` (3.294): phần bù | 39,3% | **39,3%** | 8,6% | 38,6% | |

Model một mình (test Kaggle của v6, 119.239 URL): AUC 0,983, recall 84,8% ở FPR 1%; dạng URL lệch nhau tối đa 1,1%.
Tốc độ: CHOTTO không ML ~1,6 ms/link, có model ~13 ms/link.

Chưa đạt / cần biết:

- Lừa đảo VN chỉ tên miền mới được bù 39%: tên miền ngẫu nhiên mới đăng ký (`volgabite.com`, `jadexis-hk.com`) không có
  tín hiệu trong chuỗi URL, phải nhờ Tầng 3 (tuổi tên miền).
- Một báo nhầm đã biết: `login.account.rakuten.com` (+45). Trang blogspot sạch có gạch nối (đã WARN vì `free_hosting`) có thể lên HIGH.
- **Cảnh báo rò rỉ khi đánh giá:** phần lừa đảo của `tools/eval_accuracy.py` (lấy từ Phishing.Database) trùng ~82% URL với dữ liệu
  train, nên recall trên đó vô nghĩa. Chỉ tin bộ zero-day đóng băng (trùng ~1%) và test tách theo nhóm tên miền của notebook.
  Blacklist cục bộ cũng lấy từ Phishing.Database, nên số "có blacklist" chỉ để tham khảo.
- Lớp sạch Common Crawl trong dữ liệu train có lẫn link lừa đảo thật (xem `false_positives.csv` của notebook).
