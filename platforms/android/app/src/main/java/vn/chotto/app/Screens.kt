package vn.chotto.app

import android.app.role.RoleManager
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.os.Build
import android.provider.Settings as AndroidSettings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.core.EaseInOut
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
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
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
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
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale
import kotlinx.coroutines.Dispatchers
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

// ---- Cửa sổ ứng dụng (y như chotto/web/app.html) --------------------------------------------------

private enum class Tab(val icon: String, val vi: String, val en: String) {
    HOME(Icons.NAV_HOME, "Tổng quan", "Overview"),
    CHECK(Icons.NAV_CHECK, "Kiểm tra link", "Check a link"),
    LOG(Icons.NAV_LOG, "Nhật ký", "Activity"),
    SETTINGS(Icons.NAV_SETTINGS, "Cài đặt", "Settings"),
}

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
    Box(Modifier.fillMaxSize().appBackground()) {
        Column(Modifier.fillMaxSize()) {
            // Thanh trên cùng như cửa sổ Desktop: logo trên ô trắng + "Chotto"
            Row(Modifier.fillMaxWidth().height(52.dp).padding(horizontal = 20.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(30.dp).clip(RoundedCornerShape(8.dp)).background(Color.White)) {
                    Image(
                        painterResource(R.mipmap.ic_launcher_foreground), contentDescription = null,
                        contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize().scale(1.5f),
                    )
                }
                Spacer(Modifier.width(8.dp))
                Text("Chotto", color = Ink, fontSize = 16.sp, fontWeight = FontWeight.ExtraBold, letterSpacing = (-0.16).sp)
            }
            Box(Modifier.weight(1f)) {
                when (tab) {
                    Tab.HOME -> HomeTab(isDefault, logDb, shield, logVersion)
                    Tab.CHECK -> CheckTab(shield)
                    Tab.LOG -> LogTab(logDb, settings, logVersion, onShareCsv) { logVersion++ }
                    Tab.SETTINGS -> SettingsTab(shield, settings, isDefault, onLanguage)
                }
            }
        }
        if (!WindowInsets.isImeVisible) FloatingNav(
            Tab.entries.map { it.icon to tr(it.vi, it.en) }, tab.ordinal,
            Modifier.align(Alignment.BottomCenter).padding(start = 16.dp, end = 16.dp, bottom = 16.dp),
        ) { tab = Tab.entries[it] }
    }
}

/** Trang cuộn của một tab: lề 22, chừa chỗ cho thanh điều hướng nổi. */
@Composable
private fun Pane(content: @Composable () -> Unit) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(start = 22.dp, end = 22.dp, top = 6.dp, bottom = 112.dp)) {
        content()
    }
}

@Composable
private fun blacklistText(shield: Shield): String {
    val context = LocalContext.current
    val count by produceState(-1) { value = withContext(Dispatchers.IO) { shield.blacklist.count() } }
    val last = BlacklistUpdater.lastSuccess(context)
    val n = if (count < 0) "…" else "%,d".format(count).replace(',', '.')
    if (last == 0L) return tr("Danh sách lừa đảo: $n mục (bản kèm app)", "Scam list: $n entries (built-in copy)")
    return tr("Danh sách lừa đảo cập nhật: ${whenText(last)}", "Scam list updated: ${whenText(last)}")
}

// ---- Tab "Tổng quan" ----------------------------------------------------------------------------

