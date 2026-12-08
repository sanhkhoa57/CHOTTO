"""HtmlExtractor: một lượt html.parser → PageModel. Không dựng DOM, không chạy gì."""
from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin

from .text import fold
from .models import FormModel, IframeModel, InputModel, PageModel

MAX_FORMS, MAX_INPUTS, MAX_RESOURCES, MAX_IFRAMES = 50, 200, 2000, 20
MAX_TEXT = 200 * 1024
MAX_SCRIPT, MAX_SCRIPTS_TOTAL = 64 * 1024, 512 * 1024
_SKIP_TEXT = {"script", "style", "noscript", "template", "svg"}
_VOID_INPUT_TYPES = {"hidden", "submit", "button", "image", "reset", "checkbox", "radio", "file", "range", "color"}
_FULL = re.compile(r"100(?:%|vw|vh)|position\s*:\s*(?:fixed|absolute)", re.I)


class _Parser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base_url
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.text_len = 0
        self.forms: list[dict[str, Any]] = []
        self.cur_form: dict[str, Any] | None = None
        self.orphans: list[InputModel | _Pending] = []
        self.n_inputs = 0
        self.resources: list[tuple[str, str]] = []
        self.iframes: list[IframeModel] = []
        self.scripts: list[str] = []
        self.scripts_total = 0
        self.meta_refresh: str | None = None
        self.favicon: str | None = None
        self.alts: list[str] = []
        self.labels_for: dict[str, str] = {}
        self.label_stack: list[tuple[str | None, list[str]]] = []
        self.recent_text = ""
        self.stack_skip = 0
        self.in_title = False
        self.in_script = False
        self.script_buf: list[str] = []

    # ---------------------------------------------------------------- helpers
    def _abs(self, u: str | None) -> str:
        if not u:
            return ""
        u = u.strip()
        if u.lower().startswith(("javascript:", "data:", "about:", "mailto:", "tel:")):
            return u[:200]
        try:
            return urljoin(self.base, u)
        except ValueError:
            return ""

    def _res(self, kind: str, u: str | None) -> None:
        if u and len(self.resources) < MAX_RESOURCES:
            a = self._abs(u)
            if a.startswith(("http://", "https://")):
                self.resources.append((kind, a))

    # ---------------------------------------------------------------- events
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag in _SKIP_TEXT:
            self.stack_skip += 1
        if tag == "title":
            self.in_title = True
        elif tag == "base" and a.get("href"):
            self.base = self._abs(a["href"]) or self.base
        elif tag == "script":
            if a.get("src"):
                self._res("script", a["src"])
            self.in_script, self.script_buf = True, []
        elif tag == "meta":
            if a.get("http-equiv", "").lower() == "refresh":
                self.meta_refresh = a.get("content", "")[:600]
        elif tag == "link":
            rel = a.get("rel", "").lower()
            if "icon" in rel:
                self.favicon = self._abs(a.get("href"))
                self._res("icon", a.get("href"))
            elif "stylesheet" in rel:
                self._res("css", a.get("href"))
        elif tag == "img":
            self._res("img", a.get("src"))
            if a.get("alt"):
                self.alts.append(fold(a["alt"])[:200])
        elif tag == "iframe" and len(self.iframes) < MAX_IFRAMES:
            src = self._abs(a.get("src"))
            full = bool(_FULL.search(a.get("style", ""))) or (
                a.get("width", "") in ("100%", "100vw") and a.get("height", "") in ("100%", "100vh"))
            self.iframes.append(IframeModel(src, full))
        elif tag == "form" and len(self.forms) < MAX_FORMS:
            self.cur_form = {"action": self._abs(a.get("action")) or self.base,
                             "method": (a.get("method") or "get").lower(), "inputs": []}
            self.forms.append(self.cur_form)
        elif tag == "label":
            self.label_stack.append((a.get("for") or None, []))
        elif tag in ("input", "textarea", "select") and self.n_inputs < MAX_INPUTS:
            itype = (a.get("type") or ("text" if tag != "select" else "select")).lower()
            if itype in _VOID_INPUT_TYPES:
                return
            self.n_inputs += 1
            iid = a.get("id", "")
            label = a.get("aria-label", "")
            if self.label_stack:
                label += " " + " ".join(self.label_stack[-1][1])
            label += " " + self.recent_text[-80:]
            self.recent_text = ""  # chữ đứng trước chỉ làm nhãn cho MỘT ô nhập
            inp = InputModel(type=itype, name=fold(a.get("name", ""))[:100], id=fold(iid)[:100],
                             placeholder=fold(a.get("placeholder", ""))[:200],
                             autocomplete=fold(a.get("autocomplete", ""))[:60],
                             label=fold(label)[:300])
            item: InputModel | _Pending = _Pending(inp, iid) if iid else inp  # gán nhãn <label for> sau
            (self.cur_form["inputs"] if self.cur_form is not None else self.orphans).append(item)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag in _SKIP_TEXT:
            self.stack_skip = max(0, self.stack_skip - 1)

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TEXT:
            self.stack_skip = max(0, self.stack_skip - 1)
        if tag == "title":
            self.in_title = False
        elif tag == "script" and self.in_script:
            self.in_script = False
            src = "".join(self.script_buf)[:MAX_SCRIPT]
            if src.strip() and self.scripts_total < MAX_SCRIPTS_TOTAL:
                self.scripts.append(src)
                self.scripts_total += len(src)
        elif tag == "form":
            self.cur_form = None
        elif tag == "label" and self.label_stack:
            target, parts = self.label_stack.pop()
            if target:
                self.labels_for[fold(target)] = fold(" ".join(parts))[:200]

    def handle_data(self, data: str) -> None:
        if self.in_script:
            if sum(map(len, self.script_buf)) < MAX_SCRIPT:
                self.script_buf.append(data)
            return
        if self.in_title:
            self.title_parts.append(data)
        if self.stack_skip:
            return
        d = data.strip()
        if not d:
            return
        if self.label_stack:
            self.label_stack[-1][1].append(d)
        self.recent_text = d[-200:]  # chỉ giữ đoạn chữ gần nhất
        if self.text_len < MAX_TEXT:
            self.text_parts.append(d)
            self.text_len += len(d) + 1


