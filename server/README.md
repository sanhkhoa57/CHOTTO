# Máy chủ bản quyền CHOTTO (Supabase)

Đăng nhập Google (Supabase Auth) + bảng `licenses`/`orders` (Postgres) + một Edge Function `api`.
Máy chủ ký token Ed25519 bằng khóa bí mật; CHOTTO và Launcher chỉ giữ khóa công khai và kiểm token offline
(định dạng giống hệt `Launcher/license_crypto.py`, khóa bằng `tests/data/license_vectors.json`).

```
supabase/migrations/…_licenses.sql   bảng, RLS, hàm SQL (mọi thao tác ghi đi qua đây)
supabase/functions/api/index.ts      điểm vào Deno
supabase/functions/_shared/          logic (chạy được cả trên Deno lẫn Node để test)
tests/                               node --test (không cần cài gói nào)
```

## Endpoint

Gốc: `https://<project-ref>.supabase.co/functions/v1/api`. Route người dùng cần `Authorization: Bearer <access_token Supabase>`.

| Route | Thân | Kết quả |
|---|---|---|
| `GET /health` | | `{ok:true}` |
| `GET /me` | | `user, tier` (gói hiệu lực), `plan_tier, expires_at, active, device, device_changes_left, server_time` |
| `POST /sync-token` | `{machine_id, device_name?}` | như `/me` + `token, token_iat, token_exp`; `409 device_conflict` (kèm `device`) nếu máy khác đang giữ |
| `POST /remove-device` | `{machine_id?}` | `status: removed\|none`; `409 device_mismatch`; `429 device_change_limit` (kèm `retry_at`) |
| `POST /set-plan` | `{tier: free\|pro}` | như `/me`; `403 plan_switch_disabled` khi không bật `FREE_PLAN_SWITCH` |
| `POST /checkout` | `{tier: pro\|ultra, provider: payos\|lemonsqueezy}` | `{checkout_url, order_id}`; `409 downgrade_while_active`; `503 provider_unavailable`; `502 provider_error` |
| `POST /webhook/payos` | (payOS gửi) | kiểm chữ ký `data` + số tiền |
| `POST /webhook/lemonsqueezy` | (Lemon Squeezy gửi) | kiểm `X-Signature` + variant |

Quy tắc:
- 1 tài khoản = 1 máy. Gắn máy bằng MỘT câu `UPDATE … WHERE machine_id IS NULL OR machine_id = $mid` nên hai máy cùng kích hoạt chỉ một máy thắng.
- Token hết hạn `min(bây giờ + TOKEN_TTL_DAYS, ngày hết gói)`; gói hết hạn = token `free`.
- **Token không thu hồi được** (kiểm offline): gỡ máy cũ thì máy đó vẫn dùng gói tới khi token hết hạn. Vì vậy TTL mặc định 7 ngày và giới hạn 2 lần gỡ máy / 30 ngày. Launcher phải tự gọi `/sync-token` định kỳ để gia hạn.
- Mua lại cùng gói đang chạy: cộng `PLAN_DAYS` vào ngày hết hạn. Nâng gói hoặc gói đã hết: gói mới tính từ bây giờ (ngày còn lại của gói thấp bị bỏ).
  Mua gói thấp hơn khi gói cao còn hạn: `/checkout` từ chối; nếu một đơn gói thấp tạo từ trước vẫn được trả tiền thì đơn chuyển **`held`**
  (đã thu tiền, KHÔNG cộng gì) và log ghi lại: xem bảng `orders` where `status = 'held'` để hoàn tiền/quy đổi bằng tay.
- Mỗi giao dịch (mã orderCode của payOS / order id của Lemon Squeezy) chỉ được áp dụng một lần (`unique (provider, provider_order_id)` + khóa dòng đơn).
  Một link Lemon Squeezy trả tiền lần hai (giao dịch mới) được ghi thành đơn riêng và cũng được cộng ngày. Link Lemon Squeezy hết hạn sau 24 giờ và chỉ cho chọn đúng variant đã đặt.
  Sai số tiền / sai variant: đơn chuyển `failed`, không nâng gói.
- CHƯA xử lý hoàn tiền (`order_refunded`) và tranh chấp: hạ gói tay trong bảng `licenses`.

## Triển khai (bạn làm, cần tài khoản)

