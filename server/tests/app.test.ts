import assert from "node:assert/strict";
import { createHmac } from "node:crypto";
import { readFileSync } from "node:fs";
import { beforeEach, test } from "node:test";
import { createHandler, routeOf } from "../supabase/functions/_shared/app.ts";
import { type Config, loadConfig } from "../supabase/functions/_shared/config.ts";
import { payosSignString } from "../supabase/functions/_shared/payos.ts";
import { b64uDecode } from "../supabase/functions/_shared/token.ts";
import { FakeRepo } from "./fake_repo.ts";

const vectors = JSON.parse(
  readFileSync(new URL("../../tests/data/license_vectors.json", import.meta.url), "utf8"),
);
const DAY = 86_400_000;
const MID_A = "a".repeat(32);
const MID_B = "b".repeat(32);
const USERS: Record<string, { id: string; email: string }> = {
  "jwt-alice": { id: "aaaaaaaa-0000-4000-8000-000000000001", email: "alice@example.com" },
  "jwt-bob": { id: "bbbbbbbb-0000-4000-8000-000000000002", email: "bob@example.com" },
};

let clock: number;
let repo: FakeRepo;
let logs: string[];
let outbound: { url: string; init: RequestInit }[];
let providerReply: () => Response;
let handler: (req: Request) => Promise<Response>;

function makeConfig(over: Partial<Config> = {}): Config {
  const env: Record<string, string> = {
    CHOTTO_ED25519_PRIVATE_KEY: vectors.private_key_b64,
    PRICE_PRO_VND: "49000",
    PRICE_ULTRA_VND: "99000",
    PAYOS_CLIENT_ID: "cid",
    PAYOS_API_KEY: "akey",
    PAYOS_CHECKSUM_KEY: "ckey",
    LEMONSQUEEZY_API_KEY: "lkey",
    LEMONSQUEEZY_STORE_ID: "7",
    LEMONSQUEEZY_SIGNING_SECRET: "lsecret",
    LS_VARIANT_PRO: "111",
    LS_VARIANT_ULTRA: "222",
  };
  return { ...loadConfig((k) => env[k]), ...over };
}

function build(over: Partial<Config> = {}) {
  handler = createHandler({
    config: makeConfig(over),
    repo,
    auth: (jwt) => Promise.resolve(USERS[jwt] ?? null),
    fetch: (input: RequestInfo | URL, init?: RequestInit) => {
      outbound.push({ url: String(input), init: init ?? {} });
      return Promise.resolve(providerReply());
    },
    now: () => clock,
    log: (m) => logs.push(m),
  });
}

beforeEach(() => {
  clock = Date.parse("2026-12-10T00:00:00Z");
  repo = new FakeRepo(() => clock);
  logs = [];
  outbound = [];
  providerReply = () => new Response("{}", { status: 500 });
  build();
});

async function call(method: string, path: string, opts: { jwt?: string; body?: unknown; raw?: string; headers?: Record<string, string> } = {}) {
  const headers: Record<string, string> = { ...(opts.headers ?? {}) };
  if (opts.jwt) headers.Authorization = `Bearer ${opts.jwt}`;
  const body = opts.raw ?? (opts.body === undefined ? undefined : JSON.stringify(opts.body));
  const res = await handler(new Request(`https://x.supabase.co/functions/v1/api${path}`, { method, headers, body }));
  const text = await res.text();
  return { status: res.status, json: text ? JSON.parse(text) : null };
}

async function verifyToken(token: string) {
  const pub = await crypto.subtle.importKey("raw", b64uDecode(vectors.public_key_b64), { name: "Ed25519" }, false, [
    "verify",
  ]);
  const [p, s] = token.split(".");
  assert.ok(await crypto.subtle.verify({ name: "Ed25519" }, pub, b64uDecode(s), new TextEncoder().encode(p)));
  return JSON.parse(new TextDecoder().decode(b64uDecode(p)));
}

function payosHook(orderCode: number, amount: number, code = "00", key = "ckey") {
  const data = { orderCode, amount, description: "CHOTTO", currency: "VND", code, desc: "ok", reference: "R1" };
  return { code: "00", desc: "success", success: true, data, signature: createHmac("sha256", key).update(payosSignString(data)).digest("hex") };
}

test("routing", async () => {
  assert.equal(routeOf("/functions/v1/api/me"), "/me");
  assert.equal(routeOf("/api/webhook/payos/"), "/webhook/payos");
  assert.equal(routeOf("/api"), "/");
  assert.equal((await call("GET", "/health")).status, 200);
  assert.equal((await call("GET", "/nope")).status, 404);
  assert.equal((await call("GET", "/sync-token", { jwt: "jwt-alice" })).status, 405);
});