class _Pending:
    """Ô nhập có id, chờ ghép nhãn <label for=id> xuất hiện sau nó."""

    __slots__ = ("inp", "iid")

    def __init__(self, inp: InputModel, iid: str) -> None:
        self.inp, self.iid = inp, fold(iid)


def _resolve(items: list[InputModel | _Pending], labels: dict[str, str]) -> tuple[InputModel, ...]:
    out = []
    for it in items:
        if isinstance(it, _Pending):
            inp = it.inp
            extra = labels.get(it.iid)
            if extra:
                inp = InputModel(inp.type, inp.name, inp.id, inp.placeholder, inp.autocomplete,
                                 (inp.label + " " + extra).strip())
            out.append(inp)
        else:
            out.append(it)
    return tuple(out)


def parse(html: str, base_url: str) -> PageModel:
    p = _Parser(base_url)
    p.feed(html)
    p.close()
    forms = tuple(FormModel(f["action"], f["method"], _resolve(f["inputs"], p.labels_for)) for f in p.forms)
    return PageModel(
        base_url=p.base,
        title=fold(" ".join(p.title_parts))[:300],
        text=fold(" ".join(p.text_parts))[:MAX_TEXT],
        forms=forms,
        orphan_inputs=_resolve(p.orphans, p.labels_for),
        resources=tuple(p.resources),
        iframes=tuple(p.iframes),
        inline_scripts=tuple(p.scripts),
        meta_refresh=p.meta_refresh,
        favicon=p.favicon,
        img_alts=tuple(p.alts[:100]),
    )
