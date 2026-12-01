package vn.chotto.app

import android.content.Context
import android.os.SystemClock
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import vn.chotto.app.ui.theme.Accent
import vn.chotto.app.ui.theme.AccentInk
import vn.chotto.app.ui.theme.BlockedChip
import vn.chotto.app.ui.theme.BlockedInk
import vn.chotto.app.ui.theme.BlockedSolid
import vn.chotto.app.ui.theme.HighChip
import vn.chotto.app.ui.theme.HighInk
import vn.chotto.app.ui.theme.HighSolid
import vn.chotto.app.ui.theme.Ink
import vn.chotto.app.ui.theme.Line
import vn.chotto.app.ui.theme.LineStrong
import vn.chotto.app.ui.theme.Mono
import vn.chotto.app.ui.theme.Muted
import vn.chotto.app.ui.theme.ShieldOk
import vn.chotto.app.ui.theme.Surface
import vn.chotto.app.ui.theme.Surface2
import vn.chotto.app.ui.theme.WarnChip
import vn.chotto.app.ui.theme.WarnOn
import vn.chotto.app.ui.theme.WarnSolid

/** Bảng chữ màn cảnh báo (`assets/plain_{vi,en}.json`), đọc một lần mỗi ngôn ngữ. */
object PlainText {
    private val cache = HashMap<String, ShieldView.Plain>()
    fun get(context: Context, lang: String): ShieldView.Plain = synchronized(cache) {
        val code = if (lang == "vi") "vi" else "en"
        cache.getOrPut(code) { ShieldView.Plain(context.assets.open("plain_$code.json").bufferedReader().use { it.readText() }) }
    }
}

/** Màu theo mức (nhánh sáng của shield.css): dải lớn, ô biểu tượng, vạch điểm; tông chữ/tô sáng của tên miền. */
class ShieldTone(
    val band: Color, val bandInk: Color, val bandTile: Color, val bandTrack: Color,
    val tone: Color, val toneInk: Color, val toneChip: Color, val icon: String,
) {
    companion object {
        fun of(level: LinkInspector.Level) = when (level) {
            LinkInspector.Level.BLOCKED -> ShieldTone(
                BlockedSolid, Color.White, Color.Black.copy(alpha = 0.22f), Color.Black.copy(alpha = 0.3f),
                BlockedSolid, BlockedInk, BlockedChip, Icons.BLOCKED,
            )
            LinkInspector.Level.HIGH -> ShieldTone(
                HighSolid, Color.White, Color.Black.copy(alpha = 0.18f), Color.Black.copy(alpha = 0.25f),
                HighSolid, HighInk, HighChip, Icons.HIGH,
            )
            else -> ShieldTone(
                WarnSolid, WarnOn, Color(0x241C1204), Color(0x331C1204),
                Color(0xFF8A5300), Color(0xFF6B4000), WarnChip, Icons.WARN,
            )
        }
    }
}

/**
 * Tên miền thật: user@ / tiền tố (nhạt, gạch đi nếu ngụy trang), tên miền đăng ký (đậm, tô sáng phần giống thương hiệu,
 * gạch chân ký tự ngoài ASCII của tên miền Unicode), phần còn lại (nhạt). Như `renderUrl` của shield.js.
 */
