// @ts-check
/**
 * Port 1-1 của ``chotto/ml/url_features.py`` (feature cho model Tầng 2.5).
 * Python đếm theo CODE POINT, không phải UTF-16, nên mọi độ dài ở đây cũng đếm theo code point.
 * @module engine/ml_features
 */

import * as lists from "./ml_lists.js";
import { parseUrl } from "./url.js";
import { unquote } from "./util.js";

/**
 * @typedef {object} Parts
 * @property {string} raw
 * @property {string} host
 * @property {number | null} port
 * @property {string} path
 * @property {string} query
 * @property {string} fragment
 * @property {string} reg
 * @property {string} platformKind
 * @property {string} platform
 * @property {string} tenant
 */

/**
 * @typedef {object} PlatformRule
 * @property {number} points
 * @property {string} reason
 */

/** @typedef {{dist: number, exact: boolean, brand: string}} BrandMatch */

const NO_MATCH = Object.freeze(/** @type {BrandMatch} */ ({ dist: 1.0, exact: false, brand: "" }));
const SPLIT_RE = /[^a-z0-9]+/;
const NOT_ALNUM_RE = /[^a-z0-9]/g;
const IPV4_RE = /^\p{Nd}{1,3}(\.\p{Nd}{1,3}){3}$/u;
const HEX_RUN_RE = /[0-9a-f]{16,}/;
const DECIMAL_DIGIT_RE = /^\p{Nd}$/u;
const LETTER_RE = /^\p{L}$/u;
const VOWELS = "aeiouy";
const DELEET_FROM = "013457@$";
const DELEET_TO = "oleastas";
const SPECIAL_CHARS = new Set([..."~_=&!*$;,+"]);
const PY_WHITESPACE = "\\t\\n\\x0b\\x0c\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
const PY_STRIP_RE = new RegExp(`^[${PY_WHITESPACE}]+|[${PY_WHITESPACE}]+$`, "g");
const SCHEME_CHAR_RE = /^[A-Za-z0-9+\-.]+$/;

/** @type {Map<string, string>} */
const VI_MAP = new Map();
for (let i = 0; i < lists.VI_FROM.length; i += 1) VI_MAP.set(lists.VI_FROM[i], lists.VI_TO[i]);

/** @type {Map<string, string>} */
const DELEET_MAP = new Map();
for (let i = 0; i < DELEET_FROM.length; i += 1) DELEET_MAP.set(DELEET_FROM[i], DELEET_TO[i]);

/** @type {Array<{brand: string, len: number, cap: number, charSet: string[]}>} */
const FUZZY_BRANDS = lists.BRANDS
  .filter((brand) => brand.length > 5 && !lists.TOKEN_ONLY_BRANDS.has(brand))
  .map((brand) => ({
    brand,
    len: brand.length,
    cap: brand.length <= 9 ? 2 : 3,
    charSet: [...new Set(brand)],
  }));

// ---- Tiện ích kiểu Python ------------------------------------------------------------------

/**
 * Danh sách code point của ``s``.
 * @param {string} s
 * @returns {number[]}
 */
function cps(s) {
  /** @type {number[]} */
  const out = [];
  for (let i = 0; i < s.length; ) {
    const c = /** @type {number} */ (s.codePointAt(i));
    out.push(c);
    i += c > 0xFFFF ? 2 : 1;
  }
  return out;
}

/**
 * Số code point của ``s``.
 * @param {string} s
 * @returns {number}
 */
function cpLen(s) {
  let n = 0;
  for (let i = 0; i < s.length; ) {
    const c = /** @type {number} */ (s.codePointAt(i));
    n += 1;
    i += c > 0xFFFF ? 2 : 1;
  }
  return n;
}

/**
 * Lấy tối đa ``n`` code point đầu của ``s``.
 * @param {string} s
 * @param {number} n
 * @returns {string}
 */
function cpTake(s, n) {
  let i = 0;
  let seen = 0;
  while (i < s.length && seen < n) {
    const c = /** @type {number} */ (s.codePointAt(i));
    i += c > 0xFFFF ? 2 : 1;
    seen += 1;
  }
  return s.slice(0, i);
}

/** @param {string} s */
function pyStrip(s) {
  return s.replace(PY_STRIP_RE, "");
}

