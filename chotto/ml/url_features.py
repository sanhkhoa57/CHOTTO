"""Trích feature từ CHUỖI URL cho model phân loại URL lừa đảo của Chotto.

Chỉ dùng thư viện chuẩn, không gọi mạng, không mở link. Cùng một file này dùng cho cả lúc train (Kaggle)
và lúc chạy offline trong Chotto, để feature lúc train và lúc chạy khớp nhau tuyệt đối.

Điểm chính: xử lý lừa đảo HOST TRÊN NỀN TẢNG UY TÍN (sites.google.com, *.web.app, *.github.io, ...).
Với các URL này, tên miền gốc là sạch nên mọi feature theo tên miền đều vô dụng. Ta tách ra phần
"tenant" (phần do kẻ lừa đảo tự đặt: /view/hotro-gereina, abc.web.app, ...) và tính feature riêng trên đó:
từ khoá dụ dỗ tiếng Việt (hotro, cskh, nhanqua...), tên thương hiệu viết sai (gereina ~ garena), độ ngẫu nhiên.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache
from urllib.parse import unquote, urlsplit

FEATURE_VERSION = 2

# Mã hoá ký tự cho char-CNN. Đổi cách mã hoá => tăng CHAR_VERSION và train lại.
CHAR_VERSION = 2   # v2: bỏ "www." đầu và luôn có "/" sau host (chống lệch định dạng)
CHAR_MAXLEN = 200

# ---------------------------------------------------------------------------
# Danh sách tĩnh. Sửa danh sách => tăng FEATURE_VERSION và train lại.
# ---------------------------------------------------------------------------

# Hậu tố nhiều cấp, coi như public suffix để lấy tên miền đăng ký. Gồm cả nền tảng host
# (github.io, web.app...) vì mỗi subdomain trên đó là một chủ khác nhau.
MULTI_SUFFIXES = {
    "com.vn", "net.vn", "org.vn", "edu.vn", "gov.vn", "info.vn", "biz.vn", "name.vn", "pro.vn", "health.vn",
    "ac.vn", "int.vn", "co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "net.au", "org.au", "co.jp", "ne.jp",
    "or.jp", "co.kr", "or.kr", "com.br", "com.cn", "com.tw", "com.hk", "com.sg", "com.my", "co.id", "co.th",
    "co.in", "co.nz", "co.za", "com.mx", "com.ar", "com.tr", "com.ph", "com.pk", "com.ua", "com.ru",
}
# Nền tảng mà mỗi SUBDOMAIN là một tenant (abc.web.app => tenant "abc").
SUBDOMAIN_PLATFORMS = {
    "github.io", "web.app", "firebaseapp.com", "netlify.app", "vercel.app", "pages.dev", "workers.dev",
    "r2.dev", "glitch.me", "herokuapp.com", "000webhostapp.com", "weebly.com", "weeblysite.com",
    "wixsite.com", "blogspot.com", "wordpress.com", "webflow.io", "framer.app", "framer.website",
    "square.site", "godaddysites.com", "mystrikingly.com", "carrd.co", "notion.site", "replit.app",
    "repl.co", "azurewebsites.net", "web.core.windows.net", "s3.amazonaws.com", "appspot.com",
    "myshopify.com", "duckdns.org", "ddns.net", "no-ip.org", "ngrok-free.app", "ngrok.io",
    "trycloudflare.com", "surge.sh", "onrender.com", "fly.dev", "gitbook.io", "translate.goog",
    "ladi.me", "ladipage.me", "page.link", "ipfs.dweb.link", "on-fleek.app", "4everland.app",
    "yolasite.com", "jimdosite.com", "site123.me", "webnode.page", "tilda.ws", "mailchimpsites.com",
}
# Nền tảng mà tenant nằm trong PATH: host => số đoạn path đầu tiên thuộc tenant.
PATH_PLATFORMS = {
    "sites.google.com": 2,          # /view/<tenant> hoặc /<tên-miền-workspace>/<tenant>
    "docs.google.com": 4,           # /forms/d/e/<id>, /document/d/<id>
    "drive.google.com": 2,
    "storage.googleapis.com": 1,    # /<bucket>
    "forms.gle": 1, "forms.office.com": 2, "form.jotform.com": 1, "linktr.ee": 1,
    "t.me": 1, "zalo.me": 1, "bit.ly": 1, "tinyurl.com": 1, "rb.gy": 1, "cutt.ly": 1, "is.gd": 1,
    "shorturl.at": 1, "s.id": 1, "t.ly": 1, "rebrand.ly": 1, "ipfs.io": 2, "dweb.link": 2,
    "github.com": 2, "gitlab.com": 2, "dropbox.com": 2, "onedrive.live.com": 1, "1drv.ms": 2,
    "canva.site": 1, "canva.com": 2, "my.canva.site": 1, "wixsite.com": 1, "heyzine.com": 2,
}
FORM_HOSTS = {"docs.google.com", "forms.gle", "forms.office.com", "form.jotform.com"}
SHORTENERS = {"bit.ly", "tinyurl.com", "rb.gy", "cutt.ly", "is.gd", "shorturl.at", "s.id", "t.ly",
              "rebrand.ly", "goo.gl", "ow.ly", "tiny.cc", "shorte.st", "v.gd", "1drv.ms", "page.link"}
# Link chỉ là mã định danh trên dịch vụ nhắn tin / rút gọn (zalo.me/g/abc123, t.me/xyz, bit.ly/xyz): chuỗi URL
# không chứa thông tin lừa đảo, model chỉ học tỉ lệ nền. Không chấm model, để luật / tra cứu đích xử lý.
NO_SCORE_HOSTS = SHORTENERS | {"t.me", "telegram.me", "telegram.dog", "zalo.me", "chat.zalo.me", "m.me", "wa.me",
                               "discord.gg", "fb.me"}


def model_applicable(url: str) -> bool:
    """False nếu không nên chấm model cho URL này (link mã định danh / rút gọn)."""
    return parse(url)["host"].removeprefix("www.") not in NO_SCORE_HOSTS


RISKY_TLDS = {"xyz", "top", "icu", "cyou", "cfd", "sbs", "click", "link", "shop", "online", "site",
              "store", "live", "buzz", "monster", "rest", "bond", "lol", "quest", "beauty", "hair",
              "tk", "ml", "ga", "cf", "gq", "pw", "cc", "su", "work", "fun", "life", "today", "vip",
              "asia", "win", "bid", "loan", "club", "info", "ws", "me", "io", "app", "dev"}

# Thương hiệu hay bị giả mạo (ưu tiên VN). Dùng để bắt cả bản viết sai (gereina ~ garena).
BRANDS = [
    "garena", "freefire", "lienquan", "zalopay", "zalo", "momo", "vnpay", "viettelpay", "shopeepay",
    "vietcombank", "techcombank", "vietinbank", "agribank", "sacombank", "vpbank", "tpbank", "mbbank",
    "hdbank", "ocb", "shb", "seabank", "bidv", "acb", "vib", "eximbank", "lienvietpostbank", "vcb",
    "shopee", "lazada", "tiki", "tiktok", "sendo", "facebook", "messenger", "instagram", "whatsapp",
    "telegram", "google", "gmail", "youtube", "apple", "icloud", "microsoft", "outlook", "office",
    "onedrive", "sharepoint", "paypal", "netflix", "amazon", "binance", "metamask", "coinbase",
    "trustwallet", "steam", "roblox", "viettel", "vnpt", "mobifone", "vinaphone", "evn", "vneid",
    "dichvucong", "baohiemxahoi", "giaohangnhanh", "ghtk", "viettelpost", "vnpost", "grab", "dhl",
    "fedex", "usps", "visa", "mastercard", "vietjet", "vietnamairlines", "bamboo", "fptshop",
    "thegioididong", "dienmayxanh", "chotot", "batdongsan", "linkedin", "twitter", "discord", "meta",
]
# Thương hiệu trùng với từ thông dụng hoặc quá ngắn: chỉ tính khi đứng thành token riêng, không so mờ.
TOKEN_ONLY_BRANDS = {"office", "apple", "steam", "bamboo", "meta", "visa", "grab", "evn", "zalo", "momo",
                     "tiki", "vcb", "acb", "ocb", "shb", "vib", "bidv", "ghtk", "dhl", "usps", "sendo",
                     "vnpt", "fedex", "vneid", "gmail"}
# Từ khoá dụ dỗ. Viết liền không dấu vì ta so trên chuỗi đã bỏ dấu, bỏ gạch.
LURE_VI = [
    "hotro", "cskh", "chamsockhachhang", "nhanqua", "quatang", "trian", "tangqua", "sukien", "khuyenmai",
    "trungthuong", "nhanthuong", "phanthuong", "xacminh", "xacthuc", "khoataikhoan", "motaikhoan",
    "mokhoa", "baomat", "capnhat", "dangnhap", "taikhoan", "napthe", "thecao", "kimcuong", "quanhuy",
    "vaytien", "giaingan", "hoantien", "nhantien", "ruttien", "vieclam", "tuyendung", "congtacvien",
    "lamthem", "kiemtien", "dinhdanh", "khieunai", "khangcao", "minhoa", "phatnguoi", "nopphat",
    "hoanthue", "baohiem", "nangcap", "kichhoat", "vongquay", "freefire", "mienphi", "lixi", "thuong",
]
LURE_EN = [
    "login", "signin", "logon", "verify", "verification", "secure", "security", "account", "update",
    "confirm", "unlock", "suspend", "suspended", "restore", "recovery", "support", "helpdesk", "help",
    "billing", "payment", "invoice", "wallet", "claim", "reward", "gift", "bonus", "free", "prize",
    "airdrop", "refund", "appeal", "violation", "copyright", "authentication", "auth", "session",
    "password", "webscr", "cmd", "validate", "connect", "sync", "dapp", "seed", "redeem", "event",
    "delivery", "parcel", "tracking", "official", "service", "center", "customer", "admin", "portal",
]
SUSP_EXT = (".php", ".html", ".htm", ".asp", ".aspx", ".exe", ".apk", ".zip", ".js", ".cgi")

_VI_TRANS = str.maketrans(
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ",
    "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd",
)
_SPLIT = re.compile(r"[^a-z0-9]+")
_IPV4 = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
_HEX_RUN = re.compile(r"[0-9a-f]{16,}")
_VOWELS = set("aeiouy")
_BRAND_SETS: dict[str, set[str]] = {}


# ---------------------------------------------------------------------------
# Tiện ích
# ---------------------------------------------------------------------------

def _fold(s: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt, giải %xx."""
    return unquote(s).lower().translate(_VI_TRANS)


