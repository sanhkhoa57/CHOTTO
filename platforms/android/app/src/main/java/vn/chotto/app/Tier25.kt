package vn.chotto.app

/**
 * Tầng 2.5 (như `Engine._tier25` + `combine_ml` của `chotto/engine.py`): điểm model ML và luật trang tự dựng trên
 * nền tảng uy tín. Điểm số dùng đúng giá trị mặc định của Desktop (`config.py`, khóa `ml_*`, chế độ host-only "soft").
 */
object Tier25 {
    private const val STRONG = 45
    private const val MODERATE = 30
    private const val HOST_ONLY_SOFT = 15
    private const val CONFIRM = 12
    private val NAMED_TENANT_PLATFORMS = setOf("sites.google.com")
    private val BRAND_CODES = setOf("combosquat", "homoglyph", "typosquat", "brand_in_path")

    private class Raw(val extra: LinkInspector.Signal?, val dropped: Set<String>, val points: Int, val prob: Double)

    /** `max(base + min(ml, cap), ml)`: sàn điểm khi Tầng 2 chưa thấy gì, chỉ bù thêm tối đa `cap` khi đã nghi ngờ. */
    fun combine(base: Int, ml: Int, cap: Int = CONFIRM): Int {
        val b = base.coerceIn(0, 100)
        return if (ml <= 0) b else minOf(100, maxOf(b + minOf(ml, cap), ml))
    }

    /** Áp Tầng 2.5 lên kết quả Tầng 2. `model` là `null` (tắt hoặc không nạp được) thì giữ nguyên. */
    fun apply(a: LinkInspector.Analysis, model: UrlModel?): LinkInspector.Analysis {
        if (model == null) return a
        val raw = try { rate(a, model) } catch (_: Exception) { return a }   // fail-open: lỗi thì như khi không có model
        var extra = raw.extra
        var dropped = raw.dropped
        // Luật nền tảng và dấu hiệu mạo danh cùng nói về một thương hiệu giả: chỉ giữ bên điểm cao hơn.
        val brand = a.signals.filter { it.code in BRAND_CODES && it.code !in dropped }
        if (extra != null && brand.isNotEmpty()) {
            if (extra.points >= brand.maxOf { it.points }) dropped = dropped + brand.map { it.code }
            else extra = null
        }
        val signals = a.signals.filter { it.code !in dropped }.toMutableList()
        if (extra != null) signals.add(extra)
        val base = signals.sumOf { it.points }.coerceIn(0, 100)
        val score = combine(base, raw.points)
        if (score > base) {
            val word = if (raw.points >= STRONG) "rất giống" else "có nét giống"
            val percent = Math.rint(raw.prob * 100).toInt()   // như round() của Python
            signals.add(
                LinkInspector.Signal(
                    "ml", score - base, "Bộ phân tích AI cục bộ của CHOTTO thấy link này $word link lừa đảo ($percent%)",
                ),
            )
        }
        return LinkInspector.Analysis(a.original, a.chain, a.final, signals, a.trusted, combined = score, rulesScore = a.score)
    }

    private fun rate(a: LinkInspector.Analysis, model: UrlModel): Raw {
        val href = a.final.href
        val parts = MlFeatures.parse(href)
        val onPlatform = parts.platformKind.isNotEmpty()
        val namedTenant = parts.platformKind == "subdomain" || parts.platform in NAMED_TENANT_PLATFORMS
        val hostOnly = (parts.path == "" || parts.path == "/") && parts.query.isEmpty()
        val rule = MlFeatures.platformRule(href)
        val extra = rule?.let { LinkInspector.Signal("platform_abuse", it.points, it.reason) }
        val none = emptySet<String>()
        if ((a.trusted && !namedTenant) || a.signals.any { it.code == "shortener" } || !MlFeatures.applicable(href)) {
            return Raw(extra, none, 0, 0.0)
        }
        val prob = try { model.score(href) } catch (_: Exception) { return Raw(extra, none, 0, 0.0) }
        if (prob >= model.fpr001) return Raw(extra, none, STRONG, prob)
        if (prob >= model.fpr01) return Raw(extra, none, if (hostOnly) HOST_ONLY_SOFT else MODERATE, prob)
        // Trang trên nền tảng mà model thấy sạch: bỏ dấu hiệu free_hosting (bắn vào cả trang sạch).
        return Raw(extra, if (onPlatform && rule == null) setOf("free_hosting") else none, 0, prob)
    }
}
