# Model ML của bước 2: đặt file model ở đâu

File model **không nằm trong git** (`.gitignore` bỏ `chotto/data/ml/*.onnx` và `chotto/data/ml/chotto_url_meta.json`).
Thiếu model thì CHOTTO vẫn chạy bình thường, chỉ bỏ qua bước 2 (fail-open).

## 1. Cài phụ thuộc

```powershell
pip install -e ".[ml]"
```

Extra `ml` gồm `onnxruntime` và `numpy`.

## 2. Lấy model

Model được train bằng notebook Kaggle `chotto_url_train_v3.ipynb`. Sau khi chạy xong, tải `chotto_url_model.zip` (thư mục `model/`) trong phần Output của notebook.
Bản v3 cần ba file:

| File | Kích thước | Nội dung |
|---|---|---|
| `chotto_url_lgbm.onnx` | ~14,8 MB | LightGBM trên 59 feature thủ công |
| `chotto_url_charcnn_int8.onnx` | ~0,3 MB | char-CNN đã lượng tử hoá int8 |
| `chotto_url_meta.json` | ~2 KB | phiên bản feature/ký tự, trọng số gộp `w`, ngưỡng FPR 1% và 0,1% |

Bản v2 chỉ cần `chotto_url_lgbm.onnx` và `chotto_url_meta.json`. Loader tự nhận dạng v2 hay v3 qua meta.

## 3. Đặt model

Chọn một trong hai cách:

- Chép ba file vào `chotto/data/ml/`.
- Để model ở thư mục khác và đặt biến môi trường `CHOTTO_ML_DIR` trỏ tới thư mục đó:

  ```powershell
  $env:CHOTTO_ML_DIR = "C:\models\chotto-v3"
  ```

## 4. Kiểm tra

```powershell
python -m unittest tests.test_ml -v
```

Khi có model và đã cài extra `ml`, nhóm `RealModelTest` sẽ chạy thay vì bị bỏ qua.

## Lưu ý khi cập nhật model

`chotto/ml/url_features.py` phải là bản chép **nguyên văn** từ `model/url_features.py` của đúng lần train đó.
Meta ghi `feature_version` và `char_version`; nếu lệch với mã nguồn, loader ghi cảnh báo và bỏ qua model.