test("user routes need a valid Supabase token", async () => {
  for (const [m, p] of [["GET", "/me"], ["POST", "/sync-token"], ["POST", "/remove-device"], ["POST", "/checkout"]]) {
    assert.equal((await call(m, p)).status, 401, p);
    assert.equal((await call(m, p, { jwt: "forged" })).status, 401, p);
  }
});

test("/me on a new account is free with no device", async () => {
  const r = await call("GET", "/me", { jwt: "jwt-alice" });
  assert.equal(r.status, 200);
  assert.equal(r.json.tier, "free");
  assert.equal(r.json.active, false);
  assert.equal(r.json.device, null);
  assert.equal(r.json.user.email, "alice@example.com");
  assert.equal(r.json.device_changes_left, 2);
});

test("sync-token binds one machine and signs a token for it", async () => {
  const r = await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_A, device_name: "Laptop" } });
  assert.equal(r.status, 200);
  const claims = await verifyToken(r.json.token);
  assert.deepEqual(Object.keys(claims), ["exp", "iat", "mid", "tier", "uid", "v"]);
  assert.equal(claims.mid, MID_A);
  assert.equal(claims.uid, USERS["jwt-alice"].id);
  assert.equal(claims.tier, "free");
  assert.equal(claims.exp - claims.iat, 7 * 86400);
  assert.equal(r.json.device.device_name, "Laptop");

  // Same machine again: fine, same binding.
  const again = await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_A } });
  assert.equal(again.status, 200);
  assert.equal(again.json.device.bound_at, r.json.device.bound_at);

  // Another machine: 409, tells which device holds the account.
  const other = await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_B } });
  assert.equal(other.status, 409);
  assert.equal(other.json.error, "device_conflict");
  assert.equal(other.json.device.machine_id, MID_A);
  assert.equal(other.json.token, undefined);

  // Accounts are independent.
  assert.equal((await call("POST", "/sync-token", { jwt: "jwt-bob", body: { machine_id: MID_B } })).status, 200);
});

test("sync-token input validation", async () => {
  for (const body of [{}, { machine_id: "A".repeat(32) }, { machine_id: "a".repeat(31) }, { machine_id: 5 }]) {
    const r = await call("POST", "/sync-token", { jwt: "jwt-alice", body });
    assert.equal(r.status, 400);
    assert.equal(r.json.error, "invalid_machine_id");
  }
  assert.equal((await call("POST", "/sync-token", { jwt: "jwt-alice", raw: "{bad" })).status, 400);
  assert.equal((await call("POST", "/sync-token", { jwt: "jwt-alice", raw: "[1]" })).status, 400);
  const big = await call("POST", "/sync-token", { jwt: "jwt-alice", raw: JSON.stringify({ machine_id: MID_A, pad: "x".repeat(70_000) }) });
  assert.equal(big.status, 413);
  assert.equal(repo.licenses.get(USERS["jwt-alice"].id)?.machine_id ?? null, null);
});

test("sync-token without a signing key answers 503 and binds nothing", async () => {
  build({ privateKey: null });
  const r = await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_A } });
  assert.equal(r.status, 503);
  assert.equal(repo.licenses.get(USERS["jwt-alice"].id)?.machine_id ?? null, null);
});

test("remove-device frees the account for a new machine, with a limit", async () => {
  await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_A } });

  // Stale screen naming another machine cannot unbind the current one.
  const wrong = await call("POST", "/remove-device", { jwt: "jwt-alice", body: { machine_id: MID_B } });
  assert.equal(wrong.status, 409);
  assert.equal(wrong.json.error, "device_mismatch");

  const rm = await call("POST", "/remove-device", { jwt: "jwt-alice", body: { machine_id: MID_A } });
  assert.equal(rm.status, 200);
  assert.equal(rm.json.status, "removed");
  assert.equal(rm.json.device, null);
  assert.equal(rm.json.device_changes_left, 1);

  // Nothing bound: no-op, not counted.
  const none = await call("POST", "/remove-device", { jwt: "jwt-alice" });
  assert.equal(none.json.status, "none");
  assert.equal(none.json.device_changes_left, 1);

  assert.equal((await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_B } })).status, 200);
  assert.equal((await call("POST", "/remove-device", { jwt: "jwt-alice", body: {} })).status, 200);
  await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_A } });

  const limited = await call("POST", "/remove-device", { jwt: "jwt-alice" });
  assert.equal(limited.status, 429);
  assert.equal(limited.json.error, "device_change_limit");
  assert.equal(Date.parse(limited.json.retry_at), clock + 30 * DAY);

  clock += 30 * DAY;
  assert.equal((await call("POST", "/remove-device", { jwt: "jwt-alice" })).status, 200);
  assert.equal((await call("POST", "/remove-device", { jwt: "jwt-alice", body: { machine_id: "zz" } })).status, 400);
});

