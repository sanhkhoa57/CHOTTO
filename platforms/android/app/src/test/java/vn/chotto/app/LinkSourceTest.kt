package vn.chotto.app

import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import vn.chotto.app.LinkSource.Kind

class LinkSourceTest {
    private val self = "vn.chotto.app"
    private fun kind(vararg refs: String, internal: Kind? = null) = LinkSource.classify(refs.toList(), self, internal)

    @Test fun zaloAppIsZalo() {
        assertEquals(Kind.ZALO, kind("android-app://com.zing.zalo"))
        assertEquals(Kind.ZALO, kind("android-app://com.zing.zalo/"))
        assertEquals(Kind.ZALO, kind("android-app://COM.ZING.ZALO"))
        assertEquals(Kind.ZALO, kind("android-app://com.zing.zalo.beta"))
    }

    @Test fun lookalikePackageIsNotZalo() {
        assertEquals(Kind.OTHER, kind("android-app://com.zing.zalofake"))
        assertEquals(Kind.OTHER, kind("android-app://vn.zalo.clone"))
    }

    @Test fun otherAppsAreOther() {
        assertEquals(Kind.OTHER, kind("android-app://com.facebook.orca"))
        assertEquals(Kind.OTHER, kind("android-app://com.google.android.gm"))
    }

    @Test fun noReferrerIsUnknown() {
        assertEquals(Kind.UNKNOWN, kind())
        assertEquals(Kind.UNKNOWN, kind("https://example.com/"))
        assertEquals(Kind.UNKNOWN, kind("android-app://"))
    }

    @Test fun systemIntermediariesAreUnknownNotOther() {
        assertEquals(Kind.UNKNOWN, kind("android-app://android"))
        assertEquals(Kind.UNKNOWN, kind("android-app://com.android.intentresolver"))
        assertEquals(Kind.UNKNOWN, kind("android-app://com.google.android.intentresolver"))
        assertEquals(Kind.UNKNOWN, kind("android-app://com.android.systemui"))
        assertEquals(Kind.UNKNOWN, kind("android-app://com.miui.securitycenter"))
        assertEquals(Kind.ZALO, kind("android-app://android", "android-app://com.zing.zalo"))
        assertEquals(Kind.OTHER, kind("android-app://android", "android-app://com.facebook.orca"))
    }

    @Test fun previousAppDecidesWhenNoReferrer() {
        fun guess(vararg apps: String) = LinkSource.fromRecentApps(apps.toList(), self)
        assertEquals(Kind.ZALO, guess(self, "com.zing.zalo", "com.facebook.orca"))
        assertEquals(Kind.ZALO, guess("com.android.intentresolver", "com.zing.zalo"))
        assertEquals(Kind.OTHER, guess("com.facebook.orca", "com.zing.zalo"))
        assertEquals(Kind.UNKNOWN, guess())
        assertEquals(Kind.UNKNOWN, guess(self, "com.android.systemui"))
    }

    /** Zalo tự khai referrer web thì vẫn là Zalo; bất kỳ nguồn nào là Zalo đều thắng (link Zalo không bao giờ lọt). */
    @Test fun anyZaloSignalWins() {
        assertEquals(Kind.ZALO, kind("https://chat.zalo.me/"))
        assertEquals(Kind.ZALO, kind("android-app://com.android.chrome", "android-app://com.zing.zalo"))
        assertEquals(Kind.ZALO, kind("android-app://com.facebook.orca", "https://zalo.me/x"))
        assertEquals(Kind.UNKNOWN, kind("https://notzalo.me/"))
    }

    @Test fun selfReferrerUsesTrustedInternalSource() {
        assertEquals(Kind.UNKNOWN, kind("android-app://vn.chotto.app"))
        assertEquals(Kind.ZALO, kind("android-app://vn.chotto.app", internal = Kind.ZALO))
        assertEquals(Kind.OTHER, kind("android-app://vn.chotto.app", internal = Kind.OTHER))
        assertEquals(Kind.ZALO, kind("android-app://com.facebook.orca", internal = Kind.ZALO))
    }

    @Test fun inspectionPolicy() {
        assertTrue(LinkSource.shouldInspect(Kind.ZALO, false))
        assertTrue(LinkSource.shouldInspect(Kind.ZALO, true))
        assertFalse(LinkSource.shouldInspect(Kind.OTHER, false))
        assertFalse(LinkSource.shouldInspect(Kind.OTHER, true))
        assertFalse(LinkSource.shouldInspect(Kind.UNKNOWN, false))
        assertTrue(LinkSource.shouldInspect(Kind.UNKNOWN, true))
    }
}

/** Danh sách đen không được chặn cả dịch vụ rút gọn (bản sửa `bit.ly` của Desktop 1.6.0). */
class ShortenerBlacklistTest {
    private val rules: Rules by lazy {
        val a = File("src/main/assets")
        Rules.parse(File(a, "rules.json").readText(), File(a, "popular_vn.txt").readText(), File(a, "public_suffix_list.dat").readText())
    }
    private val protectedDomains by lazy { BlacklistEntry.protectedDomains(rules) }
    private fun accepted(line: String) = BlacklistEntry.acceptedKey(line, rules, protectedDomains)

    @Test fun bareShortenerIsDropped() {
        assertTrue("bit.ly" in rules.shorteners)
        assertNull(accepted("bit.ly"))
        assertNull(accepted("bit.ly."))
        assertNull(accepted("https://bit.ly/"))
        assertNull(accepted("||bit.ly^"))
    }

    @Test fun shortenerWithPathIsKept() {
        assertEquals("bit.ly/abc123", accepted("https://bit.ly/abc123"))
    }

    @Test fun normalDomainIsKept() {
        assertNotNull(accepted("vietcombank-xacnhan.top"))
    }

    /** `blacklist.fp` dựng bằng bản cũ có `bit.ly`: lúc tra phải bỏ qua, nhưng vẫn khớp mục có đường dẫn. */
    @Test fun oldListWithBareShortenerDoesNotBlockAllShortLinks() {
        val set = FingerprintSet.of(longArrayOf(FingerprintSet.fingerprint("bit.ly"), FingerprintSet.fingerprint("bit.ly/bad1")))
        val skip: (String) -> Boolean = { BlacklistEntry.isShortener(it, rules) }
        assertNull(set.lookup("bit.ly", "/good", rules.psl, skip))
        assertEquals("bit.ly/bad1", set.lookup("bit.ly", "/bad1", rules.psl, skip))
        assertEquals("bit.ly", set.lookup("bit.ly", "/good", rules.psl))   // không có bộ lọc = hành vi cũ
    }
}
