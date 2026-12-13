"""Câu thông báo EN/VI của cửa sổ ứng dụng và các tác vụ (cài, gỡ, cập nhật, xuất nhật ký): một bảng duy nhất.

Thiếu bản tiếng Việt thì dùng bản tiếng Anh. Riêng cài/gỡ bằng tiếng Việt dùng câu chi tiết theo hệ điều hành do
``chotto.platforms`` trả về (hướng dẫn cụ thể cho Windows/macOS), nên không có khóa ``installed``/``uninstalled``
tiếng Việt ở đây.
"""
from __future__ import annotations

from typing import Final

__all__ = ["MESSAGES", "msg"]

MESSAGES: Final[dict[str, dict[str, str]]] = {
    "en": {
        "never": "Built-in scam list, not updated online yet",
        "today": "Scam list updated at {time} today", "yesterday": "Scam list updated at {time} yesterday",
        "date": "Scam list updated on {date}",
        "save_failed": "Couldn't save settings: {error}", "empty": "Paste a link first",
        "pro_only": "Tier 2.5 needs the Pro plan.",
        "pro_mascot": "A custom character needs the Pro plan.",
        "check_failed": "Chotto couldn't check this link", "not_link": "This doesn't look like a link",
        # Phần mềm không tự đặt mặc định được: người dùng còn một bước xác nhận trong cửa sổ hệ thống vừa mở.
        "installed": ("Almost done: confirm CHOTTO as the app for web links in system settings "
                      "(Windows: Default apps, set it for both HTTP and HTTPS). The status here turns green when it is set."),
        "uninstalled": ("CHOTTO no longer asks to handle web links. If links still open in CHOTTO, pick your usual "
                        "browser for web links in system settings."),
        "updated": "Added {count} entries to the scam list.",
        "unchanged": ("The current scam list was kept (no new data, a source was unreachable, or a new list looked "
                      "incomplete). See chotto.log for details."),
        "exported": "Exported {count} rows to {path}.",
        "cleared": "Activity log cleared.",
        "failed": "Couldn't finish: {error}", "unknown": "Unknown action",
        "bad_key": "That doesn't look like an API key (no spaces, up to 400 characters)",
        "friction_title": "Chotto · Hold on!",
        # Đẩy lên Cây Canh Gác
        "push_title": "Push {count} domain(s) to the Watch Tree?",
        "push_body": ("Once pushed, these domains will appear on the Watch Tree as blue leaves (unverified) and fall off "
                      "by themselves after 2 days. The activity log entries for these domains on this computer will be "
                      "deleted completely. Only the domain name, signal codes, score and report time are sent, together "
                      "with an anonymous random device ID."),
        "push_yes": "Push", "push_no": "Cancel",
        "push_none": "None of the selected rows can be pushed (the score must be above {min}).",
        "push_done": "Pushed {count} domain(s) to the Watch Tree and removed them from the activity log.",
        "push_done_kept": ("Pushed {count} domain(s) to the Watch Tree, but couldn't remove them from the activity log. "
                           "Try again later or clear the log yourself."),
        "push_rejected": "{count} not pushed: {reasons}.",
        "push_failed": "Nothing was pushed and nothing was deleted: {reason}",
        "push_err_network": "couldn't reach the Chotto server (check your connection).",
        "push_err_server": "the Chotto server had a problem. Try again later.",
        "push_err_limit": "the daily push limit for this computer has been reached.",
        "push_err_log": "couldn't read the activity log.",
        "push_why_score": "score not above {min}", "push_why_invalid": "not a valid domain",
        "push_why_ip": "an IP address", "push_why_internal": "a local or reserved name",
        "push_why_nxdomain": "domain doesn't exist (no DNS records)",
        "push_why_private": "domain points to a private address",
        "push_why_dns_timeout": "DNS lookup timed out", "push_why_dns_failed": "DNS lookup failed",
        "push_why_limit": "daily limit reached", "push_why_too_many": "more than {max} at once",
        "push_why_duplicate": "listed twice", "push_why_server": "refused by the server",
        "push_why_protected": "a well-known official site, can't be pushed",
        "push_why_full": "the tree already has the maximum number of blue leaves, try again later",
        "push_why_busy": "the server was busy, try again later",
    },
    "vi": {
        "never": "Danh sách lừa đảo khởi tạo, chưa cập nhật qua mạng",
        "today": "Danh sách lừa đảo cập nhật lúc {time} hôm nay",
        "yesterday": "Danh sách lừa đảo cập nhật lúc {time} hôm qua", "date": "Danh sách lừa đảo cập nhật ngày {date}",
        "save_failed": "Không lưu được cài đặt: {error}", "empty": "Hãy dán một link",
        "pro_only": "Tầng 2.5 cần gói Pro.",
        "pro_mascot": "Nhân vật tự tạo cần gói Pro.",
        "check_failed": "Chotto không kiểm tra được link này", "not_link": "Đây không giống một link",
        "updated": "Đã nạp {count} mục vào danh sách đen.",
        "unchanged": ("Không có dữ liệu mới (các nguồn không đổi hoặc không tải được); danh sách hiện tại vẫn được giữ. "
                      "Xem chotto.log để biết chi tiết."),
        "exported": "Đã xuất {count} dòng ra {path}.",
        "cleared": "Đã xóa nhật ký.",
        "failed": "Không thực hiện được: {error}", "unknown": "Tác vụ không hợp lệ",
        "bad_key": "Khóa API không hợp lệ (không có khoảng trắng, tối đa 400 ký tự)",
        "friction_title": "Chotto · Khoan đã!",
        "push_title": "Đẩy {count} tên miền lên Cây Canh Gác?",
        "push_body": ("Khi đẩy lên, các tên miền này sẽ hiện trên Cây Canh Gác dưới dạng lá xanh dương (chưa xác định) và "
                      "tự rụng sau 2 ngày. Các dòng nhật ký của những tên miền này trên máy bạn sẽ bị xóa sạch. Chỉ gửi "
                      "tên miền, mã tín hiệu, điểm và thời điểm báo, kèm một mã máy ẩn danh sinh ngẫu nhiên."),
        "push_yes": "Đẩy lên", "push_no": "Hủy",
        "push_none": "Không dòng nào đã chọn đủ điều kiện (điểm phải trên {min}).",
        "push_done": "Đã đẩy {count} tên miền lên Cây Canh Gác và xóa khỏi nhật ký.",
        "push_done_kept": ("Đã đẩy {count} tên miền lên Cây Canh Gác nhưng chưa xóa được khỏi nhật ký. "
                           "Thử lại sau hoặc tự xóa nhật ký."),
        "push_rejected": "{count} tên miền không được đẩy: {reasons}.",
        "push_failed": "Chưa đẩy và chưa xóa gì: {reason}",
        "push_err_network": "không kết nối được máy chủ Chotto (kiểm tra mạng).",
        "push_err_server": "máy chủ Chotto đang gặp lỗi. Thử lại sau.",
        "push_err_limit": "máy này đã hết lượt đẩy hôm nay.",
        "push_err_log": "không đọc được nhật ký.",
        "push_why_score": "điểm không trên {min}", "push_why_invalid": "không phải tên miền hợp lệ",
        "push_why_ip": "là địa chỉ IP", "push_why_internal": "là tên nội bộ hoặc dành riêng",
        "push_why_nxdomain": "tên miền không tồn tại (không có bản ghi DNS)",
        "push_why_private": "tên miền trỏ về địa chỉ nội bộ",
        "push_why_dns_timeout": "tra DNS quá giờ", "push_why_dns_failed": "tra DNS lỗi",
        "push_why_limit": "hết lượt hôm nay", "push_why_too_many": "quá {max} tên miền một lần",
        "push_why_duplicate": "bị trùng", "push_why_server": "máy chủ từ chối",
        "push_why_protected": "là trang chính thống/phổ biến, không đẩy được",
        "push_why_full": "cây đã đủ số lá xanh tối đa, thử lại sau",
        "push_why_busy": "máy chủ đang bận, thử lại sau",
    },
}


def msg(lang: str, key: str, **values: object) -> str:
    """Câu thông báo theo ngôn ngữ (thiếu bản tiếng Việt thì dùng bản tiếng Anh)."""
    table = MESSAGES["vi" if lang == "vi" else "en"]
    return table.get(key, MESSAGES["en"][key]).format(**values)
