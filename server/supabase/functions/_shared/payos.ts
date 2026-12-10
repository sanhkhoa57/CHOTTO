// payOS (VietQR) payment links + webhook signature.
// Signature rules follow payOS's official SDK (sortObjDataByKey +
// convertObjToQueryStr): keys sorted, `key=value` joined by `&`, undefined keys
// dropped, null/"null"/"undefined" become "", arrays JSON-encoded with sorted keys.

import { hexEqual, hmacSha256Hex } from "./hmac.ts";

export interface PayosConfig {
  clientId: string;
  apiKey: string;
  checksumKey: string;
  apiBase: string;
}

function sortKeys(obj: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const k of Object.keys(obj).sort()) out[k] = obj[k];
  return out;
}

export function payosSignString(data: Record<string, unknown>): string {
  const sorted = sortKeys(data);
  return Object.keys(sorted)
    .filter((k) => sorted[k] !== undefined)
    .map((k) => {
      let value: unknown = sorted[k];
      if (Array.isArray(value)) {
        // The SDK runs sortObjDataByKey (Object.keys + sort) on every element:
        // a number becomes {}, a string {"0":"a",...}, null/undefined throw.
        value = JSON.stringify(
          value.map((v) => {
            if (v === null || v === undefined) throw new Error("payOS: null array element");
            return sortKeys(Object(v) as Record<string, unknown>);
          }),
        );
      }
      if (value === null || value === undefined || value === "null" || value === "undefined") {
        value = "";
      }
      return `${k}=${String(value)}`;
    })
    .join("&");
}

export async function payosSign(data: Record<string, unknown>, checksumKey: string): Promise<string> {
  return await hmacSha256Hex(checksumKey, payosSignString(data));
}

export interface PayosPaid {
  orderCode: string;
  amount: number;
  currency: string;
}

export type PayosWebhook =
  | { kind: "invalid" }
  | { kind: "ignored" }
  | { kind: "paid"; paid: PayosPaid };

/** Verifies and reads a payOS webhook body. Only a signed, successful payment is "paid". */
export async function readPayosWebhook(body: unknown, checksumKey: string): Promise<PayosWebhook> {
  if (body === null || typeof body !== "object") return { kind: "invalid" };
  const b = body as Record<string, unknown>;
  const data = b.data;
  const signature = b.signature;
  if (data === null || typeof data !== "object" || Array.isArray(data) || typeof signature !== "string") {
    return { kind: "invalid" };
  }
  const d = data as Record<string, unknown>;
  let expected: string;
  try {
    expected = await payosSign(d, checksumKey);
  } catch {
    return { kind: "invalid" };
  }
  if (!hexEqual(expected, signature)) return { kind: "invalid" };
  // `data.code` is inside the signed part; the outer `code`/`success` are not.
  if (d.code !== "00") return { kind: "ignored" };
  const orderCode = d.orderCode;
  const amount = d.amount;
  if (
    (typeof orderCode !== "number" && typeof orderCode !== "string") ||
    typeof amount !== "number" || !Number.isSafeInteger(amount)
  ) {
    return { kind: "ignored" };
  }
  return {
    kind: "paid",
    paid: {
      orderCode: String(orderCode),
      amount,
      currency: typeof d.currency === "string" && d.currency ? d.currency : "VND",
    },
  };
}

export interface PayosLinkRequest {
  orderCode: number;
  amount: number;
  description: string;
  returnUrl: string;
  cancelUrl: string;
}

/** Creates a payment link; returns its checkout URL. */
export async function createPayosLink(
  cfg: PayosConfig,
  req: PayosLinkRequest,
  fetchFn: typeof fetch,
): Promise<string> {
  const signature = await payosSign(
    {
      amount: req.amount,
      cancelUrl: req.cancelUrl,
      description: req.description,
      orderCode: req.orderCode,
      returnUrl: req.returnUrl,
    },
    cfg.checksumKey,
  );
  const res = await fetchFn(`${cfg.apiBase}/v2/payment-requests`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-client-id": cfg.clientId,
      "x-api-key": cfg.apiKey,
    },
    body: JSON.stringify({ ...req, signature }),
  });
  const json = await res.json().catch(() => null) as
    | { code?: string; data?: { checkoutUrl?: unknown } }
    | null;
  const url = json?.data?.checkoutUrl;
  if (!res.ok || json?.code !== "00" || typeof url !== "string" || !url.startsWith("https://")) {
    throw new Error(`payOS create link failed (${res.status}, code ${json?.code ?? "?"})`);
  }
  return url;
}
