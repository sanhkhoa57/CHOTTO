import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { b64uDecode, b64uEncode, importSigningKey, signLicenseToken } from "../supabase/functions/_shared/token.ts";

const vectors = JSON.parse(
  readFileSync(new URL("../../tests/data/license_vectors.json", import.meta.url), "utf8"),
);

test("tokens are byte-identical to Python sign_token", async () => {
  const key = await importSigningKey(vectors.private_key_b64);
  assert.ok(vectors.cases.length >= 3);
  for (const c of vectors.cases) {
    const token = await signLicenseToken(key, { uid: c.uid, tier: c.tier, mid: c.mid, iat: c.iat, exp: c.exp });
    assert.equal(token, c.token, `case uid=${JSON.stringify(c.uid)}`);
  }
});

test("signature verifies with the published public key", async () => {
  const pub = await crypto.subtle.importKey("raw", b64uDecode(vectors.public_key_b64), { name: "Ed25519" }, false, [
    "verify",
  ]);
  const [payload, sig] = vectors.cases[0].token.split(".");
  const enc = new TextEncoder();
  assert.ok(await crypto.subtle.verify({ name: "Ed25519" }, pub, b64uDecode(sig), enc.encode(payload)));
  assert.ok(!(await crypto.subtle.verify({ name: "Ed25519" }, pub, b64uDecode(sig), enc.encode(payload + "x"))));
});

test("rejects bad seeds and non-integer claims", async () => {
  await assert.rejects(importSigningKey(b64uEncode(new Uint8Array(31))));
  await assert.rejects(importSigningKey("not base64!"));
  const key = await importSigningKey(vectors.private_key_b64);
  await assert.rejects(signLicenseToken(key, { uid: "u", tier: "pro", mid: "a".repeat(32), iat: 1.5, exp: 2 }));
});

test("base64url round trip", () => {
  const bytes = new Uint8Array([0, 251, 255, 62, 63, 1]);
  assert.deepEqual(b64uDecode(b64uEncode(bytes)), bytes);
  assert.ok(!b64uEncode(bytes).includes("="));
});
