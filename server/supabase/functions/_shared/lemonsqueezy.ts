// Lemon Squeezy (international cards) checkouts + webhook signature
// (X-Signature = hex HMAC-SHA256 of the raw request body with the signing secret).

import { hexEqual, hmacSha256Hex } from "./hmac.ts";
import { isUuid, type PaidTier } from "./rules.ts";

export interface LemonConfig {
  apiKey: string;
  storeId: string;
  signingSecret: string;
  variants: Partial<Record<PaidTier, string>>;
  allowTestMode: boolean;
  apiBase: string;
}

export type LemonWebhook =
  | { kind: "invalid" }
  | { kind: "ignored"; why: string }
  | { kind: "paid"; orderId: string; lemonOrderId: string; tier: PaidTier };

export async function verifyLemonSignature(raw: string, header: string | null, secret: string): Promise<boolean> {
  if (!header) return false;
  return hexEqual(await hmacSha256Hex(secret, raw), header.trim());
}

function obj(v: unknown): Record<string, unknown> | null {
  return v !== null && typeof v === "object" && !Array.isArray(v) ? v as Record<string, unknown> : null;
}

/** Verifies and reads a webhook. Only a paid `order_created` for a known variant is "paid". */
export async function readLemonWebhook(
  raw: string,
  signature: string | null,
  cfg: LemonConfig,
): Promise<LemonWebhook> {
  if (!(await verifyLemonSignature(raw, signature, cfg.signingSecret))) return { kind: "invalid" };
  let body: unknown;
  try {
    body = JSON.parse(raw);
  } catch {
    return { kind: "invalid" };
  }
  const meta = obj(obj(body)?.meta);
  const data = obj(obj(body)?.data);
  const attrs = obj(data?.attributes);
  if (!meta || !data || !attrs) return { kind: "ignored", why: "shape" };
  if (meta.event_name !== "order_created") return { kind: "ignored", why: "event" };
  // Lemon Squeezy puts the flag on the order (data.attributes); meta has it on
  // some events. Either one set = test payment.
  const testMode = attrs.test_mode === true || meta.test_mode === true;
  if (testMode && !cfg.allowTestMode) return { kind: "ignored", why: "test_mode" };
  if (attrs.status !== "paid") return { kind: "ignored", why: "status" };
  const orderId = obj(meta.custom_data)?.order_id;
  if (!isUuid(orderId)) return { kind: "ignored", why: "order_id" };
  const variantId = obj(attrs.first_order_item)?.variant_id;
  const variant = variantId === undefined || variantId === null ? "" : String(variantId);
  const tier = (Object.keys(cfg.variants) as PaidTier[]).find((t) => cfg.variants[t] === variant);
  if (!variant || !tier) return { kind: "ignored", why: "variant" };
  const lemonOrderId = data.id;
  if (typeof lemonOrderId !== "string" && typeof lemonOrderId !== "number") {
    return { kind: "ignored", why: "id" };
  }
  return { kind: "paid", orderId: orderId.toLowerCase(), lemonOrderId: String(lemonOrderId), tier };
}

export interface LemonCheckoutRequest {
  tier: PaidTier;
  orderId: string;
  userId: string;
  email: string | null;
  redirectUrl: string;
  /** ISO 8601 time after which the checkout link stops working. */
  expiresAt: string;
}

export async function createLemonCheckout(
  cfg: LemonConfig,
  req: LemonCheckoutRequest,
  fetchFn: typeof fetch,
): Promise<string> {
  const variant = cfg.variants[req.tier];
  if (!variant) throw new Error(`no Lemon Squeezy variant for ${req.tier}`);
  const checkoutData: Record<string, unknown> = {
    custom: { order_id: req.orderId, user_id: req.userId },
  };
  if (req.email) checkoutData.email = req.email;
  const res = await fetchFn(`${cfg.apiBase}/v1/checkouts`, {
    method: "POST",
    headers: {
      Accept: "application/vnd.api+json",
      "Content-Type": "application/vnd.api+json",
      Authorization: `Bearer ${cfg.apiKey}`,
    },
    body: JSON.stringify({
      data: {
        type: "checkouts",
        attributes: {
          checkout_data: checkoutData,
          // Lock the page to the ordered variant: otherwise the buyer can pick
          // another tier, pay, and the webhook refuses it (tier_mismatch).
          product_options: { redirect_url: req.redirectUrl, enabled_variants: [Number(variant)] },
          // Limits paying twice through one link (a second payment still applies:
          // order_mark_paid records it as its own order).
          expires_at: req.expiresAt,
        },
        relationships: {
          store: { data: { type: "stores", id: cfg.storeId } },
          variant: { data: { type: "variants", id: variant } },
        },
      },
    }),
  });
  const json = await res.json().catch(() => null) as
    | { data?: { attributes?: { url?: unknown } } }
    | null;
  const url = json?.data?.attributes?.url;
  if (!res.ok || typeof url !== "string" || !url.startsWith("https://")) {
    throw new Error(`Lemon Squeezy checkout failed (${res.status})`);
  }
  return url;
}
