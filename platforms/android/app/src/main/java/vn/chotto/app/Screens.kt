package vn.chotto.app

import android.app.role.RoleManager
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings as AndroidSettings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.togetherWith
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.interaction.collectIsDraggedAsState
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.ProvideTextStyle
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.graphics.vector.group
import androidx.compose.ui.graphics.vector.rememberVectorPainter
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import vn.chotto.app.ui.theme.Accent
import vn.chotto.app.ui.theme.DangerInk
import vn.chotto.app.ui.theme.Faint
import vn.chotto.app.ui.theme.Ink
import vn.chotto.app.ui.theme.Line
import vn.chotto.app.ui.theme.LineStrong
import vn.chotto.app.ui.theme.Mono
import vn.chotto.app.ui.theme.Muted
import vn.chotto.app.ui.theme.Ok
import vn.chotto.app.ui.theme.OkChip
import vn.chotto.app.ui.theme.Onest
import vn.chotto.app.ui.theme.ShieldOk
import vn.chotto.app.ui.theme.Surface
import vn.chotto.app.ui.theme.Warn
import vn.chotto.app.ui.theme.Danger
import vn.chotto.app.ui.theme.HighSolid
import vn.chotto.app.ui.theme.WarnOn
import vn.chotto.app.ui.theme.WarnSolid
import vn.chotto.app.ui.theme.Bg
import vn.chotto.app.ui.theme.Inter
import vn.chotto.app.ui.theme.Z

/** Ngôn ngữ giao diện: "en" | "vi". */
val LocalLang = compositionLocalOf { "en" }

@Composable
fun tr(vi: String, en: String): String = if (LocalLang.current == "vi") vi else en

/** "Hôm nay, 14:56" / "Hôm qua, 14:56" / "29-11, 08:23" như `when()` của app.js. */
@Composable
private fun whenText(ts: Long): String {
    val vi = LocalLang.current == "vi"
    val hm = SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(ts))
    val day = Calendar.getInstance().apply { timeInMillis = ts; set(Calendar.HOUR_OF_DAY, 12) }
    val today = Calendar.getInstance().apply { set(Calendar.HOUR_OF_DAY, 12) }
    val days = Math.round((today.timeInMillis - day.timeInMillis) / 86_400_000.0).toInt()
    return when (days) {
        0 -> if (vi) "Hôm nay, $hm" else "Today, $hm"
        1 -> if (vi) "Hôm qua, $hm" else "Yesterday, $hm"
        else -> SimpleDateFormat(if (vi) "dd-MM" else "MM/dd", Locale.getDefault()).format(Date(ts)) + ", $hm"
    }
}

// ---- Đang kiểm tra (Tầng 3) -----------------------------------------------------------------------

@Composable
fun CheckingScreen() {
    Column(Modifier.fillMaxSize().appBackground(), verticalArrangement = Arrangement.Center, horizontalAlignment = Alignment.CenterHorizontally) {
        CircularProgressIndicator(color = Accent, strokeWidth = 2.5.dp, modifier = Modifier.size(30.dp))
        Spacer(Modifier.height(16.dp))
        Text(tr("Chotto đang kiểm tra link…", "Chotto is checking the link…"), color = Muted, fontSize = 15.sp, fontWeight = FontWeight.Medium)
    }
}

// ---- Cửa sổ ứng dụng: skin "Zeno" của Desktop (chotto/web/app.html + zeno.css), chỉnh cho điện thoại ----------------
// Desktop: thanh bên trái + đầu trang + nội dung. Điện thoại: đầu trang giữ nguyên, thanh bên thành thanh chữ ở đáy.

private enum class Tab(val vi: String, val en: String) {
    HOME("Tổng quan", "Overview"),
    CHECK("Kiểm tra link", "Check"),
    LOG("Nhật ký", "Activity"),
    GUIDE("Zalo", "Zalo"),
    SETTINGS("Cài đặt", "Settings"),
}

private const val SITE_HOME = "https://chotto.id.vn/"
private const val SITE_COMMUNITY = "https://chotto.id.vn/community/"

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun HomeApp(
    shield: Shield,
    settings: Settings,
    logDb: LogDb,
    isDefault: Boolean,
    onLanguage: (String) -> Unit,
    onShareCsv: () -> Unit,
) {
    var tab by remember { mutableStateOf(Tab.HOME) }
    var logVersion by remember { mutableIntStateOf(0) }       // tăng khi xóa nhật ký: các tab đọc lại
    var listVersion by remember { mutableIntStateOf(0) }      // tăng khi cập nhật danh sách: dòng trạng thái đọc lại
    var updating by remember { mutableStateOf(false) }
    var updateStatus by remember { mutableStateOf("") }
    val downloading = tr("Đang tải…", "Downloading…")
    val okText = tr("Đã cập nhật: %s mục", "Updated: %s entries")
    val same = tr("Không có dữ liệu mới (giữ nguyên danh sách).", "No new data (list unchanged).")
    val update = {
        if (!updating) {
            updating = true
            updateStatus = downloading
            Thread {
                val n = runCatching { shield.updateBlacklist() }.getOrDefault(0)
                updateStatus = if (n > 0) okText.format("%,d".format(n).replace(',', '.')) else same
                updating = false
                listVersion++
            }.start()
        }
    }
    ProvideTextStyle(LocalTextStyle.current.copy(fontFamily = Inter)) {
        Column(Modifier.fillMaxSize().background(Z.Pane)) {
            TopBar(isDefault, blacklistText(shield, listVersion), updating, update)
            Box(Modifier.weight(1f)) {
                AnimatedContent(
                    tab,
                    transitionSpec = {
                        // Chuyển tab: cả trang trượt lên 8dp + hiện dần .34s (zRise của zeno.css).
                        (fadeIn(tween(340, easing = ZenoEase)) + slideInVertically(tween(340, easing = ZenoEase)) { it / 60 }) togetherWith
                            fadeOut(tween(120))
                    },
                    label = "tab",
                ) { t ->
                    when (t) {
                        Tab.HOME -> HomeTab(isDefault, shield) { tab = it }
                        Tab.CHECK -> CheckTab(shield)
                        Tab.LOG -> LogTab(logDb, settings, logVersion, onShareCsv) { logVersion++ }
                        Tab.GUIDE -> GuideTab(isDefault) { tab = Tab.CHECK }
                        Tab.SETTINGS -> SettingsTab(settings, isDefault, updating, updateStatus.ifEmpty { blacklistText(shield, listVersion) }, update, onLanguage)
                    }
                }
            }
            if (!WindowInsets.isImeVisible) BottomTabs(Tab.entries.map { tr(it.vi, it.en) }, tab.ordinal) { tab = Tab.entries[it] }
        }
    }
}

