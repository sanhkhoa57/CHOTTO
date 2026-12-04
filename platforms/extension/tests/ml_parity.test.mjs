// @ts-check
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { Engine } from "../src/engine/engine.js";
import * as mlFeatures from "../src/engine/ml_features.js";
import { Fingerprints, keysFromLines, protectedDomains } from "../src/engine/tier1.js";
import * as tier25 from "../src/engine/tier25.js";
import { UrlModel } from "../src/engine/url_model.js";
import { EXTENSION_DIR, REPO_DIR, loadData } from "./helpers.mjs";

const EXT_DATA = path.join(EXTENSION_DIR, "data");
const REPO_TESTS_DATA = path.join(REPO_DIR, "tests", "data");

const data = await loadData();
const metaText = await readFile(path.join(EXT_DATA, "ml/chotto_url_meta.json"), "utf-8");
const modelBlob = await readFile(path.join(EXT_DATA, "ml/chotto_url_model.bin"));
const model = await UrlModel.load(metaText, modelBlob);

test("ML features (parse, 59 đặc trưng, charEncode, applicable, platformRule) khớp 100% bản Python", async () => {
  const file = path.join(REPO_TESTS_DATA, "ml_features.json");
  assert.ok(existsSync(file), "Thiếu tests/data/ml_features.json");
  const rows = JSON.parse(await readFile(file, "utf-8")).rows;
  /** @type {string[]} */
  const problems = [];
  for (const row of rows) {
    const url = row.url;
    /** @type {string[]} */
    const diffs = [];
    const p = mlFeatures.parse(url);
    for (const [key, value] of [
      ["host", p.host], ["reg", p.reg], ["path", p.path], ["query", p.query],
      ["platform_kind", p.platformKind], ["platform", p.platform], ["tenant", p.tenant],
    ]) {
      if (value !== row[key]) diffs.push(`${key} '${value}' != '${row[key]}'`);
    }
    const actual = mlFeatures.extract(url);
    for (let i = 0; i < actual.length; i += 1) {
      if (Math.abs(actual[i] - row.features[i]) > 1e-9) {
        diffs.push(`feature[${i}] ${actual[i]} != ${row.features[i]}`);
      }
    }
    const chars = mlFeatures.charEncode(url, 200);
    if (chars.length !== row.chars.length || chars.some((c, i) => c !== row.chars[i])) {
      diffs.push("chars khác");
    }
    if (mlFeatures.applicable(url) !== row.applicable) diffs.push("applicable khác");
    const rule = mlFeatures.platformRule(url);
    const actualRule = rule ? `${rule.points}|${rule.reason}` : null;
    const expectedRule = row.rule ? `${row.rule[0]}|${row.rule[1]}` : null;
    if (actualRule !== expectedRule) diffs.push(`rule ${actualRule} != ${expectedRule}`);
    if (diffs.length) problems.push(`${url.slice(0, 140)}\n  ${diffs.join("\n  ")}`);
  }
  assert.equal(problems.length, 0, `${problems.length}/${rows.length} lệch:\n${problems.slice(0, 10).join("\n")}`);
});

test("ML model scores (LightGBM + char-CNN int8) khớp bản Python trên toàn bộ vector", async (t) => {
  const file = path.join(REPO_TESTS_DATA, "ml_vectors.json");
  if (!existsSync(file)) {
    t.skip("Không có tests/data/ml_vectors.json");
    return;
  }
  const rows = JSON.parse(await readFile(file, "utf-8")).vectors;
  /** @type {string[]} */
  const problems = [];
  const bucket = (/** @type {number} */ x) => (x >= model.fpr01 ? 1 : 0) + (x >= model.fpr001 ? 1 : 0);
  for (const row of rows) {
    const pTrees = model.pTrees(row.url);
    const z = model.zCnn(row.url);
    const p = model.score(row.url);
    if (
      Math.abs(pTrees - row.p_lgbm) > 1e-5
      || Math.abs(z - row.z_cnn) > 1e-3
      || Math.abs(p - row.p) > 1e-5
      || bucket(p) !== bucket(row.p)
    ) {
      problems.push(`${row.url.slice(0, 140)} trees ${pTrees}/${row.p_lgbm} z ${z}/${row.z_cnn} p ${p}/${row.p}`);
    }
  }
  assert.equal(problems.length, 0, `${problems.length}/${rows.length} lệch:\n${problems.slice(0, 10).join("\n")}`);
});

