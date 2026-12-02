package vn.chotto.app

import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.Popup
import androidx.compose.ui.window.PopupProperties
import vn.chotto.app.ui.theme.Accent
import vn.chotto.app.ui.theme.AccentInk
import vn.chotto.app.ui.theme.Bg
import vn.chotto.app.ui.theme.DangerChip
import vn.chotto.app.ui.theme.DangerInk
import vn.chotto.app.ui.theme.HighSolid
import vn.chotto.app.ui.theme.Ink
import vn.chotto.app.ui.theme.Lavender
import vn.chotto.app.ui.theme.Line
import vn.chotto.app.ui.theme.Muted
import vn.chotto.app.ui.theme.Ok
import vn.chotto.app.ui.theme.OkChip
import vn.chotto.app.ui.theme.Peach
import vn.chotto.app.ui.theme.Shadow
import vn.chotto.app.ui.theme.Surface
import vn.chotto.app.ui.theme.Surface2
import vn.chotto.app.ui.theme.WarnChip
import vn.chotto.app.ui.theme.WarnInk
import vn.chotto.app.ui.theme.Z

// Thành phần giao diện dùng chung, dựng theo chotto/web/app.html + style.css (cùng kích thước, bo góc, màu).

/** Biểu tượng nét (SVG 24x24) như shield.js / thanh điều hướng của Desktop. */
object Icons {
    const val WARN = "M12 3.5 22 20.5H2z M12 10v4.5 M12 17.4h.01"
    const val HIGH = "M8.2 3h7.6L21 8.2v7.6L15.8 21H8.2L3 15.8V8.2z M12 7.5v5.5 M12 16.5h.01"
    const val BLOCKED = "M5 11h14v9H5z M7.5 11V8a4.5 4.5 0 0 1 9 0v3 M12 14.5v2.5"
    const val CHECK = "M5 12.5l4.5 4.5L19 7.5"
    const val COPY = "M9 9h11v11H9z M5 15V4h11"
    const val CHAT = "M4 5h16v11H9l-5 4z"
    const val CHEVRON = "M6 9l6 6 6-6"
    const val BACK = "M15 5l-7 7 7 7"
    const val NAV_HOME = "M12 3l8 3v6c0 4.5-3.3 8-8 9-4.7-1-8-4.5-8-9V6z"
    const val NAV_CHECK = "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M20 20l-3.5-3.5"
    const val NAV_LOG = "M5 6h14M5 12h14M5 18h9"
    const val NAV_SETTINGS = "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z M19 12a7 7 0 0 0-.1-1.2l2-1.5-2-3.4-2.3.9a7 7 0 0 0-2-1.2L14.2 3h-4l-.4 2.6a7 7 0 0 0-2 1.2l-2.4-1-2 3.5 2 1.5A7 7 0 0 0 5 12c0 .4 0 .8.1 1.2l-2 1.5 2 3.4 2.3-.9a7 7 0 0 0 2 1.2l.4 2.6h4l.4-2.6a7 7 0 0 0 2-1.2l2.4 1 2-3.5-2-1.5c0-.4.1-.8.1-1.2z"
    private val DETAIL = mapOf(
        "alert" to "M12 7.5v5.5 M12 16.6h.01 M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z",
        "shield" to "M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6z M8.5 12l2.5 2.5 4.5-5",
        "badge" to "M3 6h18v12H3z M7 12.5a2 2 0 1 0 4 0 2 2 0 0 0-4 0 M14 10h4 M14 14h3",
        "eye" to "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z M9 12a3 3 0 1 0 6 0 3 3 0 0 0-6 0",
        "tag" to "M3 3h8l10 10-8 8L3 11z M7.5 7.5h.01",
        "shuffle" to "M3 7h4l10 10h4 M3 17h4l3-3 M14 10l3-3h4 M18 4l3 3-3 3 M18 14l3 3-3 3",
        "server" to "M4 4h16v6H4z M4 14h16v6H4z M8 7h.01 M8 17h.01",
        "route" to "M6 4v8a4 4 0 0 0 4 4h8 M15 13l3 3-3 3",
        "lock" to "M5 11h14v9H5z M7.5 11V8a4.5 4.5 0 0 1 9 0v3",
        "link" to "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1 M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1",
        "clock" to "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 7v5l3 2",
    )

    /** Biểu tượng cho mục "Xem vì sao"; tên lạ rơi về dấu chấm than trong vòng tròn. */
    fun detail(name: String): String = DETAIL[name] ?: DETAIL.getValue("alert")
}