test("payOS: checkout, webhook upgrades to pro, token follows the plan", async () => {
  providerReply = () => Response.json({ code: "00", data: { checkoutUrl: "https://pay.payos.vn/web/abc" } });
  const co = await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier: "pro", provider: "payos" } });
  assert.equal(co.status, 200);
  assert.equal(co.json.checkout_url, "https://pay.payos.vn/web/abc");

  // Outbound payment request is signed per payOS rules.
  const sent = JSON.parse(String(outbound[0].init.body));
  assert.equal(outbound[0].url, "https://api-merchant.payos.vn/v2/payment-requests");
  assert.equal(sent.amount, 49000);
  assert.ok(sent.description.length <= 25);
  const expectedSig = createHmac("sha256", "ckey").update(
    `amount=${sent.amount}&cancelUrl=${sent.cancelUrl}&description=${sent.description}&orderCode=${sent.orderCode}&returnUrl=${sent.returnUrl}`,
  ).digest("hex");
  assert.equal(sent.signature, expectedSig);

  // Wrong amount is refused and the order is burned.
  const bad = await call("POST", "/webhook/payos", { body: payosHook(sent.orderCode, 1000) });
  assert.equal(bad.status, 200);
  assert.equal(bad.json.result, "amount_mismatch");
  assert.equal((await call("GET", "/me", { jwt: "jwt-alice" })).json.tier, "free");
  assert.equal((await call("POST", "/webhook/payos", { body: payosHook(sent.orderCode, 49000) })).json.result, "unknown");

  // New order, correct payment.
  const co2 = await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier: "pro", provider: "payos" } });
  assert.equal(co2.status, 200);
  const code2 = JSON.parse(String(outbound[1].init.body)).orderCode;
  const ok = await call("POST", "/webhook/payos", { body: payosHook(code2, 49000) });
  assert.equal(ok.json.result, "applied");
  const dup = await call("POST", "/webhook/payos", { body: payosHook(code2, 49000) });
  assert.equal(dup.json.result, "duplicate");

  const me = await call("GET", "/me", { jwt: "jwt-alice" });
  assert.equal(me.json.tier, "pro");
  assert.equal(Date.parse(me.json.expires_at), clock + 30 * DAY);

  const tok = await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_A } });
  const claims = await verifyToken(tok.json.token);
  assert.equal(claims.tier, "pro");
  assert.equal(claims.exp, Math.floor((clock + 7 * DAY) / 1000));

  // Two days before the plan ends the token stops with the plan.
  clock += 28 * DAY;
  const late = await verifyToken((await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_A } })).json.token);
  assert.equal(late.exp, Math.floor((clock + 2 * DAY) / 1000));
  assert.equal(late.tier, "pro");

  // After it ends: free token.
  clock += 3 * DAY;
  const after = await verifyToken((await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_A } })).json.token);
  assert.equal(after.tier, "free");
});

test("payOS webhook: forged, unpaid and unknown orders", async () => {
  const forged = await call("POST", "/webhook/payos", { body: payosHook(100001, 49000, "00", "wrong-key") });
  assert.equal(forged.status, 401);
  const unpaid = await call("POST", "/webhook/payos", { body: payosHook(100001, 49000, "01") });
  assert.equal(unpaid.json.result, "ignored");
  // payOS "confirm webhook" test call: signed, unknown order -> 200.
  const probe = await call("POST", "/webhook/payos", { body: payosHook(123, 3000) });
  assert.equal(probe.status, 200);
  assert.equal(probe.json.result, "unknown");
  assert.equal((await call("POST", "/webhook/payos", { raw: "nope" })).status, 400);
});