/**
 * ``str.isdigit`` của Python: chữ số thập phân và các chữ số trên/dưới dòng, khoanh tròn.
 * @param {number} c
 * @returns {boolean}
 */
function isPyDigit(c) {
  if (c >= 0x30 && c <= 0x39) return true;
  if (
    c === 0xB2 || c === 0xB3 || c === 0xB9 || c === 0x2070
    || (c >= 0x2074 && c <= 0x2079) || (c >= 0x2080 && c <= 0x2089)
    || (c >= 0x2460 && c <= 0x2468) || (c >= 0x2474 && c <= 0x247C)
    || (c >= 0x2488 && c <= 0x2490) || c === 0x24EA || (c >= 0x24F5 && c <= 0x24FD)
    || c === 0x24FF || (c >= 0x2776 && c <= 0x277E) || (c >= 0x2780 && c <= 0x2788)
    || (c >= 0x278A && c <= 0x2792)
  ) return true;
  return c > 0x7F && DECIMAL_DIGIT_RE.test(String.fromCodePoint(c));
}

/** @param {string} s */
function digits(s) {
  let n = 0;
  for (const c of cps(s)) if (isPyDigit(c)) n += 1;
  return n;
}

/**
 * @param {string} s
 * @param {string} ch
 */
function countChar(s, ch) {
  let n = 0;
  for (let i = 0; i < s.length; i += 1) if (s[i] === ch) n += 1;
  return n;
}

/** @param {string} s */
function fold(s) {
  const text = unquote(s).toLowerCase();
  let out = "";
  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i];
    out += VI_MAP.get(ch) ?? ch;
  }
  return out;
}

/** @param {string} s */
function squash(s) {
  return s.replace(NOT_ALNUM_RE, "");
}

/** @param {string} s */
function deleet(s) {
  let out = "";
  for (let i = 0; i < s.length; i += 1) {
    const ch = s[i];
    out += DELEET_MAP.get(ch) ?? ch;
  }
  return out;
}

/** @param {string} s */
function entropy(s) {
  if (!s) return 0.0;
  const chars = cps(s);
  /** @type {Map<number, number>} */
  const counts = new Map();
  for (const c of chars) counts.set(c, (counts.get(c) ?? 0) + 1);
  let sum = 0.0;
  for (const c of counts.values()) {
    const p = c / chars.length;
    sum += p * Math.log2(p);
  }
  return -sum;
}

/**
 * Khoảng cách sửa nhỏ nhất giữa ``brand`` và mọi chuỗi con của ``t`` (Sellers), dừng sớm khi > cap.
 * @param {string} brand
 * @param {string} t
 * @param {number} cap
 * @returns {number}
 */
function substringDistance(brand, t, cap) {
  let prev = new Int32Array(t.length + 1);
  let cur = new Int32Array(t.length + 1);
  for (let i = 1; i <= brand.length; i += 1) {
    cur[0] = i;
    let rowMin = i;
    const bCh = brand.charCodeAt(i - 1);
    for (let j = 1; j <= t.length; j += 1) {
      let v = prev[j - 1] + (bCh !== t.charCodeAt(j - 1) ? 1 : 0);
      if (prev[j] + 1 < v) v = prev[j] + 1;
      if (cur[j - 1] + 1 < v) v = cur[j - 1] + 1;
      cur[j] = v;
      if (v < rowMin) rowMin = v;
    }
    if (rowMin > cap) return cap + 1;
    const swap = prev;
    prev = cur;
    cur = swap;
  }
  let best = prev[0];
  for (let j = 1; j < prev.length; j += 1) if (prev[j] < best) best = prev[j];
  return best;
}

/**
 * @param {string} t
 * @returns {BrandMatch}
 */
function tokenFuzzy(t) {
  let best = 1.0;
  let which = "";
  const chars = new Set(t);
  for (const item of FUZZY_BRANDS) {
    if (t.length < item.len - 1) continue;
    let missing = 0;
    for (const ch of item.charSet) {
      if (!chars.has(ch)) {
        missing += 1;
        if (missing > item.cap) break;
      }
    }
    if (missing > item.cap) continue;
    const d = substringDistance(item.brand, t, item.cap);
    if (d <= item.cap && d / item.len < best) {
      best = d / item.len;
      which = item.brand;
    }
  }
  return { dist: best, exact: false, brand: which };
}

/**
 * @param {string} text
 * @returns {BrandMatch}
 */
