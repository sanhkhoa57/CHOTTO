"""Chữ EN/VI của giao diện Tk dự phòng (``ui.py``, ``ui_guardian.py``), theo khóa cấu hình ``ui_language`` (mặc định ``en``)."""
from __future__ import annotations

from typing import Final

__all__ = ["TEXT", "lang", "tr"]

TEXT: Final[dict[str, dict[str, str]]] = {
    "en": {
        "settings.title": "CHOTTO – Settings", "settings.tagline": "Hold on! Check Zalo links before they open.",
        "set.ml": "On-device AI link analyzer (Tier 2.5), runs offline",
        "set.mlPro": "Tier 2.5 (AI analyzer): Pro plan only, off on the Free plan",
        "set.tier3": "Look up domain age online (Tier 3). Off = fully private",
        "set.advice": "Show local advice when the domain age can't be looked up",
        "set.unknown": "Also check links whose source can't be identified",
        "set.log": "Keep a local activity log (domain names only)",
        "set.seconds": "Lock “Open anyway” for (seconds):", "set.secondsBad": "The lock time must be a whole number from 3 to 15.",
        "set.save": "Save settings", "set.saved": "Settings saved.", "set.needPin": "Not saved: the guardian PIN is needed. Press Save again.",
        "set.saveFailed": "Couldn't save settings: {error}", "busy": "Working…", "done": "Done.",
        "act.install": "Set as link handler", "act.uninstall": "Stop using CHOTTO", "act.update": "Update scam list", "act.export": "Export log (CSV)",
        "act.exportTitle": "Export log",
        "uninstall.confirm": "Stop using CHOTTO as the default link handler?\n\nYou'll then need to pick your default browser again in system settings.",
        "pin.settings": "Family Protection is on. Enter the guardian PIN to open Settings.",
        "pin.weaken": "This change weakens Family Protection. Enter the guardian PIN.",
        "pin.uninstall": "Family Protection is on. Enter the guardian PIN to stop using CHOTTO.",
        "pin.open": "Enter the guardian PIN to open this link.",
        "pin.cancel": "Cancel", "pin.ok": "Confirm", "pin.forgot": "Forgot PIN?",
        "pin.locked": "Too many wrong tries. Try again in {minutes}:{seconds}.",
        "pin.wrong": "Wrong PIN. {left} tries left.", "pin.badNew": "The new PIN must be 4 to 6 digits.",
        "pin.corrupt": "Couldn't read the guardian data. The link stays locked.",
        "pin.recoveryAsk": "Enter your saved recovery key (CHOTTO-XXXX-XXXX-XXXX):", "pin.newAsk": "New PIN (4 to 6 digits):",
        "pin.againAsk": "Enter the new PIN again:", "pin.mismatch": "The two entries don't match.",
        "pin.newDone": "New PIN set.\n\nNEW RECOVERY KEY (the old one no longer works):\n\n{code}\n\n"
                       "Take a photo with your phone or write it down; don't keep it on this computer. Press OK only when it's saved.",
    },
    "vi": {
        "settings.title": "CHOTTO – Cài đặt", "settings.tagline": "Khoan đã! Kiểm tra link Zalo trước khi mở.",
        "set.ml": "Bộ phân tích AI cục bộ (Tầng 2.5), chạy ngoại tuyến",
        "set.mlPro": "Tầng 2.5 (AI phân tích): chỉ có ở gói Pro, gói Free thì tắt",
        "set.tier3": "Tra tuổi tên miền qua mạng (Tầng 3). Tắt = riêng tư 100%",
        "set.advice": "Hiện lời khuyên cục bộ khi không tra được tuổi tên miền",
        "set.unknown": "Kiểm tra cả link không xác định được nguồn gọi",
        "set.log": "Ghi nhật ký cục bộ (chỉ lưu tên miền) để thống kê",
        "set.seconds": "Thời gian khóa nút “vẫn mở” (giây):", "set.secondsBad": "Thời gian khóa phải là số nguyên từ 3 đến 15.",
        "set.save": "Lưu cài đặt", "set.saved": "Đã lưu cài đặt.", "set.needPin": "Chưa lưu: cần mã PIN giám hộ, hãy bấm Lưu lại.",
        "set.saveFailed": "Không lưu được cài đặt: {error}", "busy": "Đang thực hiện…", "done": "Xong.",
        "act.install": "Cài làm trình duyệt mặc định", "act.uninstall": "Hủy đăng ký", "act.update": "Cập nhật danh sách đen",
        "act.export": "Xuất nhật ký CSV", "act.exportTitle": "Xuất nhật ký",
        "uninstall.confirm": "Hủy đăng ký CHOTTO làm trình duyệt mặc định?\n\nSau đó bạn cần chọn lại trình duyệt mặc định trong Cài đặt của hệ thống.",
        "pin.settings": "Đang bật Bảo vệ Gia đình. Nhập mã PIN giám hộ để mở Cài đặt.",
        "pin.weaken": "Thay đổi này làm yếu Bảo vệ Gia đình. Nhập mã PIN giám hộ.",
        "pin.uninstall": "Đang bật Bảo vệ Gia đình. Nhập mã PIN giám hộ để hủy đăng ký.",
        "pin.open": "Nhập mã PIN giám hộ để mở liên kết này.",
        "pin.cancel": "Hủy", "pin.ok": "Xác nhận", "pin.forgot": "Quên mã PIN?",
        "pin.locked": "Nhập sai quá nhiều lần. Thử lại sau {minutes}:{seconds}.",
        "pin.wrong": "Mã không đúng. Còn {left} lần thử.", "pin.badNew": "Mã PIN mới phải gồm 4 đến 6 chữ số.",
        "pin.corrupt": "Không đọc được dữ liệu giám hộ. Liên kết vẫn bị khóa.",
        "pin.recoveryAsk": "Nhập mã khôi phục đã lưu (CHOTTO-XXXX-XXXX-XXXX):", "pin.newAsk": "Mã PIN mới (4 đến 6 chữ số):",
        "pin.againAsk": "Nhập lại mã PIN mới:", "pin.mismatch": "Hai lần nhập không giống nhau.",
        "pin.newDone": "Đã đặt PIN mới.\n\nMÃ KHÔI PHỤC MỚI (mã cũ hết hiệu lực):\n\n{code}\n\n"
                       "Hãy chụp ảnh bằng điện thoại hoặc ghi lại, không lưu trên máy này. Chỉ bấm OK khi đã lưu xong.",
    },
}


def lang() -> str:
    """Ngôn ngữ đang chọn (``en`` | ``vi``); đọc lỗi thì tiếng Anh."""
    try:
        from .config import load_config

        return "vi" if load_config()["ui_language"] == "vi" else "en"
    except Exception:  # noqa: BLE001 - giao diện dự phòng không được chết vì cấu hình
        return "en"


def tr(key: str, language: str | None = None, **values: object) -> str:
    """Câu theo ngôn ngữ (mặc định: ngôn ngữ đang chọn)."""
    text = TEXT["vi" if (language or lang()) == "vi" else "en"][key]
    return text.format(**values) if values else text
