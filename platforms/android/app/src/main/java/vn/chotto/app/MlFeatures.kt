package vn.chotto.app

import java.text.Normalizer
import kotlin.math.log2

/**
 * Port 1-1 của `chotto/ml/url_features.py` (feature cho model Tầng 2.5). Python đếm theo CODE POINT, không phải
 * UTF-16, nên mọi độ dài ở đây cũng đếm theo code point. `MlParityTest` so từng feature với bản Python.
 */
object MlFeatures {
    class Parts(
        val raw: String, val host: String, val port: Int?, val path: String, val query: String, val fragment: String,
        val reg: String, val platformKind: String, val platform: String, val tenant: String,
    )

    class Rule(val points: Int, val reason: String)

    private class Split(val netloc: String, val path: String, val query: String, val fragment: String)
    private class Match(val dist: Double, val exact: Boolean, val brand: String)

    private val NO_MATCH = Match(1.0, false, "")
    private val SPLIT = Regex("[^a-z0-9]+")
    private val NOT_ALNUM = Regex("[^a-z0-9]")
    private val IPV4 = Regex("\\p{Nd}{1,3}(\\.\\p{Nd}{1,3}){3}")
    private val HEX_RUN = Regex("[0-9a-f]{16,}")
    private const val VOWELS = "aeiouy"
    private const val DELEET_FROM = "013457@$"
    private const val DELEET_TO = "oleastas"

    // ---- Tiện ích kiểu Python ------------------------------------------------------------------

    private fun cps(s: String): IntArray {
        val out = IntArray(s.codePointCount(0, s.length))
        var i = 0
        var n = 0
        while (i < s.length) { val c = s.codePointAt(i); out[n++] = c; i += Character.charCount(c) }
        return out
    }

    private fun len(s: String): Int = s.codePointCount(0, s.length)

    private fun take(s: String, n: Int): String = if (len(s) <= n) s else s.substring(0, s.offsetByCodePoints(0, n))

    /** `str.isspace` của Python. */
    private fun isPySpace(c: Char): Boolean {
        val x = c.code
        return x in 0x09..0x0D || x in 0x1C..0x20 || x == 0x85 || x == 0xA0 || x == 0x1680 || x in 0x2000..0x200A ||
            x == 0x2028 || x == 0x2029 || x == 0x202F || x == 0x205F || x == 0x3000
    }

    private fun pyStrip(s: String): String = s.trim { isPySpace(it) }

    /** `str.isdigit` của Python: chữ số thập phân và các chữ số trên/dưới dòng, khoanh tròn. */
    private fun isPyDigit(c: Int): Boolean = Character.getType(c) == Character.DECIMAL_DIGIT_NUMBER.toInt() ||
        c == 0xB2 || c == 0xB3 || c == 0xB9 || c == 0x2070 || c in 0x2074..0x2079 || c in 0x2080..0x2089 ||
        c in 0x2460..0x2468 || c in 0x2474..0x247C || c in 0x2488..0x2490 || c == 0x24EA || c in 0x24F5..0x24FD ||
        c == 0x24FF || c in 0x2776..0x277E || c in 0x2780..0x2788 || c in 0x278A..0x2792

    private fun digits(s: String): Int = cps(s).count { isPyDigit(it) }

    private fun count(s: String, c: Char): Int = s.count { it == c }

    private fun fold(s: String): String {
        val text = LinkInspector.unquote(s).lowercase()
        val out = StringBuilder(text.length)
        for (ch in text) {
            val i = MlLists.VI_FROM.indexOf(ch)
            out.append(if (i < 0) ch else MlLists.VI_TO[i])
        }
        return out.toString()
    }

    private fun squash(s: String): String = s.replace(NOT_ALNUM, "")

    private fun deleet(s: String): String = buildString {
        for (ch in s) { val i = DELEET_FROM.indexOf(ch); append(if (i < 0) ch else DELEET_TO[i]) }
    }