fun domainText(d: ShieldView.Domain, t: ShieldTone): AnnotatedString = buildAnnotatedString {
    val faint = SpanStyle(color = Muted, fontWeight = FontWeight.Normal)
    val struck = faint.copy(textDecoration = TextDecoration.LineThrough)
    if (d.userinfo.isNotEmpty()) withStyle(struck) { append(d.userinfo) }
    if (d.prefix.isNotEmpty()) withStyle(if (d.decoyPrefix) struck else faint) { append(d.prefix) }
    val text = d.registered
    val from = if (d.hit.isNotEmpty()) text.indexOf(d.hit) else -1
    val to = if (from >= 0) from + d.hit.length else -1
    val odd = d.punycode.isNotEmpty()
    withStyle(SpanStyle(color = Ink, fontWeight = FontWeight.ExtraBold)) {
        var i = 0
        while (i < text.length) {
            val cp = text.codePointAt(i)
            val n = Character.charCount(cp)
            var style: SpanStyle? = null
            if (i in from until to) style = SpanStyle(background = t.toneChip, color = t.toneInk, textDecoration = TextDecoration.Underline)
            if (odd && cp > 127) style = (style ?: SpanStyle()).merge(SpanStyle(color = t.toneInk, textDecoration = TextDecoration.Underline))
            if (style != null) withStyle(style) { append(text, i, i + n) } else append(text, i, i + n)
            i += n
        }
    }
    if (d.rest.isNotEmpty()) withStyle(faint) { append(d.rest) }
}

/** Dòng "Trang chính thức của X là x.vn" với dấu tích xanh, tên miền chính thức in đậm. */
@Composable
fun OfficialLine(line: String, official: String) {
    if (line.isEmpty()) return
    val at = if (official.isNotEmpty()) line.lastIndexOf(official) else -1
    Row(verticalAlignment = Alignment.CenterVertically) {
        SvgIcon(Icons.CHECK, ShieldOk, 18.dp, stroke = 2.4f)
        Spacer(Modifier.width(10.dp))
        Text(
            buildAnnotatedString {
                if (at < 0) append(line) else {
                    append(line.substring(0, at))
                    withStyle(SpanStyle(fontWeight = FontWeight.Bold, fontFamily = Mono, fontSize = 13.5.sp)) { append(official) }
                    append(line.substring(at + official.length))
                }
            },
            color = Ink, fontSize = 14.sp, lineHeight = 20.sp,
        )
    }
}

// ---- Màn hình cảnh báo "Khoan đã!" (y như friction.html bản sáng) --------------------------------