test("buying again extends; upgrading starts the new plan now; no downgrade while active", async () => {
  providerReply = () => Response.json({ code: "00", data: { checkoutUrl: "https://pay.payos.vn/web/x" } });
  const pay = async (tier: string) => {
    const co = await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier, provider: "payos" } });
    if (co.status !== 200) return co;
    const sent = JSON.parse(String(outbound.at(-1)!.init.body));
    return await call("POST", "/webhook/payos", { body: payosHook(sent.orderCode, sent.amount) });
  };
  await pay("pro");
  clock += 10 * DAY;
  await pay("pro");
  let me = await call("GET", "/me", { jwt: "jwt-alice" });
  assert.equal(Date.parse(me.json.expires_at), clock + 50 * DAY);

  await pay("ultra");
  me = await call("GET", "/me", { jwt: "jwt-alice" });
  assert.equal(me.json.tier, "ultra");
  assert.equal(Date.parse(me.json.expires_at), clock + 30 * DAY);

  const down = await pay("pro");
  assert.equal(down.status, 409);
  assert.equal(down.json.error, "downgrade_while_active");
});

test("checkout validation and provider failures", async () => {
  assert.equal((await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier: "free", provider: "payos" } })).status, 400);
  assert.equal((await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier: "pro", provider: "paypal" } })).status, 400);
  const fail = await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier: "pro", provider: "payos" } });
  assert.equal(fail.status, 502);
  assert.ok(logs.every((l) => !l.includes("ckey") && !l.includes("akey")));
  build({ payos: null });
  assert.equal((await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier: "pro", provider: "payos" } })).status, 503);
  build({ pricesVnd: {} });
  assert.equal((await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier: "pro", provider: "payos" } })).status, 503);
});

test("Lemon Squeezy: checkout carries our order id; webhook applies the variant's tier once", async () => {
  providerReply = () => Response.json({ data: { attributes: { url: "https://chotto.lemonsqueezy.com/checkout/c/1" } } });
  const co = await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier: "ultra", provider: "lemonsqueezy" } });
  assert.equal(co.status, 200);
  const sent = JSON.parse(String(outbound[0].init.body));
  assert.equal(sent.data.attributes.checkout_data.custom.order_id, co.json.order_id);
  assert.equal(sent.data.relationships.variant.data.id, "222");

  const hook = (variant: number) => {
    const raw = JSON.stringify({
      meta: { event_name: "order_created", test_mode: false, custom_data: { order_id: co.json.order_id } },
      data: { id: "555", attributes: { status: "paid", first_order_item: { variant_id: variant } } },
    });
    return { raw, headers: { "X-Signature": createHmac("sha256", "lsecret").update(raw).digest("hex") } };
  };
  // Paid for the pro variant on an ultra order: refused.
  const wrongVariant = await call("POST", "/webhook/lemonsqueezy", hook(111));
  assert.equal(wrongVariant.json.result, "tier_mismatch");

  const co2 = await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier: "ultra", provider: "lemonsqueezy" } });
  const raw = JSON.stringify({
    meta: { event_name: "order_created", test_mode: false, custom_data: { order_id: co2.json.order_id } },
    data: { id: "556", attributes: { status: "paid", first_order_item: { variant_id: 222 } } },
  });
  const headers = { "X-Signature": createHmac("sha256", "lsecret").update(raw).digest("hex") };
  assert.equal((await call("POST", "/webhook/lemonsqueezy", { raw, headers })).json.result, "applied");
  assert.equal((await call("POST", "/webhook/lemonsqueezy", { raw, headers })).json.result, "duplicate");
  assert.equal((await call("GET", "/me", { jwt: "jwt-alice" })).json.tier, "ultra");
  assert.equal((await call("POST", "/webhook/lemonsqueezy", { raw, headers: { "X-Signature": "00" } })).status, 401);
});

test("errors from the data layer do not leak details", async () => {
  repo.getLicense = () => Promise.reject(new Error("db exploded"));
  const r = await call("GET", "/me", { jwt: "jwt-alice" });
  assert.equal(r.status, 500);
  assert.deepEqual(r.json, { error: "server_error" });
});

test("tokens never appear in logs", async () => {
  const r = await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_A } });
  assert.ok(logs.every((l) => !l.includes(r.json.token.split(".")[0])));
});

test("stale lower-tier order paid during a higher plan is held, not applied (Codex P1)", async () => {
  providerReply = () => Response.json({ code: "00", data: { checkoutUrl: "https://pay.payos.vn/web/x" } });
  const order = async (tier: string) => {
    await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier, provider: "payos" } });
    return JSON.parse(String(outbound.at(-1)!.init.body));
  };
  const stalePro = await order("pro");
  const ultra = await order("ultra");
  assert.equal((await call("POST", "/webhook/payos", { body: payosHook(ultra.orderCode, ultra.amount) })).json.result, "applied");
  const held = await call("POST", "/webhook/payos", { body: payosHook(stalePro.orderCode, stalePro.amount) });
  assert.equal(held.json.result, "held");
  const me = await call("GET", "/me", { jwt: "jwt-alice" });
  assert.equal(me.json.tier, "ultra");
  assert.equal(Date.parse(me.json.expires_at), clock + 30 * DAY);
  assert.equal((await call("POST", "/webhook/payos", { body: payosHook(stalePro.orderCode, stalePro.amount) })).json.result, "duplicate");
  assert.ok(logs.some((l) => l.includes("held")));
});

