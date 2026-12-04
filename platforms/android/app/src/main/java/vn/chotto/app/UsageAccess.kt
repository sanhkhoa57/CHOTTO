package vn.chotto.app

import android.app.AppOpsManager
import android.app.usage.UsageEvents
import android.app.usage.UsageStatsManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Process
import android.provider.Settings

/**
 * Quyền "Truy cập dữ liệu sử dụng": khi app mở link không khai nguồn (Zalo làm vậy), CHOTTO xem app nào vừa ở trên
 * màn hình ngay trước nó. Chỉ đọc lúc nhận link, không lưu, không gửi đi. Không có quyền thì nguồn là "không rõ".
 */
object UsageAccess {
    private const val LOOKBACK_MS = 24 * 60 * 60 * 1000L

    fun granted(context: Context): Boolean = runCatching {
        val ops = context.getSystemService(AppOpsManager::class.java)
        val mode = if (Build.VERSION.SDK_INT >= 29) {
            ops.unsafeCheckOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), context.packageName)
        } else {
            @Suppress("DEPRECATION")
            ops.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), context.packageName)
        }
        mode == AppOpsManager.MODE_ALLOWED
    }.getOrDefault(false)

    /** Gói của các màn hình vừa hiện lên, mới nhất trước; rỗng nếu chưa có quyền hoặc lỗi. */
    fun recentApps(context: Context): List<String> = runCatching {
        if (!granted(context)) return emptyList()
        val now = System.currentTimeMillis()
        val events = context.getSystemService(UsageStatsManager::class.java).queryEvents(now - LOOKBACK_MS, now)
        val event = UsageEvents.Event()
        val seen = ArrayList<String>()
        while (events.getNextEvent(event)) {
            // 1 = ACTIVITY_RESUMED (API 29), cùng giá trị MOVE_TO_FOREGROUND ở máy cũ.
            if (event.eventType == 1) event.packageName?.let { seen += it }
        }
        seen.asReversed()
    }.getOrDefault(emptyList())

    /** Mở trang cấp quyền (ưu tiên đúng trang của CHOTTO, máy không hỗ trợ thì mở danh sách). */
    fun openSettings(context: Context) {
        val list = Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS)
        runCatching { context.startActivity(Intent(list).setData(Uri.parse("package:${context.packageName}"))) }
            .onFailure { runCatching { context.startActivity(list) } }
    }
}