private val iconCache = HashMap<Pair<String, Float>, ImageVector>()

fun strokeIcon(d: String, stroke: Float = 1.8f): ImageVector = iconCache.getOrPut(d to stroke) {
    ImageVector.Builder(defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 24f, viewportHeight = 24f)
        .addPath(
            pathData = addPathNodes(d), fill = null, stroke = SolidColor(Color.Black), strokeLineWidth = stroke,
            strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round,
        ).build()
}

@Composable
fun SvgIcon(d: String, tint: Color, size: Dp, modifier: Modifier = Modifier, stroke: Float = 1.8f) =
    Icon(strokeIcon(d, stroke), contentDescription = null, tint = tint, modifier = modifier.size(size))

/** Nền cửa sổ app Desktop: kem + quầng cam đào góc phải, oải hương góc trái. */
fun Modifier.appBackground(): Modifier = drawBehind {
    drawRect(Bg)
    drawRect(Brush.radialGradient(listOf(Peach, Color.Transparent), center = Offset(size.width, 0f), radius = size.width * 0.75f))
    drawRect(Brush.radialGradient(listOf(Lavender, Color.Transparent), center = Offset(0f, 0f), radius = size.width * 0.68f))
}

/** Bóng mềm `--shadow` của Desktop. */
fun Modifier.softShadow(shape: Shape, elevation: Dp = 12.dp, color: Color = Shadow): Modifier =
    shadow(elevation, shape, clip = false, ambientColor = color, spotColor = color)

// ---- Thành phần cửa sổ app: skin "Zeno" của Desktop (chotto/web/zeno.css + desk.css) ------------------------------
// Góc vuông hơn: thẻ 8, nút / ô nhập / nút chia đoạn 6; chỉ công tắc, chip và chấm màu còn tròn. Thẻ không đổ bóng,
// chỉ viền mảnh `--line`.

val CardShape = RoundedCornerShape(8.dp)
val CtlShape = RoundedCornerShape(6.dp)

/** `.card`: thẻ trắng bo 8, viền mảnh, không bóng. */
@Composable
fun AppCard(
    modifier: Modifier = Modifier,
    padding: PaddingValues = PaddingValues(horizontal = 18.dp, vertical = 4.dp),
    content: @Composable ColumnScope.() -> Unit,
) = Column(
    modifier.fillMaxWidth().background(Z.Surface, CardShape).border(BorderStroke(1.dp, Z.Line), CardShape).padding(padding),
    content = content,
)

/** `.page-h` của Zeno: 22sp đậm 600 + ô "i". */
@Composable
fun PageTitle(text: String, tip: String) = Row(verticalAlignment = Alignment.CenterVertically) {
    Text(text, color = Z.Ink, fontSize = 22.sp, lineHeight = 26.sp, fontWeight = FontWeight.SemiBold, letterSpacing = (-0.33).sp)
    InfoTip(tip, big = true)
}

/** `.h2` trong thẻ: 15sp đậm 600. */
@Composable
fun CardTitle(text: String) =
    Text(text, color = Z.Ink, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(top = 16.dp, bottom = 4.dp))

/** Ô tròn "i": chạm để xem lời giải thích (bong bóng đen `--navy` như `.tip::after` của Zeno). */
@Composable
fun InfoTip(text: String, big: Boolean = false) {
    var open by remember { mutableStateOf(false) }
    val size = if (big) 16.dp else 15.dp
    Box(Modifier.padding(start = if (big) 10.dp else 7.dp)) {
        Box(
            Modifier.size(size).background(if (open) Z.Solid else Color.Transparent, CircleShape)
                .border(BorderStroke(1.25.dp, if (open) Z.Solid else Z.Muted), CircleShape)
                .clickable(role = Role.Button) { open = !open },
            contentAlignment = Alignment.Center,
        ) {
            Text(
                "i", color = if (open) Color.White else Z.Muted, fontSize = 10.sp, lineHeight = 10.sp,
                fontFamily = FontFamily.Serif, fontStyle = FontStyle.Italic, fontWeight = FontWeight.Bold,
            )
        }
        if (open) {
            val dy = with(LocalDensity.current) { (size + 9.dp).roundToPx() }
            val dx = with(LocalDensity.current) { (-8).dp.roundToPx() }
            Popup(offset = IntOffset(dx, dy), onDismissRequest = { open = false }, properties = PopupProperties(focusable = true)) {
                Text(
                    text, color = Color.White, fontSize = 12.5.sp, lineHeight = 17.5.sp, fontWeight = FontWeight.Medium,
                    modifier = Modifier.widthIn(max = 230.dp).softShadow(CtlShape, 10.dp, Z.Ink.copy(alpha = 0.4f))
                        .background(Z.Solid, CtlShape).padding(horizontal = 12.dp, vertical = 9.dp),
                )
            }
        }
    }
}