    private fun entropy(s: String): Double {
        if (s.isEmpty()) return 0.0
        val chars = cps(s)
        val counts = LinkedHashMap<Int, Int>()
        for (c in chars) counts[c] = (counts[c] ?: 0) + 1
        var sum = 0.0
        for (c in counts.values) { val p = c.toDouble() / chars.size; sum += p * log2(p) }
        return -sum
    }

    /** Khoảng cách sửa nhỏ nhất giữa `brand` và mọi chuỗi con của `t` (Sellers), dừng sớm khi > cap. */
    private fun substringDistance(brand: String, t: String, cap: Int): Int {
        var prev = IntArray(t.length + 1)
        var cur = IntArray(t.length + 1)
        for (i in 1..brand.length) {
            cur[0] = i
            var rowMin = i
            for (j in 1..t.length) {
                var v = prev[j - 1] + if (brand[i - 1] != t[j - 1]) 1 else 0
                if (prev[j] + 1 < v) v = prev[j] + 1
                if (cur[j - 1] + 1 < v) v = cur[j - 1] + 1
                cur[j] = v
                if (v < rowMin) rowMin = v
            }
            if (rowMin > cap) return cap + 1
            val swap = prev; prev = cur; cur = swap
        }
        var best = prev[0]
        for (v in prev) if (v < best) best = v
        return best
    }

    private fun tokenFuzzy(t: String): Match {
        var best = 1.0
        var which = ""
        val chars = t.toSet()
        for (brand in MlLists.BRANDS) {
            val l = brand.length
            if (l <= 5 || brand in MlLists.TOKEN_ONLY_BRANDS || t.length < l - 1) continue
            val cap = if (l <= 9) 2 else 3
            if (brand.toSet().count { it !in chars } > cap) continue
            val d = substringDistance(brand, t, cap)
            if (d <= cap && d.toDouble() / l < best) { best = d.toDouble() / l; which = brand }
        }
        return Match(best, false, which)
    }

    private fun brandMatch(text: String): Match {
        if (text.isEmpty()) return NO_MATCH
        val squashed = squash(text)
        val all = text.split(SPLIT).filter { it.isNotEmpty() }.toCollection(LinkedHashSet())
        for (brand in MlLists.BRANDS) {
            if (brand in MlLists.TOKEN_ONLY_BRANDS) {
                if (brand in all) return Match(0.0, true, brand)
            } else if (brand in squashed || brand in deleet(squashed)) return Match(0.0, true, brand)
        }
        val tokens = all.filter { it.length in 4..40 }.toCollection(LinkedHashSet())
        tokens.addAll(tokens.map { deleet(it) })
        var best = NO_MATCH
        for (t in tokens) {
            val m = tokenFuzzy(t)
            if (m.dist < best.dist) best = m
        }
        return best
    }

    private fun countKeywords(text: String, words: List<String>): Int = words.count { it in text }

    private fun consonantRun(s: String): Int {
        var run = 0
        var best = 0
        for (ch in s) {
            if (ch.isLetter() && ch !in VOWELS) { run++; best = maxOf(best, run) } else run = 0
        }
        return best
    }

    // ---- Tách URL (như urllib.parse.urlsplit) --------------------------------------------------

    private fun urlsplit(input: String): Split? {
        var url = input.trimStart { it <= ' ' }.filterNot { it == '\t' || it == '\r' || it == '\n' }
        val colon = url.indexOf(':')
        if (colon > 0 && url[0].code < 128 && url[0].isLetter() &&
            url.substring(0, colon).all { it.code < 128 && (it.isLetterOrDigit() || it in "+-.") }
        ) url = url.substring(colon + 1)
        var netloc = ""
        if (url.startsWith("//")) {
            var end = url.length
            for (c in "/?#") { val i = url.indexOf(c, 2); if (i >= 0) end = minOf(end, i) }
            netloc = url.substring(2, end)
            url = url.substring(end)
            if (('[' in netloc) != (']' in netloc)) return null
            if ('[' in netloc && !bracketsValid(netloc)) return null
        }
        var fragment = ""
        var query = ""
        val hash = url.indexOf('#')
        if (hash >= 0) { fragment = url.substring(hash + 1); url = url.substring(0, hash) }
        val question = url.indexOf('?')
        if (question >= 0) { query = url.substring(question + 1); url = url.substring(0, question) }
        if (netloc.any { it.code > 127 }) {
            val n = netloc.filterNot { it in "@:#?" }
            val normalized = Normalizer.normalize(n, Normalizer.Form.NFKC)
            if (n != normalized && normalized.any { it in "/?#@:" }) return null
        }
        return Split(netloc, url, query, fragment)
    }

