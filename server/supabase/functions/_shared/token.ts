// Ed25519 license tokens, byte-identical to Launcher/license_crypto.sign_token():
//   <base64url(payload JSON)>.<base64url(Ed25519 signature over the ASCII payload_b64)>
// Payload JSON = Python json.dumps(sort_keys=True, separators=(",", ":"),
// ensure_ascii=True). tests/data/license_vectors.json pins both sides.

import type { Tier } from "./rules.ts";

export interface TokenClaims {
  uid: string;
  tier: Tier;
  mid: string;
  iat: number;
  exp: number;
}

// DER header of a PKCS#8 Ed25519 private key; the 32-byte seed follows.
const PKCS8_PREFIX = new Uint8Array([
  0x30, 0x2e, 0x02, 0x01, 0x00, 0x30, 0x05, 0x06, 0x03, 0x2b, 0x65, 0x70, 0x04, 0x22, 0x04, 0x20,
]);

export function b64uEncode(bytes: Uint8Array): string {
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function b64uDecode(text: string): Uint8Array {
  if (!/^[A-Za-z0-9_-]*$/.test(text)) throw new Error("invalid base64url");
  const b64 = text.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (text.length % 4)) % 4);
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

/** JSON string literal escaped the way Python's json.dumps(ensure_ascii=True) does. */
function pyJsonString(s: string): string {
  return JSON.stringify(s).replace(/[^\x20-\x7e]/g, (c) =>
    "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0")
  );
}

function intField(name: string, v: number): string {
  if (!Number.isSafeInteger(v)) throw new Error(`${name} must be an integer`);
  return String(v);
}

/** Canonical payload JSON (keys sorted: exp, iat, mid, tier, uid, v). */
export function canonicalPayload(c: TokenClaims): string {
  return `{"exp":${intField("exp", c.exp)},"iat":${intField("iat", c.iat)},` +
    `"mid":${pyJsonString(c.mid)},"tier":${pyJsonString(c.tier)},` +
    `"uid":${pyJsonString(c.uid)},"v":1}`;
}

/** Imports a base64url 32-byte Ed25519 seed (CHOTTO_ED25519_PRIVATE_KEY). */
export async function importSigningKey(seedB64u: string): Promise<CryptoKey> {
  const seed = b64uDecode(seedB64u.trim());
  if (seed.length !== 32) throw new Error("Ed25519 seed must be 32 bytes");
  const der = new Uint8Array(PKCS8_PREFIX.length + 32);
  der.set(PKCS8_PREFIX);
  der.set(seed, PKCS8_PREFIX.length);
  return await crypto.subtle.importKey("pkcs8", der, { name: "Ed25519" }, false, ["sign"]);
}

export async function signLicenseToken(key: CryptoKey, claims: TokenClaims): Promise<string> {
  const payloadB64 = b64uEncode(new TextEncoder().encode(canonicalPayload(claims)));
  const sig = await crypto.subtle.sign({ name: "Ed25519" }, key, new TextEncoder().encode(payloadB64));
  return `${payloadB64}.${b64uEncode(new Uint8Array(sig))}`;
}
