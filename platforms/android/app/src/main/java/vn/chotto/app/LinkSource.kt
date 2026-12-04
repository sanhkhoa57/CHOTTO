package vn.chotto.app

/**
 * Nguồn của một link (giống `Caller.from_zalo` của Desktop): CHOTTO kiểm link mở từ Zalo và (mặc định) link
 * không rõ nguồn (vì nhiều máy Android ẩn referrer qua hệ thống trung gian); link biết chắc từ app khác mở thẳng.
 *
 * Đầu vào là các chuỗi referrer: `android-app://<gói>` (hệ thống điền theo app đã mở link hoặc `EXTRA_APPLICATION_ID`)
 * hoặc URL web mà app gọi tự khai (`EXTRA_REFERRER`). Có nguồn nào là Zalo thì coi là Zalo: app khác giả làm Zalo
 * chỉ làm link bị kiểm thêm, không bao giờ làm một link Zalo lọt qua.
 */
object LinkSource {
    enum class Kind { ZALO, OTHER, UNKNOWN }

    /** Gói Android của Zalo (bản chính và các biến thể cùng tiền tố). */
    private const val ZALO_PACKAGE = "com.zing.zalo"

    /**
     * Các gói trung gian của hệ điều hành (bộ chọn ứng dụng, cầu nối hệ thống...): không thể biết app gốc là Zalo
     * hay app khác nên coi như không rõ nguồn (`UNKNOWN`), tuyệt đối không xếp thành `OTHER` kẻo làm lọt link Zalo.
     */
    private val SYSTEM_INTERMEDIARIES = setOf(
        "android",
        "com.android.intentresolver",
        "com.google.android.intentresolver",
        "com.android.systemui",
        "com.miui.securitycenter",
        "com.oplus.appplatform",
        "com.coloros.safecenter",
    )

    fun isZaloPackage(pkg: String): Boolean {
        val p = pkg.trim().lowercase()
        return p == ZALO_PACKAGE || p.startsWith("$ZALO_PACKAGE.")
    }

    fun isSystemIntermediary(pkg: String): Boolean = pkg.trim().lowercase() in SYSTEM_INTERMEDIARIES

    /** Gói trong `android-app://<gói>[/...]`, hoặc `null` nếu không phải dạng đó. */
    fun packageOf(referrer: String): String? {
        val prefix = "android-app://"
        if (!referrer.startsWith(prefix, ignoreCase = true)) return null
        return referrer.substring(prefix.length).substringBefore('/').trim().lowercase().ifEmpty { null }
    }

    private fun isZaloWeb(referrer: String): Boolean {
        val url = Url.parse(referrer) ?: return false
        if (url.scheme != "http" && url.scheme != "https") return false
        return LinkInspector.inDomain(url.host, "zalo.me")
    }

    /**
     * @param referrers các referrer đọc được (hệ thống + app tự khai), theo thứ tự bất kỳ.
     * @param selfPackage gói của CHOTTO: referrer là chính CHOTTO thì không tính (xem `trustedInternal`).
     * @param trustedInternal nguồn CHOTTO tự chuyển kèm khi mở lại chính nó (chỉ tin khi referrer hệ thống là CHOTTO).
     */
    fun classify(referrers: List<String>, selfPackage: String, trustedInternal: Kind? = null): Kind {
        var other = false
        for (r in referrers) {
            val pkg = packageOf(r)
            when {
                pkg != null && isZaloPackage(pkg) -> return Kind.ZALO
                pkg == null && isZaloWeb(r) -> return Kind.ZALO
                pkg != null && pkg != selfPackage.lowercase() && !isSystemIntermediary(pkg) -> other = true
            }
        }
        if (trustedInternal == Kind.ZALO) return Kind.ZALO
        if (other) return Kind.OTHER
        return trustedInternal ?: Kind.UNKNOWN
    }

    /**
     * Đoán nguồn từ các app vừa ở trên màn hình (mới nhất trước), dùng khi app mở link không khai gì.
     * Bỏ qua chính CHOTTO và các gói trung gian của hệ thống; app đầu tiên còn lại quyết định.
     */
    fun fromRecentApps(recent: List<String>, selfPackage: String): Kind {
        val previous = recent.firstOrNull { !it.equals(selfPackage, ignoreCase = true) && !isSystemIntermediary(it) }
            ?: return Kind.UNKNOWN
        return if (isZaloPackage(previous)) Kind.ZALO else Kind.OTHER
    }

    /** Có kiểm link không, hay chuyển thẳng sang trình duyệt (giống `forwards_unchecked` của Desktop). */
    fun shouldInspect(kind: Kind, inspectUnknown: Boolean): Boolean =
        kind == Kind.ZALO || (kind == Kind.UNKNOWN && inspectUnknown)
}
