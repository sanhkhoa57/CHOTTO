package vn.chotto.app

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color as AndroidColor
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.provider.Browser
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import vn.chotto.app.ui.theme.Bg
import vn.chotto.app.ui.theme.Z
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import vn.chotto.app.ui.theme.CHOTTOTheme

class MainActivity : ComponentActivity() {

    private val shield by lazy { Shield.get(this) }
    private val settings by lazy { shield.settings }
    private val logDb by lazy { LogDb(this) }

    /** Link đáng ngờ đang chờ quyết định; `null` = giao diện ứng dụng (mở từ màn hình chính). */
    private var current by mutableStateOf<LinkInspector.Result?>(null)

    /** Đang chạy Tầng 3 (tra tuổi tên miền, tối đa ~2 giây). */
    private var checking by mutableStateOf(false)
    private var isDefault by mutableStateOf(false)
    private var lang by mutableStateOf("en")

    /** Đã ghi quyết định cho link đang hiện chưa (đóng bằng Back/Home = "không mở"). */
    private var decided = false
    private var shownAt = 0L
    private var generation = 0

    override fun onResume() {
        super.onResume()
        isDefault = isDefaultBrowser(this)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        lang = settings.language
        // Lên lịch cập nhật danh sách đen hằng ngày (WorkManager nhớ lịch, KEEP nên không tạo trùng).
        Thread { BlacklistUpdater.schedule(this, settings.autoUpdate) }.start()
        if (handle(intent)) return
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.light(AndroidColor.TRANSPARENT, AndroidColor.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.light(AndroidColor.TRANSPARENT, AndroidColor.TRANSPARENT),
        )
        setContent {
            CHOTTOTheme {
                CompositionLocalProvider(LocalLang provides lang) {
                    val home = !checking && current == null
                    // Trang app (skin Zeno): thanh trạng thái trắng như đầu trang, thanh điều hướng hệ thống xám như thanh tab đáy.
                    Box(
                        Modifier.fillMaxSize()
                            .drawBehind {
                                if (home) {
                                    drawRect(Z.Pane)
                                    drawRect(Z.Bg, topLeft = Offset(0f, size.height / 2), size = Size(size.width, size.height / 2))
                                } else drawRect(Bg)
                            }
                            .windowInsetsPadding(WindowInsets.safeDrawing),
                    ) {
                        val result = current
                        when {
                            checking -> CheckingScreen()
                            result != null -> WarningScreen(
                                result = result,
                                frictionSeconds = settings.frictionFor(result.level),
                                advice = if (settings.aiAdvice) Advisor.advise(result.signals, lang) else null,
                                onClose = { decide("cancel"); finish() },
                                onOpenAnyway = { decide("proceed"); openInRealBrowser(result.openUrl) },
                            )
                            else -> HomeApp(
                                shield = shield,
                                settings = settings,
                                logDb = logDb,
                                isDefault = isDefault,
                                onLanguage = { lang = it; settings.language = it },
                                onShareCsv = ::shareCsv,
                            )
                        }
                    }
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (isFinishing) {
            // Màn cảnh báo vừa bị đóng (Home) đang huỷ dở mà link mới đã tới: Android vẫn giao link cho Activity đang
            // huỷ, nên link sẽ mất theo. Mở một phiên mới sạch để kiểm tra link này.
            // Referrer của phiên mới sẽ là chính CHOTTO: nhớ lại nguồn thật cho phiên đó.
            intent.dataString?.let { relaunch = it to sourceOf(intent) }
            startActivity(Intent(intent).setClass(this, MainActivity::class.java)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK))
            return
        }
        setIntent(intent)
        handle(intent)
    }

    override fun onDestroy() {
        // Màn cảnh báo bị đóng (Back, vuốt bỏ) mà chưa bấm "Vẫn mở" = không mở.
        if (isFinishing && !isChangingConfigurations) decide("cancel")
        super.onDestroy()
    }
    // KHÔNG đóng màn cảnh báo trong onStop: sau khi bấm Home, Android gọi onStop trễ ~1 giây, lúc đó link MỚI có thể
    // đã được giao vào chính Activity này; đóng ở onStop sẽ làm mất link mới. Màn cảnh báo để nguyên là an toàn
    // (quay lại vẫn phải chờ đếm ngược).

    /**
     * Thẩm định link trong `intent`. Link an toàn được chuyển ngay sang trình duyệt thật.
     * @return `true` nếu Activity đã kết thúc (không cần dựng giao diện).
     */
    private fun handle(intent: Intent?): Boolean {
        generation++
        // Intent mới thay link đang chờ quyết định: link cũ coi như không mở.
        if (current != null) decide("cancel")
        val uri = intent?.takeIf { it.action == Intent.ACTION_VIEW }?.data
        if (uri == null) {
            current = null
            checking = false
            return false
        }
        // Chỉ kiểm link mở từ Zalo (nguồn đọc NGAY tại đây: trong onNewIntent hệ thống chỉ giữ referrer mới tạm thời).
        if (!LinkSource.shouldInspect(sourceOf(intent), settings.inspectUnknown)) {
            current = null
            checking = false
            openInRealBrowser(uri.toString())
            return isFinishing
        }
        // Thẩm định ngoài luồng giao diện: Tầng 2.5 phải nạp và chạy model, Tầng 3 chờ mạng (tối đa TIER3_TIMEOUT_S giây).
        current = null
        checking = true
        val token = generation
        lifecycleScope.launch {
            val result = withContext(Dispatchers.IO) {
                // Lỗi ngoài dự kiến thì cảnh báo (fail-safe), không bao giờ mở thẳng.
                runCatching {
                    val (prelim, job) = shield.inspectFast(uri.toString())
                    if (job == null) prelim else runCatching { shield.complete(job) }.getOrDefault(prelim)
                }.getOrElse { shield.inspector.unparseable(uri.toString()) }
            }
            if (token == generation) {
                checking = false
                dispatch(result)
            }
        }
        return false
    }

    /**
     * Nguồn của link trong `intent`. Đọc riêng referrer hệ thống (app thật đã mở link) và referrer app tự khai
     * (`EXTRA_REFERRER`/`EXTRA_REFERRER_NAME`; `getReferrer()` ưu tiên chúng nên phải tạm giấu đi mới thấy bản hệ thống).
     */
    private fun sourceOf(intent: Intent): LinkSource.Kind {
        val declared = mutableListOf<String>()
        runCatching {
            @Suppress("DEPRECATION")
            (intent.getParcelableExtra(Intent.EXTRA_REFERRER) as? Uri)?.let { declared += it.toString() }
        }
        runCatching { intent.getStringExtra(Intent.EXTRA_REFERRER_NAME)?.let { declared += it } }
        runCatching {
            intent.getStringExtra(Browser.EXTRA_APPLICATION_ID)?.trim()?.takeIf { it.isNotEmpty() }
                ?.let { declared += "android-app://$it" }
        }
        val saved = getIntent()
        val system = try {
            setIntent(Intent(intent).apply { removeExtra(Intent.EXTRA_REFERRER); removeExtra(Intent.EXTRA_REFERRER_NAME) })
            referrer?.toString()
        } catch (_: Exception) {
            null
        } finally {
            setIntent(saved)
        }
        // CHOTTO tự mở lại chính nó (xem onNewIntent): dùng nguồn đã đọc từ lần nhận link gốc. Giữ trong bộ nhớ,
        // không qua extra của intent để app khác không giả được.
        relaunch?.let { (link, kind) ->
            if (link == intent.dataString) {
                relaunch = null
                return kind
            }
        }
        val kind = LinkSource.classify(listOfNotNull(system) + declared, packageName)
        if (kind != LinkSource.Kind.UNKNOWN) return kind
        return LinkSource.fromRecentApps(UsageAccess.recentApps(this), packageName)
    }

    /** Link sạch: mở ngay. Đáng ngờ: hiện màn cảnh báo. @return `true` nếu đã kết thúc Activity. */
    private fun dispatch(result: LinkInspector.Result): Boolean {
        if (!result.isSuspicious) {
            if (settings.logDecisions) logDb.record(result, "auto_open", 0)
            openInRealBrowser(result.openUrl)
            return isFinishing
        }
        current = result
        decided = false
        shownAt = SystemClock.elapsedRealtime()
        return false
    }

    private fun decide(decision: String) {
        val r = current ?: return
        if (decided) return
        decided = true
        if (settings.logDecisions) logDb.record(r, decision, SystemClock.elapsedRealtime() - shownAt)
    }

    private fun t(vi: String, en: String) = if (settings.language == "vi") vi else en

    private fun shareCsv() {
        val send = Intent(Intent.ACTION_SEND).setType("text/csv")
            .putExtra(Intent.EXTRA_SUBJECT, "CHOTTO – ${t("nhật ký", "activity log")}")
            .putExtra(Intent.EXTRA_TEXT, logDb.csv())
        startActivity(Intent.createChooser(send, t("Xuất nhật ký", "Export log")))
    }

    /**
     * Anti-loop: luôn gọi đích danh một trình duyệt KHÁC CHOTTO (ưu tiên Chrome), không bao giờ gửi
     * intent "trơn" vì khi CHOTTO là trình duyệt mặc định, intent đó sẽ quay lại chính nó.
     */
    private fun openInRealBrowser(url: String) {
        val browser = findRealBrowser(this)
        if (browser == null) {
            Toast.makeText(
                this,
                t("Chưa có trình duyệt nào khác CHOTTO trên máy (ví dụ Chrome).", "No other browser than CHOTTO is installed (e.g. Chrome)."),
                Toast.LENGTH_LONG,
            ).show()
            return
        }
        val view = Intent(Intent.ACTION_VIEW, Uri.parse(url))
            .addCategory(Intent.CATEGORY_BROWSABLE)
            .setPackage(browser)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        try {
            startActivity(view)
            finish()
        } catch (_: ActivityNotFoundException) {
            Toast.makeText(this, t("Không mở được trình duyệt.", "Could not open the browser."), Toast.LENGTH_LONG).show()
        }
    }
}

private const val CHROME = "com.android.chrome"
/** Link + nguồn đang chờ phiên Activity mới nhận lại. */
private var relaunch: Pair<String, LinkSource.Kind>? = null

/** Gói của trình duyệt thật để chuyển link sang: Chrome nếu có, không thì trình duyệt khác bất kỳ (trừ CHOTTO). */
fun findRealBrowser(context: Context): String? {
    val probe = Intent(Intent.ACTION_VIEW, Uri.parse("https://example.com")).addCategory(Intent.CATEGORY_BROWSABLE)
    val flags = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) PackageManager.MATCH_ALL else 0
    @Suppress("DEPRECATION")
    val packages = context.packageManager.queryIntentActivities(probe, flags)
        .map { it.activityInfo.packageName }
        .filter { it != context.packageName }
        .distinct()
    return packages.firstOrNull { it == CHROME } ?: packages.firstOrNull()
}

/** CHOTTO đang là trình duyệt mặc định? */
fun isDefaultBrowser(context: Context): Boolean {
    val probe = Intent(Intent.ACTION_VIEW, Uri.parse("https://example.com"))
    @Suppress("DEPRECATION")
    val info = context.packageManager.resolveActivity(probe, PackageManager.MATCH_DEFAULT_ONLY)
    return info?.activityInfo?.packageName == context.packageName
}
