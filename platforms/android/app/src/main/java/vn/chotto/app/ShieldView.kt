package vn.chotto.app

import org.json.JSONObject

/**
 * Nội dung màn hình "Khoan đã!" (hiển thị lũy tiến): bản Kotlin của `chotto/shield.py` / `platforms/extension/src/view.js`.
 * CÙNG CHỮ với Desktop: bảng chữ là `assets/plain_{vi,en}.json` do `tools/sync_extension_data.py` sinh từ `chotto/plain.py`.
 * `ParityTest` so từng ký tự với `tests/data/view_vectors.json`.
 */
data class ShieldView(
    val level: LinkInspector.Level,
    val levelLabel: String,
    val headline: String,
    val reasonShort: String,
    val domain: Domain,
    val officialLine: String,
    val details: List<Detail>,
    val copyText: String,
    val reportText: String,
    val labels: Map<String, String>,
) {
    data class Domain(
        val userinfo: String = "", val prefix: String = "", val decoyPrefix: Boolean = false, val registered: String = "",
        val rest: String = "", val hit: String = "", val punycode: String = "", val isIp: Boolean = false,
        val brand: String = "", val official: String = "",
    )

    data class Detail(val icon: String, val text: String)

    /** Bảng chữ của một ngôn ngữ (`plain_xx.json`). */
    class Plain(json: String) {
        private val o = JSONObject(json)
        val levels: Map<String, Pair<String, String>> = o.getJSONObject("levels").let { l ->
            l.keys().asSequence().associateWith { k -> l.getJSONObject(k).let { it.getString("label") to it.getString("sub") } }
        }
        val combos: List<Pair<List<Set<String>>, String>> = o.getJSONArray("combos").let { a ->
            List(a.length()) { i ->
                val c = a.getJSONObject(i)
                val groups = c.getJSONArray("groups").let { g ->
                    List(g.length()) { j -> g.getJSONArray(j).let { arr -> List(arr.length()) { arr.getString(it) }.toSet() } }
                }
                groups to c.getString("text")
            }
        }
        val single: Map<String, String> = strings(o.getJSONObject("single"))
        val default: Map<String, String> = strings(o.getJSONObject("default"))
        val brand: String = o.getString("brand")
        val details: Map<String, Map<String, String>> = o.getJSONObject("details").let { d ->
            d.keys().asSequence().associateWith { strings(d.getJSONObject(it)) }
        }
        val labels: Map<String, String> = strings(o.getJSONObject("labels"))
        val maxDetails: Int = o.getInt("max_details")

        private fun strings(x: JSONObject): Map<String, String> = x.keys().asSequence().associateWith { x.getString(it) }
    }

    companion object {
        private const val REST_LIMIT = 40
        private const val RAW_LIMIT = 90
        private const val USERINFO_LIMIT = 30
        private const val MAX_EDIT = 2
        private const val MIN_KEYWORD = 4
        private val IMPERSONATION = setOf("combosquat", "homoglyph", "typosquat")

        fun build(result: LinkInspector.Result, plain: Plain, rules: Rules): ShieldView {
            val labels = plain.labels
            val level = if (result.level == LinkInspector.Level.SAFE) LinkInspector.Level.WARN else result.level
            val brand = result.signals.firstOrNull { it.brand.isNotEmpty() }?.brand ?: ""
            val official = if (brand.isNotEmpty()) officialDomain(brand, rules) else ""
            val domain = domainParts(result, brand, rules).copy(brand = brand, official = official)
            val shown = domain.registered.ifEmpty { labels.getValue("unknown") }
            val (label, sub) = plain.levels.getValue(level.name)
            return ShieldView(
                level = level,
                levelLabel = label,
                headline = headline(result, plain),
                reasonShort = sub,
                domain = domain,
                officialLine = if (official.isEmpty()) "" else
                    labels.getValue("official").replace("{brand}", brand).replace("{domain}", official),
                details = details(result, plain),
                copyText = sanitize(result.finalUrl.ifEmpty { result.originalUrl }),
                reportText = labels.getValue("report_text").replace("{domain}", shown.replace(".", "[.]")),
                labels = labels,
            )
        }

        /** Thay ký tự điều khiển/vô hình/đảo chiều (Cc, Cf, Co, Cs, Zl, Zp) bằng U+FFFD. */
        fun sanitize(text: String): String = buildString {
            var i = 0
            while (i < text.length) {
                val cp = text.codePointAt(i)
                val bad = when (Character.getType(cp).toByte()) {
                    Character.CONTROL, Character.FORMAT, Character.PRIVATE_USE, Character.SURROGATE,
                    Character.LINE_SEPARATOR, Character.PARAGRAPH_SEPARATOR -> true
                    else -> false
                }
                if (bad) append('�') else appendCodePoint(cp)
                i += Character.charCount(cp)
            }
        }

        /** Rút gọn ở giữa (giữ đầu và cuối), đếm theo ký tự Unicode như bản Python. */
        private fun truncate(text: String, limit: Int): String {
            val cps = text.codePoints().toArray()
            if (cps.size <= limit) return text
            val head = (limit - 1) * 2 / 3
            val tail = limit - 1 - head
            return String(cps, 0, head) + "…" + String(cps, cps.size - tail, tail)
        }

        private fun levenshtein(a: String, b: String): Int {
            var previous = IntArray(b.length + 1) { it }
            for (i in 1..a.length) {
                val row = IntArray(b.length + 1)
                row[0] = i
                for (j in 1..b.length) {
                    row[j] = minOf(previous[j] + 1, row[j - 1] + 1, previous[j - 1] + if (a[i - 1] == b[j - 1]) 0 else 1)
                }
                previous = row
            }
            return previous[b.length]
        }

        /** Phần của tên miền đăng ký giống tên thương hiệu nhất (để tô sáng), rỗng nếu không thấy. */
        fun brandHit(registered: String, brand: String, rules: Rules): String {
            val keywords = (rules.brands.firstOrNull { it.name.lowercase() == brand.lowercase() }?.keywords ?: emptyList())
                .map { it.lowercase() }.sortedByDescending { it.length }
            val lowered = registered.lowercase()
            if (lowered.length != registered.length) return ""
            for (keyword in keywords) {
                val at = lowered.indexOf(keyword)
                if (at >= 0) return registered.substring(at, at + keyword.length)
            }
            var best = ""
            var bestDistance = MAX_EDIT + 1
            for (keyword in keywords) {
                if (keyword.length < MIN_KEYWORD) continue
                for (size in listOf(keyword.length, keyword.length - 1, keyword.length + 1)) {
                    var start = 0
                    while (start + size <= lowered.length) {
                        val distance = levenshtein(lowered.substring(start, start + size), keyword)
                        if (distance < bestDistance) {
                            best = registered.substring(start, start + size)
                            bestDistance = distance
                        }
                        start++
                    }
                }
            }
            return best
        }

        private fun officialDomain(brand: String, rules: Rules): String =
            rules.brands.firstOrNull { it.name.lowercase() == brand.lowercase() && it.domains.isNotEmpty() }?.domains?.first() ?: ""

        /** Dấu hiệu có điểm dương, mạnh nhất trước (cùng điểm giữ thứ tự của engine: sortedBy ổn định). */
        private fun positive(result: LinkInspector.Result) = result.signals.filter { it.points > 0 }.sortedByDescending { it.points }

        fun headline(result: LinkInspector.Result, plain: Plain): String {
            val ordered = positive(result)
            val present = ordered.map { it.code }.toSet()
            val level = if (result.level == LinkInspector.Level.SAFE) LinkInspector.Level.WARN else result.level
            if (result.tier == 0) return plain.single.getValue("unparseable")
            if (level == LinkInspector.Level.BLOCKED && "blacklist" in present) return plain.single.getValue("blacklist")
            for ((groups, text) in plain.combos) {
                val hits = groups.map { g -> g.filter { it in present } }
                if (hits.all { it.isNotEmpty() }) {
                    val matched = hits.flatten().toSet()
                    val brand = ordered.firstOrNull { it.code in matched && it.brand.isNotEmpty() }?.brand ?: plain.brand
                    return text.replace("{brand}", brand)
                }
            }
            for (s in ordered) {
                val text = plain.single[s.code] ?: continue
                return text.replace("{brand}", s.brand.ifEmpty { plain.brand })
            }
            return plain.default.getValue(level.name)
        }

        fun details(result: LinkInspector.Result, plain: Plain): List<Detail> {
            val rows = mutableListOf<Detail>()
            for (s in positive(result)) {
                val spec = plain.details[s.code] ?: continue
                var text = spec.getValue("text")
                val pattern = spec["pattern"]
                if (!pattern.isNullOrEmpty()) {
                    val found = Regex(pattern).find(s.reason)
                    text = when {
                        found != null -> text.replace("{0}", sanitize(found.groupValues[1]))
                        spec.containsKey("fallback") -> spec.getValue("fallback")
                        else -> continue
                    }
                }
                rows += Detail(spec.getValue("icon"), text.replace("{brand}", s.brand.ifEmpty { plain.brand }))
                if (rows.size == plain.maxDetails) break
            }
            return rows
        }

        private fun domainParts(result: LinkInspector.Result, brand: String, rules: Rules): Domain {
            val raw = result.finalUrl.ifEmpty { result.originalUrl }
            val url = (if (result.tier == 0) null else Url.parse(raw))
                ?: return Domain(registered = truncate(sanitize(raw), RAW_LIMIT))
            val rest = (url.port?.let { ":$it" } ?: "") + url.path + (if (url.query.isNotEmpty()) "?${url.query}" else "")
            val base = Domain(
                userinfo = if (url.username.isNotEmpty()) truncate(sanitize(url.username), USERINFO_LIMIT) + "@" else "",
                rest = if (rest == "/") "" else truncate(sanitize(rest), REST_LIMIT),
            )
            if (url.isIp) return base.copy(registered = url.host, isIp = true)
            val domain = result.displayDomain.ifEmpty { url.host }
            val prefix = if (url.host.endsWith(".$domain")) url.host.substring(0, url.host.length - domain.length) else ""
            val registered = sanitize(Url.domainToUnicode(domain))
            val hit = if (brand.isNotEmpty() && result.signals.any { it.code in IMPERSONATION }) brandHit(registered, brand, rules) else ""
            return base.copy(
                registered = registered,
                punycode = if (registered != domain) domain else "",
                hit = hit,
                prefix = if (prefix.isNotEmpty()) sanitize(Url.domainToUnicode(prefix.trimEnd('.'))) + "." else "",
                decoyPrefix = prefix.isNotEmpty() && brand.isNotEmpty(),
            )
        }
    }
}