test("Lemon Squeezy checkout locks the variant and expires; a second payment of one checkout applies once", async () => {
  providerReply = () => Response.json({ data: { attributes: { url: "https://chotto.lemonsqueezy.com/checkout/c/1" } } });
  const co = await call("POST", "/checkout", { jwt: "jwt-alice", body: { tier: "pro", provider: "lemonsqueezy" } });
  const sent = JSON.parse(String(outbound[0].init.body));
  assert.deepEqual(sent.data.attributes.product_options.enabled_variants, [111]);
  assert.equal(Date.parse(sent.data.attributes.expires_at), clock + 24 * 3_600_000);

  const pay = (lemonId: string, attrsTest = false) => {
    const raw = JSON.stringify({
      meta: { event_name: "order_created", custom_data: { order_id: co.json.order_id } },
      data: { id: lemonId, attributes: { status: "paid", test_mode: attrsTest, first_order_item: { variant_id: 111 } } },
    });
    return call("POST", "/webhook/lemonsqueezy", { raw, headers: { "X-Signature": createHmac("sha256", "lsecret").update(raw).digest("hex") } });
  };
  // test_mode on data.attributes (where Lemon Squeezy puts it) is refused.
  assert.equal((await pay("700", true)).json.result, "ignored");
  assert.equal((await pay("701")).json.result, "applied");
  assert.equal((await pay("701")).json.result, "duplicate");
  assert.equal((await pay("702")).json.result, "applied");
  assert.equal((await pay("702")).json.result, "duplicate");
  const me = await call("GET", "/me", { jwt: "jwt-alice" });
  assert.equal(Date.parse(me.json.expires_at), clock + 60 * DAY);
});

test("fake repo mirrors SQL: null reference matches nothing, CHECK constraints", async () => {
  await repo.createOrder(USERS["jwt-alice"].id, "lemonsqueezy", "pro", 30, null, null);
  assert.equal(await repo.markPaid({ provider: "lemonsqueezy", orderId: null, providerRef: null, amount: null, currency: null, tier: null }), "unknown");
  await assert.rejects(repo.createOrder("u", "payos", "pro", 0, 1, "VND"));
  await assert.rejects(repo.createOrder("u", "payos", "pro", 30, -1, "VND"));
  await assert.rejects(repo.bindDevice("u", null, "INVALID", "x"));
  await assert.rejects(repo.bindDevice("u", null, MID_A, "x".repeat(49)));
});

test("fake repo: CHECK only applies when the bind UPDATE matches", async () => {
  await repo.bindDevice("u2", null, MID_A, "PC");
  assert.equal((await repo.bindDevice("u2", null, MID_B, "x".repeat(49))).status, "conflict");
});

test("set-plan is closed unless the free switch is on", async () => {
  const r = await call("POST", "/set-plan", { jwt: "jwt-alice", body: { tier: "pro" } });
  assert.equal(r.status, 403);
  assert.equal(r.json.error, "plan_switch_disabled");
});

test("free switch: pick pro and free again; turning it off removes free pro", async () => {
  build({ freePlanSwitch: true });
  assert.equal((await call("POST", "/set-plan", { body: { tier: "pro" } })).status, 401);
  assert.equal((await call("POST", "/set-plan", { jwt: "jwt-alice", body: { tier: "ultra" } })).status, 400);
  assert.equal((await call("POST", "/set-plan", { jwt: "jwt-alice", body: { tier: "pro" } })).json.tier, "pro");
  const t = await call("POST", "/sync-token", { jwt: "jwt-alice", body: { machine_id: MID_A } });
  assert.equal(t.json.tier, "pro");
  assert.equal(t.json.token_exp, clock / 1000 + 7 * 86_400);
  build();
  assert.equal((await call("GET", "/me", { jwt: "jwt-alice" })).json.tier, "free");
  build({ freePlanSwitch: true });
  assert.equal((await call("POST", "/set-plan", { jwt: "jwt-alice", body: { tier: "free" } })).json.tier, "free");
});
