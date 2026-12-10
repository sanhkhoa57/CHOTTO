// In-memory Repo with the same rules as the SQL functions in
// supabase/migrations/20261210000000_licenses.sql (keep both in step).

import type { BindResult, MarkPaid, PaidResult, Provider, RemoveResult, Repo } from "../supabase/functions/_shared/repo.ts";
import { type License, type PaidTier, tierRank, toMs } from "../supabase/functions/_shared/rules.ts";

const DAY = 86_400_000;

interface Order {
  id: string;
  user_id: string | null;
  provider: Provider;
  provider_order_id: string | null;
  tier: PaidTier;
  days: number;
  amount: number | null;
  currency: string | null;
  status: "pending" | "paid" | "held" | "cancelled" | "failed";
}

export class FakeRepo implements Repo {
  licenses = new Map<string, License>();
  orders: Order[] = [];
  private seq = 100001;
  private ids = 0;
  now: () => number;

  constructor(now: () => number) {
    this.now = now;
  }

  private iso(ms: number): string {
    return new Date(ms).toISOString();
  }

  private ensure(uid: string, email: string | null): License {
    let lic = this.licenses.get(uid);
    if (!lic) {
      lic = {
        user_id: uid,
        email,
        tier: "free",
        expires_at: null,
        free_pro: false,
        machine_id: null,
        device_name: null,
        bound_at: null,
        device_changes: 0,
        device_window_start: null,
      };
      this.licenses.set(uid, lic);
    } else if (email !== null && lic.email !== email) {
      lic.email = email;
    }
    return lic;
  }

  getLicense(uid: string, email: string | null): Promise<License> {
    return Promise.resolve({ ...this.ensure(uid, email) });
  }

  async bindDevice(uid: string, email: string | null, mid: string, name: string): Promise<BindResult> {
    const lic = this.ensure(uid, email);
    if (lic.machine_id === null || lic.machine_id === mid) {
      // CHECK constraints only fire when the UPDATE matches (char_length
      // counts code points); checked before any change, like a rollback.
      if (!/^[0-9a-f]{32}$/.test(mid)) throw new Error("licenses.machine_id check");
      if (Array.from(name).length > 48) throw new Error("licenses.device_name check");
      if (lic.machine_id !== mid) lic.bound_at = this.iso(this.now());
      lic.machine_id = mid;
      lic.device_name = name;
      return Promise.resolve({ status: "ok", license: { ...lic } });
    }
    return Promise.resolve({ status: "conflict", license: { ...lic } });
  }

  setFreePro(uid: string, email: string | null, on: boolean): Promise<License> {
    const lic = this.ensure(uid, email);
    lic.free_pro = on;
    return Promise.resolve({ ...lic });
  }

  removeDevice(uid: string, mid: string | null, max: number, windowDays: number): Promise<RemoveResult> {
    const lic = this.ensure(uid, null);
    if (lic.machine_id === null) return Promise.resolve({ status: "none", license: { ...lic } });
    if (mid !== null && mid !== lic.machine_id) return Promise.resolve({ status: "mismatch", license: { ...lic } });
    const now = this.now();
    const start = toMs(lic.device_window_start);
    let win: number;
    let used: number;
    if (start === null || start <= now - windowDays * DAY) {
      win = now;
      used = 0;
    } else {
      win = start;
      used = lic.device_changes;
    }
    if (max > 0 && used >= max) {
      return Promise.resolve({ status: "limited", retry_at: this.iso(win + windowDays * DAY), license: { ...lic } });
    }
    lic.machine_id = null;
    lic.device_name = null;
    lic.bound_at = null;
    lic.device_changes = used + 1;
    lic.device_window_start = this.iso(win);
    return Promise.resolve({ status: "removed", license: { ...lic } });
  }

  async createOrder(
    uid: string,
    provider: Provider,
    tier: PaidTier,
    days: number,
    amount: number | null,
    currency: string | null,
  ): Promise<{ id: string; provider_order_id: string | null }> {
    const id = `00000000-0000-4000-8000-${String(++this.ids).padStart(12, "0")}`;
    const ref = provider === "payos" ? String(this.seq++) : null;
    const order: Order = { id, user_id: uid, provider, provider_order_id: ref, tier, days, amount, currency, status: "pending" };
    this.checkOrder(order);
    this.orders.push(order);
    return Promise.resolve({ id, provider_order_id: ref });
  }

  markPaid(p: MarkPaid): Promise<PaidResult> {
    const done = (r: PaidResult) => Promise.resolve(r);
    // SQL `provider_order_id = NULL` never matches.
    const o = p.orderId !== null
      ? this.orders.find((x) => x.provider === p.provider && x.id === p.orderId)
      : p.providerRef !== null
      ? this.orders.find((x) => x.provider === p.provider && x.provider_order_id === p.providerRef)
      : undefined;
    if (!o) return done("unknown");
    const byRef = p.providerRef === null
      ? undefined
      : this.orders.find((x) => x.provider === p.provider && x.provider_order_id === p.providerRef);
    if (byRef && (byRef.status === "paid" || byRef.status === "held")) return done("duplicate");
    if (o.status === "failed") return done("unknown");
    const amountBad = (p.amount !== null && p.amount !== o.amount) ||
      (p.currency !== null && o.currency !== null && p.currency.toUpperCase() !== o.currency.toUpperCase());
    if (amountBad || (p.tier !== null && p.tier !== o.tier)) {
      if (o.status === "pending") o.status = "failed";
      return done(amountBad ? "amount_mismatch" : "tier_mismatch");
    }

    let target: Order;
    if (o.status === "paid" || o.status === "held") {
      if (p.providerRef === null) return done("duplicate");
      // Second payment through the same checkout: its own order row.
      target = { ...o, id: `00000000-0000-4000-9000-${String(++this.ids).padStart(12, "0")}`, provider_order_id: p.providerRef, status: "pending" };
      this.checkOrder(target);
      this.orders.push(target);
    } else {
      target = o;
      if (o.provider_order_id === null && p.providerRef !== null) {
        if (byRef) throw new Error("duplicate key value violates unique constraint");
        o.provider_order_id = p.providerRef;
      }
    }

    if (o.user_id === null) {
      target.status = "paid";
      return done("orphan");
    }
    const lic = this.ensure(o.user_id, null);
    const now = this.now();
    const exp = toMs(lic.expires_at);
    const active = lic.tier !== "free" && exp !== null && exp > now;
    if (active && tierRank(lic.tier) > tierRank(o.tier)) {
      target.status = "held";
      return done("held");
    }
    target.status = "paid";
    lic.expires_at = this.iso((active && lic.tier === o.tier ? exp! : now) + o.days * DAY);
    lic.tier = o.tier;
    return done("applied");
  }

  /** CHECK constraints of the orders table. */
  private checkOrder(o: Order): void {
    if (!Number.isInteger(o.days) || o.days < 1 || o.days > 366) throw new Error("orders.days check");
    if (o.amount !== null && !(o.amount > 0)) throw new Error("orders.amount check");
    if (o.provider_order_id !== null && this.orders.some((x) => x !== o && x.provider === o.provider && x.provider_order_id === o.provider_order_id)) {
      throw new Error("duplicate key value violates unique constraint");
    }
  }
}
