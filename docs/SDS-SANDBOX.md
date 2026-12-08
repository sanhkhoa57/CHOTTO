# Đặc tả thiết kế phần mềm (SDS)
## CHOTTO · Tầng 4 Sandbox: đọc trang trước khi cho mở

| Mục | Nội dung |
|---|---|
| Phiên bản | 1.0 · 08/12/2026 |
| Nhánh | `feat/sandbox-layer4` |
| Package | `chotto/sandbox/` |
| Ngôn ngữ | Python, chạy trên 3.14 và 3.15, chỉ dùng thư viện chuẩn |
| Tài liệu liên quan | `LLD.md` (thiết kế chi tiết ban đầu), `INTEGRATION.md`, `ml/KET_QUA_LAYER2.md`, `docs/GUARDIAN-MODE.md` |

---

## 1. Giới thiệu

### 1.1 Mục đích
Tài liệu mô tả thiết kế của Tầng 4 Sandbox trong CHOTTO, để người phát triển, người chấm đồ án và người bảo trì sau này hiểu hệ thống làm gì, vì sao thiết kế như vậy, và kiểm chứng bằng cách nào.

### 1.2 Phạm vi
Tầng 4 tải trang web mà người dùng vừa bấm trong một môi trường cô lập: không chạy JavaScript, không gửi cookie, không ghi file xuống đĩa. Sau đó nó phân tích nội dung tĩnh để tìm dấu hiệu lừa đảo, rồi **cộng thêm** điểm rủi ro vào kết quả của các tầng trước khi người dùng được mở link.

Giai đoạn 1 áp dụng cho bản Desktop (Python). Tiện ích trình duyệt và renderer có chạy JS là hướng phát triển (mục 13).

### 1.3 Thuật ngữ
| Thuật ngữ | Nghĩa |
|---|---|
| Tầng 1 | Blacklist |
| Bước 2 / AI | Model LightGBM + char-CNN chấm chuỗi URL (Layer 2 v6) |
| Tầng 2 | Heuristics tiếng Việt |
| Tầng 3 | Tuổi tên miền (RDAP/WHOIS) |
| Tầng 4 | Sandbox (tài liệu này) |
| Mức | `SAFE` < 30 ≤ `WARN` < 60 ≤ `HIGH`; `BLOCKED` = có trong blacklist |
| Tên miền đăng ký | eTLD+1. Với nền tảng host (`abc.web.app`), mỗi tenant được tính là một tên miền riêng |
| Nền tảng host | Dịch vụ cho người khác dựng trang trên tên miền uy tín (sites.google.com, *.web.app, *.github.io…) |
| Fail-open | Lỗi thì giữ nguyên kết quả cũ, không chặn thêm |
| SSRF | Server-Side Request Forgery: lợi dụng chương trình gửi request vào mạng nội bộ |

### 1.4 Bối cảnh: chỗ hở cần bù
Theo kết quả Layer 2, các tầng hiện có chỉ đọc **chuỗi URL** nên còn hở ba nhóm:
1. Lừa đảo host trên nền tảng uy tín: model một mình chỉ bắt được khoảng 15–30%.
2. Link rút gọn hoặc mã định danh (bit.ly, zalo.me/g/…): AI không chấm được.
3. Tên miền mới, tên ngẫu nhiên: chuỗi URL không có tín hiệu.

Cả ba nhóm đều lộ dấu hiệu khi đọc nội dung trang: form mật khẩu, giả logo ngân hàng, form gửi về Telegram, chuyển hướng sang tên miền lạ.

---

## 2. Yêu cầu

