# Model ML của Tầng 2.5 (Desktop)

Model v6 (LightGBM trên 59 feature thủ công + char-CNN int8, notebook Kaggle `chotto_url_train_v6.ipynb`) chấm điểm
chuỗi URL ngay trên máy. Chạy **bằng numpy thuần** (`chotto/ml/npmodel.py`), không cần onnxruntime: onnxruntime/onnx
chưa có bản cho Python 3.15.

Thiết kế chấm điểm và điều kiện Tầng 3: `docs/NOTE-CHAM-DIEM-AI.txt`.

## File

| File | Nội dung |
|---|---|
| `chotto/data/ml/chotto_url_model.npz` (~3 MB) | Cây LightGBM trải phẳng + đồ thị char-CNN int8 (lượng tử hóa động) |
| `chotto/data/ml/chotto_url_meta.json` | Phiên bản feature/ký tự, trọng số gộp `w`, ngưỡng FPR 1% / 0,1%, `numpy.sha256` của file `.npz` |
| `chotto/ml/url_features.py` | Bản chép **nguyên văn** từ notebook (đừng sửa tay) |
| `chotto/ml/url_model.py` | Nạp lười, kiểm meta + sha256, fail-open |
| `tests/data/ml_vectors.json` | Xác suất do onnxruntime tính cho ~2.500 URL; `tests/test_ml.py` so backend numpy với nó |

File ONNX gốc **không** nằm trong repo (`.gitignore`): lấy từ Output của notebook khi cần chuyển lại.

## Cài

```powershell
uv sync --extra ml        # extra "ml" = numpy
```

Thiếu numpy, thiếu file, meta hỏng, sha256 lệch hoặc lệch `feature_version`/`char_version` thì CHOTTO vẫn chạy, chỉ bỏ qua
Tầng 2.5 (ghi log một lần). Bộ cài (MSIX/Inno/py2app) hiện CHƯA kèm model: script build loại numpy và `chotto/data/ml`.

## Thay model

1. Tải `chotto_url_model.zip` ở Output của notebook, giải nén ra một thư mục tạm (cần `chotto_url_lgbm.onnx`,
   `chotto_url_charcnn_int8.onnx`, `chotto_url_meta.json`). Chép `model/url_features.py` của đúng lần train đó đè lên
   `chotto/ml/url_features.py`.
2. Chuyển sang numpy (môi trường tạm Python 3.14, không đụng `.venv`):

   ```powershell
   uv run --no-project --python 3.14 --with onnx --with onnxruntime --with numpy python tools/ml_export_numpy.py <thư mục tạm>
   ```

   Công cụ tự so backend numpy với onnxruntime trên mọi URL mẫu, lệch quá 1e-5 thì dừng, không ghi file. Phép ONNX lạ
   (ngoài danh sách trong `npmodel._OPS`) cũng làm công cụ dừng: khi đó thêm phép vào `npmodel.py`.
3. Chạy `python -m unittest tests.test_ml -v`.

Muốn thử model ở thư mục khác: đặt `CHOTTO_ML_DIR` trỏ tới thư mục chứa `.npz` + meta.

## Gộp điểm (engine.py)

- Điểm model quy đổi từ xác suất: ≥ ngưỡng FPR 0,1% → `ml_points_strong` (45); ≥ ngưỡng FPR 1% → `ml_points_moderate`
  (30); URL chỉ có host ở vùng giữa → theo `ml_host_only_mode` (mặc định `soft` = `ml_points_host_only_soft`, 15).
- **Không cộng thẳng** với Tầng 2 (hai bên dùng chung nhiều đặc trưng):
  `điểm = max(Tầng 2 + min(AI, ml_confirm_points), AI)` (`engine.combine_ml`, `ml_confirm_points` = 12).
  Tầng 2 mù thì AI làm sàn; Tầng 2 đã nghi thì AI chỉ xác nhận thêm tối đa 12. Dấu hiệu `ml` trong `signals` ghi
  `points` = điểm thực đã góp, `raw` = điểm AI trước khi gộp.
- **Tầng 3:** chạy khi `điểm sau AI ≥ tier3_low` **và** `điểm Tầng 2 gốc ≤ tier3_high`. AI bật được Tầng 3 nhưng không
  tắt được nó: AI đẩy lên 60–70 thì Tầng 3 vẫn tra tuổi tên miền (xác nhận tên miền mới, hoặc trừ điểm giải oan).
- Không chấm model: tên miền tin cậy/phổ biến (trừ trang tự dựng: `sites.google.com/view/…`, `*.blogspot.com`,
  `*.github.io`…), link rút gọn, link mã định danh (`zalo.me/g/…`, `t.me/…`, `wa.me/…`).
- Luật nền tảng `platform_abuse` (trang tự dựng giả thương hiệu kèm từ dụ dỗ, 25/35/60 điểm) tính vào phần luật.
  Trang nền tảng model thấy sạch (< ngưỡng FPR 1%) thì bỏ dấu hiệu `free_hosting`.

Bật/tắt: Cài đặt > Quyền riêng tư > "Tầng 2.5 · Bộ phân tích AI cục bộ" (khóa `ml_enabled`; Bảo vệ Gia đình đang bật thì
tắt cần PIN). Các khóa còn lại chỉ sửa trong `config.json`.

## Đồng bộ đa nền tảng

Từ 1.6.0 cả extension (JavaScript, `platforms/extension/src/engine/`, model ở `data/ml/`) lẫn Android (Kotlin thuần, `MlParityTest`) đều có Tầng 2.5; macOS dùng chung bản Python. Model Android sinh bằng `tools/export_android_ml.py`, danh sách bằng `tools/gen_android_ml_lists.py`; đổi model, `url_features.py` hay luật thì chạy lại cả hai. `tests/test_parity.py`, `tools/gen_engine_vectors.py`, `tools/gen_view_vectors.py`,
`tools/zero_day_gap.py` chạy với `ml_enabled=False`; `tools/eval_accuracy.py` thêm `--ml` để đo khi bật.

## Hiệu năng (Windows, Python 3.15, numpy 2.5)

Nạp model lần đầu ~0,3 giây (một lần mỗi tiến trình). Mỗi link: feature ~0,1 ms, LightGBM ~4,6 ms, char-CNN ~7,4 ms.

## KPI v6 (đo 2026-12-03 với cộng thẳng, TRƯỚC khi có `combine_ml`)

Số dưới đây đo khi điểm AI cộng thẳng vào Tầng 2; cách gộp mới cho điểm thấp hơn hoặc bằng nên tỉ lệ báo nhầm không tăng,
nhưng phần bù zero-day cần đo lại (`tools/eval_accuracy.py --ml`, bộ zero-day đóng băng).

| Chỉ số (chế độ `soft`) | Kết quả | KPI |
|---|---|---|
| Báo nhầm mới, top 10k toàn cầu | 0,9% | ≤ 1,5% |
| Báo nhầm mới, web VN holdout | 0,7% | ≤ 1,5% |
| Zero-day bắt được (không ML: 43,2%) | 53,1% | ≥ 50% |

Model một mình (test Kaggle, 119.239 URL): AUC 0,983, recall 84,8% ở FPR 1%.
Cảnh báo rò rỉ: phần lừa đảo của `tools/eval_accuracy.py` trùng ~82% URL với dữ liệu train; chỉ tin bộ zero-day đóng băng.