private val ZenoEase = CubicBezierEasing(.22f, 1f, .36f, 1f)

/** Đầu trang `.tb`: ô logo trắng + "Chotto" + dòng trạng thái, nút đặc "Cập nhật" bên phải. */
@Composable
private fun TopBar(on: Boolean, listText: String, updating: Boolean, onUpdate: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().background(Z.Pane).padding(start = 18.dp, end = 18.dp, top = 14.dp, bottom = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.size(44.dp).clip(CardShape).background(Color.White).border(BorderStroke(1.dp, Z.Line), CardShape)) {
            Image(
                painterResource(R.mipmap.ic_launcher_foreground), contentDescription = null,
                contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize().scale(1.5f),
            )
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text("Chotto", color = Z.Ink, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
            if (on) {
                Text(
                    tr("Đang được bảo vệ", "Protected") + " · " + listText, color = Z.Ink2, fontSize = 12.5.sp, lineHeight = 16.sp,
                    maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 2.dp),
                )
            } else {
                // Chưa bảo vệ: chữ vàng đồng, font có chân (Newsreader trên Desktop; điện thoại dùng serif của máy).
                Text(
                    tr("Chưa bảo vệ", "Not protecting yet"), color = Z.Caution, fontSize = 15.sp, fontFamily = FontFamily.Serif,
                    fontWeight = FontWeight.Medium, modifier = Modifier.padding(top = 1.dp),
                )
            }
        }
        Spacer(Modifier.width(10.dp))
        Box(
            Modifier.height(38.dp).clip(CtlShape).background(Z.Solid).clickable(enabled = !updating, role = Role.Button, onClick = onUpdate)
                .padding(horizontal = 14.dp),
            contentAlignment = Alignment.Center,
        ) {
            Text(if (updating) tr("Đang cập nhật…", "Updating…") else tr("Cập nhật", "Update"), color = Z.SolidInk, fontSize = 13.sp, fontWeight = FontWeight.Medium)
        }
    }
}

/** Trang cuộn của một tab: lề 18. */
@Composable
private fun Pane(content: @Composable () -> Unit) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(start = 18.dp, end = 18.dp, top = 4.dp, bottom = 28.dp)) {
        content()
    }
}

@Composable
private fun blacklistText(shield: Shield, version: Int = 0): String {
    val context = LocalContext.current
    val count by produceState(-1, version) { value = withContext(Dispatchers.IO) { shield.blacklist.count() } }
    val last = BlacklistUpdater.lastSuccess(context)
    val n = if (count < 0) "…" else "%,d".format(count).replace(',', '.')
    if (last == 0L) return tr("Danh sách lừa đảo: $n mục (bản kèm app)", "Scam list: $n entries (built-in copy)")
    return tr("Danh sách lừa đảo cập nhật: ${whenText(last)}", "Scam list updated: ${whenText(last)}")
}

/** Mở trang web bằng trình duyệt thật (không gửi intent trơn: Chotto là trình duyệt mặc định, link sẽ quay về chính nó). */
private fun openSite(context: Context, url: String) {
    val browser = findRealBrowser(context) ?: return
    runCatching {
        context.startActivity(
            Intent(Intent.ACTION_VIEW, Uri.parse(url)).addCategory(Intent.CATEGORY_BROWSABLE).setPackage(browser)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        )
    }
}

// ---- Tab "Tổng quan" ----------------------------------------------------------------------------

@Composable
private fun HomeTab(isDefault: Boolean, shield: Shield, go: (Tab) -> Unit) {
    val context = LocalContext.current
    val hasBrowser = remember { findRealBrowser(context) != null }
    val roleLauncher = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { }
    Pane {
        if (!isDefault) GuardStrip { requestDefaultBrowser(context) { roleLauncher.launch(it) } }
        if (!hasBrowser) {
            Text(
                tr(
                    "Chưa thấy trình duyệt nào khác trên máy. Chotto cần một trình duyệt thật (ví dụ Chrome) để mở link an toàn.",
                    "No other browser found. Chotto needs a real browser (e.g. Chrome) to open safe links.",
                ),
                color = Z.DangerInk, fontSize = 13.5.sp, lineHeight = 19.sp, modifier = Modifier.padding(bottom = 14.dp, start = 2.dp),
            )
        }
        Hero(go) { openSite(context, SITE_HOME) }
        Row(Modifier.fillMaxWidth().padding(top = 26.dp, bottom = 14.dp), verticalAlignment = Alignment.Bottom) {
            Text(tr("Tìm hiểu Chotto", "Learn Chotto"), color = Z.Ink, fontSize = 20.sp, fontWeight = FontWeight.SemiBold, letterSpacing = (-0.3).sp, modifier = Modifier.weight(1f))
            Text(
                "chotto.id.vn", color = Z.Muted, fontSize = 13.sp,
                modifier = Modifier.clip(CtlShape).clickable(role = Role.Button) { openSite(context, SITE_HOME) }.padding(vertical = 2.dp),
            )
        }
        // Desktop xếp 3 thẻ một hàng; điện thoại hẹp nên cho cuộn ngang, thẻ sau ló mép để biết còn nữa.
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            LearnCard(R.drawable.card_check, "URL", tr("Kiểm tra link", "Check a link"), tr("Dán link bất kỳ để xem nó thật sự dẫn tới đâu trước khi bấm.", "Paste any link to see where it really goes before you tap it.")) { go(Tab.CHECK) }
            LearnCard(R.drawable.site_day, "WEB", tr("Trang Chotto", "The Chotto site"), tr("Tải bản Windows, macOS và xem hướng dẫn. Bấm nút hoa để bật giao diện Sakura.", "Get the Windows and macOS apps and read the guides. Tap the flower for the Sakura look.")) { openSite(context, SITE_HOME) }
            LearnCard(R.drawable.site_tree, "WEB", tr("Cây cộng đồng", "The community tree"), tr("Mỗi chiếc lá là một tên miền lừa đảo có thật. Kéo để xoay cây, chạm vào lá để xem.", "Every leaf is a real scam domain. Drag to turn the tree and tap a leaf.")) { openSite(context, SITE_COMMUNITY) }
        }
        ZaloCard()
    }
}

