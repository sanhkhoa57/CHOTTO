import assert from "node:assert/strict";
import { test } from "node:test";
import { loadConfig } from "../supabase/functions/_shared/config.ts";
import {
  cleanDeviceName,
  deviceChangesLeft,
  effectiveTier,
  isMachineId,
  type License,
  tokenExpiry,
} from "../supabase/functions/_shared/rules.ts";

const DAY = 86_400_000;
const NOW = Date.parse("2026-12-10T00:00:00Z");

function lic(over: Partial<License> = {}): License {
  return {
    user_id: "u",
    email: null,
    tier: "free",
    expires_at: null,
    free_pro: false,
    machine_id: null,
    device_name: null,
    bound_at: null,
    device_changes: 0,
    device_window_start: null,
    ...over,
  };
}

test("machine id must match Launcher's 32 lowercase hex", () => {
  assert.ok(isMachineId("0123456789abcdef0123456789abcdef"));
  assert.ok(!isMachineId("0123456789ABCDEF0123456789abcdef"));
  assert.ok(!isMachineId("0123456789abcdef0123456789abcde"));
  assert.ok(!isMachineId("0123456789abcdef0123456789abcdef0"));
  assert.ok(!isMachineId(123));
  assert.ok(!isMachineId("0123456789abcdef0123456789abcdeg"));
});

test("device name is cleaned and capped at 48 characters", () => {
  assert.equal(cleanDeviceName("  My\nPC\u0000 "), "My PC");
  assert.equal(cleanDeviceName(""), "Windows PC");
  assert.equal(cleanDeviceName(null), "Windows PC");
  assert.equal(Array.from(cleanDeviceName("😀".repeat(60))).length, 48);
});

test("lapsed paid plan counts as free", () => {
  assert.equal(effectiveTier(lic({ tier: "pro", expires_at: new Date(NOW + DAY).toISOString() }), NOW), "pro");
  assert.equal(effectiveTier(lic({ tier: "pro", expires_at: new Date(NOW - 1).toISOString() }), NOW), "free");
  assert.equal(effectiveTier(lic({ tier: "ultra", expires_at: null }), NOW), "free");
  assert.equal(effectiveTier(lic({ tier: "pro", expires_at: "garbage" }), NOW), "free");
});

test("token expiry is now + TTL, capped at the plan's end", () => {
  const ttl = 7;
  assert.equal(tokenExpiry(lic(), NOW, ttl), (NOW + 7 * DAY) / 1000);
  const longPlan = lic({ tier: "pro", expires_at: new Date(NOW + 20 * DAY).toISOString() });
  assert.equal(tokenExpiry(longPlan, NOW, ttl), (NOW + 7 * DAY) / 1000);
  const endingPlan = lic({ tier: "pro", expires_at: new Date(NOW + 2 * DAY).toISOString() });
  assert.equal(tokenExpiry(endingPlan, NOW, ttl), (NOW + 2 * DAY) / 1000);
  const lapsed = lic({ tier: "pro", expires_at: new Date(NOW - DAY).toISOString() });
  assert.equal(tokenExpiry(lapsed, NOW, ttl), (NOW + 7 * DAY) / 1000);
});

test("device changes left resets after the window", () => {
  assert.equal(deviceChangesLeft(lic(), NOW, 2, 30), 2);
  const used = lic({ device_changes: 2, device_window_start: new Date(NOW - 10 * DAY).toISOString() });
  assert.equal(deviceChangesLeft(used, NOW, 2, 30), 0);
  const old = lic({ device_changes: 2, device_window_start: new Date(NOW - 30 * DAY).toISOString() });
  assert.equal(deviceChangesLeft(old, NOW, 2, 30), 2);
  assert.equal(deviceChangesLeft(used, NOW, 0, 30), null);
});

test("config defaults and validation", () => {
  const cfg = loadConfig(() => undefined);
  assert.equal(cfg.tokenTtlDays, 7);
  assert.equal(cfg.planDays, 30);
  assert.equal(cfg.deviceChangesPerWindow, 2);
  assert.equal(cfg.privateKey, null);
  assert.equal(cfg.payos, null);
  assert.equal(cfg.lemon, null);
  assert.throws(() => loadConfig((k) => (k === "TOKEN_TTL_DAYS" ? "31" : undefined)));
  assert.throws(() => loadConfig((k) => (k === "CHECKOUT_RETURN_URL" ? "http://x" : undefined)));
  // A malformed key disables signing instead of crashing every route.
  assert.equal(loadConfig((k) => (k === "CHOTTO_ED25519_PRIVATE_KEY" ? "abc" : undefined)).privateKey, null);
  const partialPayos = loadConfig((k) => (k === "PAYOS_CLIENT_ID" ? "x" : undefined));
  assert.equal(partialPayos.payos, null);
});