function brandMatch(text) {
  if (!text) return NO_MATCH;
  const squashed = squash(text);
  const deleetedSquashed = deleet(squashed);
  /** @type {Set<string>} */
  const all = new Set();
  for (const part of text.split(SPLIT_RE)) if (part) all.add(part);
  for (const brand of lists.BRANDS) {
    if (lists.TOKEN_ONLY_BRANDS.has(brand)) {
      if (all.has(brand)) return { dist: 0.0, exact: true, brand };
    } else if (squashed.includes(brand) || deleetedSquashed.includes(brand)) {
      return { dist: 0.0, exact: true, brand };
    }
  }
  /** @type {Set<string>} */
  const tokens = new Set();
  for (const t of all) if (t.length >= 4 && t.length <= 40) tokens.add(t);
  for (const t of [...tokens]) tokens.add(deleet(t));
  /** @type {BrandMatch} */
  let best = NO_MATCH;
  for (const t of tokens) {
    const m = tokenFuzzy(t);
    if (m.dist < best.dist) best = m;
  }
  return best;
}

/**
 * @param {string} text
 * @param {readonly string[]} words
 */
function countKeywords(text, words) {
  let n = 0;
  for (const w of words) if (text.includes(w)) n += 1;
  return n;
}

/** @param {string} s */
function consonantRun(s) {
  let run = 0;
  let best = 0;
  for (const ch of s) {
    const isAsciiLetter = (ch >= "a" && ch <= "z") || (ch >= "A" && ch <= "Z");
    const isLetter = isAsciiLetter || (ch.charCodeAt(0) > 0x7F && LETTER_RE.test(ch));
    if (isLetter && !VOWELS.includes(ch)) {
      run += 1;
      if (run > best) best = run;
    } else {
      run = 0;
    }
  }
  return best;
}

// ---- Tách URL (như urllib.parse.urlsplit) --------------------------------------------------

/**
 * @param {string} netloc
 * @returns {boolean}
 */
function bracketsValid(netloc) {
  const hostPort = netloc.slice(netloc.lastIndexOf("@") + 1);
  const open = hostPort.indexOf("[");
  let host = "";
  if (open >= 0) {
    if (open > 0) return false;
    const rest = hostPort.slice(1);
    const close = rest.indexOf("]");
    host = close < 0 ? rest : rest.slice(0, close);
    const port = close < 0 ? "" : rest.slice(close + 1);
    if (port && !port.startsWith(":")) return false;
  } else {
    const idx = hostPort.indexOf(":");
    host = idx < 0 ? hostPort : hostPort.slice(0, idx);
  }
  if (host.startsWith("v") || host.startsWith("V")) return /^[vV][a-fA-F0-9]+\..+$/.test(host);
  const pct = host.indexOf("%");
  const address = pct < 0 ? host : host.slice(0, pct);
  if (!address.includes(":")) return false;
  try {
    parseUrl(`http://[${address}]/`);
    return true;
  } catch {
    return false;
  }
}

/**
 * @param {string} input
 * @returns {{netloc: string, path: string, query: string, fragment: string} | null}
 */