### 2.1 Yêu cầu chức năng
| ID | Yêu cầu |
|---|---|
| FR-1 | Chỉ chạy khi người dùng bấm link, và chỉ khi chính sách kích hoạt cho phép (mục 6.2) |
| FR-2 | Theo chuỗi chuyển hướng HTTP 3xx, `<meta refresh>` và JS redirect đơn giản, tối đa 5 bước |
| FR-3 | Khi trang đích khác tên miền đăng ký, chấm lại tên miền đích bằng các tầng cũ (`inspect_fast`) |
| FR-4 | Phân tích HTML ra 15 loại tín hiệu (phụ lục A), mỗi tín hiệu có mã, điểm và lý do tiếng Việt |
| FR-5 | Chỉ cộng điểm, không bao giờ trừ, tối đa +60. Không bao giờ hạ mức |
| FR-6 | Cache kết quả theo URL: 30 phút nếu tải được, 2 phút nếu lỗi |
| FR-7 | Có CLI để debug: `python -m chotto.sandbox inspect <url> [--base-score N] [--json]` |
| FR-8 | Mọi mã `SB_*` đều có bản dịch tiếng Anh trong giao diện |

### 2.2 Yêu cầu phi chức năng
| ID | Yêu cầu | Mục tiêu |
|---|---|---|
| NFR-1 | Độ trễ | Hạn tổng cứng 6 s; p50 ≤ 2 s |
| NFR-2 | An toàn | Không SSRF, không DNS rebinding, không thực thi nội dung, không ghi body xuống đĩa |
| NFR-3 | Không phá luồng cũ | Lỗi bất kỳ thì trả nguyên `Result` cũ |
| NFR-4 | Báo nhầm mới | ≤ 0,5% trên bộ web sạch (đo ở giai đoạn đánh giá) |
| NFR-5 | Phụ thuộc | Chỉ thư viện chuẩn |
| NFR-6 | Chất lượng mã | `mypy --strict` sạch, ruff sạch, có unit test cho mọi thành phần |
| NFR-7 | Riêng tư | Cache chỉ lưu hash của URL; không lưu HTML |

### 2.3 Ràng buộc và giả định
- **Không sửa** `chotto/engine.py` và `chotto/data/rules.json`, để số đo zero-day vẫn khách quan.
- Python 3.15 là mục tiêu. Tuy nhiên `onnxruntime` 1.32.0 (Tầng AI) chưa có bản cho 3.15, nên code **không dùng cú pháp chỉ có ở 3.15** (`frozendict`, `lazy import`) để chạy được trên 3.14 cùng Tầng AI (phương án A, đã duyệt).
- Sandbox tải trang **từ máy người dùng**. Kẻ gian sẽ thấy IP như khi người dùng tự mở link, nhưng không nhận được cookie và JS không chạy.

---

## 3. Tổng quan kiến trúc

### 3.1 Vị trí trong pipeline
```
Bấm link ─► Tầng 1 ─► AI ─► Tầng 2 ─► (Tầng 3 nền) ─► Tầng 4 Sandbox ─► UI: mở / đếm ngược / chặn / Guardian
                     inspect_fast                 merge_after_tier3   apply_sandbox
```

### 3.2 Sơ đồ khối
```
chotto/service/handler.py  LinkHandler.sandbox = apply_sandbox
                │  (engine, result)
                ▼
┌─────────────────────── chotto/sandbox ───────────────────────┐
│ integration.apply_sandbox ──► SandboxInspector.inspect        │
│                                  │                            │
│   policy.skip_reason ◄───────────┤  bỏ qua? → trả nguyên     │
│   cache.VerdictCache ◄───────────┤  trúng cache? → rebase    │
│   fetcher.SafeFetcher ◄──────────┤  tải trang                │
│        └─ netguard (DNS + IP)    │                            │
│   extractor.parse ◄──────────────┤  HTML → PageModel         │
│   detectors.DETECTORS ◄──────────┤  PageModel → Signal[]     │
│   engine.inspect_fast(final) ◄───┤  chấm lại tên miền đích   │
│   scorer.combine ◄───────────────┘  gộp điểm, áp trần        │
│ integration.merge_verdict ──► dataclasses.replace(result,…)  │
└───────────────────────────────────────────────────────────────┘
```