    private fun bracketsValid(netloc: String): Boolean {
        val hostPort = netloc.substring(netloc.lastIndexOf('@') + 1)
        val open = hostPort.indexOf('[')
        val host: String
        if (open >= 0) {
            if (open > 0) return false
            val rest = hostPort.substring(1)
            val close = rest.indexOf(']')
            host = if (close < 0) rest else rest.substring(0, close)
            val port = if (close < 0) "" else rest.substring(close + 1)
            if (port.isNotEmpty() && !port.startsWith(":")) return false
        } else host = hostPort.substringBefore(':')
        if (host.startsWith("v") || host.startsWith("V")) return Regex("[vV][a-fA-F0-9]+\\..+").matches(host)
        val address = host.substringBefore('%')
        return ':' in address && Url.parse("http://[$address]/") != null
    }

    /** `(hostname, port)` của netloc; `null` nếu cổng hỏng (Python ném ValueError). */
    private fun hostPort(netloc: String): Pair<String, Int?>? {
        val info = netloc.substring(netloc.lastIndexOf('@') + 1)
        val open = info.indexOf('[')
        val host: String
        val port: String
        if (open >= 0) {
            val bracketed = info.substring(open + 1)
            host = bracketed.substringBefore(']')
            port = bracketed.substringAfter(']', "").substringAfter(':', "")
        } else {
            host = info.substringBefore(':')
            port = info.substringAfter(':', "")
        }
        val lowered = host.substringBefore('%').lowercase() + if ('%' in host) "%" + host.substringAfter('%') else ""
        if (port.isEmpty()) return lowered to null
        if (!port.all { it in '0'..'9' }) return null
        val trimmed = port.trimStart('0')
        if (trimmed.length > 5) return null
        val number = if (trimmed.isEmpty()) 0 else trimmed.toInt()
        return if (number > 65535) null else lowered to number
    }

    private fun registeredDomain(host: String): String {
        val labels = host.split('.')
        if (labels.size <= 2 || IPV4.matches(host)) return host
        val last2 = labels.takeLast(2).joinToString(".")
        val last3 = labels.takeLast(3).joinToString(".")
        if (last3 in MlLists.SUBDOMAIN_PLATFORMS) return if (labels.size >= 4) labels.takeLast(4).joinToString(".") else host
        if (last2 in MlLists.MULTI_SUFFIXES || last2 in MlLists.SUBDOMAIN_PLATFORMS) return last3
        return last2
    }

    private fun platformOf(host: String): Pair<String, String> {
        for (p in MlLists.SUBDOMAIN_PLATFORMS) if (host.endsWith(".$p")) return "subdomain" to p
        if (host in MlLists.PATH_PLATFORMS) return "path" to host
        if (host.startsWith("www.") && host.substring(4) in MlLists.PATH_PLATFORMS) return "path" to host.substring(4)
        return "" to ""
    }

