// Data access. The real implementation calls the SQL functions of
// supabase/migrations through PostgREST with the service role key; tests use
// an in-memory fake with the same rules.

import { isTier, type License, type PaidTier } from "./rules.ts";

export type Provider = "payos" | "lemonsqueezy";

export type BindResult = { status: "ok" | "conflict"; license: License };
export type RemoveResult = {
  status: "removed" | "none" | "mismatch" | "limited";
  license: License;
  retry_at?: string;
};
export type PaidResult =
  | "applied"
  | "duplicate"
  | "unknown"
  | "amount_mismatch"
  | "tier_mismatch"
  | "orphan"
  | "held";

export interface MarkPaid {
  provider: Provider;
  orderId: string | null;
  providerRef: string | null;
  amount: number | null;
  currency: string | null;
  tier: PaidTier | null;
}

export interface AuthUser {
  id: string;
  email: string | null;
}

export interface Repo {
  getLicense(uid: string, email: string | null): Promise<License>;
  bindDevice(uid: string, email: string | null, mid: string, name: string): Promise<BindResult>;
  setFreePro(uid: string, email: string | null, on: boolean): Promise<License>;
  removeDevice(uid: string, mid: string | null, max: number, windowDays: number): Promise<RemoveResult>;
  createOrder(
    uid: string,
    provider: Provider,
    tier: PaidTier,
    days: number,
    amount: number | null,
    currency: string | null,
  ): Promise<{ id: string; provider_order_id: string | null }>;
  markPaid(p: MarkPaid): Promise<PaidResult>;
}

const PAID_RESULTS: readonly string[] = [
  "applied",
  "duplicate",
  "unknown",
  "amount_mismatch",
  "tier_mismatch",
  "orphan",
  "held",
];

function asLicense(v: unknown): License {
  const o = v as Record<string, unknown> | null;
  if (!o || typeof o.user_id !== "string" || !isTier(o.tier)) {
    throw new Error("unexpected license row");
  }
  const s = (k: string) => (typeof o[k] === "string" ? o[k] as string : null);
  return {
    user_id: o.user_id,
    email: s("email"),
    tier: o.tier,
    expires_at: s("expires_at"),
    free_pro: o.free_pro === true,
    machine_id: s("machine_id"),
    device_name: s("device_name"),
    bound_at: s("bound_at"),
    device_changes: typeof o.device_changes === "number" ? o.device_changes : 0,
    device_window_start: s("device_window_start"),
  };
}

export class SupabaseRepo implements Repo {
  private readonly url: string;
  private readonly key: string;
  private readonly fetchFn: typeof fetch;

  constructor(url: string, serviceKey: string, fetchFn: typeof fetch = fetch) {
    this.url = url.replace(/\/+$/, "");
    this.key = serviceKey;
    this.fetchFn = fetchFn;
  }

  private headers(): Record<string, string> {
    const h: Record<string, string> = { apikey: this.key, "Content-Type": "application/json" };
    // Legacy service_role keys are JWTs and go in Authorization too; new
    // `sb_secret_...` keys only work in the apikey header.
    if (this.key.split(".").length === 3) h.Authorization = `Bearer ${this.key}`;
    return h;
  }

  private async rpc(name: string, args: Record<string, unknown>): Promise<unknown> {
    const res = await this.fetchFn(`${this.url}/rest/v1/rpc/${name}`, {
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(args),
    });
    if (!res.ok) {
      await res.body?.cancel();
      throw new Error(`rpc ${name} failed (${res.status})`);
    }
    return await res.json();
  }

  async getLicense(uid: string, email: string | null): Promise<License> {
    return asLicense(await this.rpc("license_get", { p_uid: uid, p_email: email }));
  }

  async bindDevice(uid: string, email: string | null, mid: string, name: string): Promise<BindResult> {
    const r = await this.rpc("license_bind", { p_uid: uid, p_email: email, p_mid: mid, p_name: name }) as
      Record<string, unknown>;
    if (r.status !== "ok" && r.status !== "conflict") throw new Error("unexpected bind status");
    return { status: r.status, license: asLicense(r.license) };
  }

  async setFreePro(uid: string, email: string | null, on: boolean): Promise<License> {
    return asLicense(await this.rpc("license_set_free_pro", { p_uid: uid, p_email: email, p_on: on }));
  }

  async removeDevice(uid: string, mid: string | null, max: number, windowDays: number): Promise<RemoveResult> {
    const r = await this.rpc("license_remove", {
      p_uid: uid,
      p_mid: mid,
      p_max: max,
      p_window_days: windowDays,
    }) as Record<string, unknown>;
    const status = r.status;
    if (status !== "removed" && status !== "none" && status !== "mismatch" && status !== "limited") {
      throw new Error("unexpected remove status");
    }
    const out: RemoveResult = { status, license: asLicense(r.license) };
    if (typeof r.retry_at === "string") out.retry_at = r.retry_at;
    return out;
  }

  async createOrder(
    uid: string,
    provider: Provider,
    tier: PaidTier,
    days: number,
    amount: number | null,
    currency: string | null,
  ): Promise<{ id: string; provider_order_id: string | null }> {
    const r = await this.rpc("order_create", {
      p_uid: uid,
      p_provider: provider,
      p_tier: tier,
      p_days: days,
      p_amount: amount,
      p_currency: currency,
    }) as Record<string, unknown>;
    if (typeof r.id !== "string") throw new Error("unexpected order row");
    return {
      id: r.id,
      provider_order_id: typeof r.provider_order_id === "string" ? r.provider_order_id : null,
    };
  }

  async markPaid(p: MarkPaid): Promise<PaidResult> {
    const r = await this.rpc("order_mark_paid", {
      p_provider: p.provider,
      p_order_id: p.orderId,
      p_provider_ref: p.providerRef,
      p_amount: p.amount,
      p_currency: p.currency,
      p_tier: p.tier,
    });
    if (typeof r !== "string" || !PAID_RESULTS.includes(r)) throw new Error("unexpected mark_paid result");
    return r as PaidResult;
  }
}

/** Resolves a Supabase access token (from Google sign-in) to its user, or null. */
export function supabaseAuth(url: string, apiKey: string, fetchFn: typeof fetch = fetch) {
  const base = url.replace(/\/+$/, "");
  return async (jwt: string): Promise<AuthUser | null> => {
    const res = await fetchFn(`${base}/auth/v1/user`, {
      headers: { apikey: apiKey, Authorization: `Bearer ${jwt}` },
    });
    if (res.status === 401 || res.status === 403) {
      await res.body?.cancel();
      return null;
    }
    if (!res.ok) {
      await res.body?.cancel();
      throw new Error(`auth lookup failed (${res.status})`);
    }
    const u = await res.json() as Record<string, unknown>;
    if (typeof u.id !== "string") return null;
    return { id: u.id, email: typeof u.email === "string" ? u.email : null };
  };
}