### 3.3 Quyết định kiến trúc chính
| # | Quyết định | Lý do | Phương án bị loại |
|---|---|---|---|
| AD-1 | Sandbox là **lớp bọc ngoài Engine** (decorator), không phải tier trong Engine | Không sửa engine/rules, giữ số đo zero-day khách quan; bật/tắt bằng cấu hình | Thêm tier4 vào `Engine.inspect` |
| AD-2 | Đọc **HTML tĩnh**, không chạy JS | Không cần trình duyệt headless (nặng, bề mặt tấn công lớn); đủ bắt form, thương hiệu, exfil | Playwright/Chromium ngay từ đầu |
| AD-3 | **Chỉ cộng điểm** | Nội dung trang do kẻ gian kiểm soát; cho phép trừ là cho phép lách | Cho trang "trông sạch" được trừ điểm |
| AD-4 | **Fail-open** khi không tải được | Mạng chậm là chuyện thường; fail-closed sẽ báo nhầm hàng loạt | Giữ mức cảnh báo khi lỗi |
| AD-5 | Tự phân giải DNS rồi **kết nối thẳng tới IP đã kiểm** | Chống SSRF và DNS rebinding | Dùng `urllib` và kiểm IP trước |
| AD-6 | Detector là **hàm thuần** | Test bằng fixture HTML, không cần mạng | Detector tự tải tài nguyên |
| AD-7 | Bảng điểm nằm trong `data/signals.json` | Chỉnh điểm không phải sửa code; tách khỏi `rules.json` | Hard-code trong detector |

---

## 4. Phân rã thành phần

| Module | Trách nhiệm | Phụ thuộc |
|---|---|---|
| `integration.py` | Hợp đồng với handler: `apply_sandbox`, `merge_verdict`, `build_inspector` | inspector, cache, fetcher, `chotto.tier2`, `chotto.engine` (chỉ khi type-check) |
| `inspector.py` | Điều phối: policy → cache → fetch → parse → detect → rescore → score; chạy nền, gộp yêu cầu trùng | tất cả bên dưới |
| `policy.py` | Quyết định có chạy hay không | `_urlfeat` |
| `netguard.py` | Phân giải DNS, lọc IP | `ipaddress`, `socket` |
| `fetcher.py` | Tải trang có giới hạn, theo chuyển hướng | netguard, `http.client`, `ssl`, `zlib` |
| `extractor.py` | Một lượt `html.parser` → `PageModel` | text, models |
| `detectors/` | 14 hàm phát hiện (+ `SB_UNREACHABLE` do inspector sinh) | models, table, `_urlfeat` |
| `scorer.py` | Gộp điểm, áp trần, tính mức | — |
| `cache.py` | Cache SQLite theo hash URL | `sqlite3` |
| `table.py` | Nạp `signals.json`, `brand_domains.json` | — |
| `models.py` | Dataclass bất biến dùng chung | — |
| `text.py` | Fold tiếng Việt (bỏ dấu, đ → d), tách token | `unicodedata` |
| `_urlfeat.py` | Dùng lại `url_features.py` của Tầng AI (tên miền đăng ký, danh sách thương hiệu, nền tảng) | `url_features` |
| `__main__.py` | CLI debug | inspector |

---

## 5. Thiết kế dữ liệu

### 5.1 Mô hình trong bộ nhớ (`models.py`, tất cả `frozen`)
| Kiểu | Trường chính |
|---|---|
| `Hop` | `url`, `status`, `kind` (`start`/`http`/`meta`/`js`), `ip` đã kết nối |
| `FetchResult` | `requested_url`, `final_url`, `hops`, `status`, `content_type`, `headers` (chỉ đọc), `body` (≤ 2 MB), `text`, `truncated`, `tls_ok`, `error`, `error_detail`, `elapsed_ms` |
| `FetchError` | `timeout`, `dns_fail`, `blocked_ip`, `bad_url`, `bad_scheme`, `bad_port`, `too_many_redirects`, `tls_error`, `conn_error` |
| `InputModel` | `type`, `name`, `id`, `placeholder`, `autocomplete`, `label` (đều đã fold) |
| `FormModel` | `action` (URL tuyệt đối), `method`, `inputs` |
| `PageModel` | `title`, `text` (≤ 200 KB), `forms`, `orphan_inputs`, `resources`, `iframes`, `inline_scripts`, `meta_refresh`, `favicon`, `img_alts` |
| `Signal` | `code`, `points`, `reason` (tiếng Việt), `evidence`, `brand` |
| `SandboxVerdict` | `ran`, `skipped_reason`, `base_score`, `redirect_score`, `sandbox_points`, `final_score`, `level`, `signals`, `reasons`, `final_url`, `fetch_error`, `elapsed_ms`, `from_cache` |