    fun parse(url: String): Parts {
        var raw = pyStrip(url)
        if ("://" !in take(raw, 12)) raw = "http://$raw"
        var split = urlsplit(raw)
        var hp = split?.let { hostPort(it.netloc) }
        if (split == null || hp == null) {
            split = Split("invalid", "/", "", "")
            hp = "" to null
        }
        val host = hp.first.trimEnd('.').lowercase()
        val path = split.path.ifEmpty { "/" }
        val (kind, platform) = platformOf(host)
        val segments = path.split('/').filter { it.isNotEmpty() }
        var tenant = ""
        if (kind == "subdomain") {
            tenant = host.substring(0, host.length - platform.length - 1)
        } else if (kind == "path") {
            var own = segments.take(MlLists.PATH_PLATFORMS.getValue(platform))
            if (platform == "sites.google.com" && own.firstOrNull() == "view") own = own.drop(1)
            if (platform == "docs.google.com" && own.firstOrNull() in listOf("forms", "document", "presentation")) {
                own = segments.drop(1).take(3)
            }
            tenant = own.joinToString(" ")
        }
        val reg = if (host.isEmpty()) "" else registeredDomain(host)
        return Parts(raw, host, hp.second, path, split.query, split.fragment, reg, kind, platform, tenant)
    }

    /** `false` với link chỉ là mã định danh / rút gọn (zalo.me/..., bit.ly/...): model không chấm. */
    fun applicable(url: String): Boolean = parse(url).host.removePrefix("www.") !in MlLists.NO_SCORE_HOSTS

    // ---- Feature -------------------------------------------------------------------------------

    fun extract(url: String): DoubleArray {
        val p = parse(url)
        val host = p.host
        val reg = p.reg
        val path = p.path
        val query = p.query
        val raw = p.raw.substringAfter("://")
        val foldedUrl = fold(raw)
        val labels = if (host.isEmpty()) emptyList() else host.split('.')
        val tld = labels.lastOrNull() ?: ""
        val regLabel = if (reg.isEmpty()) "" else reg.substringBefore('.')
        val sub = if (host.endsWith(".$reg")) host.substring(0, host.length - reg.length - 1) else ""
        val isIp = IPV4.matches(host) || host.startsWith("[")

        val outsideFolded = fold("$sub $path $query")
        val outside = squash(outsideFolded)
        val outsideBrand = brandMatch(outsideFolded)
        val regSquashed = squash(regLabel)
        val regBrand = if (p.platformKind.isEmpty()) brandMatch(regLabel) else NO_MATCH

        val tokens = foldedUrl.split(SPLIT).filter { it.isNotEmpty() }
        val tenant = fold(p.tenant)
        val tenantSquashed = squash(tenant)
        val tenantLetters = tenantSquashed.filter { it.isLetter() }
        val tenantBrand = if (tenantSquashed.isEmpty()) NO_MATCH else brandMatch(tenant)
        val tenantVi = countKeywords(tenantSquashed, MlLists.LURE_VI)
        val tenantEn = countKeywords(tenantSquashed, MlLists.LURE_EN)
        val n = maxOf(len(raw), 1)

        fun b(x: Boolean) = if (x) 1.0 else 0.0
        val f = doubleArrayOf(
            len(raw).toDouble(), len(host).toDouble(), len(path).toDouble(), len(query).toDouble(), len(p.fragment).toDouble(),
            path.split('/').count { it.isNotEmpty() }.toDouble(), query.split('&').count { it.isNotEmpty() }.toDouble(),
            count(host, '.').toDouble(), count(host, '-').toDouble(), digits(host).toDouble(), maxOf(labels.size - 2, 0).toDouble(),
            b(isIp), b(p.port != null && p.port != 0),
            b('@' in raw.substringBefore('?')), b("//" in path),
            b("xn--" in host), b(raw.any { it.code > 127 }),
            count(raw, '%').toDouble(), digits(raw).toDouble() / n,
            raw.count { it in "~_=&!*$;,+" }.toDouble(), entropy(host), entropy(path),
            (tokens.maxOfOrNull { it.length } ?: 0).toDouble(), b(HEX_RUN.containsMatchIn(foldedUrl)),
            b(MlLists.SUSP_EXT.any { path.lowercase().endsWith(it) }),
            b(tld in MlLists.RISKY_TLDS), b(tld == "vn"), len(tld).toDouble(),
            b(host in MlLists.SHORTENERS), b(host.startsWith("www.")),
            countKeywords(outside, MlLists.LURE_VI).toDouble(), countKeywords(outside, MlLists.LURE_EN).toDouble(),
            outsideBrand.dist, b(outsideBrand.exact),
            b(outsideBrand.exact && outsideBrand.brand !in regSquashed),
            b(regBrand.exact),
            len(regLabel).toDouble(), count(regLabel, '-').toDouble(), digits(regLabel).toDouble(), entropy(regLabel),
            regBrand.dist,
            (countKeywords(regSquashed, MlLists.LURE_VI) + countKeywords(regSquashed, MlLists.LURE_EN)).toDouble(),
            b(regBrand.exact && regBrand.brand != regSquashed),
            b(p.platformKind.isNotEmpty()), b(p.platformKind == "path"),
            b(p.platform in MlLists.FORM_HOSTS),
            len(tenantSquashed).toDouble(), tenant.split(SPLIT).count { it.isNotEmpty() }.toDouble(), count(tenant, '-').toDouble(),
            digits(tenantSquashed).toDouble(), entropy(tenantSquashed), consonantRun(tenantSquashed).toDouble(),
            if (tenantLetters.isEmpty()) 0.0 else tenantLetters.count { it in VOWELS }.toDouble() / tenantLetters.length,
            tenantVi.toDouble(), tenantEn.toDouble(), tenantBrand.dist, b(tenantBrand.exact),
            b(p.platform == "sites.google.com" && '.' in p.tenant.substringBefore(' ')),
            b(tenantVi + tenantEn > 0 && tenantBrand.dist <= 0.34),
        )
        check(f.size == MlLists.FEATURE_COUNT)
        return f
    }

