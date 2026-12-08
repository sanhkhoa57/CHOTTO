"""Dựng VĂN BẢN đầu vào cho model ngữ nghĩa từ HTML của một trang.

Dùng chung một file cho lúc train (Kaggle) và lúc chạy trong Chotto, để đầu vào khớp tuyệt đối
(giống url_features.py của Tầng AI). Chỉ thư viện chuẩn, không mạng, không chạy JS.

Cố ý KHÔNG đưa URL / tên miền vào văn bản: chuỗi URL đã do Tầng AI (Layer 2) chấm. Model này chỉ đọc
NỘI DUNG trang, để hai model bổ sung cho nhau và không học lối tắt theo tên miền của bộ dữ liệu.

Định dạng (đổi định dạng => tăng TEXT_VERSION và train lại):
    [TITLE] ... [HEAD] h1-h3 ... [FORM] nhãn / placeholder / loại ô / nút ... [TEXT] chữ hiển thị ...
"""
from __future__ import annotations

import re
import unicodedata
from html.parser import HTMLParser

TEXT_VERSION = 1
MAX_CHARS = 1800            # ~ 512 token của e5 với tiếng Việt / Anh
MAX_SECTION = {"title": 200, "head": 300, "form": 500}
_SKIP = {"script", "style", "noscript", "template", "svg", "head"}
_HEADINGS = {"h1", "h2", "h3"}
_WS = re.compile(r"\s+")
_IGNORED_INPUT_TYPES = {"hidden", "image", "reset", "range", "color"}
MAX_HTML = 2 * 1024 * 1024


class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.in_title = False
        self.in_heading = 0
        self.in_button = 0
        self.in_label = 0
        self.title: list[str] = []
        self.heads: list[str] = []
        self.form: list[str] = []
        self.text: list[str] = []
        self.text_len = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self.in_title = True
            return
        if tag in _SKIP:
            self.skip += 1
            return
        if tag in _HEADINGS:
            self.in_heading += 1
        elif tag == "button":
            self.in_button += 1
        elif tag == "label":
            self.in_label += 1
        elif tag in ("input", "textarea", "select"):
            itype = (a.get("type") or "text").lower()
            if itype in _IGNORED_INPUT_TYPES:
                return
            parts = [f"<{itype}>"]
            for key in ("placeholder", "aria-label", "name", "value" if itype in ("submit", "button") else ""):
                if key and a.get(key):
                    parts.append(a[key][:60])
            self.form.append(" ".join(parts))
        elif tag == "img" and a.get("alt"):
            self._text(a["alt"][:80])

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag in _SKIP:
            self.skip = max(0, self.skip - 1)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        elif tag in _SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in _HEADINGS:
            self.in_heading = max(0, self.in_heading - 1)
        elif tag == "button":
            self.in_button = max(0, self.in_button - 1)
        elif tag == "label":
            self.in_label = max(0, self.in_label - 1)

    def handle_data(self, data: str) -> None:
        d = _WS.sub(" ", data).strip()
        if not d:
            return
        if self.in_title:
            self.title.append(d)
            return
        if self.skip:
            return
        if self.in_heading:
            self.heads.append(d)
        if self.in_button:
            self.form.append(f"<button> {d[:60]}")
        elif self.in_label or _looks_like_label(d):
            self.form.append(d)
        self._text(d)

    def _text(self, d: str) -> None:
        if self.text_len < MAX_CHARS * 2:
            self.text.append(d)
            self.text_len += len(d) + 1


def _looks_like_label(d: str) -> bool:
    """Chữ ngắn kết thúc bằng ':' hoặc '*' thường là nhãn ô nhập."""
    return len(d) <= 40 and d.endswith((":", "*"))


def _clip(parts: list[str], limit: int) -> str:
    out = " | ".join(parts)
    return out[:limit]


def normalize(s: str) -> str:
    """NFC, gom khoảng trắng. GIỮ dấu tiếng Việt (model đa ngôn ngữ hiểu được dấu)."""
    return _WS.sub(" ", unicodedata.normalize("NFC", s)).strip()


def build_text(html: str) -> str:
    """HTML -> văn bản đầu vào model. Rỗng nếu trang không có chữ gì."""
    c = _Collector()
    try:
        c.feed(html[:MAX_HTML])
        c.close()
    except Exception:  # HTML hỏng: dùng phần đã đọc được
        pass
    title = normalize(_clip(c.title, MAX_SECTION["title"]))
    head = normalize(_clip(c.heads, MAX_SECTION["head"]))
    form = normalize(_clip(c.form, MAX_SECTION["form"]))
    text = normalize(" ".join(c.text))
    if not (title or head or form or text):
        return ""
    out = f"[TITLE] {title} [HEAD] {head} [FORM] {form} [TEXT] "
    return out + text[: max(0, MAX_CHARS - len(out))]


def model_input(html: str) -> str:
    """Thêm tiền tố mà họ model e5 cần cho tác vụ phân loại."""
    t = build_text(html)
    return f"query: {t}" if t else ""