/** Dải "Chưa bảo vệ" (`.guard.off` của Zeno): mascot giơ tay chặn trên ô nền kem, chữ, nút đặc. Không dùng đỏ. */
@Composable
private fun GuardStrip(onInstall: () -> Unit) {
    Column(Modifier.padding(bottom = 14.dp).fillMaxWidth().background(Z.Surface, CardShape).border(BorderStroke(1.dp, Z.LineStrong), CardShape).padding(14.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(56.dp).clip(CardShape).background(Z.GuardTile), contentAlignment = Alignment.BottomCenter) {
                Image(painterResource(R.drawable.guard_stop), contentDescription = null, modifier = Modifier.fillMaxWidth(0.94f), contentScale = ContentScale.FillWidth)
            }
            Spacer(Modifier.width(14.dp))
            Column(Modifier.weight(1f)) {
                Text(tr("Link trong Zalo chưa được kiểm tra", "Links in Zalo aren't being checked"), color = Z.Ink, fontSize = 14.5.sp, fontWeight = FontWeight.SemiBold, lineHeight = 19.sp)
                Text(
                    tr("Đặt Chotto làm trình duyệt mặc định để kiểm tra mọi link trước khi mở.", "Make Chotto the default browser so every link is checked before it opens."),
                    color = Z.Muted, fontSize = 13.sp, lineHeight = 18.sp, modifier = Modifier.padding(top = 2.dp),
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        PillButton(tr("Đặt làm trình duyệt mặc định", "Set as default browser"), onInstall, height = 40.dp, container = Z.Solid, content = Z.SolidInk)
    }
}

private class Slide(val image: Int, val vi: Triple<String, String, String>, val en: Triple<String, String, String>, val action: (go: (Tab) -> Unit, site: () -> Unit) -> Unit)

private val SLIDES = listOf(
    Slide(
        R.drawable.hero_night,
        Triple("Chotto kiểm tra trước", "Mọi link bấm trong Zalo đều được kiểm tra trước khi mở.", "Kiểm tra link"),
        Triple("Chotto checks first", "Every link tapped in Zalo is checked before it opens.", "Check a link"),
    ) { go, _ -> go(Tab.CHECK) },
    Slide(
        R.drawable.hero_mascot,
        Triple("Có cả bản cho máy tính", "Bản Windows và macOS có nhân vật nhỏ trên taskbar, quét được mã QR.", "Tải về"),
        Triple("There's a desktop app too", "Windows and macOS get a small taskbar helper that scans QR codes.", "Download"),
    ) { _, site -> site() },
    Slide(
        R.drawable.hero_day,
        Triple("Nhật ký nằm trên máy bạn", "Chỉ lưu tên miền, không lưu đường dẫn hay nội dung tin nhắn.", "Xem nhật ký"),
        Triple("Your log stays on this phone", "Only domain names are kept, never full addresses or messages.", "See activity"),
    ) { go, _ -> go(Tab.LOG) },
)

/** Ảnh bìa trượt `.hero`: vuốt được, tự chuyển 6 giây (dừng khi đang chạm), dải tối bên trái chứa chữ, thanh chấm ở đáy. */
@Composable
private fun Hero(go: (Tab) -> Unit, site: () -> Unit) {
    val pager = rememberPagerState { SLIDES.size }
    val dragged by pager.interactionSource.collectIsDraggedAsState()
    LaunchedEffect(pager.currentPage, dragged) {
        if (dragged) return@LaunchedEffect
        delay(6000)
        pager.animateScrollToPage((pager.currentPage + 1) % SLIDES.size, animationSpec = tween(500, easing = ZenoEase))
    }
    val vi = LocalLang.current == "vi"
    Box(Modifier.fillMaxWidth().aspectRatio(1.32f).clip(CardShape).background(Z.HeroInk)) {
        HorizontalPager(pager, Modifier.fillMaxSize()) { page ->
            val s = SLIDES[page]
            val (title, body, button) = if (vi) s.vi else s.en
            Box(Modifier.fillMaxSize()) {
                Image(
                    painterResource(s.image), contentDescription = null, contentScale = ContentScale.Crop,
                    alignment = Alignment.CenterEnd, modifier = Modifier.fillMaxSize(),
                )
                // Điện thoại: chữ nằm dưới, dải tối từ đáy lên (Desktop: từ trái sang).
                Box(
                    Modifier.fillMaxSize().background(
                        Brush.verticalGradient(0f to Color.Transparent, 0.38f to Z.HeroInk.copy(alpha = 0.25f), 0.72f to Z.HeroInk.copy(alpha = 0.9f), 1f to Z.HeroInk.copy(alpha = 0.97f)),
                    ),
                )
                Column(Modifier.align(Alignment.BottomStart).padding(start = 20.dp, end = 20.dp, bottom = 30.dp)) {
                    Text(title, color = Color.White, fontSize = 22.sp, lineHeight = 26.sp, fontWeight = FontWeight.SemiBold, letterSpacing = (-0.44).sp)
                    Text(body, color = Z.HeroSub, fontSize = 13.5.sp, lineHeight = 19.sp, modifier = Modifier.padding(top = 6.dp, bottom = 14.dp).widthIn(max = 320.dp))
                    Box(
                        Modifier.height(38.dp).clip(CtlShape).background(Color.White.copy(alpha = 0.2f))
                            .border(BorderStroke(1.dp, Color.White.copy(alpha = 0.16f)), CtlShape)
                            .clickable(role = Role.Button) { s.action(go, site) }.padding(horizontal = 20.dp),
                        contentAlignment = Alignment.Center,
                    ) { Text(button, color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.Medium) }
                }
            }
        }
        Row(Modifier.align(Alignment.BottomCenter).padding(bottom = 10.dp), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            repeat(SLIDES.size) { i ->
                Box(Modifier.size(26.dp, 3.dp).clip(RoundedCornerShape(2.dp)).background(Color.White.copy(alpha = if (i == pager.currentPage) 1f else 0.32f)))
            }
        }
    }
}

/** Thẻ ảnh `.zcard`: ảnh bo 8 có nhãn góc, tên, mô tả. */
@Composable
private fun LearnCard(image: Int, tag: String, title: String, desc: String, onClick: () -> Unit) {
    Column(Modifier.width(236.dp).clip(CardShape).clickable(role = Role.Button, onClick = onClick)) {
        Box(Modifier.fillMaxWidth().aspectRatio(202f / 114f).clip(CardShape).background(Z.Surface2)) {
            Image(painterResource(image), contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
            Text(
                tag, color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.SemiBold,
                modifier = Modifier.align(Alignment.BottomEnd).padding(8.dp).background(Color(0xC70A0A0E), RoundedCornerShape(4.dp)).padding(horizontal = 8.dp, vertical = 3.dp),
            )
        }
        Text(title, color = Z.Ink, fontSize = 14.5.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(top = 12.dp))
        Text(desc, color = Z.Ink2, fontSize = 13.sp, lineHeight = 19.sp, modifier = Modifier.padding(top = 4.dp))
    }
}

/** Các dòng nhật ký `.row`: tên miền + thời điểm, nhãn quyết định bên phải. */
@Composable
private fun LogRows(entries: List<LogDb.Entry>) {
    if (entries.isEmpty()) {
        Text(tr("Chưa có link nào.", "No links yet."), color = Z.Muted, fontSize = 14.5.sp, modifier = Modifier.padding(vertical = 20.dp))
        return
    }
    entries.forEachIndexed { i, e ->
        if (i > 0) Box(Modifier.fillMaxWidth().height(1.dp).background(Z.Line))
        val (label, tone) = when {
            e.decision == "auto_open" -> tr("An toàn", "Safe") to ChipTone.OK
            e.decision == "cancel" -> tr("Bạn đã đóng", "You closed it") to ChipTone.HIGH
            e.decision == "proceed" -> tr("Bạn vẫn mở", "You opened it") to ChipTone.WARN
            else -> e.decision to ChipTone.WARN
        }
        Row(Modifier.fillMaxWidth().padding(vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(e.host.ifEmpty { tr("(không rõ)", "(unknown)") }, color = Z.Ink, fontSize = 14.5.sp, fontWeight = FontWeight.SemiBold)
                Text(whenText(e.ts), color = Z.Muted, fontSize = 12.5.sp, modifier = Modifier.padding(top = 2.dp))
            }
            Spacer(Modifier.width(12.dp))
            Chip(label, tone)
        }
    }
}

// ---- Tab "Cài với Zalo" -------------------------------------------------------------------------

/** Giống tab "Cài với Zalo" của bản Windows: các bước đánh số, thêm phần chọn cách kiểm (A / B) riêng của Android. */
@Composable
private fun GuideTab(isDefault: Boolean, goCheck: () -> Unit) {
    val context = LocalContext.current
    val roleLauncher = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { }
    var usage by remember { mutableStateOf(UsageAccess.granted(context)) }
    LifecycleResumeEffect(Unit) {
        usage = UsageAccess.granted(context)
        onPauseOrDispose { }
    }
    Pane {
        Text(tr("Cài Chotto với Zalo", "Set up Chotto with Zalo"), color = Z.Ink, fontSize = 20.sp, fontWeight = FontWeight.SemiBold)
        Text(
            tr("Mất khoảng một phút. Xong rồi thì link bạn bấm trong Zalo đều qua Chotto trước.", "About a minute. After this, links you tap in Zalo go through Chotto first."),
            color = Z.Muted, fontSize = 13.5.sp, lineHeight = 19.sp, modifier = Modifier.padding(top = 4.dp),
        )
        GuideStep(1, tr("Đặt Chotto làm trình duyệt mặc định", "Make Chotto your default browser"),
            tr("Chỉ có cách này Chotto mới nhận được link bạn bấm. Link an toàn vẫn mở bằng trình duyệt bạn hay dùng.", "This is how Chotto receives the links you tap. Safe links still open in your usual browser.")) {
            PillButton(
                if (isDefault) tr("✓ Đã đặt", "✓ Done") else tr("Đặt làm trình duyệt mặc định", "Set as default browser"),
                { requestDefaultBrowser(context) { roleLauncher.launch(it) } }, primary = !isDefault, enabled = !isDefault,
            )
        }
        GuideStep(2, tr("Bật “Mở bằng trình duyệt web” trong Zalo", "Turn on “Open in web browser” in Zalo"),
            tr("Zalo › Cá nhân › Cài đặt (bánh răng) › Quyền riêng tư › Tiện ích. Nếu không bật, Zalo tự mở link và Chotto không kiểm được.",
                "Zalo › Me › Settings (gear) › Privacy › Utilities. Otherwise Zalo opens links itself and Chotto cannot check them."))
        GuideStep(3, tr("Chọn cách kiểm link", "Choose what gets checked"),
            tr("Zalo không cho app khác biết link đến từ nó, nên có hai cách:", "Zalo does not tell apps that a link came from it, so there are two ways:")) {
            Way(
                tr("Cách A: kiểm mọi link không rõ nguồn (mặc định)", "Way A: check every link of unknown origin (default)"),
                tr("Ưu: không phải cấp quyền; gần như không lọt link Zalo.\nKhuyết: link đáng ngờ từ app khác cũng bị cảnh báo.\nCần: giữ bật “Kiểm cả link không rõ nguồn” trong Cài đặt.",
                    "Pros: no permission needed; Zalo links are very unlikely to slip through.\nCons: suspicious links from other apps are warned about too.\nNeeds: keep “Also check links of unknown origin” on in Settings."),
                active = !usage,
            )
            Way(
                tr("Cách B: chỉ kiểm link từ Zalo (cần cấp quyền)", "Way B: check Zalo links only (needs a permission)"),
                tr("Ưu: link từ app khác mở thẳng, không bị làm phiền.\nKhuyết: link lừa đảo từ app khác cũng mở thẳng; phải cấp quyền cho Chotto thấy app bạn vừa dùng; có thể đoán sai khi chia đôi màn hình hoặc đổi app quá nhanh, khi đó link Zalo có thể lọt.",
                    "Pros: links from other apps open directly.\nCons: scam links from other apps open directly too; Chotto needs a permission that shows which app you just used; the guess can be wrong with split screen or very fast app switching, so a Zalo link may slip through."),
                active = usage,
            )
            Text(
                tr("Bật cách B: bấm nút dưới, bật “Truy cập dữ liệu sử dụng” cho CHOTTO. Nếu bị mờ (“Cài đặt bị hạn chế”): bấm vào mục đó một lần, rồi vào Cài đặt › Ứng dụng › CHOTTO › ⋮ › Cho phép cài đặt bị hạn chế, và bật lại. Muốn về cách A thì tắt quyền.",
                    "To use way B: tap the button and allow “Usage access” for CHOTTO. If it is greyed out (“Restricted setting”): tap it once, then go to Settings › Apps › CHOTTO › ⋮ › Allow restricted settings, and try again. Turn the permission off to return to way A."),
                color = Z.Ink2, fontSize = 13.sp, lineHeight = 19.sp, modifier = Modifier.padding(top = 10.dp, bottom = 10.dp),
            )
            PillButton(
                if (usage) tr("Đang dùng cách B · Mở trang quyền", "Using way B · Open permission page") else tr("Cấp quyền (cách B)", "Allow access (way B)"),
                { UsageAccess.openSettings(context) }, primary = false,
            )
        }
        GuideStep(4, tr("Thử một link", "Try a link"),
            tr("Bấm một link trong Zalo như mọi khi. Link an toàn mở ngay; link đáng ngờ hiện “Khoan đã!”. Messenger và một số app tự mở link bằng trình duyệt riêng nên Chotto không thấy.",
                "Tap a link in Zalo as usual. Safe links open right away; suspicious ones show “Hold on!”. Messenger and some apps open links in their own browser, which Chotto cannot see.")) {
            PillButton(tr("Thử một link mà không mở", "Test a link without opening it"), goCheck, primary = false)
        }
    }
}

@Composable
private fun GuideStep(number: Int, title: String, desc: String, extra: @Composable () -> Unit = {}) {
    AppCard(Modifier.padding(top = 14.dp), PaddingValues(start = 18.dp, end = 18.dp, top = 2.dp, bottom = 16.dp)) {
        CardTitle("$number. $title")
        Text(desc, color = Z.Ink2, fontSize = 13.5.sp, lineHeight = 20.sp, modifier = Modifier.padding(top = 2.dp, bottom = 10.dp))
        extra()
    }
}

@Composable
private fun Way(title: String, body: String, active: Boolean) {
    Column(Modifier.fillMaxWidth().padding(top = 6.dp)) {
        Text(if (active) "● $title" else "○ $title", color = Z.Ink, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, lineHeight = 19.sp)
        Text(body, color = Z.Ink2, fontSize = 13.sp, lineHeight = 19.sp, modifier = Modifier.padding(top = 4.dp))
    }
}

/** Bước riêng của Android: Zalo phải mở link bằng trình duyệt ngoài thì Chotto mới nhận được link. */
@Composable
private fun ZaloCard() {
    AppCard(Modifier.padding(top = 26.dp), PaddingValues(start = 18.dp, end = 18.dp, top = 2.dp, bottom = 16.dp)) {
        CardTitle(tr("Bật trong Zalo", "Turn on in Zalo"))
        Text(
            tr(
                "Zalo › Cá nhân › Cài đặt (bánh răng) › Quyền riêng tư › Tiện ích › bật “Mở bằng trình duyệt web”. " +
                    "Nếu không, Zalo tự mở link trong trình duyệt riêng và Chotto không kiểm tra được.",
                "Zalo › Me › Settings (gear) › Privacy › Utilities › turn on “Open in web browser”. " +
                    "Otherwise Zalo opens links in its own browser and Chotto cannot check them.",
            ),
            color = Z.Ink2, fontSize = 13.5.sp, lineHeight = 20.sp, modifier = Modifier.padding(top = 2.dp),
        )
    }
}

// ---- Tab "Kiểm tra link" ------------------------------------------------------------------------

@Composable
private fun CheckTab(shield: Shield) {
    val context = LocalContext.current
    val lang = LocalLang.current
    var text by remember { mutableStateOf("") }
    var result by remember { mutableStateOf<LinkInspector.Result?>(null) }
    var busy by remember { mutableStateOf(false) }
    var focused by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val keyboard = LocalSoftwareKeyboardController.current
    val run = {
        keyboard?.hide()
        var s = text.trim()
        if (s.isNotEmpty() && !s.contains("://")) s = "https://$s"
        if (s.isNotEmpty() && !busy) {
            busy = true
            scope.launch {
                result = withContext(Dispatchers.IO) { runCatching { shield.inspect(s) }.getOrElse { shield.inspector.unparseable(s) } }
                busy = false
            }
        }
    }
    Pane {
        PageTitle(tr("Kiểm tra link", "Check a link"), tr("Dán link ai đó gửi bạn. Chotto kiểm tra mà không mở trang.", "Paste a link someone sent you. Chotto checks it without opening the page."))
        AppCard(Modifier.padding(top = 18.dp), PaddingValues(16.dp)) {
            BasicTextField(
                value = text,
                onValueChange = { text = it; result = null },
                singleLine = true,
                textStyle = TextStyle(color = Z.Ink, fontSize = 15.sp, fontFamily = Inter),
                cursorBrush = SolidColor(Z.Accent),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Go),
                keyboardActions = KeyboardActions(onGo = { run() }),
                modifier = Modifier.fillMaxWidth().onFocus { focused = it },
                decorationBox = { inner ->
                    // `.field input` của Zeno: nền xám nhạt, viền mảnh; focus = viền xanh + quầng xanh nhạt 3dp.
                    Box(
                        Modifier.fillMaxWidth().height(48.dp)
                            .then(if (focused) Modifier.border(BorderStroke(3.dp, Z.AccentSoft), RoundedCornerShape(9.dp)).padding(3.dp) else Modifier.padding(3.dp))
                            .background(Z.Surface2, CtlShape)
                            .border(BorderStroke(1.dp, if (focused) Z.Accent else Z.Line), CtlShape)
                            .padding(horizontal = 14.dp),
                        contentAlignment = Alignment.CenterStart,
                    ) {
                        if (text.isEmpty()) Text(tr("Dán link vào đây", "Paste a link here"), color = Z.Faint, fontSize = 15.sp)
                        inner()
                    }
                },
            )
            Spacer(Modifier.height(10.dp))
            PillButton(tr("Kiểm tra", "Check"), { run() }, enabled = !busy)
            when {
                busy -> Text(tr("Đang kiểm tra…", "Checking…"), color = Z.Muted, fontSize = 14.sp, modifier = Modifier.padding(top = 18.dp))
                result != null -> {
                    Box(Modifier.padding(top = 18.dp).fillMaxWidth().height(1.dp).background(Z.Line))
                    CheckResult(result!!, PlainText.get(context, lang), shield)
                }
            }
        }
    }
}

@Composable
private fun CheckResult(r: LinkInspector.Result, plain: ShieldView.Plain, shield: Shield) {
    val lang = LocalLang.current
    Column(Modifier.padding(top = 18.dp)) {
        if (r.level == LinkInspector.Level.SAFE) {
            Verdict(ShieldOk, Color.White, Icons.CHECK, tr("An toàn", "Safe"), r.displayDomain.ifEmpty { r.host }, r.riskScore)
            Row(
                Modifier.fillMaxWidth().background(Z.OkChip, CardShape).padding(horizontal = 14.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                SvgIcon(Icons.CHECK, Z.Ok, 18.dp, stroke = 2.4f)
                Spacer(Modifier.width(10.dp))
                Text(tr("Không thấy dấu hiệu lừa đảo.", "No scam signs found."), color = Z.Ok, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            }
            return
        }
        val view = remember(r, lang) { ShieldView.build(r, plain, shield.rules) }
        val warn = r.level == LinkInspector.Level.WARN
        Verdict(
            if (warn) WarnSolid else HighSolid, if (warn) WarnOn else Color.White, if (warn) Icons.WARN else Icons.HIGH,
            if (warn) tr("Đáng ngờ", "Suspicious") else tr("Nguy hiểm", "Dangerous"), view.headline, r.riskScore,
        )
        Text(domainText(view.domain, ShieldTone.of(view.level)), fontFamily = Mono, fontSize = 18.sp, lineHeight = 25.sp)
        if (view.officialLine.isNotEmpty()) {
            Spacer(Modifier.height(12.dp))
            OfficialLine(view.officialLine, view.domain.official)
        }
        val reasons = r.reasons(lang)
        if (reasons.isNotEmpty()) {
            Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                reasons.forEach { reason ->
                    Row {
                        Text("•", color = Z.Ink, fontSize = 14.5.sp, modifier = Modifier.width(18.dp))
                        Text(reason, color = Z.Ink, fontSize = 14.5.sp, lineHeight = 21.sp)
                    }
                }
            }
        }
    }
}

/** `.verdict`: dải màu kết luận + điểm to (màu theo mức như màn cảnh báo, góc 8 như Zeno). */
@Composable
private fun Verdict(bg: Color, fg: Color, icon: String, title: String, sub: String, score: Int) {
    Column(Modifier.padding(bottom = 18.dp).fillMaxWidth().background(bg, CardShape).padding(horizontal = 18.dp, vertical = 16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            SvgIcon(icon, fg, 36.dp, stroke = 2.2f)
            Spacer(Modifier.width(14.dp))
            Column {
                Text(title, color = fg, fontSize = 21.sp, lineHeight = 25.sp, fontWeight = FontWeight.SemiBold, letterSpacing = (-0.3).sp)
                Text(sub, color = fg.copy(alpha = 0.92f), fontSize = 14.sp, lineHeight = 19.sp, fontWeight = FontWeight.Medium, modifier = Modifier.padding(top = 3.dp))
            }
        }
        Row(Modifier.padding(top = 12.dp), verticalAlignment = Alignment.Bottom) {
            Text("$score", color = fg, fontSize = 72.sp, lineHeight = 66.sp, fontWeight = FontWeight.Light, letterSpacing = (-3).sp)
            Text("/100", color = fg.copy(alpha = 0.8f), fontSize = 16.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(start = 2.dp, bottom = 9.dp))
        }
    }
}

// ---- Tab "Nhật ký" ------------------------------------------------------------------------------

@Composable
private fun LogTab(logDb: LogDb, settings: Settings, logVersion: Int, onShareCsv: () -> Unit, onCleared: () -> Unit) {
    val entries = remember(logVersion) { logDb.recent() }
    var confirm by remember { mutableStateOf(false) }
    Pane {
        PageTitle(tr("Nhật ký", "Activity"), tr("Chỉ lưu tên miền trên máy bạn, không lưu đường dẫn hay nội dung.", "Only domain names are kept on this device, never full addresses or content."))
        AppCard(Modifier.padding(top = 18.dp), PaddingValues(horizontal = 18.dp, vertical = 4.dp)) {
            if (!settings.logDecisions && entries.isEmpty()) {
                Text(tr("Nhật ký đang tắt.", "Log is off."), color = Z.Muted, fontSize = 14.5.sp, modifier = Modifier.padding(vertical = 20.dp))
            } else {
                LogRows(entries)
            }
        }
        Row(Modifier.padding(top = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            PillButton(tr("Xuất ra file CSV", "Export to CSV"), onShareCsv, Modifier.width(170.dp), primary = false, enabled = entries.isNotEmpty())
            Spacer(Modifier.weight(1f))
            if (entries.isNotEmpty()) DangerLink(tr("Xóa nhật ký", "Clear activity log"), { confirm = true })
        }
    }
    if (confirm) {
        ConfirmSheet(
            tr("Xóa nhật ký?", "Clear the activity log?"), tr("Mọi dòng nhật ký trên máy này sẽ bị xóa.", "Every log entry on this device will be deleted."),
            tr("Giữ lại", "Keep it"), tr("Xóa", "Clear"), { confirm = false },
        ) { logDb.clear(); confirm = false; onCleared() }
    }
}

// ---- Tab "Cài đặt" ------------------------------------------------------------------------------

@Composable
private fun SettingsTab(
    settings: Settings,
    isDefault: Boolean,
    updating: Boolean,
    listStatus: String,
    onUpdate: () -> Unit,
    onLanguage: (String) -> Unit,
) {
    val context = LocalContext.current
    val lang = LocalLang.current
    var friction by remember { mutableIntStateOf(settings.frictionSeconds) }
    var tier3 by remember { mutableStateOf(settings.tier3Enabled) }
    var unknown by remember { mutableStateOf(settings.inspectUnknown) }
    var usage by remember { mutableStateOf(UsageAccess.granted(context)) }
    LifecycleResumeEffect(Unit) {
        usage = UsageAccess.granted(context)
        onPauseOrDispose { }
    }
    var ml by remember { mutableStateOf(settings.mlEnabled) }
    var advice by remember { mutableStateOf(settings.aiAdvice) }
    var log by remember { mutableStateOf(settings.logDecisions) }
    var auto by remember { mutableStateOf(settings.autoUpdate) }
    var confirmRemove by remember { mutableStateOf(false) }
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { }
    Pane {
        PageTitle(tr("Cài đặt", "Settings"), tr("Thay đổi được lưu ngay.", "Changes are saved right away."))
        Spacer(Modifier.height(18.dp))
        Group(tr("Chung", "General")) {
            OptRow(tr("Ngôn ngữ", "Language"), null, first = true) { LangToggle(lang, onLanguage) }
        }
        Group(tr("Quyền riêng tư", "Privacy")) {
            OptRow(tr("Tra tuổi tên miền", "Domain age lookup"), tr("Tắt đi thì Chotto chạy hoàn toàn ngoại tuyến.", "Turn off to keep Chotto fully offline."), first = true) {
                PillSwitch(tier3) { tier3 = it; settings.tier3Enabled = it }
            }
            OptRow(tr("Ghi nhật ký", "Activity log"), tr("Chỉ lưu tên miền để bạn xem lại.", "Domain names only, so you can review them."), first = false) {
                PillSwitch(log) { log = it; settings.logDecisions = it }
            }
        }
        Group(tr("Link đáng ngờ", "Suspicious links")) {
            OptRow(tr("Hiện lời khuyên", "Show advice"), tr("Gợi ý việc nên làm, tạo ngay trên máy bạn.", "Tips on what to do, made on this device."), first = true) {
                PillSwitch(advice) { advice = it; settings.aiAdvice = it }
            }
            OptRow(
                tr("Chỉ kiểm link từ Zalo", "Check Zalo links only"),
                tr(
                    "Android yêu cầu bạn cấp quyền \"Truy cập dữ liệu sử dụng\" vì Zalo không cho biết link đến từ nó. Chotto chỉ xem app ngay trước khi mở link, không lưu, không gửi. Chưa cấp quyền: mọi link không rõ nguồn đều được kiểm.",
                    "Android requires the \"Usage access\" permission because Zalo does not tell apps that a link came from it. Chotto only looks at the app used right before the link, nothing is stored or sent. Without it, every link of unknown origin is checked.",
                ),
                first = false,
            ) {
                PillSwitch(usage) { UsageAccess.openSettings(context) }
            }
            OptRow(
                tr("Kiểm cả link không rõ nguồn", "Also check links of unknown origin"),
                tr("Dùng khi không biết được link từ đâu. Nên bật để không lọt link Zalo; link biết chắc từ app khác vẫn mở thẳng.", "Used when the origin cannot be told. Keep on so Zalo links are never missed; links clearly from other apps still open directly."),
                first = false,
            ) {
                PillSwitch(unknown) { unknown = it; settings.inspectUnknown = it }
            }
            OptRow(
                tr("Tầng 2.5: AI trên máy", "Tier 2.5: on-device AI"),
                tr("Model nhỏ chấm địa chỉ link ngay trên điện thoại, không gửi đi đâu.", "A small model rates the link address on your phone; nothing is sent anywhere."),
                first = false,
            ) {
                PillSwitch(ml) { ml = it; settings.mlEnabled = it }
            }
            Box(Modifier.fillMaxWidth().height(1.dp).background(Z.Line))
            Column(Modifier.padding(vertical = 14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(tr("Thời gian chờ mở", "Open-anyway delay"), color = Z.Ink, fontSize = 14.5.sp, fontWeight = FontWeight.SemiBold)
                    InfoTip(tr("Để bạn kịp nghĩ lại. Link nguy hiểm chờ thêm 3 đến 5 giây.", "Time to think it over. Dangerous links wait 3 to 5 seconds longer."))
                }
                Spacer(Modifier.height(12.dp))
                Segmented(listOf(3, 5, 8, 15).map { it to tr("$it giây", "$it sec") }, friction, Modifier.fillMaxWidth()) {
                    friction = it; settings.frictionSeconds = it
                }
            }
        }
        Group(tr("Danh sách lừa đảo", "Scam list")) {
            OptRow(
                tr("Tự cập nhật mỗi ngày", "Update daily"),
                tr("Mỗi ngày một lần khi có mạng (Phishing.Database, malware-filter).", "Once a day when online (Phishing.Database, malware-filter)."),
                first = true,
            ) {
                PillSwitch(auto) { auto = it; settings.autoUpdate = it; BlacklistUpdater.schedule(context, it) }
            }
            Box(Modifier.fillMaxWidth().height(1.dp).background(Z.Line))
            Text(listStatus, color = Z.Muted, fontSize = 13.sp, lineHeight = 18.sp, modifier = Modifier.padding(top = 14.dp, bottom = 12.dp))
            PillButton(if (updating) tr("Đang cập nhật…", "Updating…") else tr("Cập nhật danh sách", "Update scam list"), onUpdate, Modifier.padding(bottom = 14.dp), primary = false, enabled = !updating)
        }
        Column(Modifier.padding(top = 4.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(10.dp)) {
            PillButton(
                if (isDefault) tr("✓ Đã đặt làm trình duyệt mặc định", "✓ Default browser set") else tr("Đặt làm trình duyệt mặc định", "Set as default browser"),
                { requestDefaultBrowser(context) { launcher.launch(it) } }, primary = false, enabled = !isDefault,
            )
            if (isDefault) DangerLink(tr("Gỡ Chotto", "Stop using Chotto"), { confirmRemove = true })
        }
        Text(
            tr("Phát triển bởi ", "Developed by ") + "AECCUS", color = Z.Muted, fontSize = 12.sp,
            modifier = Modifier.fillMaxWidth().padding(top = 20.dp), textAlign = androidx.compose.ui.text.style.TextAlign.Center,
        )
    }
    if (confirmRemove) {
        val browser = remember { findRealBrowser(context)?.let { appLabel(context, it) } }
        ConfirmSheet(
            tr("Gỡ Chotto?", "Remove Chotto?"),
            tr(
                "Link trong Zalo sẽ mở thẳng, không được kiểm tra. Ở trang tiếp theo, chọn ${browser ?: "trình duyệt khác"}.",
                "Links in Zalo will open without being checked. On the next screen, pick ${browser ?: "another browser"}.",
            ),
            tr("Giữ lại", "Keep it"), tr("Gỡ", "Remove"), { confirmRemove = false },
        ) { confirmRemove = false; openBrowserRoleSettings(context) }
    }
}

/** `.group`: thẻ cài đặt có tiêu đề. */
@Composable
private fun Group(title: String, content: @Composable () -> Unit) {
    AppCard(Modifier.padding(bottom = 14.dp)) {
        CardTitle(title)
        content()
    }
}

private fun Modifier.onFocus(change: (Boolean) -> Unit): Modifier = onFocusChanged { change(it.isFocused) }

// ---- Đặt / gỡ trình duyệt mặc định -----------------------------------------------------------------

private fun appLabel(context: Context, pkg: String): String? = runCatching {
    val pm = context.packageManager
    pm.getApplicationLabel(pm.getApplicationInfo(pkg, 0)).toString()
}.getOrNull()

/** Trang chọn trình duyệt mặc định (Android 10+: thẳng vào mục "Ứng dụng trình duyệt"), dự phòng trang Ứng dụng mặc định. */
private fun openBrowserRoleSettings(context: Context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
        try {
            context.startActivity(
                Intent("android.settings.MANAGE_DEFAULT_APP")
                    .putExtra("android.intent.extra.ROLE_NAME", RoleManager.ROLE_BROWSER)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            )
            return
        } catch (_: Exception) { /* máy không có trang này */ }
    }
    openDefaultAppsSettings(context)
}

/**
 * Android 10+: xin vai trò trình duyệt qua RoleManager (hộp thoại hệ thống hỏi "Đặt CHOTTO làm trình duyệt mặc định?").
 * Không được thì mở thẳng trang "Ứng dụng mặc định" của Cài đặt.
 */
private fun requestDefaultBrowser(context: Context, launch: (Intent) -> Unit) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
        val rm = context.getSystemService(RoleManager::class.java)
        if (rm != null && rm.isRoleAvailable(RoleManager.ROLE_BROWSER) && !rm.isRoleHeld(RoleManager.ROLE_BROWSER)) {
            try {
                launch(rm.createRequestRoleIntent(RoleManager.ROLE_BROWSER))
                return
            } catch (_: ActivityNotFoundException) { /* dùng trang cài đặt */ }
        }
    }
    openDefaultAppsSettings(context)
}

private fun openDefaultAppsSettings(context: Context) {
    for (i in listOf(
        Intent(AndroidSettings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS),
        Intent(AndroidSettings.ACTION_SETTINGS),
    )) {
        try {
            context.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            return
        } catch (_: ActivityNotFoundException) { /* thử cách tiếp theo */ }
    }
}

