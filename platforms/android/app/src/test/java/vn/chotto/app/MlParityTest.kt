package vn.chotto.app

import java.io.File
import kotlin.math.abs
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * Tầng 2.5 trên Android phải khớp Desktop. Dữ liệu sinh bằng `python tools/export_android_ml.py`
 * (chạy lại khi đổi model, `url_features.py` hoặc luật).
 */
class MlParityTest {
    private val rules: Rules by lazy {
        val a = File("src/main/assets")
        Rules.parse(File(a, "rules.json").readText(), File(a, "popular_vn.txt").readText(), File(a, "public_suffix_list.dat").readText())
    }
    private val model: UrlModel by lazy {
        val a = File("src/main/assets/ml")
        UrlModel.load(File(a, "chotto_url_meta.json").readText(), File(a, "chotto_url_model.bin").readBytes())
    }

    private fun data(name: String) = JSONObject(File("../../../tests/data/$name").readText())
    private fun rows(a: JSONArray) = List(a.length()) { a.getJSONObject(it) }
    private fun report(name: String, problems: List<String>, total: Int) {
        File("build/$name.txt").writeText("${problems.size}/$total lệch\n\n" + problems.joinToString("\n"))
        assertEquals("${problems.size}/$total lệch, xem app/build/$name.txt\n" + problems.take(12).joinToString("\n"), 0, problems.size)
    }

    @Test fun featuresMatchPython() {
        val all = rows(data("ml_features.json").getJSONArray("rows"))
        val problems = mutableListOf<String>()
        for (row in all) {
            val url = row.getString("url")
            val diffs = mutableListOf<String>()
            val p = MlFeatures.parse(url)
            for ((key, value) in listOf(
                "host" to p.host, "reg" to p.reg, "path" to p.path, "query" to p.query,
                "platform_kind" to p.platformKind, "platform" to p.platform, "tenant" to p.tenant,
            )) if (value != row.getString(key)) diffs += "$key '$value' != '${row.getString(key)}'"
            val expected = row.getJSONArray("features")
            val actual = MlFeatures.extract(url)
            for (i in actual.indices) {
                if (abs(actual[i] - expected.getDouble(i)) > 1e-9) diffs += "feature[$i] ${actual[i]} != ${expected.getDouble(i)}"
            }
            val chars = row.getJSONArray("chars")
            if (!MlFeatures.charEncode(url, 200).contentEquals(IntArray(chars.length()) { chars.getInt(it) })) diffs += "chars khác"
            if (MlFeatures.applicable(url) != row.getBoolean("applicable")) diffs += "applicable khác"
            val rule = MlFeatures.platformRule(url)?.let { "${it.points}|${it.reason}" }
            val expectedRule = if (row.isNull("rule")) null else row.getJSONArray("rule").let { "${it.getInt(0)}|${it.getString(1)}" }
            if (rule != expectedRule) diffs += "rule $rule != $expectedRule"
            if (diffs.isNotEmpty()) problems += url.take(150) + "\n    " + diffs.joinToString("\n    ")
        }
        report("ml-features-report", problems, all.size)
    }

    /** Toàn bộ đáp án xác suất (onnxruntime/numpy). */
    @Test fun modelScoresMatchPython() {
        val all = rows(data("ml_vectors.json").getJSONArray("vectors"))
        val problems = mutableListOf<String>()
        var worst = 0.0
        for (row in all) {
            val url = row.getString("url")
            val pTrees = model.pTrees(url)
            val z = model.zCnn(url)
            val p = model.score(url)
            val dp = abs(p - row.getDouble("p"))
            worst = maxOf(worst, dp)
            val bucket = { x: Double -> (if (x >= model.fpr01) 1 else 0) + (if (x >= model.fpr001) 1 else 0) }
            if (abs(pTrees - row.getDouble("p_lgbm")) > 1e-5 || abs(z - row.getDouble("z_cnn")) > 1e-3 || dp > 1e-5 ||
                bucket(p) != bucket(row.getDouble("p"))
            ) problems += "${url.take(150)}\n    trees $pTrees/${row.getDouble("p_lgbm")} z $z/${row.getDouble("z_cnn")} p $p/${row.getDouble("p")}"
        }
        println("ML: sai số xác suất lớn nhất $worst trên ${all.size} URL")
        report("ml-score-report", problems, all.size)
    }

    /** Cả bộ thẩm định khi BẬT Tầng 2.5: điểm, mức, dấu hiệu, lý do, lời khuyên giống engine Python. */
    @Test fun engineWithModelMatchesDesktop() {
        val inspector = LinkInspector(rules)
        val protectedDomains = BlacklistEntry.protectedDomains(rules)
        val seed = File("src/main/assets/blacklist.seed.txt").readLines()
            .mapNotNull { BlacklistEntry.acceptedKey(it, rules, protectedDomains) }
        val blacklist = FingerprintSet.of(seed.map(FingerprintSet::fingerprint).toLongArray())
        val tiers = Tiers(inspector, { model }) { host, path -> blacklist.lookup(host, path, rules.psl) }
        val all = rows(data("engine_ml_vectors.json").getJSONArray("vectors"))
        val problems = mutableListOf<String>()
        for (v in all) {
            val url = v.getString("url")
            val r = try { tiers.fast(url, tier3Enabled = false).first } catch (e: Throwable) {
                problems += "$url\n    CRASH $e"; continue
            }
            val expectedSignals = v.getJSONArray("signals").let { a ->
                List(a.length()) { a.getJSONArray(it).let { s -> "${s.getString(0)}:${s.getInt(1)}:${s.getString(2)}" } }
            }
            val actualSignals = r.signals.sortedByDescending { it.points }.map { "${it.code}:${it.points}:${it.brand}" }
            val expectedReasons = v.getJSONArray("reasons").let { a -> List(a.length()) { a.getString(it) } }
            val sorted = r.signals.sortedByDescending { it.points }
            val advice = if (r.level != LinkInspector.Level.SAFE) Advisor.advise(sorted, "vi") else ""
            val diffs = buildList {
                if (r.riskScore != v.getInt("score")) add("score ${r.riskScore} != ${v.getInt("score")}")
                if (r.level.name != v.getString("level")) add("level ${r.level} != ${v.getString("level")}")
                if (actualSignals != expectedSignals) add("signals $actualSignals != $expectedSignals")
                if (r.reasons("vi") != expectedReasons) add("reasons ${r.reasons("vi")} != $expectedReasons")
                if (advice != v.getString("advice")) add("advice khác")
            }
            if (diffs.isNotEmpty()) problems += url.take(150) + "\n    " + diffs.joinToString("\n    ")
        }
        report("ml-engine-report", problems, all.size)
    }
}
