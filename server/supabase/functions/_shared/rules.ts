// Pure license rules shared by the HTTP handler and the tests.
// Mirrors the SQL functions in supabase/migrations (keep both in step).

export type Tier = "free" | "pro" | "ultra";
export type PaidTier = "pro" | "ultra";
export const TIERS: readonly Tier[] = ["free", "pro", "ultra"];

export interface License {
  user_id: string;
  email: string | null;
  tier: Tier;
  expires_at: string | null;
  free_pro: boolean;
  machine_id: string | null;
  device_name: string | null;
  bound_at: string | null;
  device_changes: number;
  device_window_start: string | null;
}

const DAY_MS = 86_400_000;

export function isTier(v: unknown): v is Tier {
  return v === "free" || v === "pro" || v === "ultra";
}

export function isPaidTier(v: unknown): v is PaidTier {
  return v === "pro" || v === "ultra";
}

export function tierRank(t: Tier): number {
  return t === "ultra" ? 2 : t === "pro" ? 1 : 0;
}

/** Same shape as Launcher/license_crypto.get_machine_id(): 32 lowercase hex. */
export function isMachineId(v: unknown): v is string {
  return typeof v === "string" && /^[0-9a-f]{32}$/.test(v);
}

export function isUuid(v: unknown): v is string {
  return typeof v === "string" &&
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v);
}

/** Printable device label, at most 48 characters (DB check). */
export function cleanDeviceName(v: unknown): string {
  const raw = typeof v === "string" ? v : "";
  // Control characters and line/paragraph separators become spaces.
  const text = raw.replace(/[\p{Cc}\p{Zl}\p{Zp}]/gu, " ")
    .replace(/\s+/g, " ").trim();
  const chars = Array.from(text).slice(0, 48).join("").trim();
  return chars || "Windows PC";
}

export function toMs(iso: string | null): number | null {
  if (!iso) return null;
  const ms = Date.parse(iso);
  return Number.isFinite(ms) ? ms : null;
}

/** The tier the user actually has now: a lapsed paid plan counts as free. */
export function effectiveTier(lic: License, nowMs: number): Tier {
  if (lic.tier === "free") return "free";
  const exp = toMs(lic.expires_at);
  return exp !== null && exp > nowMs ? lic.tier : "free";
}

/** What the token grants: the paid tier, or Pro picked for free while that is open. */
export function grantedTier(lic: License, nowMs: number, freeSwitch: boolean): Tier {
  const paid = effectiveTier(lic, nowMs);
  return paid === "free" && freeSwitch && lic.free_pro ? "pro" : paid;
}

/**
 * Token expiry in Unix seconds: now + TTL, never past the paid plan's end, so a
 * token for a lapsing plan stops working when the plan does.
 */
export function tokenExpiry(lic: License, nowMs: number, ttlDays: number): number {
  const cap = nowMs + ttlDays * DAY_MS;
  let exp = cap;
  if (effectiveTier(lic, nowMs) !== "free") {
    const planEnd = toMs(lic.expires_at);
    if (planEnd !== null && planEnd < cap) exp = planEnd;
  }
  return Math.floor(exp / 1000);
}

/** Removals still allowed in the current window (null = unlimited). */
export function deviceChangesLeft(
  lic: License,
  nowMs: number,
  maxChanges: number,
  windowDays: number,
): number | null {
  if (maxChanges <= 0) return null;
  const start = toMs(lic.device_window_start);
  if (start === null || start <= nowMs - windowDays * DAY_MS) return maxChanges;
  return Math.max(0, maxChanges - lic.device_changes);
}