def _squash(s: str) -> str:
    """Bỏ mọi ký tự không phải chữ/số: 'ho-tro_gereina' -> 'hotrogereina'."""
    return re.sub(r"[^a-z0-9]", "", s)


def _deleet(s: str) -> str:
    return s.translate(str.maketrans("013457@$", "oleastas"))


def _entropy(s: str) -> float:
    if not s:
        return 0.0
    n = len(s)
    counts: dict[str, int] = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    return -sum(c / n * math.log2(c / n) for c in counts.values())


def _levenshtein(a: str, b: str, cap: int) -> int:
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        best = i
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            best = min(best, cur[j])
        if best > cap:
            return cap + 1
        prev = cur
    return prev[-1]


def brand_match(text: str) -> tuple[float, int, str]:
    """So khớp mờ thương hiệu bên trong chuỗi (đã fold).

    Trả về (khoảng cách chuẩn hoá nhỏ nhất 0..1, có khớp chính xác không, tên thương hiệu).
    0 = trùng khít, 1 = không giống. Thương hiệu <= 4 ký tự chỉ khớp chính xác (tránh báo nhầm).
    So từng token (tách theo ký tự không phải chữ/số) và cả chuỗi squash để bắt 'hotrogarena'.
    """
    best, which = 1.0, ""
    if not text:
        return best, 0, which
    squashed = _squash(text)
    all_tokens = {t for t in _SPLIT.split(text) if t}
    for brand in BRANDS:
        if brand in TOKEN_ONLY_BRANDS:
            if brand in all_tokens:
                return 0.0, 1, brand
        elif brand in squashed or brand in _deleet(squashed):
            return 0.0, 1, brand
    tokens = {t for t in all_tokens if 4 <= len(t) <= 40}
    tokens |= {_deleet(t) for t in tokens}
    for t in tokens:
        d, brand = _token_fuzzy(t)
        if d < best:
            best, which = d, brand
    return best, 0, which


