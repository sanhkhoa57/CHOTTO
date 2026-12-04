// @ts-check
/**
 * Tầng 2.5 (như ``Engine._tier25`` + ``combine_ml`` của ``chotto/engine.py`` và ``Tier25.kt``):
 * điểm model ML và luật trang tự dựng trên nền tảng uy tín. Điểm số dùng đúng giá trị mặc định của
 * Desktop (``config.py``, khóa ``ml_*``, chế độ host-only ``"soft"``).
 * @module engine/tier25
 */

import { applicable, parse, platformRule } from "./ml_features.js";
import { roundHalfEven } from "./util.js";

const STRONG = 45;
const MODERATE = 30;
const HOST_ONLY_SOFT = 15;
const CONFIRM = 12;
const NAMED_TENANT_PLATFORMS = new Set(["sites.google.com"]);
const BRAND_CODES = new Set(["combosquat", "homoglyph", "typosquat", "brand_in_path"]);

/**
 * @typedef {import("./tier2.js").Signal} Signal
 * @typedef {import("./tier2.js").Tier2Result} Analysis
 * @typedef {import("./url_model.js").UrlModel} UrlModel
 */

/**
 * ``max(base + min(ml, cap), ml)``: sàn điểm khi Tầng 2 chưa thấy gì, chỉ bù thêm tối đa ``cap`` khi đã nghi ngờ.
 * @param {number} base
 * @param {number} ml
 * @param {number} [cap]
 * @returns {number}
 */
export function combine(base, ml, cap = CONFIRM) {
  const b = Math.max(0, Math.min(100, base));
  if (ml <= 0) return b;
  return Math.min(100, Math.max(b + Math.min(ml, cap), ml));
}

/**
 * @param {Analysis} analysis
 * @param {UrlModel} model
 * @returns {{extra: Signal | null, dropped: Set<string>, points: number, prob: number}}
 */
function rate(analysis, model) {
  const href = analysis.final.href;
  const parts = parse(href);
  const onPlatform = parts.platformKind.length > 0;
  const namedTenant = parts.platformKind === "subdomain" || NAMED_TENANT_PLATFORMS.has(parts.platform);
  const hostOnly = (parts.path === "" || parts.path === "/") && parts.query === "";
  const rule = platformRule(href);
  /** @type {Signal | null} */
  const extra = rule ? { code: "platform_abuse", points: rule.points, reason: rule.reason, brand: "" } : null;
  /** @type {Set<string>} */
  const none = new Set();

  if (
    (analysis.trusted && !namedTenant)
    || analysis.signals.some((s) => s.code === "shortener")
    || !applicable(href)
  ) {
    return { extra, dropped: none, points: 0, prob: 0.0 };
  }

  let prob = 0.0;
  try {
    prob = model.score(href);
  } catch (error) {
    console.warn("CHOTTO: Tầng 2.5 chấm điểm lỗi, bỏ qua model", error);
    return { extra, dropped: none, points: 0, prob: 0.0 };
  }
  if (prob >= model.fpr001) return { extra, dropped: none, points: STRONG, prob };
  if (prob >= model.fpr01) return { extra, dropped: none, points: hostOnly ? HOST_ONLY_SOFT : MODERATE, prob };
  // Trang trên nền tảng mà model thấy sạch: bỏ dấu hiệu free_hosting (bắn vào cả trang sạch).
  return { extra, dropped: onPlatform && rule === null ? new Set(["free_hosting"]) : none, points: 0, prob };
}

/**
 * Áp Tầng 2.5 lên kết quả Tầng 2. ``model`` là ``null`` (tắt hoặc không nạp được) thì giữ nguyên.
 * @param {Analysis} analysis
 * @param {UrlModel | null} model
 * @returns {{score: number, rulesScore: number, signals: Signal[]}}
 */
export function apply(analysis, model) {
  if (model === null) {
    return { score: analysis.score, rulesScore: analysis.score, signals: analysis.signals.map((s) => ({ ...s })) };
  }
  let raw;
  try {
    raw = rate(analysis, model);
  } catch (error) {
    console.warn("CHOTTO: Tầng 2.5 lỗi, quay về Tầng 2", error);
    return { score: analysis.score, rulesScore: analysis.score, signals: analysis.signals.map((s) => ({ ...s })) };
  }

  let extra = raw.extra;
  const dropped = new Set(raw.dropped);
  // Luật nền tảng và dấu hiệu mạo danh cùng nói về một thương hiệu giả: chỉ giữ bên điểm cao hơn.
  const brand = analysis.signals.filter((s) => BRAND_CODES.has(s.code) && !dropped.has(s.code));
  if (extra !== null && brand.length > 0) {
    let maxBrand = -Infinity;
    for (const s of brand) if (s.points > maxBrand) maxBrand = s.points;
    if (extra.points >= maxBrand) {
      for (const s of brand) dropped.add(s.code);
    } else {
      extra = null;
    }
  }

  /** @type {Signal[]} */
  const signals = analysis.signals.filter((s) => !dropped.has(s.code)).map((s) => ({ ...s }));
  if (extra !== null) signals.push(extra);

  let baseSum = 0;
  for (const s of signals) baseSum += s.points;
  const base = Math.max(0, Math.min(100, baseSum));
  const score = combine(base, raw.points);
  if (score > base) {
    const word = raw.points >= STRONG ? "rất giống" : "có nét giống";
    const percent = roundHalfEven(raw.prob * 100);
    signals.push({
      code: "ml",
      points: score - base,
      reason: `Bộ phân tích AI cục bộ của CHOTTO thấy link này ${word} link lừa đảo (${percent}%)`,
      brand: "",
    });
  }
  return { score, rulesScore: analysis.score, signals };
}
