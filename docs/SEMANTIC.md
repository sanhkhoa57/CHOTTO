# SB_SEMANTIC: model đọc ngữ nghĩa trang (Tầng 4)

## Nó làm gì
Các detector cũ đọc **cấu trúc** (form, ô mật khẩu, form gửi đi đâu). Model này đọc **ý nghĩa** của chữ trên trang:
tiêu đề, heading, nhãn ô nhập, nút bấm, đoạn chữ đầu trang. Nó bắt được các câu dụ dỗ viết theo kiểu mới mà
danh sách cụm từ không có ("hệ thống phát hiện đăng nhập bất thường, vui lòng xác thực lại để tránh bị đình chỉ").

```
HTML ──page_text.build_text──► "[TITLE] … [HEAD] … [FORM] … [TEXT] …"   (KHÔNG có URL)
     ──"query: " + văn bản──► multilingual-e5-small (ONNX int8) ──mean pool + L2──► vector 384 chiều
     ──Logistic Regression (head.json)──► p(lừa đảo)
p ≥ ngưỡng FPR 0,1% → SB_SEMANTIC +30 ;  p ≥ ngưỡng FPR 1% → +15
```
- Không chứa URL: chuỗi URL đã do Layer 2 chấm. Hai model đọc hai thứ khác nhau nên bổ sung cho nhau.
- Bỏ qua khi trang đích tin cậy (`final_trusted`), khi trang gần như không có chữ, hoặc khi chưa có model.
- Vẫn nằm trong trần +60 của sandbox và vẫn chỉ cộng điểm.

## File
| File | Vai trò |
|---|---|
| `chotto/sandbox/semantic/page_text.py` | HTML → văn bản. **Cùng một file** cho train (Kaggle) và chạy. Đổi định dạng → tăng `TEXT_VERSION` và train lại |
| `chotto/sandbox/semantic/runtime.py` | Nạp `encoder.onnx` + `tokenizer.json` + `head.json`; thiếu file hoặc thư viện thì trả None (sandbox chạy tiếp) |
| `chotto/sandbox/detectors/semantic.py` | Detector `SB_SEMANTIC` |
| `tools/collect_pages.py` | Thu snapshot HTML trang lừa đảo VN ngay khi tên miền vừa lên feed (dùng DB của `zero_day_gap.py`) |
| `chotto/ml/chotto_page_train.ipynb` | Notebook Kaggle: train, đặt ngưỡng trên model int8, xuất `chotto_semantic_model.zip` |

Thư mục model (ngoài git): `$CHOTTO_SEMANTIC_DIR` → `$CHOTTO_ML_DIR/semantic` → `chotto/data/ml/semantic`.

## Ghép vào repo trên PC (bản PC đã có 4 chỗ sửa, nên KHÔNG chép đè các file cũ)
1. Chép mới: `chotto/sandbox/semantic/` (cả thư mục), `chotto/sandbox/detectors/semantic.py`, `tools/collect_pages.py`,
   `tests/sandbox/test_semantic.py`, `tests/sandbox/test_semantic_onnx.py`, `tests/sandbox/test_collect_pages.py`,
   `chotto/ml/chotto_page_train.ipynb` (hoặc chỗ để notebook trong repo).
2. Sửa tay `chotto/sandbox/detectors/__init__.py`:
   - `from . import brand, content, forms, script, semantic, transport`
   - thêm `semantic.semantic,` vào cuối `DETECTORS`.
3. Thêm vào `chotto/sandbox/data/signals.json` trong `"signals"`:
   `"SB_SEMANTIC": {"points": 30, "points_low": 15, "reason": "Nội dung trang {what} trang lừa đảo (model đọc ngữ nghĩa)"}`
4. Thêm vào `_REASONS_EN` (viewmodel.py):
   `"SB_SEMANTIC": _fill("The page content reads like a scam page (semantic model)", ""),`
5. Phụ thuộc mới: `tokenizers` (có wheel abi3 cho Windows, chạy được 3.14 và 3.15). `onnxruntime`, `numpy` đã có từ Layer 2.
   Thêm `tokenizers` vào pyproject (nhóm optional giống onnxruntime nếu repo đang làm vậy).

## Quy trình có model
1. **Thu dữ liệu VN** (càng sớm càng tốt, trang lừa đảo chết rất nhanh). Thêm vào task 30 phút đang chạy `zero_day_gap collect`:
   `python tools/collect_pages.py snap-phish --db zero_day.db --since-hours 2`
   Thêm một lần danh sách web VN sạch: `python tools/collect_pages.py snap-benign --list benign_vn.txt`
   Sau vài ngày: `python tools/collect_pages.py status` rồi `export --out pages_vn.jsonl.gz`.
