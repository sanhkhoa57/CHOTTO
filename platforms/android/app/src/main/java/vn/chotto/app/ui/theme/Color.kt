package vn.chotto.app.ui.theme

import androidx.compose.ui.graphics.Color

// Cùng bảng màu với giao diện Desktop (chotto/web/app.html + nhánh sáng của shield.css): nền kem, chữ tím đậm, cam đào.
val Bg = Color(0xFFFBF6F1)
val Surface = Color(0xFFFFFFFF)
val Surface2 = Color(0xFFF5ECE6)
val Ink = Color(0xFF3A2547)
val Muted = Color(0xFF675A69)
val Faint = Color(0xFF8E8190)
val Line = Color(0x173A2547)
val LineStrong = Color(0x383A2547)
val Accent = Color(0xFFF28A3A)
val AccentHi = Color(0xFFF69A52)
val AccentInk = Color(0xFF2B1400)
val Danger = Color(0xFFE04048)
val DangerInk = Color(0xFFB3262D)
val DangerChip = Color(0xFFFDE3E1)
val Warn = Color(0xFFE69A1E)
val WarnInk = Color(0xFF8A5300)
val WarnChip = Color(0xFFFFECCB)
val Ok = Color(0xFF1F8A56)
val OkChip = Color(0xFFDFF3E8)
val Lavender = Color(0xFFEBE3FB)
val Peach = Color(0xFFFFE3CF)
val Shadow = Color(0x475A3250)

// Màn cảnh báo (shield.css, nhánh sáng): dải màu theo mức.
val WarnSolid = Color(0xFFF2B34A)
val WarnOn = Color(0xFF3A2200)
val HighSolid = Color(0xFFC92B32)
val HighInk = Color(0xFF9C1D23)
val HighChip = Color(0xFFFDE3E1)
val BlockedSolid = Color(0xFFA91818)
val BlockedInk = Color(0xFF8A0F0F)
val BlockedChip = Color(0xFFFBD9D5)
val ShieldOk = Color(0xFF1D7A4B)

// Cửa sổ app (Tổng quan, Kiểm tra link, Nhật ký, Cài đặt): skin "Zeno" của app Desktop (chotto/web/zeno.css, bản sáng).
// Màn cảnh báo vẫn dùng bảng ở trên (Desktop cũng giữ bảng cũ cho friction.*).
object Z {
    val Bg = Color(0xFFF4F5F7)          // --bg / --side-bg (thanh điều hướng)
    val Pane = Color(0xFFFFFFFF)        // --pane (vùng nội dung)
    val Surface = Color(0xFFFFFFFF)
    val Surface2 = Color(0xFFECEEF2)
    val Ink = Color(0xFF111114)
    val Ink2 = Color(0xFF3C3C44)
    val Muted = Color(0xFF65656E)
    val Faint = Color(0xFF8A8A93)
    val Line = Color(0xFFE4E5EA)
    val LineStrong = Color(0xFFCFD0D7)
    val Accent = Color(0xFF2F6BFF)
    val AccentSoft = Color(0xFFDBE6FF)
    val Solid = Color(0xFF17181C)       // nút đặc một màu (mực)
    val SolidInk = Color(0xFFF7F5F0)
    val Caution = Color(0xFF7D5A1E)     // chữ "Chưa bảo vệ" (vàng đồng)
    val Danger = Color(0xFFD92D3A)
    val DangerInk = Color(0xFFB21F2B)
    val DangerChip = Color(0xFFFDE8EA)
    val WarnInk = Color(0xFF815200)
    val WarnChip = Color(0xFFFFF2D8)
    val Ok = Color(0xFF118551)
    val OkChip = Color(0xFFE3F5EC)
    val GuardTile = Color(0xFFEFE3C8)   // ô nền kem sau mascot giơ tay chặn
    val HeroInk = Color(0xFF131B3A)     // nền ảnh bìa + dải tối bên trái
    val HeroSub = Color(0xFFC3C8E0)
}