test("Engine JS khi BẬT Tầng 2.5 khớp Engine Python trên toàn bộ engine_ml_vectors.json", async () => {
  const file = path.join(REPO_TESTS_DATA, "engine_ml_vectors.json");
  assert.ok(existsSync(file), "Thiếu tests/data/engine_ml_vectors.json");
  const vectors = JSON.parse(await readFile(file, "utf-8")).vectors;
  const { keys } = keysFromLines(data.seed, protectedDomains(data.rules));
  const bl = await Fingerprints.fromKeys(keys);
  const engine = new Engine({
    rules: data.rules,
    advice: data.advice,
    settings: { tier3Enabled: false, mlEnabled: true, aiAdvice: true },
    blacklist: async () => bl,
    mlModel: async () => model,
  });

  /** @type {string[]} */
  const problems = [];
  for (const v of vectors) {
    const r = await engine.inspect(v.url);
    const expectedSignals = v.signals.map((/** @type {[string, number, string]} */ s) => `${s[0]}:${s[1]}:${s[2]}`);
    const actualSignals = r.signals.map((s) => `${s.code}:${s.points}:${s.brand}`);
    /** @type {string[]} */
    const diffs = [];
    if (r.score !== v.score) diffs.push(`score ${r.score} != ${v.score}`);
    if (r.level !== v.level) diffs.push(`level ${r.level} != ${v.level}`);
    if (JSON.stringify(actualSignals) !== JSON.stringify(expectedSignals)) {
      diffs.push(`signals ${JSON.stringify(actualSignals)} != ${JSON.stringify(expectedSignals)}`);
    }
    if (JSON.stringify(r.reasons) !== JSON.stringify(v.reasons)) {
      diffs.push(`reasons ${JSON.stringify(r.reasons)} != ${JSON.stringify(v.reasons)}`);
    }
    if (r.advice !== v.advice) diffs.push(`advice khác`);
    if (diffs.length) problems.push(`${v.url.slice(0, 140)}\n  ${diffs.join("\n  ")}`);
  }
  assert.equal(problems.length, 0, `${problems.length}/${vectors.length} lệch:\n${problems.slice(0, 10).join("\n")}`);
});

test("Tầng 2.5: fail-open khi lỗi nạp model, chống sai sha256, và Quy tắc 1 (AI không tắt Tầng 3)", async () => {
  // 1. Sai sha256 -> từ chối nạp
  const badMeta = JSON.stringify({ ...JSON.parse(metaText), sha256: "0".repeat(64) });
  await assert.rejects(() => UrlModel.load(badMeta, modelBlob), /sha256/);

  // 2. Fail-open khi loader ném lỗi -> vẫn trả kết quả Tầng 2 và ghi degraded: ["ml"]
  const brokenEngine = new Engine({
    rules: data.rules,
    advice: data.advice,
    settings: { tier3Enabled: false, mlEnabled: true, aiAdvice: true },
    mlModel: async () => { throw new Error("hỏng model"); },
  });
  const degradedRes = await brokenEngine.inspect("https://vietcombank-xacthuc.top/login");
  assert.ok(degradedRes.degraded.includes("ml"));
  assert.equal(degradedRes.level, "HIGH");

  // 3. Quy tắc 1: link có Tầng 2 = 45 (<= 50), AI cộng thêm +12 -> 57 (> 50) nhưng Tầng 3 VẪN chạy
  assert.equal(tier25.combine(45, 45), 57);
  const fakeStrongModel = /** @type {any} */ ({ fpr01: 0.5, fpr001: 0.9, score: () => 0.99 });
  const rule1Engine = new Engine({
    rules: data.rules,
    advice: data.advice,
    settings: { tier3Enabled: true, mlEnabled: true, aiAdvice: true },
    mlModel: async () => fakeStrongModel,
    ageLookup: async () => ({ ageDays: 3650, createdAt: "2016-01-01", org: "", fromCache: false }),
  });
  // http://example-check.xyz -> http (27) + high_risk_tld (18) = 45 (<= 50); AI +12 -> 57 (> 50)
  const { result: prelim, job } = await rule1Engine.inspectFast("http://example-check.xyz/page");
  assert.ok(prelim.score > 50, `kỳ vọng điểm sau ML > 50, nhận ${prelim.score}`);
  assert.notEqual(job, null, "AI không được tắt Tầng 3 khi điểm Tầng 2 gốc <= 50");
});