2. **Train trên Kaggle**: upload `page_text.py`, `url_features.py`, `pages_vn.jsonl.gz` làm dataset; bật Internet + GPU T4;
   Save & Run All. Có thể chạy ngay bằng PhreshPhish trước khi có dữ liệu VN.
3. Giải nén `chotto_semantic_model.zip` vào `chotto/data/ml/semantic/`. Kiểm tra:
   `python -m chotto.sandbox inspect <url> --base-score 20`

## Kiểm thử
- 61 test sandbox qua trên Python 3.15.0 (2 test ONNX tự bỏ qua vì chưa có onnxruntime cho 3.15) và 3.14.6 (đủ 61, gồm chạy thật
  onnxruntime + tokenizers với một model ONNX tí hon tự dựng). `mypy --strict` sạch, ruff sạch.
- Detector test bằng encoder giả: mức +30, mức +15, không model, model lỗi (các detector khác vẫn chạy).

## Chưa kiểm chứng (nói thật)
- **Notebook chưa chạy được ở đây** (máy cloud bị chặn Hugging Face). Tên cột của PhreshPhish được dò tự động; nếu ô 1 báo lỗi
  thì sửa `HTML_COL/URL_COL/LABEL_COL` theo bản in ra.
- PhreshPhish phần lớn là trang tiếng Anh. Trước khi có đủ dữ liệu VN, model dựa vào khả năng hiểu đa ngôn ngữ của e5. Kết quả
  trên trang VN phải đo bằng dòng `int8 test VN` trong notebook trước khi bật trong app.
- Độ trễ ước tính 50–150 ms/trang trên CPU (notebook in số thật ở mục 7).
- Theo bảng benchmark của PhreshPhish, model embedding (GTE) đạt AP 0,876 ở tỉ lệ lừa đảo 1%, trong khi model tuyến tính chỉ đạt 0,684.
  Đó là số của bài báo, không phải số của Chotto.

## Chuẩn bị v3 (09/12/2026): đo đúng trước, train sau

### Thay đổi khi chạy
| Phần | Nội dung |
|---|---|
| Chế độ | `sandbox_semantic_mode`: `off` / `shadow` (mặc định) / `on`. Shadow chạy model, ghi vào `$CHOTTO_DATA_DIR/semantic_shadow.sqlite3` (hash URL, tên miền đích, p, kit, mã luật cứng), KHÔNG cộng điểm |
| Gating | Trang có ô nhập đòi thông tin (không tính ô tìm kiếm) hoặc có tín hiệu luật cứng về cấu trúc: +15 / +30 theo ngưỡng thường. Không có: chỉ +15 khi p ≥ `thr.strict` (mặc định 0,98). `SB_LURE_VI` không tính là cấu trúc vì bài báo cảnh báo cũng có |
| kNN theo kit | `kits.json` cạnh model: trang mới gần một kit đã xác minh (cosine ≥ ngưỡng) → `SB_KIT_MATCH`. Model và kit không cộng dồn (lấy mức cao hơn) |
| Đầu vào v2 | `TEXT_VERSION = 2`: `[TITLE] [H] [FORM] [BTN] [BODY]`, bỏ nav/footer/aside/cookie banner/menu, bỏ ô tìm kiếm. Model v1/v2 cũ tự bị từ chối vì lệch phiên bản |
| Đặc trưng cấu trúc | `semantic/struct.py`: 15 đặc trưng (ô nhập, ô mật khẩu, hỏi thông tin bí mật, tự xưng thương hiệu, các mã luật cứng). Head có thể có `ws` (trọng số) + `struct_version`. Cùng code cho train và chạy |

### Bộ đánh giá (`tools/semantic_eval.py`)
```
collect_pages.py ... → pages.sqlite3 → semantic_eval.py build → challenge.jsonl.gz (có cột split)
semantic_eval.py audit            kiểm đường tắt (ngôn ngữ, trang chủ, độ dài, số link, có form)
semantic_eval.py score --model-dir D → scores.jsonl
semantic_eval.py report           TPR tại FPR 0,5% trên trang Việt sạch, RIÊNG từng nhóm, thô và có gating
semantic_eval.py build-kits --model-dir D → kits.json
```
- Khử trùng gần đúng: SimHash 64 bit trên shingle 3 từ, gom các trang lệch ≤ 9 bit, cộng gộp theo tên miền.
- Chia theo cụm + thời gian: mỗi nhóm, cụm mới nhất vào test; val/test chỉ giữ một đại diện mỗi cụm.
- Ngưỡng đặt trên tập val tiếng Việt, đo trên test. Dữ liệu tổng hợp (`source` bắt đầu bằng `synth`) bị loại khỏi build.