    /** Luật cứng cho trang tự dựng trên nền tảng uy tín (`url_features.platform_rule`). */
    fun platformRule(url: String): Rule? {
        val p = parse(url)
        if (p.platform.isEmpty() || p.tenant.isEmpty()) return null
        val tenant = fold(p.tenant)
        val squashed = squash(tenant)
        val m = brandMatch(tenant)
        val lure = MlLists.LURE_VI.filter { it in squashed } + MlLists.LURE_EN.filter { it in squashed }
        if (m.brand.isNotEmpty() && m.dist <= 0.34 && lure.isNotEmpty()) {
            val kind = if (m.exact) "trùng tên" else "viết gần giống"
            return Rule(60, "Trang tự dựng trên ${p.platform} $kind '${m.brand}' kèm từ khoá '${lure[0]}': dấu hiệu giả mạo thương hiệu")
        }
        if (m.brand.isNotEmpty() && m.dist > 0 && m.dist <= 0.34) {
            return Rule(35, "Trang tự dựng trên ${p.platform} có tên gần giống '${m.brand}'")
        }
        if (p.platform in MlLists.FORM_HOSTS && lure.isNotEmpty()) {
            return Rule(25, "Biểu mẫu trên ${p.platform} kèm từ khoá '${lure[0]}'")
        }
        return null
    }

    /** Mã hóa URL thành dãy số cho char-CNN (`url_features.char_encode`). */
    fun charEncode(url: String, maxLen: Int): IntArray {
        var s = pyStrip(url)
        if ("://" in take(s, 12)) s = s.substringAfter("://")
        s = s.lowercase()
        if (s.startsWith("www.")) s = s.substring(4)
        var cut = s.length
        for (c in "/?#") { val i = s.indexOf(c); if (i >= 0) cut = minOf(cut, i) }
        if (cut == s.length || s[cut] != '/') s = s.substring(0, cut) + "/" + s.substring(cut)
        var chars = cps(s)
        if (chars.size > maxLen) {
            val head = maxLen * 3 / 4
            chars = chars.copyOfRange(0, head) + chars.copyOfRange(chars.size - (maxLen - head), chars.size)
        }
        val ids = IntArray(maxLen)
        for (i in chars.indices) ids[i] = if (chars[i] in 32..126) chars[i] - 30 else 1
        return ids
    }
}