### 5.2 Dạng signal trả cho Engine
```json
{"code": "SB_BRAND_MISMATCH", "points": 30,
 "reason": "Trang tự xưng là Vietcombank nhưng không phải trang chính thức của Vietcombank",
 "brand": "Vietcombank"}
```

### 5.3 Dữ liệu tĩnh
- `data/signals.json`: điểm và lý do của từng mã, trần (`cap` = 60), cụm từ dụ dỗ, mẫu trường nhạy cảm, dịch vụ nhận form, đuôi file và content-type cài đặt, thương hiệu bỏ qua khi xét hotlink.
- `data/brand_domains.json`: thương hiệu → tên miền đăng ký chính chủ. Thương hiệu không có trong file thì `SB_BRAND_MISMATCH` không kích hoạt.

### 5.4 Lưu trữ
```sql
CREATE TABLE sandbox_cache(
  url_hash   TEXT PRIMARY KEY,   -- sha256(URL)
  expires_at REAL NOT NULL,
  verdict    TEXT NOT NULL        -- JSON của SandboxVerdict, không có HTML
);
```
Vị trí: `sandbox_cache_path` trong cfg, hoặc `$CHOTTO_DATA_DIR/sandbox_cache.sqlite3`, hoặc trong RAM.

---

## 6. Thiết kế chi tiết thành phần

### 6.1 `integration.apply_sandbox(engine, result) -> Result`
1. Lấy hoặc tạo `SandboxInspector` cho `engine` (`WeakKeyDictionary`, khóa thread).
2. `verdict = inspector.inspect(result.url, result.score, result.level)`.
3. `merge_verdict(result, verdict)`:
   - `score = max(result.score, verdict.final_score)`; `level = max(result.level, verdict.level)` theo thứ tự `SAFE < WARN < HIGH < BLOCKED`.
   - Signal mới = các signal có điểm > 0, cộng thêm `SB_REDIRECT_CROSS`.
   - Lý do tối đa 4. Nếu sandbox làm đổi mức thì lý do của sandbox đứng đầu.
   - Trả `dataclasses.replace(result, …)`, không sửa object cũ.
4. Exception bất kỳ thì ghi log và trả nguyên `result`.

### 6.2 `policy.skip_reason` (chính sách kích hoạt)
Xét theo thứ tự, gặp điều kiện nào trước thì dừng:

| # | Điều kiện | Kết quả |
|---|---|---|
| 1 | `sandbox_enabled` = False | bỏ qua (`disabled`) |
| 2 | Scheme khác http/https | bỏ qua |
| 3 | Host hoặc tên miền đăng ký tin cậy (`tier2.is_trusted`) **và không phải nền tảng host** | bỏ qua (`trusted`) |
| 4 | Mức `BLOCKED` hoặc điểm ≥ ngưỡng `high` | bỏ qua (`already_blocked`) |
| 5 | Nền tảng host hoặc link rút gọn | **chạy** |
| 6 | Điểm ≥ `sandbox_min_score` (10) | **chạy** |
| 7 | Còn lại | bỏ qua (`below_grey`) |

### 6.3 `netguard`
- `is_public(ip)`: dùng `ipaddress.is_global` và loại multicast. Xử lý riêng IPv4-mapped, 6to4 và NAT64 (`64:ff9b::/96`) bằng cách xét IPv4 nhúng bên trong.
- `resolve_public(host, port)`: IP literal thì không phân giải. Còn lại gọi `getaddrinfo` **một lần** và trả IP công khai đầu tiên. Không có IP công khai nào thì ném `BlockedAddress`.