def _substring_distance(brand: str, t: str, cap: int) -> int:
    """Khoảng cách sửa nhỏ nhất giữa `brand` và MỌI chuỗi con của `t` (thuật toán Sellers), dừng sớm khi > cap."""
    prev = [0] * (len(t) + 1)
    for i, cb in enumerate(brand, 1):
        cur = [i] + [0] * len(t)
        row_min = i
        for j, ct in enumerate(t, 1):
            v = prev[j - 1] + (cb != ct)
            if prev[j] + 1 < v:
                v = prev[j] + 1
            if cur[j - 1] + 1 < v:
                v = cur[j - 1] + 1
            cur[j] = v
            if v < row_min:
                row_min = v
        if row_min > cap:
            return cap + 1
        prev = cur
    return min(prev)


@lru_cache(maxsize=1_000_000)
def _token_fuzzy(t: str) -> tuple[float, str]:
    """Khoảng cách mờ nhỏ nhất giữa một token và các thương hiệu. Có cache vì token lặp lại nhiều."""
    best, which = 1.0, ""
    tset = set(t)
    for brand in BRANDS:
        L = len(brand)
        if L <= 5 or brand in TOKEN_ONLY_BRANDS or len(t) < L - 1:
            continue
        cap = 2 if L <= 9 else 3
        if len(_BRAND_SETS[brand] - tset) > cap:
            continue  # chặn dưới nhanh: mỗi ký tự thiếu cần ít nhất 1 phép sửa
        d = _substring_distance(brand, t, cap)
        if d <= cap and d / L < best:
            best, which = d / L, brand
    return best, which


