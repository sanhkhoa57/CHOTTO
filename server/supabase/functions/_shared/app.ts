// HTTP routes of the license API. Pure Web APIs (Request/Response/crypto), so
// the same code runs in Supabase Edge Functions (Deno) and in the Node tests.
//
//   GET  /health
//   GET  /me                       (Bearer: Supabase access token)
//   POST /sync-token               {machine_id, device_name?}
//   POST /remove-device            {machine_id?}
//   POST /set-plan                 {tier: "free"|"pro"}   (only with FREE_PLAN_SWITCH=1)
//   POST /checkout                 {tier: "pro"|"ultra", provider: "payos"|"lemonsqueezy"}
//   POST /webhook/payos            (payOS signature)
//   POST /webhook/lemonsqueezy     (X-Signature)
//
// Tokens, keys and webhook bodies are never logged.

import type { Config } from "./config.ts";
import { createLemonCheckout, readLemonWebhook } from "./lemonsqueezy.ts";
import { createPayosLink, readPayosWebhook } from "./payos.ts";
import type { AuthUser, Provider, Repo } from "./repo.ts";
import {
  cleanDeviceName,
  deviceChangesLeft,
  effectiveTier,
  grantedTier,
  isMachineId,
  isPaidTier,
  type License,
  tierRank,
  tokenExpiry,
} from "./rules.ts";
import { importSigningKey, signLicenseToken } from "./token.ts";

export interface Deps {
  config: Config;
  repo: Repo;
  auth: (jwt: string) => Promise<AuthUser | null>;
  fetch: typeof fetch;
  now: () => number;
  log: (msg: string) => void;
}

const MAX_BODY = 64 * 1024;

class HttpError extends Error {
  readonly status: number;
  readonly body: Record<string, unknown>;
  constructor(status: number, error: string, extra: Record<string, unknown> = {}) {
    super(error);
    this.status = status;
    this.body = { error, ...extra };
  }
}

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" },
  });
}

/** Route inside the function: ".../api/me" -> "/me". */
export function routeOf(pathname: string): string {
  const i = pathname.indexOf("/api/");
  if (i >= 0) return pathname.slice(i + 4).replace(/\/+$/, "") || "/";
  if (pathname.endsWith("/api")) return "/";
  return pathname.replace(/\/+$/, "") || "/";
}

async function readText(req: Request): Promise<string> {
  const declared = Number(req.headers.get("content-length") ?? "0");
  if (declared > MAX_BODY) throw new HttpError(413, "body_too_large");
  if (!req.body) return "";
  const reader = req.body.getReader();
  const chunks: Uint8Array[] = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > MAX_BODY) {
      await reader.cancel();
      throw new HttpError(413, "body_too_large");
    }
    chunks.push(value);
  }
  const all = new Uint8Array(size);
  let off = 0;
  for (const c of chunks) {
    all.set(c, off);
    off += c.byteLength;
  }
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(all);
  } catch {
    throw new HttpError(400, "invalid_body");
  }
}

function parseObject(text: string): Record<string, unknown> {
  if (!text.trim()) return {};
  let v: unknown;
  try {
    v = JSON.parse(text);
  } catch {
    throw new HttpError(400, "invalid_json");
  }
  if (v === null || typeof v !== "object" || Array.isArray(v)) throw new HttpError(400, "invalid_json");
  return v as Record<string, unknown>;
}

function iso(ms: number): string {
  return new Date(ms).toISOString();
}

function deviceView(lic: License) {
  return lic.machine_id
    ? { machine_id: lic.machine_id, device_name: lic.device_name, bound_at: lic.bound_at }
    : null;
}