enum class ChipTone(val bg: Color, val fg: Color) { OK(Z.OkChip, Z.Ok), WARN(Z.WarnChip, Z.WarnInk), HIGH(Z.DangerChip, Z.DangerInk) }

/** `.chip`: nhãn bo tròn có chấm màu. */
@Composable
fun Chip(text: String, tone: ChipTone, modifier: Modifier = Modifier) = Row(
    modifier.background(tone.bg, CircleShape).padding(horizontal = 12.dp, vertical = 5.dp),
    verticalAlignment = Alignment.CenterVertically,
) {
    Box(Modifier.size(6.dp).background(tone.fg, CircleShape))
    Spacer(Modifier.width(7.dp))
    Text(text, color = tone.fg, fontSize = 12.5.sp, fontWeight = FontWeight.SemiBold, maxLines = 1)
}

/**
 * Nút của Zeno, bo 6, cao 44: chính `.btn--primary` (xanh dương), phụ `.btn--secondary` (xám nhạt viền mảnh),
 * hoặc nút đặc một màu `.cta` khi truyền `container`.
 */
@Composable
fun PillButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    primary: Boolean = true,
    enabled: Boolean = true,
    height: Dp = 44.dp,
    container: Color? = null,
    content: Color? = null,
) {
    val bg = container ?: when { !enabled -> Z.Surface2; primary -> Z.Accent; else -> Z.Surface2 }
    val fg = content ?: when { !enabled -> Z.Muted; primary -> Color.White; else -> Z.Ink }
    var m = modifier.fillMaxWidth().height(height).background(bg, CtlShape)
    if (!primary && container == null) m = m.border(BorderStroke(1.dp, Z.Line), CtlShape)
    Box(m.clip(CtlShape).clickable(enabled = enabled, role = Role.Button, onClick = onClick), contentAlignment = Alignment.Center) {
        Text(text, color = fg, fontSize = 14.sp, fontWeight = FontWeight.Medium, textAlign = TextAlign.Center, maxLines = 1)
    }
}

/** `.link-danger`. */
@Composable
fun DangerLink(text: String, onClick: () -> Unit, modifier: Modifier = Modifier) = Text(
    text, color = Z.DangerInk, fontSize = 14.sp, fontWeight = FontWeight.Medium,
    modifier = modifier.clip(CtlShape).clickable(role = Role.Button, onClick = onClick).padding(8.dp),
)

/** `.switch`: 52x32, nền xanh dương khi bật, nút tròn trắng trượt. */
@Composable
fun PillSwitch(checked: Boolean, onChange: (Boolean) -> Unit) {
    val x by animateDpAsState(if (checked) 23.dp else 3.dp, spring(dampingRatio = 0.7f, stiffness = 500f), label = "switch")
    Box(
        Modifier.size(52.dp, 32.dp).background(if (checked) Z.Accent else Z.LineStrong, CircleShape)
            .clickable(role = Role.Switch) { onChange(!checked) },
    ) {
        Box(Modifier.offset(x = x, y = 3.dp).size(26.dp).softShadow(CircleShape, 2.dp, Z.Ink.copy(alpha = 0.3f)).background(Color.White, CircleShape))
    }
}

/** Một dòng tùy chọn `.opt` (chữ + ô "i" + điều khiển bên phải), có vạch ngăn phía trên trừ dòng đầu. */
@Composable
fun OptRow(title: String, tip: String?, first: Boolean, control: @Composable RowScope.() -> Unit) {
    Column {
        if (!first) Box(Modifier.fillMaxWidth().height(1.dp).background(Z.Line))
        Row(Modifier.fillMaxWidth().padding(vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically) {
                Text(title, color = Z.Ink, fontSize = 14.5.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f, fill = false))
                if (tip != null) InfoTip(tip)
            }
            Spacer(Modifier.width(16.dp))
            control()
        }
    }
}

