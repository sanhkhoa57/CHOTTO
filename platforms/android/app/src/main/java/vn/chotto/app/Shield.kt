package vn.chotto.app

import android.content.Context

/**
 * Bộ thẩm định 3 tầng, cùng luồng với `chotto/engine.py`:
 * Tầng 1 danh sách đen (mọi mắt xích + URL nhúng) → Tầng 2 heuristics → Tầng 2.5 model ML → Tầng 3 tuổi tên miền
 * (chỉ khi điểm sau Tầng 2.5 ≥ `tier3_low` và điểm Tầng 2 gốc ≤ `tier3_high`). Không phân tích được link thì cảnh báo, không bao giờ SAFE.
 */
/** Việc Tầng 3 còn dở sau [Tiers.fast]. */
class Job(val raw: String, val analysis: LinkInspector.Analysis)

/** Tầng 1 + Tầng 2 + Tầng 2.5 + quyết định có cần Tầng 3 (không phụ thuộc Android, chạy được trong test JVM). */
class Tiers(
    private val inspector: LinkInspector,
    private val model: () -> UrlModel? = { null },
    private val blacklistLookup: (host: String, path: String) -> String?,
) {
    fun fast(raw: String, tier3Enabled: Boolean): Pair<LinkInspector.Result, Job?> {
        val rules = inspector.rules
        val original = Url.parse(raw) ?: return inspector.unparseable(raw) to null
        val a = inspector.analyze(original)

        // Đích cuối + URL nhúng. Mắt xích trước đó là dịch vụ bọc link đã bóc được (rules.wrappers), mà danh
        // sách đen hay liệt kê (l.instagram.com, href.li...) vì bị lợi dụng chuyển hướng: tra chúng sẽ chặn nhầm.
        val toCheck = listOf(a.final) + a.chain.flatMap { inspector.embeddedUrls(it) }
        val hit = toCheck.firstOrNull { blacklistLookup(it.host, it.path) != null }
        if (hit != null) {
            val sig = LinkInspector.Signal("blacklist", 100, "Tên miền nằm trong danh sách lừa đảo đã được cộng đồng báo cáo")
            return LinkInspector.Result(
                raw, a.final.href, hit.host, inspector.registeredDomain(hit.host), 100,
                LinkInspector.Level.BLOCKED, listOf(sig), openUrl = original.href, tier = 1,
            ) to null
        }

        val scored = Tier25.apply(a, model())
        val eligible = tier3Enabled && !a.trusted && !a.final.isIp &&
            !rules.psl.lookup(a.final.host).isPrivate &&
            a.signals.none { it.code == "shortener" } &&
            scored.score >= rules.threshold("tier3_low") && scored.tier2Score <= rules.threshold("tier3_high")
        return inspector.toResult(raw, scored) to if (eligible) Job(raw, scored) else null
    }
}

class Shield private constructor(context: Context) {
    private val app = context.applicationContext
    val settings = Settings(app)
    val rules: Rules = loadRules(app)
    val inspector = LinkInspector(rules)
    val blacklist = Blacklist(app, rules)
    private val ageLookup = AgeLookup(app, rules)


    /** Model Tầng 2.5, nạp một lần ở lần dùng đầu (~10 MB). Hỏng thì `null`: chạy như khi chưa có model. */
    private val model: UrlModel? by lazy {
        val started = android.os.SystemClock.elapsedRealtime()
        try {
            val meta = app.assets.open("ml/chotto_url_meta.json").bufferedReader().use { it.readText() }
            UrlModel.load(meta, app.assets.open("ml/chotto_url_model.bin").use { it.readBytes() })
                .also { android.util.Log.i("CHOTTO-ml", "nạp model ${android.os.SystemClock.elapsedRealtime() - started} ms") }
        } catch (e: Throwable) {
            android.util.Log.w("CHOTTO-ml", "Không nạp được model, bỏ qua Tầng 2.5", e)
            null
        }
    }

    private val tiers = Tiers(inspector, { if (settings.mlEnabled) model else null }) { host, path -> blacklist.lookup(host, path) }

    /** Phần cục bộ (chạy cả model: gọi ngoài luồng giao diện): trả (kết quả sơ bộ, việc Tầng 3 hoặc `null` nếu kết quả sơ bộ là cuối cùng). */
    fun inspectFast(raw: String): Pair<LinkInspector.Result, Job?> {
        val started = android.os.SystemClock.elapsedRealtime()
        return tiers.fast(raw, settings.tier3Enabled)
            .also { android.util.Log.i("CHOTTO-ml", "thẩm định cục bộ ${android.os.SystemClock.elapsedRealtime() - started} ms") }
    }

    /** Chạy Tầng 3 (có thể chặn tới `tier3_timeout` giây: gọi ngoài luồng giao diện). Không bao giờ ném lỗi. */
    fun complete(job: Job): LinkInspector.Result {
        val a = job.analysis
        val info = try { ageLookup.lookup(a.final.host, TIER3_TIMEOUT_S) } catch (_: Throwable) { null }
            ?: return inspector.toResult(job.raw, a, tier = 3)
        val impersonates = a.signals.any { it.code in setOf("combosquat", "homoglyph", "typosquat") }
        val (adjust, why) = AgeLookup.ageAdjustment(info.days, rules.ageCurve, impersonates)
        val extra = if (adjust != 0) LinkInspector.Signal("age", adjust, why) else null
        return inspector.toResult(job.raw, a, extra, tier = 3, ageDays = info.days)
    }

    /** Cả ba tầng, chặn luồng gọi (dùng cho tab "Kiểm tra"; gọi ngoài luồng giao diện). */
    fun inspect(raw: String): LinkInspector.Result {
        val (prelim, job) = inspectFast(raw)
        return if (job == null) prelim else complete(job)
    }

    /** Tải lại danh sách đen từ các nguồn. @return số mục mới, 0 nếu không thay. */
    fun updateBlacklist(log: (String) -> Unit = {}): Int = BlacklistUpdater.update(app, rules, blacklist, log)

    companion object {
        const val TIER3_TIMEOUT_S = 1.8

        @Volatile private var instance: Shield? = null

        fun get(context: Context): Shield = instance ?: synchronized(this) {
            instance ?: Shield(context).also { instance = it }
        }

        private fun loadRules(app: Context): Rules {
            fun asset(name: String) = app.assets.open(name).bufferedReader().use { it.readText() }
            return Rules.parse(asset("rules.json"), asset("popular_vn.txt"), asset("public_suffix_list.dat"))
        }
    }
}
