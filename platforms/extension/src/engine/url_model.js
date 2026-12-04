// @ts-check
/**
 * Model Tầng 2.5 (LightGBM + char-CNN int8) chạy bằng JavaScript thuần, cùng phép tính với
 * ``chotto/ml/npmodel.py`` và ``UrlModel.kt``. Đọc file ``data/ml/chotto_url_model.bin`` do
 * ``tools/export_android_ml.py`` sinh.
 * @module engine/url_model
 */

import { charEncode, extract } from "./ml_features.js";
import { CHAR_VERSION, FEATURE_VERSION } from "./ml_lists.js";
import { roundHalfEven } from "./util.js";

const CLIP = 1e-6;

/**
 * @typedef {object} Trees
 * @property {Int32Array} feature
 * @property {Float32Array} threshold
 * @property {Int32Array} yes
 * @property {Int32Array} no
 * @property {Uint8Array} flags
 * @property {Float64Array} value
 * @property {Int32Array} roots
 * @property {number} base
 */

/**
 * @typedef {object} Conv
 * @property {number} k
 * @property {number} padL
 * @property {number} padR
 * @property {number} outCh
 * @property {number} scale
 * @property {Int16Array} w
 * @property {Float32Array} bias
 */

/**
 * @typedef {object} Dense
 * @property {number} rows
 * @property {number} cols
 * @property {number} scale
 * @property {Int16Array} w
 * @property {Float32Array} bias
 */

/**
 * @typedef {object} Cnn
 * @property {number} embScale
 * @property {number} dim
 * @property {Int16Array} emb
 * @property {Conv[]} convs
 * @property {Dense} fc1
 * @property {Dense} fc2
 */

/**
 * @param {number} z
 * @returns {number}
 */
function sigmoid(z) {
  if (z >= 0) return 1.0 / (1.0 + Math.exp(-z));
  const ez = Math.exp(z);
  return ez / (1.0 + ez);
}

/**
 * @param {Uint8Array} bytes
 * @returns {Promise<string>}
 */