### 6.4 `fetcher.SafeFetcher`
| Bước | Chi tiết |
|---|---|
| Kiểm URL | Scheme http/https; cổng thuộc `allow_ports` (80/443); không có userinfo; IDN chuyển sang punycode |
| Kết nối | `_PinnedHTTP` / `_PinnedHTTPS`: `socket.create_connection((ip_đã_kiểm, port))`; HTTPS dùng `wrap_socket(server_hostname=host)` và vẫn kiểm chứng chỉ |
| Request | GET; UA Chrome Android; `Accept-Language: vi-VN`; `Accept-Encoding: gzip, deflate`; không Cookie, Referer hay Authorization |
| Đọc body | Chỉ với `text/html`, `xhtml`, `text/plain` hoặc trống (sniff 512 byte). Gặp file hoặc `attachment` thì không đọc. Giải nén theo khối, tối đa 2 MB sau giải nén |
| Thời gian | Hạn tổng cho cả chuỗi; mỗi lần `recv` có timeout bằng phần còn lại (chống slowloris) |
| Charset | Header → `<meta charset>` → utf-8 → cp1258 → latin-1; chuẩn hoá NFC |
| Chuyển hướng | 3xx `Location`; `<meta refresh>` với độ trễ ≤ 15 s; JS redirect bằng chuỗi literal, chỉ trên trang ≤ 8 KB. Kiểm lại netguard ở **mỗi** bước |
| TLS | Lỗi chứng chỉ → `TLS_ERROR`. **Riêng mã verify 20/21** (thiếu chứng chỉ trung gian, hay gặp trên Windows) → `CONN_ERROR "tls_unverifiable"` và fail-open (sửa sau khi chạy thật trên PC) |

### 6.5 `extractor.parse`
- Một lượt `HTMLParser`, không dựng DOM. Bỏ chữ trong `script/style/noscript/template/svg`.
- Nhãn của ô nhập lấy từ `<label for>`, `aria-label`, label bao ngoài, và đoạn chữ ngay trước ô (chỉ dùng cho một ô).
- Giới hạn: 50 form, 200 ô nhập, 2.000 tài nguyên, 20 iframe, 512 KB script inline.

### 6.6 Detectors
`DetectContext` chứa URL gốc/đích, `FetchResult`, `PageModel`, tên miền đăng ký gốc/đích, cờ `is_platform`, cờ **`final_trusted`** (trang đích là tên miền tin cậy) và bảng điểm. Nó tính sẵn một lần các giá trị dùng chung: ô mật khẩu, loại thông tin nhạy cảm, thương hiệu trang tự xưng.

Nguyên tắc chống báo nhầm:
- Ô mật khẩu **một mình** không bị tính. Chỉ tính khi đi kèm giả thương hiệu, nền tảng host, hoặc đã chuyển hướng sang tên miền khác.
- Khi trang đích tin cậy (`final_trusted`) thì bỏ qua `password_form`, `sensitive_field`, `form_exfil` và `obfuscated_js`. Lý do: github.com/login và accounts.google.com từng bị cộng điểm nhầm khi chạy thật.
- Nhắc tên thương hiệu mà không hỏi thông tin bí mật (bài báo, review) thì không tính `SB_BRAND_MISMATCH`.
- Form gửi sang tên miền khác chỉ bị tính khi form đó hỏi thông tin bí mật, hoặc gửi tới dịch vụ nhận form / Telegram.
- Khớp trường nhạy cảm theo ranh giới từ (`pin` không khớp `shipping`).

### 6.7 Inspector
- Chạy detector trong `try`; detector lỗi thì bỏ qua detector đó, các detector khác vẫn chạy.
- Tải lỗi (trừ TLS) mà không có tín hiệu nào thì thêm `SB_UNREACHABLE` (0 điểm).
- Đích chuyển hướng **không phải http(s)** (ví dụ `zalo://`) thì coi như không chuyển trang: không có `REDIRECT_CROSS`, không chấm lại.
- Kết quả cache được tính lại (rebase) theo điểm gốc của lần gọi mới.
- `submit()` chạy trong `ThreadPoolExecutor(2)`. Hai lần bấm cùng link khi đang tải chỉ tải một lần.