def _count_kw(text: str, words: list[str]) -> int:
    return sum(1 for w in words if w in text)


def _consonant_run(s: str) -> int:
    run = best = 0
    for ch in s:
        if ch.isalpha() and ch not in _VOWELS:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return best


def registered_domain(host: str) -> str:
    """Tên miền đăng ký (eTLD+1) đơn giản. Với nền tảng host, tenant được coi là một 'tên miền' riêng."""
    labels = host.split(".")
    if len(labels) <= 2 or _IPV4.match(host):
        return host
    last2, last3 = ".".join(labels[-2:]), ".".join(labels[-3:])
    if last3 in SUBDOMAIN_PLATFORMS or last2 in MULTI_SUFFIXES or last2 in SUBDOMAIN_PLATFORMS:
        if last3 in SUBDOMAIN_PLATFORMS:
            return ".".join(labels[-4:]) if len(labels) >= 4 else host
        return last3
    return last2


def _platform_of(host: str) -> tuple[str, str]:
    """('subdomain'|'path'|'', tên nền tảng)."""
    for plat in SUBDOMAIN_PLATFORMS:
        if host.endswith("." + plat):
            return "subdomain", plat
    if host in PATH_PLATFORMS:
        return "path", host
    if host.startswith("www.") and host[4:] in PATH_PLATFORMS:
        return "path", host[4:]
    return "", ""


def parse(url: str) -> dict:
    """Tách URL thành các phần đã chuẩn hoá. Không bao giờ mở URL."""
    raw = str(url).strip()
    if "://" not in raw[:12]:
        raw = "http://" + raw
    try:
        sp = urlsplit(raw)
        host = (sp.hostname or "").rstrip(".")
        port = sp.port
    except ValueError:
        sp = urlsplit("http://invalid/")
        host, port = "", None
    host_folded = host.lower()
    path = sp.path or "/"
    kind, plat = _platform_of(host_folded)
    segs = [s for s in path.split("/") if s]
    if kind == "subdomain":
        tenant = host_folded[: -len(plat) - 1]
        tenant_key = f"{tenant.split('.')[-1]}.{plat}"
    elif kind == "path":
        n = PATH_PLATFORMS[plat]
        tenant_segs = segs[:n]
        # sites.google.com/view/X -> tenant X ; sites.google.com/<domain>/X -> tenant "<domain> X"
        if plat == "sites.google.com" and tenant_segs[:1] == ["view"]:
            tenant_segs = tenant_segs[1:]
        if plat == "docs.google.com" and tenant_segs[:1] in (["forms"], ["document"], ["presentation"]):
            tenant_segs = segs[1:4]  # bỏ "forms"; id form là tenant
        tenant = " ".join(tenant_segs)
        tenant_key = f"{plat}/{'/'.join(segs[:n])}"
    else:
        tenant, tenant_key = "", ""
    reg = registered_domain(host_folded) if host_folded else ""
    return {
        "raw": raw, "scheme": sp.scheme.lower(), "host": host_folded, "port": port, "path": path,
        "query": sp.query, "fragment": sp.fragment, "reg": reg, "platform_kind": kind,
        "platform": plat, "tenant": tenant, "tenant_key": tenant_key,
    }


def group_key(url: str) -> str:
    """Khoá nhóm để chia train/test: tên miền đăng ký, hoặc tenant nếu host trên nền tảng.

    Không gộp mọi URL sites.google.com vào một nhóm (sẽ làm test toàn sites.google.com hoặc không có).
    """
    p = parse(url)
    return p["tenant_key"] or p["reg"] or p["host"]


# ---------------------------------------------------------------------------
# Feature
# ---------------------------------------------------------------------------