1. Tạo project Supabase. Cài Supabase CLI, rồi trong thư mục `server/`: `supabase link --project-ref <ref>` và `supabase db push` (chạy migration).
2. **Google:** Google Cloud Console > APIs & Services > Credentials > OAuth client ID, loại *Web application*,
   Authorized redirect URI = `https://<ref>.supabase.co/auth/v1/callback`. Dán Client ID/Secret vào Supabase > Authentication > Providers > Google.
3. Supabase > Authentication > URL Configuration > Redirect URLs: thêm `http://127.0.0.1:*/callback` (Launcher nhận mã ở cổng loopback, Chặng 2).
   Nếu Supabase không nhận cổng đại diện `*` thì thêm vài cổng cố định (vd. `http://127.0.0.1:53682/callback` … `53685`) và Launcher sẽ thử lần lượt.
4. Khóa ký: `python tools/gen_license_key.py` (ghi khóa bí mật ra `~/.chotto-license/server.env`, KHÔNG in ra màn hình, từ chối ghi trong repo),
   rồi `supabase secrets set --env-file %USERPROFILE%\.chotto-license\server.env`. Giữ file đó ở nơi an toàn: mất là phải phát hành lại toàn bộ token với cặp khóa mới.
   Khóa công khai in ra màn hình sẽ được nhúng vào CHOTTO ở Chặng 3.
5. Đặt các biến còn lại (`supabase secrets set TÊN=giá_trị …`), xem bảng dưới.
6. `supabase functions deploy api --no-verify-jwt`.
7. **payOS:** my.payos.vn > kênh thanh toán > Webhook URL = `https://<ref>.supabase.co/functions/v1/api/webhook/payos` (payOS gửi thử một đơn không có thật, máy chủ trả 200).
8. **Lemon Squeezy:** Settings > Webhooks > URL `…/api/webhook/lemonsqueezy`, chọn sự kiện `order_created`, đặt Signing secret. Tạo 2 variant (Pro, Ultra) và ghi ID vào `LS_VARIANT_*`.

## Biến môi trường

| Biến | Bắt buộc | Mặc định | Ghi chú |
|---|---|---|---|
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | có | (Supabase tự đặt) | |
| `CHOTTO_ED25519_PRIVATE_KEY` | có | | seed 32 byte base64url; thiếu/hỏng thì `/sync-token` trả 503 |
| `TOKEN_TTL_DAYS` | | 7 | 1..30 |
| `FREE_PLAN_SWITCH` | | tắt | `1` = người dùng tự đổi Free/Pro không trả tiền; tắt đi thì Pro miễn phí hết (token đã phát còn tới hạn) |
| `PLAN_DAYS` | | 30 | số ngày mỗi lần mua |
| `DEVICE_CHANGES_PER_WINDOW` | | 2 | 0 = không giới hạn |
| `DEVICE_WINDOW_DAYS` | | 30 | |
| `PRICE_PRO_VND`, `PRICE_ULTRA_VND` | cho payOS | | số nguyên VND |
| `PAYOS_CLIENT_ID`, `PAYOS_API_KEY`, `PAYOS_CHECKSUM_KEY` | cho payOS | | thiếu một cái = tắt payOS |
| `LEMONSQUEEZY_API_KEY`, `LEMONSQUEEZY_STORE_ID`, `LEMONSQUEEZY_SIGNING_SECRET` | cho LS | | thiếu một cái = tắt LS |
| `LS_VARIANT_PRO`, `LS_VARIANT_ULTRA` | cho LS | | ID variant |
| `LEMONSQUEEZY_ALLOW_TEST_MODE` | | | `1` = nhận đơn test mode (chỉ khi thử) |
| `CHECKOUT_RETURN_URL`, `CHECKOUT_CANCEL_URL` | | `https://chotto.id.vn/?payment=…` | phải là https |

## Kiểm thử

```
cd server
node --test tests/*.test.ts      # Node >= 23.6, không cần npm install
```
Phía Python: `tests/test_license_vectors.py` (cùng file vector). Các bài test dùng repository giả (`tests/fake_repo.ts`) mô phỏng đúng luật của hàm SQL;
bản thân SQL chỉ chạy thật sau khi `supabase db push` (Supabase local cần Docker). Sửa luật ở một nơi thì sửa cả hai.