@Composable
fun WarningScreen(
    result: LinkInspector.Result,
    frictionSeconds: Int,
    advice: String?,
    onClose: () -> Unit,
    onOpenAnyway: () -> Unit,
) {
    val context = LocalContext.current
    val lang = LocalLang.current
    val view = remember(result, lang) { ShieldView.build(result, PlainText.get(context, lang), Shield.get(context).rules) }
    val t = ShieldTone.of(view.level)
    val labels = view.labels
    val frictionMs = frictionSeconds * 1000L
    // Đồng hồ tính bằng elapsedRealtime và kiểm lại khi bấm, không chỉ dựa vào trạng thái nút.
    val shownAt = remember(result) { SystemClock.elapsedRealtime() }
    var elapsed by remember(result) { mutableLongStateOf(0L) }
    LaunchedEffect(result) {
        while (true) {
            elapsed = SystemClock.elapsedRealtime() - shownAt
            if (elapsed >= frictionMs) break
            delay(50)
        }
    }
    val left = ((frictionMs - elapsed + 999) / 1000).toInt().coerceAtLeast(0)
    val unlocked = left == 0
    var whyOpen by remember(result) { mutableStateOf(false) }
    var note by remember(result) { mutableStateOf("") }
    val clipboard = LocalClipboardManager.current
    val scope = rememberCoroutineScope()

    Column(Modifier.fillMaxSize().appBackground().verticalScroll(rememberScrollState()).padding(start = 18.dp, end = 18.dp, top = 22.dp, bottom = 32.dp)) {
        // (a) kết luận: dải màu lớn + điểm to
        val headShape = RoundedCornerShape(28.dp)
        Column(
            Modifier.fillMaxWidth()
                .then(if (view.level != LinkInspector.Level.WARN) Modifier.softShadow(headShape, 18.dp, t.tone.copy(alpha = 0.7f)) else Modifier)
                .background(t.band, headShape).padding(horizontal = 16.dp, vertical = 14.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(64.dp).background(t.bandTile, RoundedCornerShape(20.dp)), contentAlignment = Alignment.Center) {
                    SvgIcon(t.icon, t.bandInk, 38.dp, stroke = 2f)
                }
                Spacer(Modifier.width(16.dp))
                Text(view.levelLabel, color = t.bandInk, fontSize = 21.sp, lineHeight = 24.sp, fontWeight = FontWeight.ExtraBold)
            }
            Spacer(Modifier.height(16.dp))
            Column(Modifier.width(IntrinsicSize.Max)) {
                Row(verticalAlignment = Alignment.Bottom) {
                    Text("${result.riskScore}", color = t.bandInk, fontSize = 76.sp, lineHeight = 70.sp, fontWeight = FontWeight.Light, letterSpacing = (-3).sp)
                    Text("/100", color = t.bandInk.copy(alpha = 0.75f), fontSize = 17.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(start = 2.dp, bottom = 8.dp))
                }
                Spacer(Modifier.height(10.dp))
                Box(Modifier.fillMaxWidth().height(8.dp).background(t.bandTrack, CircleShape)) {
                    val fill by animateFloatAsState(result.riskScore.coerceIn(0, 100) / 100f, label = "score")
                    Box(Modifier.fillMaxWidth(fill).height(8.dp).background(t.bandInk, CircleShape))
                }
            }
        }
        Text(
            view.headline, color = Ink, fontSize = 34.sp, lineHeight = 38.sp, fontWeight = FontWeight.ExtraBold, letterSpacing = (-1).sp,
            modifier = Modifier.padding(top = 22.dp),
        )
        Text(view.reasonShort, color = Ink, fontSize = 19.sp, lineHeight = 27.sp, fontWeight = FontWeight.Medium, modifier = Modifier.padding(top = 10.dp))

        // (b) tên miền thật
        val domShape = RoundedCornerShape(24.dp)
        Column(
            Modifier.padding(top = 20.dp).fillMaxWidth().softShadow(domShape).background(Surface, domShape)
                .border(if (view.level == LinkInspector.Level.WARN) BorderStroke(1.dp, Line) else BorderStroke(2.dp, t.tone), domShape)
                .padding(start = 20.dp, end = 20.dp, top = 18.dp, bottom = 16.dp),
        ) {
            Text(labels.getValue("caption"), color = Muted, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
            Text(domainText(view.domain, t), fontFamily = Mono, fontSize = 20.sp, lineHeight = 27.sp, modifier = Modifier.padding(top = 8.dp))
            if (view.domain.punycode.isNotEmpty()) {
                Text(view.domain.punycode, color = Muted, fontFamily = Mono, fontSize = 13.sp, modifier = Modifier.padding(top = 4.dp))
            }
            if (view.officialLine.isNotEmpty()) {
                Spacer(Modifier.height(12.dp))
                OfficialLine(view.officialLine, view.domain.official)
            }
        }

        // Xem vì sao (thu gọn)
        val hasWhy = view.details.isNotEmpty() || advice != null
        if (hasWhy) {
            val turn by animateFloatAsState(if (whyOpen) 180f else 0f, label = "chevron")
            Row(
                Modifier.padding(top = 14.dp).clickable(role = Role.Button) { whyOpen = !whyOpen }.padding(horizontal = 4.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(labels.getValue("why"), color = Muted, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.width(8.dp))
                SvgIcon(Icons.CHEVRON, Muted, 18.dp, Modifier.rotate(turn))
            }
            AnimatedVisibility(whyOpen, enter = expandVertically() + fadeIn(), exit = shrinkVertically() + fadeOut()) {
                Column(Modifier.padding(top = 6.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    view.details.forEach { row ->
                        Row {
                            SvgIcon(Icons.detail(row.icon), t.toneInk, 20.dp, Modifier.padding(top = 1.dp))
                            Spacer(Modifier.width(12.dp))
                            Text(row.text, color = Ink, fontSize = 15.sp, lineHeight = 22.sp)
                        }
                    }
                    if (advice != null) {
                        Text(advice, color = Muted, fontSize = 14.sp, lineHeight = 21.sp,
                            modifier = Modifier.fillMaxWidth().background(Surface2, RoundedCornerShape(18.dp)).padding(14.dp))
                    }
                }
            }
        }

        // (c) hành động
        Column(Modifier.padding(top = 20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(
                Modifier.fillMaxWidth().height(58.dp).softShadow(CircleShape, 10.dp, Accent.copy(alpha = 0.8f)).background(Accent, CircleShape)
                    .clickable(role = Role.Button, onClick = onClose),
                horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically,
            ) {
                SvgIcon(Icons.BACK, AccentInk, 22.dp, stroke = 2.2f)
                Spacer(Modifier.width(10.dp))
                Text(labels.getValue("back"), color = AccentInk, fontSize = 18.sp, fontWeight = FontWeight.Bold)
            }
            val copied = labels.getValue("copied")
            val reported = labels.getValue("reported")
            GhostButton(Icons.COPY, labels.getValue("copy"), copied) {
                clipboard.setText(AnnotatedString(view.copyText)); note = copied
                scope.launch { delay(2200); if (note == copied) note = "" }
            }
            GhostButton(Icons.CHAT, labels.getValue("report"), reported) {
                clipboard.setText(AnnotatedString(view.reportText)); note = reported
                scope.launch { delay(2200); if (note == reported) note = "" }
            }
            Row(
                Modifier.align(Alignment.CenterHorizontally).padding(top = 4.dp).height(36.dp)
                    .border(BorderStroke(1.dp, Line), CircleShape)
                    .clickable(enabled = unlocked, role = Role.Button) {
                        if (SystemClock.elapsedRealtime() - shownAt >= frictionMs) onOpenAnyway()
                    }
                    .padding(start = if (unlocked) 16.dp else 10.dp, end = 16.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                if (!unlocked) {
                    Box(Modifier.size(22.dp), contentAlignment = Alignment.Center) {
                        val fraction = (1f - elapsed.toFloat() / frictionMs).coerceIn(0f, 1f)
                        Canvas(Modifier.size(22.dp)) {
                            val w = 2.2.dp.toPx()
                            val inset = (size.width - 18.dp.toPx()) / 2 + 0f
                            val arc = Size(18.dp.toPx(), 18.dp.toPx())
                            drawArc(LineStrong, 0f, 360f, false, Offset(inset, inset), arc, style = Stroke(w))
                            drawArc(t.tone, -90f, 360f * (1f - fraction), false, Offset(inset, inset), arc, style = Stroke(w, cap = StrokeCap.Butt))
                        }
                        Text("$left", color = Muted, fontSize = 10.sp, fontWeight = FontWeight.Bold)
                    }
                    Spacer(Modifier.width(8.dp))
                }
                Text(labels.getValue("proceed"), color = if (unlocked) Ink else Muted, fontSize = 13.5.sp, fontWeight = FontWeight.Medium)
            }
            Text(note, color = Muted, fontSize = 13.5.sp, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth().height(20.dp))
        }
    }
}

/** `.sh-ghost`: nút viền mảnh (sao chép địa chỉ / báo cho người gửi); chữ đổi thành lời xác nhận trong 2,2 giây. */
@Composable
private fun GhostButton(icon: String, label: String, done: String, onClick: () -> Unit) {
    var shown by remember(label) { mutableStateOf(label) }
    val scope = rememberCoroutineScope()
    Row(
        Modifier.fillMaxWidth().height(46.dp).border(BorderStroke(1.dp, LineStrong), CircleShape)
            .clickable(role = Role.Button) {
                onClick(); shown = done
                scope.launch { delay(2200); shown = label }
            },
        horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically,
    ) {
        SvgIcon(icon, Ink, 18.dp)
        Spacer(Modifier.width(8.dp))
        Text(shown, color = Ink, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, maxLines = 1)
    }
}