### 6.8 Scorer
```
anchor     = max(base_score, redirect_score or 0)
sb_points  = min(cap = 60, tổng điểm dương, mỗi mã tính một lần)
final      = max(base_score, min(100, anchor + sb_points))
level      = max(base_level, level_for(final, engine.rules["thresholds"]))   # không bao giờ tự đặt BLOCKED
```

---

## 7. Giao diện

### 7.1 Với handler
`LinkHandler.sandbox: Callable[[Engine, Result], Result] | None`, gán `apply_sandbox`. Phải gọi trong thread nền, cùng chỗ với Tầng 3. Handler cũng tự bảo đảm chỉ nâng mức và tự bắt ngoại lệ (phòng hai lớp).

### 7.2 Cấu hình (`engine.cfg`)
| Khoá | Mặc định |
|---|---|
| `sandbox_enabled` | `True` |
| `sandbox_min_score` | `10` |
| `sandbox_deadline_s` | `6.0` |
| `sandbox_user_agent` | Chrome Android |
| `sandbox_cache_path` | `$CHOTTO_DATA_DIR/sandbox_cache.sqlite3` |

### 7.3 Giao diện người dùng
- Lý do tiếng Việt lấy từ `signals.json`; bản tiếng Anh nằm trong `_REASONS_EN` của `chotto/viewmodel.py` (15 mã, regex bắt tham số từ câu tiếng Việt; `{brand}` lấy từ `signal["brand"]`).
- Khi sandbox đẩy mức lên `HIGH` và Guardian mode đang bật thì đi theo luồng xin mã người giám hộ.

### 7.4 CLI
```
python -m chotto.sandbox inspect <url> [--base-score N] [--json]
```
Đầu ra được ép UTF-8 (`sys.stdout.reconfigure`) để không sập trên console Windows cp1252.

---

## 8. Thiết kế bảo mật

### 8.1 Mô hình đe dọa của chính sandbox
| Tấn công | Biện pháp | Rủi ro còn lại |
|---|---|---|
| SSRF tới 127.0.0.1, mạng LAN, 169.254.169.254 | Lọc IP ở mọi bước chuyển hướng; chỉ cổng 80/443 | Không |
| DNS rebinding | Phân giải một lần, kết nối thẳng IP đã kiểm | Không |
| Bom nén | Giải nén theo khối, trần 2 MB | Không |
| Slowloris | Hạn tổng 6 s cho cả chuỗi | Không |
| ReDoS | Regex có giới hạn độ dài, không lồng lượng từ; cắt input trước | Thấp |
| Lỗ hổng trình phân tích | Chỉ `html.parser` thuần Python, không thực thi | Thấp |
| Nội dung trang cố hạ điểm | Chỉ cộng, không trừ | Không |
| Cloaking (trả trang sạch cho bot) | UA di động, Accept-Language vi | **Có**: kit lọc theo IP hoặc JS fingerprint vẫn lách được |
| Trang dựng bằng JS | Tín hiệu iframe, JS làm rối | **Có**, chờ giai đoạn 3 |
| Lộ IP người dùng | Giống khi mở link; không cookie, không JS | **Có** |
| Link dùng một lần bị "tiêu" | Chỉ GET | **Có**, hiếm gặp |
| Chứng chỉ thiếu trung gian (lỗi 20/21) | Fail-open thay vì cộng điểm | Trang lừa đảo có chứng chỉ thiếu trung gian không bị +20 (các tầng khác vẫn chấm) |
| Lộ riêng tư qua cache | Chỉ lưu hash URL, không lưu HTML | Không |

### 8.2 Bất biến an toàn (có test)
1. `final_score ≥ base_score` và `level ≥ base_level`.
2. Tải lỗi thì kết quả bằng đúng kết quả của các tầng trước (trừ lỗi TLS thật).
3. `apply_sandbox` không bao giờ ném ngoại lệ.
4. Không request nào tới IP không công khai, trừ khi test mở bằng `allow_ips`.

---