/** `.seg` của Zeno: khung xám bo 6, nút đang chọn nền mực chữ trắng. */
@Composable
fun <T> Segmented(options: List<Pair<T, String>>, selected: T, modifier: Modifier = Modifier, onSelect: (T) -> Unit) = Row(
    modifier.background(Z.Surface2, CtlShape).border(BorderStroke(1.dp, Z.Line), CtlShape).padding(3.dp),
) {
    val inner = RoundedCornerShape(4.dp)
    options.forEach { (value, label) ->
        val on = value == selected
        Box(
            Modifier.weight(1f).height(36.dp).clip(inner)
                .then(if (on) Modifier.background(Z.Ink, inner) else Modifier)
                .clickable(role = Role.RadioButton) { onSelect(value) },
            contentAlignment = Alignment.Center,
        ) { Text(label, color = if (on) Color.White else Z.Muted, fontSize = 13.5.sp, fontWeight = FontWeight.SemiBold, maxLines = 1) }
    }
}

/** Công tắc ngôn ngữ EN | VI (`.langtog` trong menu của Zeno): viên mực trượt, viền đen 2px. */
@Composable
fun LangToggle(lang: String, onChange: (String) -> Unit) {
    val x by animateDpAsState(if (lang == "vi") 34.dp else 3.dp, spring(dampingRatio = 0.7f, stiffness = 500f), label = "lang")
    Box(
        Modifier.size(68.dp, 32.dp).background(Z.Surface2, CircleShape).border(BorderStroke(2.dp, Z.Ink), CircleShape)
            .clickable(role = Role.Switch) { onChange(if (lang == "vi") "en" else "vi") },
    ) {
        Box(Modifier.offset(x = x, y = 4.dp).size(31.dp, 24.dp).background(Z.Ink, CircleShape))
        Row(Modifier.fillMaxHeight()) {
            for (code in listOf("en", "vi")) {
                Box(Modifier.width(34.dp).fillMaxHeight(), contentAlignment = Alignment.Center) {
                    Text(code.uppercase(), color = if (lang == code) Color.White else Z.Muted, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                }
            }
        }
    }
}

/** Hộp xác nhận `.sheet` (thay hộp thoại hệ thống). */
@Composable
fun ConfirmSheet(title: String, body: String, keep: String, yes: String, onDismiss: () -> Unit, onYes: () -> Unit) {
    Dialog(onDismissRequest = onDismiss) {
        Column(
            Modifier.fillMaxWidth().widthIn(max = 340.dp).softShadow(CardShape, 24.dp, Z.Ink.copy(alpha = 0.45f))
                .background(Z.Surface, CardShape).padding(start = 22.dp, end = 22.dp, top = 22.dp, bottom = 18.dp),
        ) {
            Text(title, color = Z.Ink, fontSize = 19.sp, fontWeight = FontWeight.SemiBold, letterSpacing = (-0.2).sp)
            Spacer(Modifier.height(8.dp))
            Text(body, color = Z.Muted, fontSize = 14.sp, lineHeight = 21.sp)
            Spacer(Modifier.height(20.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                PillButton(keep, onDismiss, Modifier.weight(1f), primary = false)
                PillButton(yes, onYes, Modifier.weight(1f), container = Z.Danger, content = Color.White)
            }
        }
    }
}

/**
 * Thanh điều hướng đáy, bản điện thoại của thanh bên Zeno: chỉ chữ, nền `--side-bg`, mục đang chọn phóng to + đậm + nghiêng
 * như chữ CHOTTO (người dùng chọn kiểu này trên Desktop; icon và vạch gạch đều bị chê).
 */
@Composable
fun BottomTabs(labels: List<String>, selected: Int, modifier: Modifier = Modifier, onSelect: (Int) -> Unit) {
    Column(modifier.fillMaxWidth().background(Z.Bg)) {
        Box(Modifier.fillMaxWidth().height(1.dp).background(Z.Line))
        Row(Modifier.fillMaxWidth().height(60.dp).padding(horizontal = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            labels.forEachIndexed { i, label ->
                val on = i == selected
                val scale by animateFloatAsState(if (on) 1.22f else 1f, tween(300, easing = CubicBezierEasing(.22f, 1f, .36f, 1f)), label = "tab")
                Box(
                    Modifier.weight(1f).fillMaxHeight().clickable(
                        interactionSource = remember { MutableInteractionSource() }, indication = null, role = Role.Tab,
                    ) { onSelect(i) },
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        label, color = if (on) Z.Ink else Z.Muted, fontSize = 13.sp, maxLines = 1,
                        fontWeight = if (on) FontWeight.Bold else FontWeight.Medium, fontStyle = if (on) FontStyle.Italic else FontStyle.Normal,
                        letterSpacing = if (on) (-0.3).sp else 0.sp, modifier = Modifier.scale(scale),
                    )
                }
            }
        }
    }
}