### Kết quả audit đầu tiên trên 2.989 trang đã thu (đo thật)
| Thuộc tính | Lừa đảo | Sạch | Kết luận |
|---|---|---|---|
| Tiếng Việt | 12,9% | 97,3% | Đường tắt: đây chính là lý do v2 không bắt được lừa đảo tiếng Việt |
| Số link (log) | 3,12 | 4,77 | Đường tắt (SMD −1,10): trang sạch toàn trang chủ nhiều link |
| Hard negative | | 0% | Thiếu hoàn toàn |
Các nhóm lừa đảo theo kịch bản (bank, game, social…) đều dưới 50 mẫu: chưa đủ để đánh giá.

### Kết quả v3 (09/12/2026, đo thật, model int8, challenge set v1 tập test)
Dữ liệu: PhreshPhish 100k/lớp + challenge set 5.379 trang (407 trang còn sống từ 7.500 tên miền ChốngLừaĐảo, 401 bài cảnh báo lừa đảo, 1.478 trang con, 2.437 trang chủ). Ngưỡng: thr_low 0,922 · thr_high 0,987.

| Nhóm (test) | n | Chỉ số | Thô | Có gating |
|---|---|---|---|---|
| Bài báo cảnh báo lừa đảo | 100 | FPR | 0,0% | 0,0% |
| Trang chủ Việt | 609 | FPR | 0,7% | 0,5% |
| Trang con Việt | 371 | FPR | 0,3% | 0,3% |
| Lừa đảo: đầu tư | 22 | TPR | 27,3% | 9,1% |
| Lừa đảo: khác | 88 | TPR | 18,2% | 6,8% |
| Lừa đảo: bank / game / ecom / loan / social / gov | 1–6 mỗi nhóm | TPR | 0–17% | 0% |

- FPR có gating trên trang Việt sạch: **0,42%** (đạt NFR-4 ≤ 0,5%). Bài báo cảnh báo: không báo nhầm bài nào.
- **Bắt lừa đảo tiếng Việt vẫn rất yếu**, và các nhóm kịch bản quá nhỏ để kết luận. Nhãn từ danh sách ChốngLừaĐảo có nhiễu (nhiều trang cờ bạc, đầu tư, không phải form lừa đảo).
- Thư viện kit: 63 kit nhưng ngưỡng cosine tự đặt ra 1,01 (có trang sạch trùng gần như y hệt một "kit"), tức là lớp kNN tự tắt. Cần duyệt nhãn các cụm trước khi dùng.
- PhreshPhish test: AUC 0,954, AP 0,937. Độ trễ int8 CPU 156 ms/trang.
- **Quyết định: chưa bật `on`.** Có thể chạy `shadow` để thu ca bất đồng khi đã cài onnxruntime.

### Giảm kích thước: cắt từ vựng (10/12/2026, đo thật)
Notebook `chotto/ml/chotto_page_prune_vocab.ipynb` (chạy trên output của notebook train): giữ các token xuất hiện ≥ 2 lần
trong dữ liệu train (PhreshPhish + challenge set) + token đặc biệt + mọi token một ký tự, cắt bảng nhúng, viết lại
`tokenizer.json`, xuất lại ONNX int8. Head, ngưỡng, kits.json giữ nguyên.

| | Trước | Sau |
|---|---|---|
| Từ vựng | 250.002 | 102.355 (phủ 99,97% lượt token trong dữ liệu) |
| `encoder.onnx` | 118,1 MB | **61,4 MB** |
| `tokenizer.json` | 17,1 MB | 3,8 MB |
| Zip | 83 MB | 42 MB |

Độ lệch trên 3.258 trang (1.758 trang Việt val/test + 1.500 PhreshPhish): cosine nhúng trung bình 0,99988, phân vị 1% 0,9964,
thấp nhất 0,970; |Δp| phân vị 99% 0,026 (lớn nhất 0,35, một trang); 2 trang đổi phía ngưỡng thấp, 1 trang đổi phía ngưỡng cao.
Độ trễ không đổi (~237 ms/trang trên CPU Kaggle): thời gian nằm ở 12 lớp transformer, không ở bảng nhúng.
Từ vựng còn lớn vì PhreshPhish có nhiều ngôn ngữ; muốn nhỏ hơn nữa thì chỉ giữ token của dữ liệu Việt + Anh.
