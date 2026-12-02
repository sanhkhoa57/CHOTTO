"""Nhân vật tự tạo: người dùng chọn 4 ảnh đã tách nền (ngủ, giật mình, chạy, "Khoan đã!") thay cho Chotto.

Ảnh được kiểm tra (PNG/WebP, có nền trong suốt, giới hạn dung lượng + số điểm ảnh), cắt bỏ lề trong suốt rồi đặt vào
khung ĐÚNG CỠ tư thế gốc tương ứng (giữ tỉ lệ, canh giữa, chân chạm đáy). Nhờ vậy cỡ hiển thị, vị trí chân và mọi
chuyển động trên taskbar giữ y như Chotto mà không phải sửa ``taskbar``. File lưu lại bằng Pillow (không giữ file gốc)
trong ``data_dir()/mascot_custom``; ảnh không rời khỏi máy. Nhân vật tự tạo không đổi màu được (không có mask).
"""
from __future__ import annotations

import base64
import logging
import os
import shutil
from pathlib import Path
from typing import TYPE_CHECKING, Final

from ..config import data_dir
from .recolor import POSES, source_poses

if TYPE_CHECKING:
    from PIL import Image

__all__ = ["MAX_BYTES", "MAX_PIXELS", "clear", "complete", "fit_to_pose", "import_pose", "load_poses", "preview_urls", "stamp"]

_LOG = logging.getLogger(__name__)

MAX_BYTES: Final[int] = 20 * 1024 * 1024        # file chọn vào
MAX_PIXELS: Final[int] = 25_000_000             # rộng x cao, kiểm TRƯỚC khi giải nén (chặn ảnh "bom")
_ALPHA_CUT: Final[int] = 16                     # điểm ảnh mờ hơn mức này coi như nền khi cắt lề
_FORMATS: Final[frozenset[str]] = frozenset({"PNG", "WEBP"})


def _dir() -> Path:
    return data_dir() / "mascot_custom"


def _file(pose: int) -> Path:
    return _dir() / f"pose_{pose}.png"


def import_pose(pose: int, source: Path | str) -> str | None:
    """Nhận ảnh cho tư thế ``pose``. Trả ``None`` nếu được, ngược lại là mã lỗi:
    ``too_big`` | ``bad_format`` | ``no_alpha`` | ``empty`` | ``failed``."""
    from PIL import Image as PILImage

    if not 0 <= pose < POSES:
        return "failed"
    path = Path(source)
    try:
        if path.stat().st_size > MAX_BYTES:
            return "too_big"
        with PILImage.open(path) as img:
            if img.format not in _FORMATS:
                return "bad_format"
            if img.width * img.height > MAX_PIXELS:
                return "too_big"
            img.seek(0)                                   # WebP/APNG động: chỉ lấy khung đầu
            rgba = img.convert("RGBA")
    except PILImage.DecompressionBombError:
        return "too_big"
    except (OSError, ValueError, SyntaxError):
        return "bad_format"
    alpha = rgba.getchannel("A")
    if alpha.getextrema()[0] == 255:
        return "no_alpha"                                 # ảnh còn nền: không cắt được dáng nhân vật
    box = alpha.point(lambda v: 255 if v >= _ALPHA_CUT else 0).getbbox()
    if box is None:
        return "empty"
    out = fit_to_pose(rgba.crop(box), pose)
    try:
        _dir().mkdir(parents=True, exist_ok=True)
        tmp = _file(pose).with_suffix(".tmp")
        out.save(tmp, "PNG", optimize=True)
        os.replace(tmp, _file(pose))
    except OSError:
        _LOG.exception("Không lưu được ảnh nhân vật tự tạo")
        return "failed"
    return None


def fit_to_pose(sprite: Image.Image, pose: int) -> Image.Image:
    """Đặt ``sprite`` (đã cắt lề) vào khung cỡ tư thế gốc ``pose``: giữ tỉ lệ, canh giữa, chân chạm đáy."""
    from PIL import Image as PILImage

    width, height = source_poses()[pose][0].size
    scale = min(width / sprite.width, height / sprite.height)
    size = (max(1, round(sprite.width * scale)), max(1, round(sprite.height * scale)))
    canvas = PILImage.new("RGBA", (width, height), (0, 0, 0, 0))
    canvas.alpha_composite(sprite.resize(size, PILImage.Resampling.LANCZOS), ((width - size[0]) // 2, height - size[1]))
    return canvas


def complete() -> bool:
    """Đủ cả 4 tư thế."""
    return all(_file(n).is_file() for n in range(POSES))


def stamp() -> tuple[str, ...] | None:
    """Dấu thay đổi của bộ ảnh (để taskbar biết mà nạp lại); ``None`` nếu chưa đủ 4 ảnh."""
    try:
        return tuple(str(_file(n).stat().st_mtime_ns) for n in range(POSES))
    except OSError:
        return None


def load_poses() -> tuple[Image.Image, ...] | None:
    """4 ảnh đã chuẩn hóa; thiếu/hỏng ảnh nào thì ``None`` (taskbar quay về Chotto)."""
    from PIL import Image as PILImage

    try:
        poses = []
        for n in range(POSES):
            with PILImage.open(_file(n)) as img:
                poses.append(img.convert("RGBA"))
        return tuple(poses)
    except (OSError, ValueError):
        return None


def preview_urls() -> list[str | None]:
    """Data URL của từng ảnh đã lưu (để xem trước trong cửa sổ app)."""
    urls: list[str | None] = []
    for n in range(POSES):
        try:
            raw = _file(n).read_bytes()
        except OSError:
            urls.append(None)
            continue
        urls.append("data:image/png;base64," + base64.b64encode(raw).decode("ascii"))
    return urls


def clear() -> None:
    """Xóa cả bộ ảnh tự tạo."""
    shutil.rmtree(_dir(), ignore_errors=True)
