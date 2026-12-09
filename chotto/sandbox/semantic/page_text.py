"""Dựng VĂN BẢN đầu vào cho model ngữ nghĩa từ HTML của một trang.

Dùng chung một file cho lúc train (Kaggle) và lúc chạy trong Chotto, để đầu vào khớp tuyệt đối
(giống url_features.py của Tầng AI). Chỉ thư viện chuẩn, không mạng, không chạy JS.

Cố ý KHÔNG đưa URL / tên miền vào văn bản: chuỗi URL đã do Tầng AI (Layer 2) chấm. Model này chỉ đọc
NỘI DUNG trang, để hai model bổ sung cho nhau và không học lối tắt theo tên miền của bộ dữ liệu.

TEXT_VERSION 2: mỗi đoạn chữ được đánh dấu VAI TRÒ trong DOM, để model phân biệt "nói về OTP"
(chữ OTP nằm trong [BODY] của bài báo) với "đòi OTP" (ô nhập OTP nằm trong [FORM]):
    [TITLE] Vietcombank - Xác thực tài khoản
    [H] Nhận ưu đãi hoàn tiền 2.000.000đ
    [FORM] <tel> Số điện thoại | <password> Mật khẩu | <text> Mã OTP
    [BTN] Xác nhận nhận quà
    [BODY] Chương trình chỉ áp dụng trong hôm nay...
- Bỏ menu, header/footer, aside, cookie banner: đó là thứ khiến model nhận ra "trang chủ" thay vì ý đồ trang.
- Ngân sách ký tự ưu tiên TITLE/H/FORM/BTN, BODY lấy phần còn lại.
- build_parts() trả từng phần riêng để notebook augment (xoá ngẫu nhiên BODY khi train).

Đổi định dạng => tăng TEXT_VERSION và train lại (runtime từ chối head.json lệch phiên bản).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser

TEXT_VERSION = 2
MAX_CHARS = 1800            # ~ 512 token của e5 với tiếng Việt / Anh
MAX_SECTION = {"title": 200, "h": 300, "form": 450, "btn": 200}
SECTIONS = ("title", "h", "form", "btn", "body")
_TAG = {"title": "[TITLE]", "h": "[H]", "form": "[FORM]", "btn": "[BTN]", "body": "[BODY]"}
_SKIP = {"script", "style", "noscript", "template", "svg", "head"}
# Phần khung trang: bỏ hẳn (kể cả chữ bên trong)
_CHROME_TAGS = {"nav", "footer", "aside"}
_CHROME_HINT = re.compile(r"(^|[\s_-])(cookie|consent|gdpr|navbar|nav|menu|breadcrumbs?|footer|site-header|"
                          r"topbar|sidebar|megamenu)($|[\s_-])", re.I)
_HEADINGS = {"h1", "h2", "h3"}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
_WS = re.compile(r"\s+")
_IGNORED_INPUT_TYPES = {"hidden", "image", "reset", "range", "color"}
_BUTTON_INPUT_TYPES = {"submit", "button"}
MAX_HTML = 2 * 1024 * 1024
_SEARCH_NAMES = {"q", "s", "search", "keyword", "keywords", "query", "tukhoa", "tu_khoa", "searchword"}
_SEARCH_HINT = re.compile(r"t[iì]m ki[eế]m|search", re.I)


def is_search_input(itype: str, name: str, placeholder: str) -> bool:
    """Ô tìm kiếm không phải là "đòi thông tin": bỏ khỏi [FORM] và khỏi đặc trưng cấu trúc."""
    return (itype == "search" or name.strip().lower() in _SEARCH_NAMES
            or bool(placeholder and _SEARCH_HINT.search(placeholder)))


class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.chrome: list[str] = []      # tag đang mở của khối khung trang bị bỏ
        self.chrome_depth = 0
        self.in_title = False
        self.in_heading = 0
        self.in_button = 0
        self.in_label = 0
        self.parts: dict[str, list[str]] = {k: [] for k in SECTIONS}
        self.body_len = 0

    def _is_chrome(self, tag: str, a: dict[str, str]) -> bool:
        if tag in _CHROME_TAGS or a.get("role") in ("navigation", "contentinfo", "banner"):
            return True
        hint = f"{a.get('id', '')} {a.get('class', '')}"
        return tag in ("div", "section", "header", "ul") and bool(_CHROME_HINT.search(hint))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self.in_title = True
            return
        if self.chrome:
            if tag == self.chrome[-1] and tag not in _VOID:
                self.chrome_depth += 1
            return
        if tag in _SKIP:
            self.skip += 1
            return
        if tag not in _VOID and self._is_chrome(tag, a):
            self.chrome.append(tag)
            self.chrome_depth = 1
            return
        if tag in _HEADINGS:
            self.in_heading += 1
        elif tag == "button":
            self.in_button += 1
        elif tag == "label":
            self.in_label += 1
        elif tag in ("input", "textarea", "select"):
            itype = (a.get("type") or ("text" if tag == "input" else tag)).lower()
            if itype in _IGNORED_INPUT_TYPES or self.skip:
                return
            if is_search_input(itype, a.get("name", ""), a.get("placeholder", "")):
                return
            if itype in _BUTTON_INPUT_TYPES:
                if a.get("value"):
                    self.parts["btn"].append(a["value"][:60])
                return
            bits = [f"<{itype}>"]
            for key in ("placeholder", "aria-label", "name"):
                if a.get(key):
                    bits.append(a[key][:60])
            self.parts["form"].append(" ".join(bits))
        elif tag == "img" and a.get("alt") and not self.skip:
            self._body(a["alt"][:80])

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag in _SKIP and not self.chrome:
            self.skip = max(0, self.skip - 1)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
            return
        if self.chrome:
            if tag == self.chrome[-1]:
                self.chrome_depth -= 1
                if self.chrome_depth <= 0:
                    self.chrome.pop()
                    self.chrome_depth = 0
            return
        if tag in _SKIP:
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
            self.parts["title"].append(d)
            return
        if self.skip or self.chrome:
            return
        if self.in_button:
            self.parts["btn"].append(d[:60])
        elif self.in_heading:
            self.parts["h"].append(d)
        elif self.in_label or _looks_like_label(d):
            self.parts["form"].append(d)
        else:
            self._body(d)

    def _body(self, d: str) -> None:
        if self.body_len < MAX_CHARS * 2:
            self.parts["body"].append(d)
            self.body_len += len(d) + 1


def _looks_like_label(d: str) -> bool:
    """Chữ ngắn kết thúc bằng ':' hoặc '*' thường là nhãn ô nhập."""
    return len(d) <= 40 and d.endswith((":", "*"))


def normalize(s: str) -> str:
    """NFC, gom khoảng trắng. GIỮ dấu tiếng Việt (model đa ngôn ngữ hiểu được dấu)."""
    return _WS.sub(" ", unicodedata.normalize("NFC", s)).strip()


@dataclass(frozen=True, slots=True)
class PageParts:
    title: str = ""
    h: str = ""
    form: str = ""
    btn: str = ""
    body: str = ""

    def empty(self) -> bool:
        return not (self.title or self.h or self.form or self.btn or self.body)


def build_parts(html: str) -> PageParts:
    """HTML -> từng phần theo vai trò DOM (đã chuẩn hoá, đã cắt theo ngân sách riêng của mỗi phần)."""
    c = _Collector()
    try:
        c.feed(html[:MAX_HTML])
        c.close()
    except Exception:  # HTML hỏng: dùng phần đã đọc được
        pass
    p = c.parts
    return PageParts(
        title=normalize(" | ".join(p["title"]))[:MAX_SECTION["title"]],
        h=normalize(" | ".join(p["h"]))[:MAX_SECTION["h"]],
        form=normalize(" | ".join(p["form"]))[:MAX_SECTION["form"]],
        btn=normalize(" | ".join(p["btn"]))[:MAX_SECTION["btn"]],
        body=normalize(" ".join(p["body"])),
    )


def compose(parts: PageParts, *, drop_body: bool = False) -> str:
    """Ghép các phần thành văn bản. Phần rỗng bị bỏ; BODY lấy phần ngân sách còn lại."""
    if parts.empty():
        return ""
    out = " ".join(f"{_TAG[k]} {v}" for k in ("title", "h", "form", "btn") if (v := getattr(parts, k)))
    if parts.body and not drop_body:
        room = MAX_CHARS - len(out) - len(_TAG["body"]) - 2
        if room > 0:
            out = f"{out} {_TAG['body']} {parts.body[:room]}".strip()
    return out[:MAX_CHARS]


def build_text(html: str) -> str:
    """HTML -> văn bản đầu vào model. Rỗng nếu trang không có chữ gì."""
    return compose(build_parts(html))


def model_input(html: str) -> str:
    """Thêm tiền tố mà họ model e5 cần cho tác vụ phân loại."""
    t = build_text(html)
    return f"query: {t}" if t else ""