function urlsplit(input) {
  let start = 0;
  while (start < input.length && input.charCodeAt(start) <= 0x20) start += 1;
  let url = input.slice(start).replace(/[\t\r\n]/g, "");
  const colon = url.indexOf(":");
  if (
    colon > 0
    && url.charCodeAt(0) < 128
    && ((url[0] >= "A" && url[0] <= "Z") || (url[0] >= "a" && url[0] <= "z"))
    && SCHEME_CHAR_RE.test(url.slice(0, colon))
  ) {
    url = url.slice(colon + 1);
  }
  let netloc = "";
  if (url.startsWith("//")) {
    let end = url.length;
    for (const c of ["/", "?", "#"]) {
      const i = url.indexOf(c, 2);
      if (i >= 0 && i < end) end = i;
    }
    netloc = url.slice(2, end);
    url = url.slice(end);
    if (netloc.includes("[") !== netloc.includes("]")) return null;
    if (netloc.includes("[") && !bracketsValid(netloc)) return null;
  }
  let fragment = "";
  let query = "";
  const hash = url.indexOf("#");
  if (hash >= 0) {
    fragment = url.slice(hash + 1);
    url = url.slice(0, hash);
  }
  const question = url.indexOf("?");
  if (question >= 0) {
    query = url.slice(question + 1);
    url = url.slice(0, question);
  }
  let hasNonAscii = false;
  for (let i = 0; i < netloc.length; i += 1) {
    if (netloc.charCodeAt(i) > 127) {
      hasNonAscii = true;
      break;
    }
  }
  if (hasNonAscii) {
    const n = netloc.replace(/[@:#?]/g, "");
    const normalized = n.normalize("NFKC");
    if (n !== normalized && /[/?#@:]/.test(normalized)) return null;
  }
  return { netloc, path: url, query, fragment };
}

/**
 * ``[hostname, port]`` của netloc; ``null`` nếu cổng hỏng (Python ném ValueError).
 * @param {string} netloc
 * @returns {[string, number | null] | null}
 */
function hostPort(netloc) {
  const info = netloc.slice(netloc.lastIndexOf("@") + 1);
  const open = info.indexOf("[");
  let host = "";
  let port = "";
  if (open >= 0) {
    const bracketed = info.slice(open + 1);
    const close = bracketed.indexOf("]");
    host = close < 0 ? bracketed : bracketed.slice(0, close);
    const after = close < 0 ? "" : bracketed.slice(close + 1);
    const colon = after.indexOf(":");
    port = colon < 0 ? "" : after.slice(colon + 1);
  } else {
    const colon = info.indexOf(":");
    host = colon < 0 ? info : info.slice(0, colon);
    port = colon < 0 ? "" : info.slice(colon + 1);
  }
  const pct = host.indexOf("%");
  const lowered = pct < 0 ? host.toLowerCase() : `${host.slice(0, pct).toLowerCase()}%${host.slice(pct + 1)}`;
  if (!port) return [lowered, null];
  if (!/^[0-9]+$/.test(port)) return null;
  const trimmed = port.replace(/^0+/, "");
  if (trimmed.length > 5) return null;
  const num = trimmed ? Number.parseInt(trimmed, 10) : 0;
  return num > 65535 ? null : [lowered, num];
}

/** @param {string} host */
function registeredDomain(host) {
  const labels = host.split(".");
  if (labels.length <= 2 || IPV4_RE.test(host)) return host;
  const last2 = labels.slice(-2).join(".");
  const last3 = labels.slice(-3).join(".");
  if (lists.SUBDOMAIN_PLATFORMS.has(last3)) return labels.length >= 4 ? labels.slice(-4).join(".") : host;
  if (lists.MULTI_SUFFIXES.has(last2) || lists.SUBDOMAIN_PLATFORMS.has(last2)) return last3;
  return last2;
}

/**
 * @param {string} host
 * @returns {[string, string]}
 */
function platformOf(host) {
  for (const p of lists.SUBDOMAIN_PLATFORMS) {
    if (host.endsWith(`.${p}`)) return ["subdomain", p];
  }
  if (lists.PATH_PLATFORMS.has(host)) return ["path", host];
  if (host.startsWith("www.") && lists.PATH_PLATFORMS.has(host.slice(4))) return ["path", host.slice(4)];
  return ["", ""];
}

/**
 * @param {string} url
 * @returns {Parts}
 */
export function parse(url) {
  let raw = pyStrip(url);
  if (!cpTake(raw, 12).includes("://")) raw = `http://${raw}`;
  let split = urlsplit(raw);
  let hp = split ? hostPort(split.netloc) : null;
  if (split === null || hp === null) {
    split = { netloc: "invalid", path: "/", query: "", fragment: "" };
    hp = ["", null];
  }
  const host = hp[0].replace(/\.+$/, "").toLowerCase();
  const path = split.path || "/";
  const [platformKind, platform] = platformOf(host);
  const segments = path.split("/").filter(Boolean);
  let tenant = "";
  if (platformKind === "subdomain") {
    tenant = host.slice(0, host.length - platform.length - 1);
  } else if (platformKind === "path") {
    let own = segments.slice(0, lists.PATH_PLATFORMS.get(platform) ?? 0);
    if (platform === "sites.google.com" && own[0] === "view") own = own.slice(1);
    if (platform === "docs.google.com" && (own[0] === "forms" || own[0] === "document" || own[0] === "presentation")) {
      own = segments.slice(1, 4);
    }
    tenant = own.join(" ");
  }
  const reg = host ? registeredDomain(host) : "";
  return { raw, host, port: hp[1], path, query: split.query, fragment: split.fragment, reg, platformKind, platform, tenant };
}

/**
 * ``false`` với link chỉ là mã định danh / rút gọn (zalo.me/..., bit.ly/...): model không chấm.
 * @param {string} url
 * @returns {boolean}
 */
export function applicable(url) {
  const host = parse(url).host;
  const bare = host.startsWith("www.") ? host.slice(4) : host;
  return !lists.NO_SCORE_HOSTS.has(bare);
}

// ---- Feature -------------------------------------------------------------------------------

/**
 * Trích 59 đặc trưng số (float64) của URL.
 * @param {string} url
 * @returns {number[]}
 */
export function extract(url) {
  const p = parse(url);
  const { host, reg, path, query } = p;
  const sep = p.raw.indexOf("://");
  const raw = sep >= 0 ? p.raw.slice(sep + 3) : p.raw;
  const foldedUrl = fold(raw);
  const labels = host ? host.split(".") : [];
  const tld = labels.length ? labels[labels.length - 1] : "";
  const dotIdx = reg.indexOf(".");
  const regLabel = !reg ? "" : (dotIdx < 0 ? reg : reg.slice(0, dotIdx));
  const sub = host.endsWith(`.${reg}`) ? host.slice(0, host.length - reg.length - 1) : "";
  const isIp = IPV4_RE.test(host) || host.startsWith("[");

  const outsideFolded = fold(`${sub} ${path} ${query}`);
  const outside = squash(outsideFolded);
  const outsideBrand = brandMatch(outsideFolded);
  const regSquashed = squash(regLabel);
  const regBrand = !p.platformKind ? brandMatch(regLabel) : NO_MATCH;

  const tokens = foldedUrl.split(SPLIT_RE).filter(Boolean);
  let maxTokLen = 0;
  for (const t of tokens) if (t.length > maxTokLen) maxTokLen = t.length;

  const tenant = fold(p.tenant);
  const tenantSquashed = squash(tenant);
  let tenantLetterCount = 0;
  let tenantVowelCount = 0;
  for (const ch of tenantSquashed) {
    const isAsciiLetter = (ch >= "a" && ch <= "z") || (ch >= "A" && ch <= "Z");
    const isLetter = isAsciiLetter || (ch.charCodeAt(0) > 0x7F && LETTER_RE.test(ch));
    if (isLetter) {
      tenantLetterCount += 1;
      if (VOWELS.includes(ch)) tenantVowelCount += 1;
    }
  }
  const tenantBrand = tenantSquashed ? brandMatch(tenant) : NO_MATCH;
  const tenantVi = countKeywords(tenantSquashed, lists.LURE_VI);
  const tenantEn = countKeywords(tenantSquashed, lists.LURE_EN);
  const n = Math.max(cpLen(raw), 1);

  const qIdx = raw.indexOf("?");
  const beforeQ = qIdx < 0 ? raw : raw.slice(0, qIdx);
  let hasNonAsciiRaw = false;
  let specialCount = 0;
  for (let i = 0; i < raw.length; i += 1) {
    if (raw.charCodeAt(i) > 127) hasNonAsciiRaw = true;
    if (SPECIAL_CHARS.has(raw[i])) specialCount += 1;
  }
  const lowerPath = path.toLowerCase();
  const hasSuspExt = lists.SUSP_EXT.some((ext) => lowerPath.endsWith(ext));
  const spIdx = p.tenant.indexOf(" ");
  const firstTenantPart = spIdx < 0 ? p.tenant : p.tenant.slice(0, spIdx);

  /** @param {boolean} x */
  const b = (x) => (x ? 1.0 : 0.0);

  const f = [
    cpLen(raw), cpLen(host), cpLen(path), cpLen(query), cpLen(p.fragment),
    path.split("/").filter(Boolean).length, query.split("&").filter(Boolean).length,
    countChar(host, "."), countChar(host, "-"), digits(host), Math.max(labels.length - 2, 0),
    b(isIp), b(p.port !== null && p.port !== 0),
    b(beforeQ.includes("@")), b(path.includes("//")),
    b(host.includes("xn--")), b(hasNonAsciiRaw),
    countChar(raw, "%"), digits(raw) / n,
    specialCount, entropy(host), entropy(path),
    maxTokLen, b(HEX_RUN_RE.test(foldedUrl)),
    b(hasSuspExt),
    b(lists.RISKY_TLDS.has(tld)), b(tld === "vn"), cpLen(tld),
    b(lists.SHORTENERS.has(host)), b(host.startsWith("www.")),
    countKeywords(outside, lists.LURE_VI), countKeywords(outside, lists.LURE_EN),
    outsideBrand.dist, b(outsideBrand.exact),
    b(outsideBrand.exact && !regSquashed.includes(outsideBrand.brand)),
    b(regBrand.exact),
    cpLen(regLabel), countChar(regLabel, "-"), digits(regLabel), entropy(regLabel),
    regBrand.dist,
    countKeywords(regSquashed, lists.LURE_VI) + countKeywords(regSquashed, lists.LURE_EN),
    b(regBrand.exact && regBrand.brand !== regSquashed),
    b(p.platformKind.length > 0), b(p.platformKind === "path"),
    b(lists.FORM_HOSTS.has(p.platform)),
    cpLen(tenantSquashed), tenant.split(SPLIT_RE).filter(Boolean).length, countChar(tenant, "-"),
    digits(tenantSquashed), entropy(tenantSquashed), consonantRun(tenantSquashed),
    tenantLetterCount === 0 ? 0.0 : tenantVowelCount / tenantLetterCount,
    tenantVi, tenantEn, tenantBrand.dist, b(tenantBrand.exact),
    b(p.platform === "sites.google.com" && firstTenantPart.includes(".")),
    b(tenantVi + tenantEn > 0 && tenantBrand.dist <= 0.34),
  ];
  if (f.length !== lists.FEATURE_COUNT) throw new Error(`Sai số lượng feature: ${f.length}`);
  return f;
}

/**
 * Luật cứng cho trang tự dựng trên nền tảng uy tín (``url_features.platform_rule``).
 * @param {string} url
 * @returns {PlatformRule | null}
 */
export function platformRule(url) {
  const p = parse(url);
  if (!p.platform || !p.tenant) return null;
  const tenant = fold(p.tenant);
  const squashed = squash(tenant);
  const m = brandMatch(tenant);
  const lure = [
    ...lists.LURE_VI.filter((w) => squashed.includes(w)),
    ...lists.LURE_EN.filter((w) => squashed.includes(w)),
  ];
  if (m.brand && m.dist <= 0.34 && lure.length > 0) {
    const kind = m.exact ? "trùng tên" : "viết gần giống";
    return {
      points: 60,
      reason: `Trang tự dựng trên ${p.platform} ${kind} '${m.brand}' kèm từ khoá '${lure[0]}': dấu hiệu giả mạo thương hiệu`,
    };
  }
  if (m.brand && m.dist > 0 && m.dist <= 0.34) {
    return {
      points: 35,
      reason: `Trang tự dựng trên ${p.platform} có tên gần giống '${m.brand}'`,
    };
  }
  if (lists.FORM_HOSTS.has(p.platform) && lure.length > 0) {
    return {
      points: 25,
      reason: `Biểu mẫu trên ${p.platform} kèm từ khoá '${lure[0]}'`,
    };
  }
  return null;
}

/**
 * Mã hóa URL thành dãy số cho char-CNN (``url_features.char_encode``).
 * @param {string} url
 * @param {number} maxLen
 * @returns {Int32Array}
 */
export function charEncode(url, maxLen) {
  let s = pyStrip(url);
  if (cpTake(s, 12).includes("://")) s = s.slice(s.indexOf("://") + 3);
  s = s.toLowerCase();
  if (s.startsWith("www.")) s = s.slice(4);
  let cut = s.length;
  for (const c of ["/", "?", "#"]) {
    const i = s.indexOf(c);
    if (i >= 0 && i < cut) cut = i;
  }
  if (cut === s.length || s[cut] !== "/") s = `${s.slice(0, cut)}/${s.slice(cut)}`;
  let chars = cps(s);
  if (chars.length > maxLen) {
    const head = Math.trunc((maxLen * 3) / 4);
    chars = chars.slice(0, head).concat(chars.slice(chars.length - (maxLen - head)));
  }
  const ids = new Int32Array(maxLen);
  for (let i = 0; i < chars.length; i += 1) {
    const c = chars[i];
    ids[i] = c >= 32 && c <= 126 ? c - 30 : 1;
  }
  return ids;
}
