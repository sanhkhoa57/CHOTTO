package vn.chotto.app.ui.theme

import androidx.compose.material3.Typography
import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import vn.chotto.app.R

/** Onest (OFL, `assets/licenses/OFL-onest.txt`): cùng font chữ với Desktop, có đủ dấu tiếng Việt. Một file biến thiên độ đậm. */
@OptIn(ExperimentalTextApi::class)
val Onest = FontFamily(
    listOf(300, 400, 500, 600, 700, 800).map { w ->
        Font(R.font.onest, FontWeight(w), variationSettings = FontVariation.Settings(FontVariation.weight(w)))
    },
)

val Mono = FontFamily.Monospace

val Typography = Typography(
    bodyLarge = TextStyle(fontFamily = Onest, fontWeight = FontWeight.Normal, fontSize = 16.sp, lineHeight = 24.sp),
    bodyMedium = TextStyle(fontFamily = Onest, fontSize = 15.sp, lineHeight = 21.sp),
    labelLarge = TextStyle(fontFamily = Onest, fontWeight = FontWeight.Bold, fontSize = 16.sp),
)

/** Inter (OFL, `assets/licenses/OFL-Inter.txt`): font của cửa sổ app Desktop (skin Zeno). Màn cảnh báo giữ Onest. */
@OptIn(ExperimentalTextApi::class)
val Inter = FontFamily(
    // Chỉ bản đứng: chữ nghiêng (mục đang chọn, chữ CHOTTO) để Compose tự nghiêng như trình duyệt làm với Inter-Variable.
    listOf(400, 500, 600, 700, 800, 900).map { w ->
        Font(R.font.inter, FontWeight(w), variationSettings = FontVariation.Settings(FontVariation.weight(w)))
    },
)
