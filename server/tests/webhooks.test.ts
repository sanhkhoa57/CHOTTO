import assert from "node:assert/strict";
import { createHmac } from "node:crypto";
import { test } from "node:test";
import { type LemonConfig, readLemonWebhook } from "../supabase/functions/_shared/lemonsqueezy.ts";
import { payosSignString, readPayosWebhook } from "../supabase/functions/_shared/payos.ts";

const KEY = "test-checksum-key";

// Independent implementation (node:crypto) of the documented payOS string.
function nodeSign(s: string, key = KEY): string {
  return createHmac("sha256", key).update(s).digest("hex");
}

const payosData = {
  orderCode: 123,
  amount: 3000,
  description: "VQRIO123",
  accountNumber: "12345678",
  reference: "TF230204212323",
  transactionDateTime: "2023-02-04 18:25:00",
  currency: "VND",
  paymentLinkId: "124c33293c43417ab7879e14c8d9eb18",
  code: "00",
  desc: "Thành công",
  counterAccountBankId: "",
  counterAccountBankName: "",
  counterAccountName: null,
  counterAccountNumber: null,
  virtualAccountName: "",
  virtualAccountNumber: "",
};

test("payOS sign string: sorted keys, null -> empty", () => {
  const s = payosSignString(payosData);
  assert.ok(s.startsWith("accountNumber=12345678&amount=3000&code=00&counterAccountBankId=&"));
  assert.ok(s.includes("&counterAccountName=&counterAccountNumber=&currency=VND&"));
  assert.ok(s.endsWith("&virtualAccountName=&virtualAccountNumber="));
  assert.equal(payosSignString({ b: undefined, a: "null", c: [{ z: 1, y: 2 }] }), 'a=&c=[{"y":2,"z":1}]');
});

test("payOS webhook: valid, tampered, unpaid", async () => {
  const signature = nodeSign(payosSignString(payosData));
  const ok = await readPayosWebhook({ code: "00", success: true, data: payosData, signature }, KEY);
  assert.deepEqual(ok, { kind: "paid", paid: { orderCode: "123", amount: 3000, currency: "VND" } });

  const tampered = await readPayosWebhook({ data: { ...payosData, amount: 3 }, signature }, KEY);
  assert.equal(tampered.kind, "invalid");
  assert.equal((await readPayosWebhook({ data: payosData, signature }, "other-key")).kind, "invalid");
  assert.equal((await readPayosWebhook({ data: payosData }, KEY)).kind, "invalid");
  assert.equal((await readPayosWebhook("x", KEY)).kind, "invalid");

  const failed = { ...payosData, code: "01" };
  const r = await readPayosWebhook({ data: failed, signature: nodeSign(payosSignString(failed)) }, KEY);
  assert.equal(r.kind, "ignored");
  // The unsigned outer fields cannot turn a failed payment into a paid one.
  const r2 = await readPayosWebhook(
    { code: "00", success: true, data: failed, signature: nodeSign(payosSignString(failed)) },
    KEY,
  );
  assert.equal(r2.kind, "ignored");
});

const lemonCfg: LemonConfig = {
  apiKey: "k",
  storeId: "1",
  signingSecret: "lemon-secret",
  variants: { pro: "111", ultra: "222" },
  allowTestMode: false,
  apiBase: "https://api.lemonsqueezy.com",
};
const ORDER = "11111111-2222-4333-8444-555555555555";

function lemonBody(over: { event?: string; test?: boolean; status?: string; variant?: number; order?: string } = {}) {
  return JSON.stringify({
    meta: {
      event_name: over.event ?? "order_created",
      test_mode: over.test ?? false,
      custom_data: { order_id: over.order ?? ORDER, user_id: "u" },
    },
    data: {
      type: "orders",
      id: "98765",
      attributes: {
        status: over.status ?? "paid",
        total: 999,
        currency: "USD",
        first_order_item: { variant_id: over.variant ?? 222 },
      },
    },
  });
}

test("Lemon Squeezy webhook: signature over the raw body", async () => {
  const raw = lemonBody();
  const sig = createHmac("sha256", "lemon-secret").update(raw).digest("hex");
  assert.deepEqual(await readLemonWebhook(raw, sig, lemonCfg), {
    kind: "paid",
    orderId: ORDER,
    lemonOrderId: "98765",
    tier: "ultra",
  });
  assert.equal((await readLemonWebhook(raw + " ", sig, lemonCfg)).kind, "invalid");
  assert.equal((await readLemonWebhook(raw, null, lemonCfg)).kind, "invalid");
  assert.equal((await readLemonWebhook(raw, "00", lemonCfg)).kind, "invalid");
});

test("Lemon Squeezy webhook: only paid order_created for a known variant", async () => {
  const cases: [Parameters<typeof lemonBody>[0], string][] = [
    [{ event: "subscription_created" }, "event"],
    [{ test: true }, "test_mode"],
    [{ status: "pending" }, "status"],
    [{ variant: 333 }, "variant"],
    [{ order: "not-a-uuid" }, "order_id"],
  ];
  for (const [over, why] of cases) {
    const raw = lemonBody(over);
    const sig = createHmac("sha256", "lemon-secret").update(raw).digest("hex");
    const r = await readLemonWebhook(raw, sig, lemonCfg);
    assert.deepEqual(r, { kind: "ignored", why }, why);
  }
  const raw = lemonBody({ test: true });
  const sig = createHmac("sha256", "lemon-secret").update(raw).digest("hex");
  assert.equal((await readLemonWebhook(raw, sig, { ...lemonCfg, allowTestMode: true })).kind, "paid");
});

test("payOS arrays follow the SDK sortObjDataByKey", async () => {
  assert.equal(payosSignString({ extra: [1, "ab", [2], { b: 1, a: 2 }] }), 'extra=[{},{"0":"a","1":"b"},{"0":2},{"a":2,"b":1}]');
  assert.throws(() => payosSignString({ extra: [null] }));
  const data = { code: "00", extra: [null] };
  assert.equal((await readPayosWebhook({ data, signature: "00" }, KEY)).kind, "invalid");
});

test("service key: new sb_secret keys first, legacy fallback", async () => {
  const { pickServiceKey } = await import("../supabase/functions/_shared/config.ts");
  assert.equal(pickServiceKey('{"default":"sb_secret_a","other":"sb_secret_b"}', "legacy"), "sb_secret_a");
  assert.equal(pickServiceKey('{"x":"sb_secret_b"}', "legacy"), "sb_secret_b");
  assert.equal(pickServiceKey("not json", " legacy "), "legacy");
  assert.equal(pickServiceKey(undefined, undefined), "");
});
