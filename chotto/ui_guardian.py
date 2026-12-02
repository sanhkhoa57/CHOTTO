"""Hộp thoại mã PIN giám hộ cho giao diện Tk dự phòng (EN/VI theo ``ui_language``, chữ ở ``ui_text``)."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog

from . import guardian
from .ui_text import tr

__all__ = ["ask_pin", "describe"]


def describe(result: guardian.AuthResult) -> str:
    """Câu báo lỗi xác thực."""
    if result.error == "locked":
        minutes, seconds = divmod(result.locked_for, 60)
        return tr("pin.locked", minutes=minutes, seconds=f"{seconds:02d}")
    if result.error == "wrong":
        return tr("pin.wrong", left=result.attempts_left)
    if result.error == "invalid_pin":
        return tr("pin.badNew")
    return tr("pin.corrupt")


def _forgot(parent: tk.Misc) -> None:
    """Đặt lại PIN bằng mã khôi phục và hiện mã khôi phục mới."""
    key = simpledialog.askstring("CHOTTO", tr("pin.recoveryAsk"), parent=parent)
    if not key:
        return
    new = simpledialog.askstring("CHOTTO", tr("pin.newAsk"), show="•", parent=parent)
    if new is None:
        return
    again = simpledialog.askstring("CHOTTO", tr("pin.againAsk"), show="•", parent=parent)
    if again is None:
        return
    if new != again:
        messagebox.showerror("CHOTTO", tr("pin.mismatch"), parent=parent)
        return
    result = guardian.recover(key, new)
    if not result.ok:
        messagebox.showerror("CHOTTO", describe(result), parent=parent)
        return
    messagebox.showinfo("CHOTTO", tr("pin.newDone", code=result.recovery_key), parent=parent)


def ask_pin(parent: tk.Tk | tk.Toplevel, title: str) -> str | None:
    """Hỏi PIN đến khi đúng hoặc người dùng bỏ cuộc; trả về PIN đúng hoặc ``None``."""
    dialog = tk.Toplevel(parent)
    dialog.title("CHOTTO")
    dialog.resizable(False, False)
    dialog.attributes("-topmost", True)
    found: list[str] = []
    tk.Label(dialog, text=title, wraplength=320, justify="left").pack(padx=20, pady=(16, 8))
    entry = tk.Entry(dialog, show="•", width=12, justify="center", font=("", 16))
    entry.pack()
    status = tk.Label(dialog, text="", fg="#b3261e", wraplength=320)
    status.pack(padx=20, pady=(6, 0))

    def submit() -> None:
        pin = entry.get()
        result = guardian.verify_pin(pin)
        if result.ok:
            found.append(pin)
            dialog.destroy()
            return
        entry.delete(0, "end")
        status.config(text=describe(result))

    def forgot() -> None:
        _forgot(dialog)
        if dialog.winfo_exists():
            entry.focus_set()

    bar = tk.Frame(dialog)
    bar.pack(padx=20, pady=(10, 4))
    tk.Button(bar, text=tr("pin.cancel"), command=dialog.destroy, width=9).pack(side="left", padx=4)
    tk.Button(bar, text=tr("pin.ok"), command=submit, width=9).pack(side="left", padx=4)
    tk.Button(dialog, text=tr("pin.forgot"), command=forgot, relief="flat", fg="#1a56b0").pack(pady=(0, 12))
    dialog.bind("<Return>", lambda _e: submit())
    dialog.bind("<Escape>", lambda _e: dialog.destroy())
    dialog.update_idletasks()
    dialog.geometry(f"+{(dialog.winfo_screenwidth() - dialog.winfo_reqwidth()) // 2}"
                    f"+{(dialog.winfo_screenheight() - dialog.winfo_reqheight()) // 3}")
    try:
        dialog.grab_set()
    except tk.TclError:
        pass
    entry.focus_force()
    parent.wait_window(dialog)
    return found[0] if found else None