export function createHandler(deps: Deps): (req: Request) => Promise<Response> {
  const { config, repo } = deps;
  let signingKey: Promise<CryptoKey> | null = null;
  const key = (): Promise<CryptoKey> => {
    if (!config.privateKey) throw new HttpError(503, "signing_unavailable");
    signingKey ??= importSigningKey(config.privateKey);
    return signingKey;
  };

  async function user(req: Request): Promise<AuthUser> {
    const m = /^Bearer\s+(\S+)$/i.exec(req.headers.get("authorization") ?? "");
    if (!m) throw new HttpError(401, "unauthorized");
    const u = await deps.auth(m[1]);
    if (!u) throw new HttpError(401, "unauthorized");
    return u;
  }

  function licenseView(lic: License, u: AuthUser) {
    const now = deps.now();
    const tier = grantedTier(lic, now, config.freePlanSwitch);
    return {
      user: { id: u.id, email: u.email ?? lic.email },
      tier,
      plan_tier: lic.tier,
      expires_at: lic.tier === "free" ? null : lic.expires_at,
      active: tier !== "free",
      plan_switch: config.freePlanSwitch,
      device: deviceView(lic),
      device_changes_left: deviceChangesLeft(lic, now, config.deviceChangesPerWindow, config.deviceWindowDays),
      server_time: iso(now),
    };
  }

  async function me(req: Request): Promise<Response> {
    const u = await user(req);
    return json(200, licenseView(await repo.getLicense(u.id, u.email), u));
  }

  async function syncToken(req: Request): Promise<Response> {
    const u = await user(req);
    const body = parseObject(await readText(req));
    if (!isMachineId(body.machine_id)) throw new HttpError(400, "invalid_machine_id");
    const signer = await key();
    // iat = a moment BEFORE the plan is read: a slow request that read Pro cannot finish after a downgrade
    // and still sign a token newer than the Free one (CHOTTO keeps the newest token).
    const now = deps.now();
    const bound = await repo.bindDevice(u.id, u.email, body.machine_id, cleanDeviceName(body.device_name));
    if (bound.status === "conflict") {
      throw new HttpError(409, "device_conflict", { device: deviceView(bound.license) });
    }
    const lic = bound.license;
    const tier = grantedTier(lic, now, config.freePlanSwitch);
    const iat = Math.floor(now / 1000);
    const exp = tokenExpiry(lic, now, config.tokenTtlDays);
    const token = await signLicenseToken(signer, { uid: u.id, tier, mid: body.machine_id, iat, exp });
    return json(200, { ...licenseView(lic, u), token, token_iat: iat, token_exp: exp });
  }

  async function setPlan(req: Request): Promise<Response> {
    const u = await user(req);
    if (!config.freePlanSwitch) throw new HttpError(403, "plan_switch_disabled");
    const { tier } = parseObject(await readText(req));
    if (tier !== "free" && tier !== "pro") throw new HttpError(400, "invalid_tier");
    return json(200, licenseView(await repo.setFreePro(u.id, u.email, tier === "pro"), u));
  }

  async function removeDevice(req: Request): Promise<Response> {
    const u = await user(req);
    const body = parseObject(await readText(req));
    const mid = body.machine_id ?? null;
    if (mid !== null && !isMachineId(mid)) throw new HttpError(400, "invalid_machine_id");
    const r = await repo.removeDevice(u.id, mid, config.deviceChangesPerWindow, config.deviceWindowDays);
    if (r.status === "mismatch") {
      throw new HttpError(409, "device_mismatch", { device: deviceView(r.license) });
    }
    if (r.status === "limited") {
      throw new HttpError(429, "device_change_limit", { retry_at: r.retry_at ?? null });
    }
    return json(200, { status: r.status, ...licenseView(r.license, u) });
  }

  async function checkout(req: Request): Promise<Response> {
    const u = await user(req);
    const body = parseObject(await readText(req));
    const tier = body.tier;
    const provider = body.provider;
    if (!isPaidTier(tier)) throw new HttpError(400, "invalid_tier");
    if (provider !== "payos" && provider !== "lemonsqueezy") throw new HttpError(400, "invalid_provider");

    const lic = await repo.getLicense(u.id, u.email);
    const current = effectiveTier(lic, deps.now());
    if (tierRank(current) > tierRank(tier)) {
      throw new HttpError(409, "downgrade_while_active", { tier: current, expires_at: lic.expires_at });
    }

    let url: string;
    let orderId: string;
    if (provider === "payos") {
      const price = config.pricesVnd[tier];
      if (!config.payos || !price) throw new HttpError(503, "provider_unavailable");
      const order = await createOrder(u.id, provider, tier, price, "VND");
      const code = Number(order.provider_order_id);
      if (!Number.isSafeInteger(code)) throw new Error("payOS order code missing");
      orderId = order.id;
      url = await providerCall(() =>
        createPayosLink(config.payos!, {
          orderCode: code,
          amount: price,
          description: `CHOTTO ${code}`.slice(0, 25),
          returnUrl: config.returnUrl,
          cancelUrl: config.cancelUrl,
        }, deps.fetch)
      );
    } else {
      if (!config.lemon || !config.lemon.variants[tier]) throw new HttpError(503, "provider_unavailable");
      // Price, tax and discounts live in Lemon Squeezy; the paid variant is
      // checked on the webhook instead of the amount.
      const order = await createOrder(u.id, provider, tier, null, null);
      orderId = order.id;
      url = await providerCall(() =>
        createLemonCheckout(config.lemon!, {
          tier,
          orderId: order.id,
          userId: u.id,
          email: u.email,
          redirectUrl: config.returnUrl,
          expiresAt: iso(deps.now() + 24 * 3_600_000),
        }, deps.fetch)
      );
    }
    return json(200, { checkout_url: url, order_id: orderId });
  }

  function createOrder(
    uid: string,
    provider: Provider,
    tier: "pro" | "ultra",
    amount: number | null,
    currency: string | null,
  ) {
    return repo.createOrder(uid, provider, tier, config.planDays, amount, currency);
  }

  async function providerCall(fn: () => Promise<string>): Promise<string> {
    try {
      return await fn();
    } catch (e) {
      deps.log(`checkout provider error: ${e instanceof Error ? e.message : "unknown"}`);
      throw new HttpError(502, "provider_error");
    }
  }

  async function webhookPayos(req: Request): Promise<Response> {
    if (!config.payos) throw new HttpError(503, "provider_unavailable");
    let body: unknown;
    try {
      body = JSON.parse(await readText(req));
    } catch (e) {
      if (e instanceof HttpError) throw e;
      throw new HttpError(400, "invalid_json");
    }
    const hook = await readPayosWebhook(body, config.payos.checksumKey);
    if (hook.kind === "invalid") throw new HttpError(401, "invalid_signature");
    // 2xx for everything signed, so payOS does not retry (its "confirm webhook"
    // test uses an orderCode we never issued).
    if (hook.kind === "ignored") return json(200, { ok: true, result: "ignored" });
    const result = await repo.markPaid({
      provider: "payos",
      orderId: null,
      providerRef: hook.paid.orderCode,
      amount: hook.paid.amount,
      currency: hook.paid.currency,
      tier: null,
    });
    if (result !== "applied" && result !== "duplicate") {
      deps.log(`payos webhook order ${hook.paid.orderCode}: ${result}`);
    }
    return json(200, { ok: true, result });
  }

  async function webhookLemon(req: Request): Promise<Response> {
    if (!config.lemon) throw new HttpError(503, "provider_unavailable");
    const raw = await readText(req);
    const hook = await readLemonWebhook(raw, req.headers.get("x-signature"), config.lemon);
    if (hook.kind === "invalid") throw new HttpError(401, "invalid_signature");
    if (hook.kind === "ignored") return json(200, { ok: true, result: "ignored", why: hook.why });
    const result = await repo.markPaid({
      provider: "lemonsqueezy",
      orderId: hook.orderId,
      providerRef: hook.lemonOrderId,
      amount: null,
      currency: null,
      tier: hook.tier,
    });
    if (result !== "applied" && result !== "duplicate") {
      deps.log(`lemonsqueezy webhook order ${hook.orderId}: ${result}`);
    }
    return json(200, { ok: true, result });
  }

  const routes: Record<string, [string, (req: Request) => Promise<Response>]> = {
    "/health": ["GET", () => Promise.resolve(json(200, { ok: true }))],
    "/me": ["GET", me],
    "/sync-token": ["POST", syncToken],
    "/remove-device": ["POST", removeDevice],
    "/set-plan": ["POST", setPlan],
    "/checkout": ["POST", checkout],
    "/webhook/payos": ["POST", webhookPayos],
    "/webhook/lemonsqueezy": ["POST", webhookLemon],
  };

  return async (req: Request): Promise<Response> => {
    const route = routes[routeOf(new URL(req.url).pathname)];
    if (!route) return json(404, { error: "not_found" });
    if (req.method !== route[0]) {
      return new Response(JSON.stringify({ error: "method_not_allowed" }), {
        status: 405,
        headers: { "Content-Type": "application/json; charset=utf-8", Allow: route[0] },
      });
    }
    try {
      return await route[1](req);
    } catch (e) {
      if (e instanceof HttpError) return json(e.status, e.body);
      deps.log(`internal error: ${e instanceof Error ? e.message : "unknown"}`);
      return json(500, { error: "server_error" });
    }
  };
}
