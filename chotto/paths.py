"""Đường dẫn tới tài nguyên đóng gói kèm (``chotto/data``, ``chotto/web``, ``chotto/mascot/assets``).

Tách khỏi ``config`` để lõi (``core/psl.py``, ``util.py``, ``ml/``) đọc được dữ liệu kèm theo mà không kéo theo cấu
hình người dùng. Module này không import gì của ``chotto``. ``chotto.config`` vẫn xuất lại ``resource_path`` cho code cũ.
"""
from __future__ import annotations

import sys
from pathlib import Path

__all__ = ["resource_path"]


def resource_path(*parts: str) -> Path:
    """Đường dẫn tới tài nguyên đóng gói kèm (hoạt động cả khi chạy script lẫn khi đóng gói PyInstaller)."""
    base = getattr(sys, "_MEIPASS", None)
    root = Path(base) / "chotto" if base else Path(__file__).resolve().parent
    return root.joinpath(*parts)