## 9. Hiệu năng
- Hạn tổng 6 s. Fetch là I/O, nên dùng thread là đủ.
- Parse HTML 2 MB bằng `html.parser` mất dưới 1 s. Detector chạy trên dữ liệu đã cắt giới hạn.
- Cache 30 phút giúp bấm lại cùng link thì có kết quả tức thì.
- Cần đo p50/p95 trên khoảng 200 link thật (chưa làm, mục 13).

---

## 10. Xử lý lỗi
| Tình huống | Hành vi |
|---|---|
| Timeout, DNS lỗi, mất mạng, proxy bắt buộc | Fail-open, kèm lý do "Không đọc được trang" |
| IP nội bộ | Fail-open, ghi log |
| Lỗi chứng chỉ (trừ 20/21) | `SB_TLS_INVALID` +20 |
| Lỗi chứng chỉ 20/21 | Fail-open (`tls_unverifiable`) |
| Quá 5 lần chuyển hướng | `TOO_MANY_REDIRECTS`, fail-open |
| Detector lỗi | Bỏ detector đó |
| Inspector hoặc integration lỗi | Trả nguyên `Result` |

---

## 11. Kiểm thử và truy vết yêu cầu

### 11.1 Bộ test (`tests/sandbox/`, không gọi mạng thật)
| File | Nội dung |
|---|---|
| `test_netguard.py` | Bảng IP (v4, v6, mapped, 6to4, NAT64, CGNAT); chọn IP công khai; IP literal |
| `test_fetcher.py` | Server HTTP cục bộ: redirect 3xx, vòng lặp, meta refresh, JS redirect, SSRF qua redirect, rebinding, body 5 MB, bom gzip, slowloris, file apk, cp1258, không cookie/referer |
| `test_detectors.py` | Fixture: trang giả Vietcombank, form Telegram, trang đăng nhập thật của Vietcombank, bài báo, diễn đàn; tải file; TLS; timeout; JS làm rối; iframe; detector lỗi |
| `test_core.py` | Bất biến của scorer, các nhánh của policy, cache và TTL, rebase, `apply_sandbox` với `Result` thật và `rules.json` thật |
| `test_real_world.py` | 6 test hồi quy từ lần chạy thật trên PC (TLS 20/21 và TLS hết hạn, trang đích tin cậy, trang trên nền tảng host vẫn bị bắt, `zalo://`) |

Kết quả: 46 test sandbox qua trên Python 3.15.0 và 3.14.6 (cloud). Trên PC sau khi ghép: 52 test sandbox (46 + 6 `test_real_world.py`), toàn repo 342 test qua trên Python 3.14.0; `mypy --strict main.py chotto` không có lỗi trong `chotto/sandbox`, chỉ còn 1 lỗi có từ trước ở `chotto/ui_shield.py:44`.

### 11.2 Ma trận truy vết
| Yêu cầu | Thành phần | Test |
|---|---|---|
| FR-1 | policy | `PolicyTest.test_branches`, `test_apply_skip_trusted`, `test_apply_disabled` |
| FR-2 | fetcher | `test_redirect_chain_cross_domain`, `test_meta_refresh`, `test_js_redirect`, `test_redirect_loop` |
| FR-3 | inspector, integration | `test_redirect_rescored`, `test_redirect_uses_engine_rescore` |
| FR-4 | detectors | `DetectorTest.*` |
| FR-5 | scorer, integration | `test_never_lowers`, `test_cap_and_dedupe`, `test_apply_raises_level` |
| FR-6 | cache | `test_roundtrip_and_ttl`, `test_inspector_uses_cache_and_rebases` |
| FR-8 | viewmodel | test sẵn có kiểm đủ mã trong `_REASONS_EN` |
| NFR-2 | netguard, fetcher | `NetguardTest.*`, `test_ssrf_*`, `test_dns_rebinding_pins_first_ip`, `test_gzip_bomb_capped`, `test_slowloris_total_deadline` |
| NFR-3 | integration | `test_apply_fail_open`, `test_apply_never_raises`, `test_detector_crash_isolated` |
| NFR-4 | detectors | `test_official_bank_login_clean`, `test_news_article_no_brand_mismatch`, `test_forum_login_not_flagged`, `test_real_world` (trang tin cậy) |