async function sha256Hex(bytes) {
  const copy = new Uint8Array(bytes.byteLength);
  copy.set(bytes);
  const digest = await globalThis.crypto.subtle.digest("SHA-256", copy);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

/**
 * Đọc nhị phân little-endian an toàn với mọi alignment.
 * @param {ArrayBuffer} buffer
 */
function makeReader(buffer) {
  const view = new DataView(buffer);
  const u8 = new Uint8Array(buffer);
  let pos = 0;

  /** @param {number} need */
  function ensure(need) {
    if (pos + need > view.byteLength) throw new Error("file model bị cắt cụt");
  }

  return {
    get remaining() {
      return view.byteLength - pos;
    },
    readInt() {
      ensure(4);
      const v = view.getInt32(pos, true);
      pos += 4;
      return v;
    },
    readFloat() {
      ensure(4);
      const v = view.getFloat32(pos, true);
      pos += 4;
      return v;
    },
    readDouble() {
      ensure(8);
      const v = view.getFloat64(pos, true);
      pos += 8;
      return v;
    },
    /** @param {number} n */
    readUint8(n) {
      ensure(n);
      const out = u8.slice(pos, pos + n);
      pos += n;
      return out;
    },
    /** @param {number} n */
    readInt8(n) {
      ensure(n);
      const out = new Int8Array(n);
      for (let i = 0; i < n; i += 1) out[i] = view.getInt8(pos + i);
      pos += n;
      return out;
    },
    /** @param {number} n */
    readInts(n) {
      ensure(n * 4);
      const out = new Int32Array(n);
      for (let i = 0; i < n; i += 1) {
        out[i] = view.getInt32(pos, true);
        pos += 4;
      }
      return out;
    },
    /** @param {number} n */
    readFloats(n) {
      ensure(n * 4);
      const out = new Float32Array(n);
      for (let i = 0; i < n; i += 1) {
        out[i] = view.getFloat32(pos, true);
        pos += 4;
      }
      return out;
    },
    /** @param {number} n */
    readDoubles(n) {
      ensure(n * 8);
      const out = new Float64Array(n);
      for (let i = 0; i < n; i += 1) {
        out[i] = view.getFloat64(pos, true);
        pos += 8;
      }
      return out;
    },
  };
}

/**
 * ``DynamicQuantizeLinear`` + ``MatMulInteger`` + giải lượng tử của ONNX (float32 giống ``UrlModel.kt``).
 * @param {Float32Array} input
 * @param {Dense} d
 * @returns {Float32Array}
 */
function dense(input, d) {
  if (input.length !== d.rows) throw new Error(`Sai kích thước dense: ${input.length} != ${d.rows}`);
  let lo = 0;
  let hi = 0;
  for (let i = 0; i < input.length; i += 1) {
    const v = input[i];
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  const scale = Math.fround(Math.fround(hi - lo) / 255);
  const zero = scale === 0 ? 0 : Math.max(0, Math.min(255, roundHalfEven(Math.fround(0 - Math.fround(lo / scale)))));
  const q = new Int32Array(input.length);
  if (scale !== 0) {
    for (let i = 0; i < input.length; i += 1) {
      const qv = Math.max(0, Math.min(255, roundHalfEven(Math.fround(input[i] / scale)) + zero));
      q[i] = qv - zero;
    }
  }
  const acc = new Int32Array(d.cols);
  for (let r = 0; r < d.rows; r += 1) {
    const a = q[r];
    if (a === 0) continue;
    const base = r * d.cols;
    for (let c = 0; c < d.cols; c += 1) acc[c] += a * d.w[base + c];
  }
  const s = Math.fround(scale * d.scale);
  const out = new Float32Array(d.cols);
  for (let c = 0; c < d.cols; c += 1) out[c] = Math.fround(Math.fround(Math.fround(acc[c]) * s) + d.bias[c]);
  return out;
}

export class UrlModel {
  /**
   * @param {Trees} trees
   * @param {Cnn} cnn
   * @param {number} w
   * @param {number} charMaxLen
   * @param {number} fpr01
   * @param {number} fpr001
   */
  constructor(trees, cnn, w, charMaxLen, fpr01, fpr001) {
    this.trees = trees;
    this.cnn = cnn;
    this.w = w;
    this.charMaxLen = charMaxLen;
    this.fpr01 = fpr01;
    this.fpr001 = fpr001;
  }

  /**
   * Xác suất từ rừng cây LightGBM.
   * @param {string} url
   * @returns {number}
   */
  pTrees(url) {
    const x = Float32Array.from(extract(url));
    const { feature, threshold, yes, no, flags, value, roots, base } = this.trees;
    let sum = 0.0;
    for (let r = 0; r < roots.length; r += 1) {
      let node = roots[r];
      let steps = 0;
      while ((flags[node] & 1) === 0) {
        const v = x[feature[node]];
        const goYes = v <= threshold[node] || (Number.isNaN(v) && (flags[node] & 2) !== 0);
        node = goYes ? yes[node] : no[node];
        steps += 1;
        if (steps >= 4096) throw new Error("cây không kết thúc");
      }
      sum += value[node];
    }
    return sigmoid(base + sum);
  }

  /**
   * Logit từ mạng char-CNN int8.
   * @param {string} url
   * @returns {number}
   */
  zCnn(url) {
    const ids = charEncode(url, this.charMaxLen);
    const length = ids.length;
    const { embScale, dim, emb, convs, fc1, fc2 } = this.cnn;

    let validCount = 0;
    while (validCount < length && ids[validCount] > 0) validCount += 1;
    const valid = Math.fround(Math.max(validCount, 1));

    // Chỉ cần nạp x tới đủ vùng phủ cửa sổ conv của các vị trí có ký tự thật (ids[t] > 0).
    let maxRight = 0;
    for (const conv of convs) {
      const right = conv.k - 1 - conv.padL;
      if (right > maxRight) maxRight = right;
    }
    const xLen = Math.min(length, validCount + maxRight);
    /** @type {Int16Array[]} */
    const x = new Array(dim);
    for (let c = 0; c < dim; c += 1) {
      const row = new Int16Array(xLen);
      for (let t = 0; t < xLen; t += 1) row[t] = emb[ids[t] * dim + c];
      x[c] = row;
    }

    let total = 0;
    for (const conv of convs) total += 2 * conv.outCh;
    const pooled = new Float32Array(total);
    let offset = 0;
    const acc = new Int32Array(Math.max(validCount, 1));

    for (const conv of convs) {
      const scale = Math.fround(embScale * conv.scale);
      const outputs = Math.min(length + conv.padL + conv.padR - conv.k + 1, length);
      const active = Math.min(outputs, validCount);
      const maxes = new Float32Array(conv.outCh);
      const means = new Float32Array(conv.outCh);
      for (let o = 0; o < conv.outCh; o += 1) {
        acc.fill(0, 0, active);
        const oBase = o * dim;
        for (let c = 0; c < dim; c += 1) {
          const row = x[c];
          const wBase = (oBase + c) * conv.k;
          for (let k = 0; k < conv.k; k += 1) {
            const weight = conv.w[wBase + k];
            if (weight === 0) continue;
            const shift = k - conv.padL;
            const end = Math.min(active, xLen - shift);
            for (let t = Math.max(0, -shift); t < end; t += 1) acc[t] += row[t + shift] * weight;
          }
        }
        let max = active < outputs ? 0 : -Infinity;
        let sum = 0.0;
        const bias = conv.bias[o];
        for (let t = 0; t < active; t += 1) {
          const v = Math.max(Math.fround(Math.fround(Math.fround(acc[t]) * scale) + bias), 0);
          if (v > max) max = v;
          sum += v;
        }
        maxes[o] = max;
        means[o] = Math.fround(Math.fround(sum) / valid);
      }
      pooled.set(maxes, offset);
      offset += conv.outCh;
      pooled.set(means, offset);
      offset += conv.outCh;
    }

    const hidden = dense(pooled, fc1);
    for (let i = 0; i < hidden.length; i += 1) if (hidden[i] < 0) hidden[i] = 0;
    return dense(hidden, fc2)[0];
  }

  /**
   * Xác suất lừa đảo 0..1 của chuỗi URL.
   * @param {string} url
   * @returns {number}
   */
  score(url) {
    const p = Math.min(1.0 - CLIP, Math.max(CLIP, this.pTrees(url)));
    return sigmoid(this.w * Math.log(p / (1.0 - p)) + (1.0 - this.w) * this.zCnn(url));
  }

  /**
   * Nạp model; file hỏng, sai sha256 hoặc lệch phiên bản feature thì ném lỗi (người gọi bỏ qua Tầng 2.5).
   * @param {string} metaJson
   * @param {ArrayBuffer | Uint8Array} blob
   * @returns {Promise<UrlModel>}
   */
  static async load(metaJson, blob) {
    const meta = JSON.parse(metaJson);
    if (meta.feature_version !== FEATURE_VERSION) throw new Error("lệch phiên bản feature");
    if (meta.char_version !== CHAR_VERSION) throw new Error("lệch cách mã hóa ký tự");
    const bytes = blob instanceof Uint8Array ? blob : new Uint8Array(blob);
    const sha = await sha256Hex(bytes);
    if (sha !== meta.sha256) throw new Error("sha256 của model không khớp");

    const buf = /** @type {ArrayBuffer} */ (bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength));
    const r = makeReader(buf);
    const magic = String.fromCharCode(...r.readUint8(4));
    if (magic !== "CHML" || r.readInt() !== 1) throw new Error("không phải file model");

    const n = r.readInt();
    const feature = r.readInts(n);
    const threshold = r.readFloats(n);
    const yes = r.readInts(n);
    const no = r.readInts(n);
    const flags = r.readUint8(n);
    const value = r.readDoubles(n);
    const roots = r.readInts(r.readInt());
    const base = r.readDouble();
    /** @type {Trees} */
    const trees = { feature, threshold, yes, no, flags, value, roots, base };

    const embScale = r.readFloat();
    const embZero = r.readInt();
    const vocab = r.readInt();
    const dim = r.readInt();
    const rawEmb = r.readUint8(vocab * dim);
    const emb = new Int16Array(rawEmb.length);
    for (let i = 0; i < rawEmb.length; i += 1) emb[i] = rawEmb[i] - embZero;

    const convCount = r.readInt();
    /** @type {Conv[]} */
    const convs = [];
    for (let i = 0; i < convCount; i += 1) {
      const k = r.readInt();
      const padL = r.readInt();
      const padR = r.readInt();
      const outCh = r.readInt();
      const scale = r.readFloat();
      const zero = r.readInt();
      const rawW = r.readInt8(outCh * dim * k);
      const w = new Int16Array(rawW.length);
      for (let j = 0; j < rawW.length; j += 1) w[j] = rawW[j] - zero;
      const bias = r.readFloats(outCh);
      convs.push({ k, padL, padR, outCh, scale, w, bias });
    }

    /** @returns {Dense} */
    const readDense = () => {
      const rows = r.readInt();
      const cols = r.readInt();
      const scale = r.readFloat();
      const zero = r.readInt();
      const rawW = r.readInt8(rows * cols);
      const w = new Int16Array(rawW.length);
      for (let j = 0; j < rawW.length; j += 1) w[j] = rawW[j] - zero;
      const bias = r.readFloats(cols);
      return { rows, cols, scale, w, bias };
    };

    /** @type {Cnn} */
    const cnn = { embScale, dim, emb, convs, fc1: readDense(), fc2: readDense() };
    if (r.remaining !== 0) throw new Error("file model thừa dữ liệu");

    const cuts = meta.thresholds;
    return new UrlModel(
      trees,
      cnn,
      Number(meta.w),
      Number(meta.char_maxlen),
      Number(cuts["fpr_0.01"]),
      Number(cuts["fpr_0.001"]),
    );
  }
}