FEATURE_NAMES: list[str] = [
    # URL tổng quát
    "url_len", "host_len", "path_len", "query_len", "frag_len", "n_path_segs", "n_query_params",
    "host_dots", "host_hyphens", "host_digits", "sub_levels", "is_ip", "has_port",
    "has_at", "has_double_slash_path", "is_punycode", "non_ascii", "pct_encoded", "url_digit_ratio",
    "url_special", "host_entropy", "path_entropy", "longest_token", "hex_run", "susp_ext",
    "tld_risky", "tld_vn", "tld_len", "is_shortener", "www",
    # Từ khoá + thương hiệu trên toàn URL (trừ tên miền đăng ký)
    "lure_vi", "lure_en", "brand_dist", "brand_exact", "brand_in_sub_or_path", "brand_in_reg",
    "reg_label_len", "reg_hyphens", "reg_digits", "reg_entropy", "reg_brand_dist", "reg_lure", "reg_brand_plus_extra",
    # Nền tảng uy tín: feature trên tenant
    "on_platform", "on_path_platform", "on_form", "tenant_len", "tenant_tokens", "tenant_hyphens",
    "tenant_digits", "tenant_entropy", "tenant_consonant_run", "tenant_vowel_ratio",
    "tenant_lure_vi", "tenant_lure_en", "tenant_brand_dist", "tenant_brand_exact",
    "tenant_custom_domain", "tenant_lure_and_brand",
]


def extract(url: str) -> list[float]:
    p = parse(url)
    host, reg, path, query = p["host"], p["reg"], p["path"], p["query"]
    # Bỏ scheme trước khi đo độ dài: nhiều nguồn không ghi http/https, để lại sẽ thành "dấu vân tay" của nguồn.
    raw = p["raw"].split("://", 1)[1]
    folded_url = _fold(raw)
    labels = host.split(".") if host else []
    tld = labels[-1] if labels else ""
    reg_label = reg.split(".")[0] if reg else ""
    sub = host[: -len(reg) - 1] if host.endswith("." + reg) else ""
    is_ip = 1.0 if _IPV4.match(host) or host.startswith("[") else 0.0

    # Phần do chủ URL tự đặt, KHÔNG gồm tên miền đăng ký (để 'google' trong sites.google.com không tính).
    outside_f = _fold(sub + " " + path + " " + query)
    outside = _squash(outside_f)
    outside_brand = brand_match(outside_f)
    reg_sq = _squash(reg_label)
    reg_brand = brand_match(reg_label) if not p["platform_kind"] else (1.0, 0, "")

    tokens = [t for t in _SPLIT.split(folded_url) if t]
    ten = _fold(p["tenant"])
    ten_sq = _squash(ten)
    ten_letters = [c for c in ten_sq if c.isalpha()]
    ten_brand = brand_match(ten) if ten_sq else (1.0, 0, "")
    ten_lure_vi = _count_kw(ten_sq, LURE_VI)
    ten_lure_en = _count_kw(ten_sq, LURE_EN)
    n = max(len(raw), 1)

    f = [
        len(raw), len(host), len(path), len(query), len(p["fragment"]),
        len([s for s in path.split("/") if s]), len([q for q in query.split("&") if q]),
        host.count("."), host.count("-"), sum(c.isdigit() for c in host), max(len(labels) - 2, 0),
        is_ip, 1.0 if p["port"] else 0.0,
        1.0 if "@" in raw.split("?")[0] else 0.0, 1.0 if "//" in path else 0.0,
        1.0 if "xn--" in host else 0.0, 1.0 if any(ord(c) > 127 for c in raw) else 0.0,
        raw.count("%"), sum(c.isdigit() for c in raw) / n,
        sum(raw.count(c) for c in "~_=&!*$;,+"), _entropy(host), _entropy(path),
        max((len(t) for t in tokens), default=0), 1.0 if _HEX_RUN.search(folded_url) else 0.0,
        1.0 if path.lower().endswith(SUSP_EXT) else 0.0,
        1.0 if tld in RISKY_TLDS else 0.0, 1.0 if tld == "vn" else 0.0, len(tld),
        1.0 if host in SHORTENERS else 0.0, 1.0 if host.startswith("www.") else 0.0,
        _count_kw(outside, LURE_VI), _count_kw(outside, LURE_EN),
        outside_brand[0], float(outside_brand[1]),
        1.0 if outside_brand[1] and outside_brand[2] not in reg_sq else 0.0,
        float(reg_brand[1]),
        len(reg_label), reg_label.count("-"), sum(c.isdigit() for c in reg_label), _entropy(reg_label),
        reg_brand[0], _count_kw(reg_sq, LURE_VI) + _count_kw(reg_sq, LURE_EN),
        1.0 if reg_brand[1] and reg_brand[2] != reg_sq else 0.0,
        1.0 if p["platform_kind"] else 0.0, 1.0 if p["platform_kind"] == "path" else 0.0,
        1.0 if p["platform"] in FORM_HOSTS else 0.0,
        len(ten_sq), len([t for t in _SPLIT.split(ten) if t]), ten.count("-"),
        sum(c.isdigit() for c in ten_sq), _entropy(ten_sq), _consonant_run(ten_sq),
        (sum(c in _VOWELS for c in ten_letters) / len(ten_letters)) if ten_letters else 0.0,
        ten_lure_vi, ten_lure_en, ten_brand[0], float(ten_brand[1]),
        1.0 if p["platform"] == "sites.google.com" and "." in p["tenant"].split(" ")[0] else 0.0,
        1.0 if (ten_lure_vi + ten_lure_en) and ten_brand[0] <= 0.34 else 0.0,
    ]
    assert len(f) == len(FEATURE_NAMES)
    return [float(x) for x in f]