@Composable
private fun HomeTab(isDefault: Boolean, logDb: LogDb, shield: Shield, logVersion: Int) {
    val context = LocalContext.current
    val hasBrowser = remember { findRealBrowser(context) != null }
    val week = remember(logVersion) { logDb.week() }
    val recent = remember(logVersion) { logDb.recent(5) }
    val roleLauncher = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { }
    Pane {
        GuardCard(isDefault, blacklistText(shield)) { requestDefaultBrowser(context) { roleLauncher.launch(it) } }
        if (!hasBrowser) {
            Text(
                tr(
                    "Chưa thấy trình duyệt nào khác trên máy. Chotto cần một trình duyệt thật (ví dụ Chrome) để mở link an toàn.",
                    "No other browser found. Chotto needs a real browser (e.g. Chrome) to open safe links.",
                ),
                color = DangerInk, fontSize = 14.sp, lineHeight = 20.sp, modifier = Modifier.padding(top = 14.dp, start = 2.dp),
            )
        }
        Text(tr("Tuần này", "This week"), color = Muted, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(start = 2.dp, top = 26.dp, bottom = 12.dp))
        WeekCard(week.total)
        Row(Modifier.padding(top = 10.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            StatTile(Modifier.weight(1f), Ok, week.safe, tr("An toàn", "Safe"), tr("Link an toàn mở ngay. Bạn không cần làm gì.", "Safe links open right away. Nothing to do."), "")
            StatTile(
                Modifier.weight(1f), Warn, week.warned, tr("Cảnh báo", "Warnings"), tr("Số lần Chotto cảnh báo bạn.", "Warnings shown to you."),
                if (week.closed > 0) tr("đóng ${week.closed}", "${week.closed} closed") else "",
            )
            StatTile(Modifier.weight(1f), Danger, week.blocked, tr("Lừa đảo", "Scams"), tr("Link có trong danh sách lừa đảo đã biết.", "Links on the known scam list."), "")
        }
        AppCard(Modifier.padding(top = 14.dp), PaddingValues(horizontal = 20.dp, vertical = 8.dp)) {
            CardTitle(tr("Gần đây", "Recent"))
            LogRows(recent)
        }
        ZaloCard()
    }
}

/** Thẻ trạng thái `.guard`: nền oải hương (chưa bảo vệ: cam hồng), linh vật, tem tròn răng cưa. */
@Composable
private fun GuardCard(on: Boolean, text: String, onInstall: () -> Unit) {
    val shape = RoundedCornerShape(34.dp)
    val bg = if (on) listOf(Color(0xFFE6DEFA), Color(0xFFD3C6F3), Color(0xFFF8D3C0)) else listOf(Color(0xFFFFD5C2), Color(0xFFFFB59A), Color(0xFFFF8E7C))
    val float by rememberInfiniteTransition(label = "float").animateFloat(
        0f, 8f, infiniteRepeatable(tween(3000, easing = EaseInOut), RepeatMode.Reverse), label = "float",
    )
    BoxWithConstraints(
        Modifier.fillMaxWidth().softShadow(shape).clip(shape)
            .background(Brush.linearGradient(bg, start = Offset(0f, 0f), end = Offset(380f, 1500f))),
    ) {
        val mascotW = minOf(maxWidth * 0.58f, 230.dp)
        Image(
            rememberVectorPainter(mascotVector(on)), contentDescription = null,
            modifier = Modifier.align(Alignment.TopEnd).offset(x = 4.dp, y = float.dp).size(mascotW),
        )
        Box(Modifier.padding(start = 22.dp, top = 28.dp).size(84.dp).rotate(-7f)) {
            Image(rememberVectorPainter(burstVector(if (on) Color(0xFFD9640F) else HighSolid)), contentDescription = null, modifier = Modifier.fillMaxSize())
            SvgIcon(if (on) Icons.CHECK else "M12 5v9M12 18.5h.01", Color.White, 40.dp, Modifier.align(Alignment.Center), stroke = 2.6f)
        }
        Column(Modifier.fillMaxWidth().padding(start = 22.dp, end = 22.dp, top = 184.dp, bottom = 24.dp)) {
            if (on) Chip(tr("Đã đặt làm trình duyệt mặc định", "Default browser set"), ChipTone.OK, Modifier.padding(bottom = 12.dp))
            Text(
                if (on) tr("Đang được bảo vệ", "Protected") else tr("Chưa bảo vệ", "Not protecting yet"),
                color = Ink, fontSize = 32.sp, lineHeight = 35.sp, fontWeight = FontWeight.ExtraBold, letterSpacing = (-1).sp,
            )
            Text(
                text, color = if (on) Color(0xFF43304F) else Color(0xFF5A1713), fontSize = 15.sp, lineHeight = 21.sp, fontWeight = FontWeight.Medium,
                modifier = Modifier.padding(top = 10.dp).widthIn(max = 300.dp),
            )
            if (!on) {
                Spacer(Modifier.height(18.dp))
                PillButton(tr("Đặt làm trình duyệt mặc định", "Set as default browser"), onInstall, container = Ink, content = Color.White)
            }
        }
    }
}

/** "Tuần này": số link đã kiểm tra trên nền quầng cam đào + oải hương. */
@Composable
private fun WeekCard(total: Int) {
    val shape = RoundedCornerShape(28.dp)
    Box(
        Modifier.fillMaxWidth().clip(shape).background(Color(0xFFFDEEE3))
            .background(Brush.radialGradient(listOf(Color(0xFFFFD9BD), Color.Transparent), center = Offset(80f, 40f), radius = 520f))
            .background(Brush.radialGradient(listOf(Color(0xFFD9CDF6), Color.Transparent), center = Offset(Float.POSITIVE_INFINITY, Float.POSITIVE_INFINITY), radius = 700f))
            .padding(horizontal = 22.dp, vertical = 22.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("$total", color = Ink, fontSize = 64.sp, lineHeight = 56.sp, fontWeight = FontWeight.Light, letterSpacing = (-3.2).sp)
            Spacer(Modifier.width(16.dp))
            Text(tr("Links đã kiểm tra", "Links checked"), color = Color(0xFF4D3A56), fontSize = 17.sp, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
private fun StatTile(modifier: Modifier, dot: Color, value: Int, label: String, tip: String, sub: String) {
    val shape = RoundedCornerShape(24.dp)
    Column(modifier.softShadow(shape).background(Surface, shape).padding(start = 14.dp, end = 14.dp, top = 16.dp, bottom = 14.dp)) {
        Box(Modifier.size(9.dp).background(dot, CircleShape))
        Spacer(Modifier.height(12.dp))
        Text("$value", color = Ink, fontSize = 38.sp, lineHeight = 38.sp, fontWeight = FontWeight.Light, letterSpacing = (-1.5).sp)
        Row(Modifier.padding(top = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(label, color = Ink, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f, fill = false))
            InfoTip(tip)
        }
        if (sub.isNotEmpty()) Text(sub, color = Muted, fontSize = 12.sp, modifier = Modifier.padding(top = 4.dp))
    }
}

/** Các dòng nhật ký `.row`: tên miền + thời điểm, nhãn quyết định bên phải. */
@Composable
private fun LogRows(entries: List<LogDb.Entry>) {
    if (entries.isEmpty()) {
        Text(tr("Chưa có link nào.", "No links yet."), color = Muted, fontSize = 16.sp, modifier = Modifier.padding(vertical = 22.dp))
        return
    }
    entries.forEachIndexed { i, e ->
        if (i > 0) Box(Modifier.fillMaxWidth().height(1.dp).background(Line))
        val (label, tone) = when {
            e.decision == "auto_open" -> tr("An toàn", "Safe") to ChipTone.OK
            e.decision == "cancel" -> tr("Bạn đã đóng", "You closed it") to ChipTone.HIGH
            e.decision == "proceed" -> tr("Bạn vẫn mở", "You opened it") to ChipTone.WARN
            else -> e.decision to ChipTone.WARN
        }
        Row(Modifier.fillMaxWidth().padding(vertical = 13.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(e.host.ifEmpty { tr("(không rõ)", "(unknown)") }, color = Ink, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                Text(whenText(e.ts), color = Muted, fontSize = 13.sp, modifier = Modifier.padding(top = 2.dp))
            }
            Spacer(Modifier.width(12.dp))
            Chip(label, tone)
        }
    }
}

/** Bước riêng của Android: Zalo phải mở link bằng trình duyệt ngoài thì Chotto mới nhận được link. */
@Composable
private fun ZaloCard() {
    AppCard(Modifier.padding(top = 14.dp), PaddingValues(start = 20.dp, end = 20.dp, top = 4.dp, bottom = 18.dp)) {
        CardTitle(tr("Bật trong Zalo", "Turn on in Zalo"))
        Text(
            tr(
                "Zalo › Cá nhân › Cài đặt (bánh răng) › Quyền riêng tư › Tiện ích › bật “Mở bằng trình duyệt web”. " +
                    "Nếu không, Zalo tự mở link trong trình duyệt riêng và Chotto không kiểm tra được.",
                "Zalo › Me › Settings (gear) › Privacy › Utilities › turn on “Open in web browser”. " +
                    "Otherwise Zalo opens links in its own browser and Chotto cannot check them.",
            ),
            color = Muted, fontSize = 14.sp, lineHeight = 20.sp, modifier = Modifier.padding(top = 4.dp),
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
        AppCard(Modifier.padding(top = 32.dp), PaddingValues(20.dp)) {
            BasicTextField(
                value = text,
                onValueChange = { text = it; result = null },
                singleLine = true,
                textStyle = TextStyle(color = Ink, fontSize = 16.sp, fontFamily = Onest),
                cursorBrush = SolidColor(Accent),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Go),
                keyboardActions = KeyboardActions(onGo = { run() }),
                modifier = Modifier.fillMaxWidth().onFocus { focused = it },
                decorationBox = { inner ->
                    Box(
                        Modifier.fillMaxWidth().height(58.dp).background(Bg, CircleShape)
                            .border(if (focused) BorderStroke(2.dp, Accent) else BorderStroke(1.dp, LineStrong), CircleShape)
                            .padding(horizontal = 22.dp),
                        contentAlignment = Alignment.CenterStart,
                    ) {
                        if (text.isEmpty()) Text(tr("Dán link vào đây", "Paste a link here"), color = Faint, fontSize = 16.sp)
                        inner()
                    }
                },
            )
            Spacer(Modifier.height(12.dp))
            PillButton(tr("Kiểm tra", "Check"), { run() }, enabled = !busy)
            when {
                busy -> Text(tr("Đang kiểm tra…", "Checking…"), color = Muted, modifier = Modifier.padding(top = 22.dp))
                result != null -> {
                    Box(Modifier.padding(top = 22.dp).fillMaxWidth().height(1.dp).background(Line))
                    CheckResult(result!!, PlainText.get(context, lang), shield)
                }
            }
        }
    }
}

@Composable
private fun CheckResult(r: LinkInspector.Result, plain: ShieldView.Plain, shield: Shield) {
    val lang = LocalLang.current
    Column(Modifier.padding(top = 20.dp)) {
        if (r.level == LinkInspector.Level.SAFE) {
            Verdict(ShieldOk, Color.White, Icons.CHECK, tr("An toàn", "Safe"), r.displayDomain.ifEmpty { r.host }, r.riskScore)
            Row(
                Modifier.fillMaxWidth().background(OkChip, RoundedCornerShape(16.dp)).padding(horizontal = 14.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                SvgIcon(Icons.CHECK, Ok, 18.dp, stroke = 2.4f)
                Spacer(Modifier.width(10.dp))
                Text(tr("Không thấy dấu hiệu lừa đảo.", "No scam signs found."), color = Ok, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            }
            return
        }
        val view = remember(r, lang) { ShieldView.build(r, plain, shield.rules) }
        val warn = r.level == LinkInspector.Level.WARN
        Verdict(
            if (warn) WarnSolid else HighSolid, if (warn) WarnOn else Color.White, if (warn) Icons.WARN else Icons.HIGH,
            if (warn) tr("Đáng ngờ", "Suspicious") else tr("Nguy hiểm", "Dangerous"), view.headline, r.riskScore,
        )
        Text(domainText(view.domain, ShieldTone.of(view.level)), fontFamily = Mono, fontSize = 19.sp, lineHeight = 26.sp)
        if (view.officialLine.isNotEmpty()) {
            Spacer(Modifier.height(12.dp))
            OfficialLine(view.officialLine, view.domain.official)
        }
        val reasons = r.reasons(lang)
        if (reasons.isNotEmpty()) {
            Column(Modifier.padding(top = 18.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                reasons.forEach { reason ->
                    Row {
                        Text("•", color = Ink, fontSize = 15.sp, modifier = Modifier.width(18.dp))
                        Text(reason, color = Ink, fontSize = 15.sp, lineHeight = 22.sp)
                    }
                }
            }
        }
    }
}

/** `.verdict`: dải màu kết luận + điểm to. */
@Composable
private fun Verdict(bg: Color, fg: Color, icon: String, title: String, sub: String, score: Int) {
    Column(Modifier.padding(bottom = 20.dp).fillMaxWidth().background(bg, RoundedCornerShape(26.dp)).padding(horizontal = 20.dp, vertical = 18.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            SvgIcon(icon, fg, 40.dp, stroke = 2.2f)
            Spacer(Modifier.width(14.dp))
            Column {
                Text(title, color = fg, fontSize = 24.sp, lineHeight = 28.sp, fontWeight = FontWeight.ExtraBold, letterSpacing = (-0.5).sp)
                Text(sub, color = fg.copy(alpha = 0.92f), fontSize = 15.sp, lineHeight = 20.sp, fontWeight = FontWeight.Medium, modifier = Modifier.padding(top = 4.dp))
            }
        }
        Row(Modifier.padding(top = 14.dp), verticalAlignment = Alignment.Bottom) {
            Text("$score", color = fg, fontSize = 84.sp, lineHeight = 76.sp, fontWeight = FontWeight.Light, letterSpacing = (-4).sp)
            Text("/100", color = fg.copy(alpha = 0.8f), fontSize = 18.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(start = 2.dp, bottom = 10.dp))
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
        AppCard(Modifier.padding(top = 32.dp, start = 8.dp, end = 8.dp), PaddingValues(horizontal = 20.dp, vertical = 8.dp)) {
            if (!settings.logDecisions && entries.isEmpty()) {
                Text(tr("Nhật ký đang tắt.", "Log is off."), color = Muted, fontSize = 16.sp, modifier = Modifier.padding(vertical = 22.dp))
            } else {
                LogRows(entries)
            }
        }
        Column(Modifier.padding(top = 28.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(10.dp)) {
            PillButton(tr("Xuất ra file CSV", "Export to CSV"), onShareCsv, primary = false, enabled = entries.isNotEmpty())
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
private fun SettingsTab(shield: Shield, settings: Settings, isDefault: Boolean, onLanguage: (String) -> Unit) {
    val context = LocalContext.current
    val lang = LocalLang.current
    var friction by remember { mutableIntStateOf(settings.frictionSeconds) }
    var tier3 by remember { mutableStateOf(settings.tier3Enabled) }
    var advice by remember { mutableStateOf(settings.aiAdvice) }
    var log by remember { mutableStateOf(settings.logDecisions) }
    var auto by remember { mutableStateOf(settings.autoUpdate) }
    var updating by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("") }
    var confirmRemove by remember { mutableStateOf(false) }
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { }
    Pane {
        PageTitle(tr("Cài đặt", "Settings"), tr("Thay đổi được lưu ngay.", "Changes are saved right away."))
        Spacer(Modifier.height(4.dp))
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
            Box(Modifier.fillMaxWidth().height(1.dp).background(Line))
            Column(Modifier.padding(vertical = 15.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(tr("Thời gian chờ mở", "Open-anyway delay"), color = Ink, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                    InfoTip(tr("Để bạn kịp nghĩ lại. Link nguy hiểm chờ thêm 3 đến 5 giây.", "Time to think it over. Dangerous links wait 3 to 5 seconds longer."))
                }
                Spacer(Modifier.height(12.dp))
                Segmented(listOf(3, 5, 8, 15).map { it to tr("$it giây", "$it sec") }, friction, Modifier.fillMaxWidth()) {
                    friction = it; settings.frictionSeconds = it
                }
            }
        }
        val downloading = tr("Đang tải…", "Downloading…")
        val ok = tr("Đã cập nhật: %s mục", "Updated: %s entries")
        val same = tr("Không có dữ liệu mới (giữ nguyên danh sách).", "No new data (list unchanged).")
        Group(tr("Danh sách lừa đảo", "Scam list")) {
            OptRow(
                tr("Tự cập nhật mỗi ngày", "Update daily"),
                tr("Mỗi ngày một lần khi có mạng (ChongLuaDao, Phishing.Database, PhishTank).", "Once a day when online (ChongLuaDao, Phishing.Database, PhishTank)."),
                first = true,
            ) {
                PillSwitch(auto) { auto = it; settings.autoUpdate = it; BlacklistUpdater.schedule(context, it) }
            }
            Box(Modifier.fillMaxWidth().height(1.dp).background(Line))
            Text(status.ifEmpty { blacklistText(shield) }, color = Muted, fontSize = 13.sp, lineHeight = 18.sp, modifier = Modifier.padding(vertical = 15.dp))
        }
        Column(Modifier.padding(top = 4.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(10.dp)) {
            PillButton(
                if (isDefault) tr("✓ Đã đặt làm trình duyệt mặc định", "✓ Default browser set") else tr("Đặt làm trình duyệt mặc định", "Set as default browser"),
                { requestDefaultBrowser(context) { launcher.launch(it) } }, primary = false, enabled = !isDefault,
            )
            PillButton(
                if (updating) tr("Đang thực hiện…", "Working…") else tr("Cập nhật danh sách", "Update scam list"),
                {
                    updating = true
                    status = downloading
                    Thread {
                        val n = runCatching { shield.updateBlacklist() }.getOrDefault(0)
                        status = if (n > 0) ok.format("%,d".format(n).replace(',', '.')) else same
                        updating = false
                    }.start()
                },
                primary = false, enabled = !updating,
            )
            if (isDefault) DangerLink(tr("Gỡ Chotto", "Stop using Chotto"), { confirmRemove = true }, Modifier.padding(top = 4.dp))
        }
        Text(
            tr("Phát triển bởi ", "Developed by ") + "AECCUS", color = Muted, fontSize = 13.sp,
            modifier = Modifier.fillMaxWidth().padding(top = 22.dp), textAlign = androidx.compose.ui.text.style.TextAlign.Center,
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

// ---- Hình vẽ của thẻ trạng thái -------------------------------------------------------------------

private fun ellipse(cx: Float, cy: Float, rx: Float, ry: Float) =
    "M${cx - rx} ${cy}a$rx $ry 0 1 0 ${2 * rx} 0a$rx $ry 0 1 0 ${-2 * rx} 0z"

/** Linh vật thỏ của app.html (SVG 200x200), thân tô gradient tròn tím (bảo vệ) hoặc cam hồng (chưa). */
private fun mascotVector(on: Boolean): ImageVector {
    val stops = if (on) arrayOf(0f to Color(0xFFEFE9FF), 0.5f to Color(0xFFB9A9F0), 1f to Color(0xFF8D78D8))
    else arrayOf(0f to Color(0xFFFFF0E8), 0.5f to Color(0xFFFFAB8F), 1f to Color(0xFFF06A5D))
    val body = Brush.radialGradient(*stops, center = Offset(71f, 52f), radius = 138f)
    val dark = SolidColor(Color(0xFF43305F))
    return ImageVector.Builder(defaultWidth = 200.dp, defaultHeight = 200.dp, viewportWidth = 200f, viewportHeight = 200f).apply {
        group(rotate = -12f, pivotX = 66f, pivotY = 44f) { addPath(addPathNodes(ellipse(66f, 44f, 17f, 34f)), fill = body) }
        group(rotate = 8f, pivotX = 120f, pivotY = 40f) { addPath(addPathNodes(ellipse(120f, 40f, 24f, 30f)), fill = body) }
        addPath(addPathNodes("M24 142C14 92 56 52 100 54c50-2 88 38 74 88-8 34-134 38-150 0z"), fill = body)
        addPath(addPathNodes(ellipse(78f, 112f, 6.5f, 6.5f) + ellipse(128f, 112f, 6.5f, 6.5f)), fill = dark)
        addPath(addPathNodes(ellipse(60f, 130f, 11f, 7f) + ellipse(146f, 130f, 11f, 7f)), fill = SolidColor(Color(0xFFFF8FA8)), fillAlpha = 0.5f)
        addPath(
            addPathNodes(if (on) "M92 128q11 11 22 0" else "M92 138q11-10 22 0"),
            stroke = dark, strokeLineWidth = 3.2f, strokeLineCap = StrokeCap.Round,
        )
    }.build()
}

/** Tem tròn răng cưa 12 gợn (BURST của app.js). */
private fun burstVector(color: Color): ImageVector {
    val d = StringBuilder()
    for (i in 0..120) {
        val a = i / 120.0 * Math.PI * 2
        val r = 45 + 3.6 * Math.cos(a * 12)
        d.append(if (i == 0) "M" else "L").append("%.1f %.1f".format(Locale.US, 50 + r * Math.cos(a), 50 + r * Math.sin(a)))
    }
    d.append("Z")
    return ImageVector.Builder(defaultWidth = 100.dp, defaultHeight = 100.dp, viewportWidth = 100f, viewportHeight = 100f)
        .addPath(addPathNodes(d.toString()), fill = SolidColor(color)).build()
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

