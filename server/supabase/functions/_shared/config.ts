// Reads settings from environment variables (Supabase secrets).
// Nothing secret is ever logged; a missing optional feature just turns off.

import type { LemonConfig } from "./lemonsqueezy.ts";
import type { PayosConfig } from "./payos.ts";
import { b64uDecode } from "./token.ts";
import type { PaidTier } from "./rules.ts";

export interface Config {
  /** base64url Ed25519 seed; null = /sync-token answers 503. */
  privateKey: string | null;
  tokenTtlDays: number;
  planDays: number;
  /** Users may pick free/pro without paying (/set-plan). Off unless FREE_PLAN_SWITCH=1. */
  freePlanSwitch: boolean;
  deviceChangesPerWindow: number;
  deviceWindowDays: number;
  pricesVnd: Partial<Record<PaidTier, number>>;
  returnUrl: string;
  cancelUrl: string;
  payos: PayosConfig | null;
  lemon: LemonConfig | null;
}

type Env = (name: string) => string | undefined;

function str(env: Env, name: string): string {
  return (env(name) ?? "").trim();
}

function int(env: Env, name: string, def: number, min: number, max: number): number {
  const raw = str(env, name);
  if (!raw) return def;
  const n = Number(raw);
  if (!Number.isSafeInteger(n) || n < min || n > max) {
    throw new Error(`${name} must be an integer in ${min}..${max}`);
  }
  return n;
}

function url(env: Env, name: string, def: string): string {
  const v = str(env, name) || def;
  if (!/^https:\/\/[^\s]+$/.test(v)) throw new Error(`${name} must be an https:// URL`);
  return v;
}

function seedOrNull(raw: string): string | null {
  if (!raw) return null;
  try {
    return b64uDecode(raw).length === 32 ? raw : null;
  } catch {
    return null;
  }
}

/**
 * Service key for PostgREST/Auth. Prefers the new `sb_secret_...` keys
 * (SUPABASE_SECRET_KEYS = JSON {name: key}, "default" first) and falls back to
 * the legacy SUPABASE_SERVICE_ROLE_KEY, which stops working once legacy keys
 * are disabled in the dashboard.
 */
export function pickServiceKey(secretKeysJson: string | undefined, legacy: string | undefined): string {
  if (secretKeysJson) {
    try {
      const keys = JSON.parse(secretKeysJson) as unknown;
      if (keys !== null && typeof keys === "object" && !Array.isArray(keys)) {
        const map = keys as Record<string, unknown>;
        const chosen = map.default ?? Object.values(map).find((v) => typeof v === "string" && v);
        if (typeof chosen === "string" && chosen) return chosen;
      }
    } catch {
      // fall through to the legacy key
    }
  }
  return (legacy ?? "").trim();
}

export function loadConfig(env: Env): Config {
  const pricesVnd: Partial<Record<PaidTier, number>> = {};
  for (const t of ["pro", "ultra"] as const) {
    const p = int(env, `PRICE_${t.toUpperCase()}_VND`, 0, 0, 1_000_000_000);
    if (p > 0) pricesVnd[t] = p;
  }

  const payosParts = [str(env, "PAYOS_CLIENT_ID"), str(env, "PAYOS_API_KEY"), str(env, "PAYOS_CHECKSUM_KEY")];
  const payos: PayosConfig | null = payosParts.every(Boolean)
    ? {
      clientId: payosParts[0],
      apiKey: payosParts[1],
      checksumKey: payosParts[2],
      apiBase: url(env, "PAYOS_API_BASE", "https://api-merchant.payos.vn"),
    }
    : null;

  const variants: Partial<Record<PaidTier, string>> = {};
  if (str(env, "LS_VARIANT_PRO")) variants.pro = str(env, "LS_VARIANT_PRO");
  if (str(env, "LS_VARIANT_ULTRA")) variants.ultra = str(env, "LS_VARIANT_ULTRA");
  const lsParts = [str(env, "LEMONSQUEEZY_API_KEY"), str(env, "LEMONSQUEEZY_STORE_ID"), str(env, "LEMONSQUEEZY_SIGNING_SECRET")];
  const lemon: LemonConfig | null = lsParts.every(Boolean)
    ? {
      apiKey: lsParts[0],
      storeId: lsParts[1],
      signingSecret: lsParts[2],
      variants,
      allowTestMode: str(env, "LEMONSQUEEZY_ALLOW_TEST_MODE") === "1",
      apiBase: url(env, "LEMONSQUEEZY_API_BASE", "https://api.lemonsqueezy.com"),
    }
    : null;

  return {
    privateKey: seedOrNull(str(env, "CHOTTO_ED25519_PRIVATE_KEY")),
    // A token cannot be revoked once issued (it is checked offline), so a removed
    // machine keeps its plan until the token expires: keep this short.
    tokenTtlDays: int(env, "TOKEN_TTL_DAYS", 7, 1, 30),
    planDays: int(env, "PLAN_DAYS", 30, 1, 366),
    freePlanSwitch: str(env, "FREE_PLAN_SWITCH") === "1",
    deviceChangesPerWindow: int(env, "DEVICE_CHANGES_PER_WINDOW", 2, 0, 1000),
    deviceWindowDays: int(env, "DEVICE_WINDOW_DAYS", 30, 1, 366),
    pricesVnd,
    returnUrl: url(env, "CHECKOUT_RETURN_URL", "https://chotto.id.vn/?payment=done"),
    cancelUrl: url(env, "CHECKOUT_CANCEL_URL", "https://chotto.id.vn/?payment=cancelled"),
    payos,
    lemon,
  };
}