def explain_platform(url: str) -> dict:
    """Dùng cho debug / hiển thị lý do: tenant là gì, khớp thương hiệu nào, từ khoá nào."""
    p = parse(url)
    ten = _fold(p["tenant"])
    ten_sq = _squash(ten)
    d, exact, brand = brand_match(ten)
    return {
        "platform": p["platform"], "tenant": p["tenant"], "group_key": group_key(url),
        "brand": brand, "brand_dist": round(d, 3), "brand_exact": bool(exact),
        "lure_vi": [w for w in LURE_VI if w in ten_sq], "lure_en": [w for w in LURE_EN if w in ten_sq],
    }


def platform_rule(url: str) -> tuple[int, str] | None:
    """Luật cứng cho trường hợp host trên nền tảng uy tín. Gợi ý gắn vào Tầng 2 của Chotto.

    Trả về (điểm cộng, lý do) hoặc None. Bắt được ví dụ sites.google.com/view/hotro-gereina/.
    """
    e = explain_platform(url)
    if not e["platform"] or not e["tenant"]:
        return None
    lure = e["lure_vi"] + e["lure_en"]
    if e["brand"] and e["brand_dist"] <= 0.34 and lure:
        kind = "trùng tên" if e["brand_exact"] else "viết gần giống"
        return 60, (f"Trang tự dựng trên {e['platform']} {kind} '{e['brand']}' kèm từ khoá "
                    f"'{lure[0]}': dấu hiệu giả mạo thương hiệu")
    if e["brand"] and 0 < e["brand_dist"] <= 0.34:
        return 35, f"Trang tự dựng trên {e['platform']} có tên gần giống '{e['brand']}'"
    if e["platform"] in FORM_HOSTS and lure:
        return 25, f"Biểu mẫu trên {e['platform']} kèm từ khoá '{lure[0]}'"
    return None


_BRAND_SETS.update({b: set(b) for b in BRANDS})


def char_encode(url: str, maxlen: int = CHAR_MAXLEN) -> list[int]:
    """Mã hoá URL thành dãy số nguyên cho char-CNN.

    Bỏ scheme (nhiều nguồn không ghi http/https), bỏ "www." đầu, luôn có "/" sau host, chữ thường. ASCII in được 32..126 -> 2..96,
    ký tự khác -> 1, đệm 0. URL dài hơn maxlen: giữ 3/4 đầu và 1/4 cuối (đuôi file, tham số cuối hay có ích).
    """
    s = str(url).strip()
    if "://" in s[:12]:
        s = s.split("://", 1)[1]
    s = s.lower()
    if s.startswith("www."):
        s = s[4:]
    cut = min([i for i in (s.find("/"), s.find("?"), s.find("#")) if i >= 0], default=len(s))
    if cut == len(s) or s[cut] != "/":
        s = s[:cut] + "/" + s[cut:]          # "abc.vn" / "abc.vn?x" -> "abc.vn/" / "abc.vn/?x"
    if len(s) > maxlen:
        head = maxlen * 3 // 4
        s = s[:head] + s[-(maxlen - head):]
    ids = [(o - 30) if 32 <= (o := ord(c)) <= 126 else 1 for c in s]
    return ids + [0] * (maxlen - len(ids))