### 11.3 Đánh giá chất lượng (chưa làm)
Lưu snapshot HTML của các link lừa đảo zero-day (thu bằng `tools/zero_day_gap.py`) và của top 10k web sạch, rồi chạy detector offline. Báo cáo theo cùng kiểu Layer 2: "phần bù" (link lừa đảo được nâng từ AN TOÀN lên CẢNH BÁO) và tỉ lệ báo nhầm mới.

---

## 12. Triển khai
- Code nằm trong `chotto/sandbox/`, test trong `tests/sandbox/`, tài liệu trong `docs/`.
- Không thêm phụ thuộc. Không cần chỉnh `DEFAULTS` (cấu hình đọc bằng `cfg.get`).
- Tắt khẩn cấp: `sandbox_enabled = False`.
- Lần đo zero-day hiện tại **không** bật sandbox.

---

## 13. Hạn chế và hướng phát triển
| Giai đoạn | Nội dung |
|---|---|
| Hạn chế hiện tại | Không chạy JS; cloaking; lộ IP người dùng; `brand_domains.json` là bản khởi tạo, cần rà lại; chưa đo độ trễ và báo nhầm trên dữ liệu thật |
| 2 | Tiện ích trình duyệt: service worker MV3 (`redirect: "manual"` không đọc được Location chéo nguồn), hoặc gọi sang Desktop qua native messaging |
| 3 | Renderer có JS (Chromium headless trong tiến trình riêng, profile tạm, chặn mạng nội bộ); hoặc fetch qua VPS để giấu IP người dùng |
| Khi onnxruntime hỗ trợ 3.15 | Chuyển cả dự án lên 3.15, đổi `MappingProxyType` sang `frozendict` và nạp `ssl`/`sqlite3` bằng `lazy import` |

---

## Phụ lục A. Bảng tín hiệu
| Mã | Điều kiện | Điểm |
|---|---|---|
| `SB_REDIRECT_CROSS` | Đích khác tên miền đăng ký (chấm lại đích) | 0 (dùng điểm của đích) |
| `SB_REDIRECT_CHAIN` | ≥ 3 bước qua ≥ 2 tên miền | +10 |
| `SB_PASSWORD_FORM` | Ô mật khẩu + (giả thương hiệu / nền tảng host / đã đổi tên miền) | +25 |
| `SB_SENSITIVE_FIELD` | Hỏi OTP, số thẻ, CVV, CCCD, PIN, cụm từ khôi phục ví | +30 |
| `SB_FORM_EXFIL` | Form hỏi thông tin bí mật gửi sang tên miền khác / http trần, hoặc gửi tới dịch vụ nhận form | +30 |
| `SB_TELEGRAM_EXFIL` | Script gọi `api.telegram.org/bot` hoặc webhook Discord | +40 |
| `SB_BRAND_MISMATCH` | Tự xưng thương hiệu X, không phải tên miền của X, và có hỏi thông tin bí mật | +30 |
| `SB_HOTLINK_BRAND` | ≥ 2 ảnh/CSS/icon lấy thẳng từ trang chính chủ của thương hiệu | +15 |
| `SB_LURE_VI` | 2–3 cụm từ dụ dỗ: +10; từ 4 cụm trở lên: +20 | +10/+20 |
| `SB_OBFUSCATED_JS` | `eval` + giải mã, hoặc khối mã hoá ≥ 2 KB | +15 |
| `SB_FULLPAGE_IFRAME` | Trang gần như không có chữ, chỉ có iframe sang tên miền khác | +15 |
| `SB_DOWNLOAD` | Trả về apk, exe, msi… | +40 |
| `SB_TLS_INVALID` | Chứng chỉ không hợp lệ (trừ lỗi 20/21) | +20 |
| `SB_HTTP_PLAIN_FORM` | Trang http hỏi thông tin bí mật | +15 |
| `SB_UNREACHABLE` | Không tải được | 0 |

Tổng điểm sandbox tối đa +60.
