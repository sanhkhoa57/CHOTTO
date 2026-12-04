package vn.chotto.app

// Sinh từ chotto/ml/url_features.py (đừng sửa tay: lệch một mục là model nhận feature khác lúc train).
internal object MlLists {
    const val FEATURE_VERSION = 2
    const val CHAR_VERSION = 2
    const val FEATURE_COUNT = 59
    val MULTI_SUFFIXES = setOf(
        "ac.uk", "ac.vn", "biz.vn", "co.id", "co.in", "co.jp", "co.kr", "co.nz", "co.th", "co.uk", "co.za", "com.ar",
        "com.au", "com.br", "com.cn", "com.hk", "com.mx", "com.my", "com.ph", "com.pk", "com.ru", "com.sg", "com.tr",
        "com.tw", "com.ua", "com.vn", "edu.vn", "gov.uk", "gov.vn", "health.vn", "info.vn", "int.vn", "name.vn",
        "ne.jp", "net.au", "net.vn", "or.jp", "or.kr", "org.au", "org.uk", "org.vn", "pro.vn",
    )
    val SUBDOMAIN_PLATFORMS = setOf(
        "000webhostapp.com", "4everland.app", "appspot.com", "azurewebsites.net", "blogspot.com", "carrd.co",
        "ddns.net", "duckdns.org", "firebaseapp.com", "fly.dev", "framer.app", "framer.website", "gitbook.io",
        "github.io", "glitch.me", "godaddysites.com", "herokuapp.com", "ipfs.dweb.link", "jimdosite.com", "ladi.me",
        "ladipage.me", "mailchimpsites.com", "myshopify.com", "mystrikingly.com", "netlify.app", "ngrok-free.app",
        "ngrok.io", "no-ip.org", "notion.site", "on-fleek.app", "onrender.com", "page.link", "pages.dev", "r2.dev",
        "repl.co", "replit.app", "s3.amazonaws.com", "site123.me", "square.site", "surge.sh", "tilda.ws",
        "translate.goog", "trycloudflare.com", "vercel.app", "web.app", "web.core.windows.net", "webflow.io",
        "webnode.page", "weebly.com", "weeblysite.com", "wixsite.com", "wordpress.com", "workers.dev", "yolasite.com",
    )
    val FORM_HOSTS = setOf(
        "docs.google.com", "form.jotform.com", "forms.gle", "forms.office.com",
    )
    val SHORTENERS = setOf(
        "1drv.ms", "bit.ly", "cutt.ly", "goo.gl", "is.gd", "ow.ly", "page.link", "rb.gy", "rebrand.ly", "s.id",
        "shorte.st", "shorturl.at", "t.ly", "tiny.cc", "tinyurl.com", "v.gd",
    )
    val RISKY_TLDS = setOf(
        "app", "asia", "beauty", "bid", "bond", "buzz", "cc", "cf", "cfd", "click", "club", "cyou", "dev", "fun",
        "ga", "gq", "hair", "icu", "info", "io", "life", "link", "live", "loan", "lol", "me", "ml", "monster",
        "online", "pw", "quest", "rest", "sbs", "shop", "site", "store", "su", "tk", "today", "top", "vip", "win",
        "work", "ws", "xyz",
    )
    val TOKEN_ONLY_BRANDS = setOf(
        "acb", "apple", "bamboo", "bidv", "dhl", "evn", "fedex", "ghtk", "gmail", "grab", "meta", "momo", "ocb",
        "office", "sendo", "shb", "steam", "tiki", "usps", "vcb", "vib", "visa", "vneid", "vnpt", "zalo",
    )
    val NO_SCORE_HOSTS = setOf(
        "1drv.ms", "bit.ly", "chat.zalo.me", "cutt.ly", "discord.gg", "fb.me", "goo.gl", "is.gd", "m.me", "ow.ly",
        "page.link", "rb.gy", "rebrand.ly", "s.id", "shorte.st", "shorturl.at", "t.ly", "t.me", "telegram.dog",
        "telegram.me", "tiny.cc", "tinyurl.com", "v.gd", "wa.me", "zalo.me",
    )
    val PATH_PLATFORMS = mapOf(
        "sites.google.com" to 2, "docs.google.com" to 4, "drive.google.com" to 2, "storage.googleapis.com" to 1,
        "forms.gle" to 1, "forms.office.com" to 2, "form.jotform.com" to 1, "linktr.ee" to 1, "t.me" to 1,
        "zalo.me" to 1, "bit.ly" to 1, "tinyurl.com" to 1, "rb.gy" to 1, "cutt.ly" to 1, "is.gd" to 1,
        "shorturl.at" to 1, "s.id" to 1, "t.ly" to 1, "rebrand.ly" to 1, "ipfs.io" to 2, "dweb.link" to 2,
        "github.com" to 2, "gitlab.com" to 2, "dropbox.com" to 2, "onedrive.live.com" to 1, "1drv.ms" to 2,
        "canva.site" to 1, "canva.com" to 2, "my.canva.site" to 1, "wixsite.com" to 1, "heyzine.com" to 2,
    )
    val BRANDS = listOf(
        "garena", "freefire", "lienquan", "zalopay", "zalo", "momo", "vnpay", "viettelpay", "shopeepay",
        "vietcombank", "techcombank", "vietinbank", "agribank", "sacombank", "vpbank", "tpbank", "mbbank", "hdbank",
        "ocb", "shb", "seabank", "bidv", "acb", "vib", "eximbank", "lienvietpostbank", "vcb", "shopee", "lazada",
        "tiki", "tiktok", "sendo", "facebook", "messenger", "instagram", "whatsapp", "telegram", "google", "gmail",
        "youtube", "apple", "icloud", "microsoft", "outlook", "office", "onedrive", "sharepoint", "paypal", "netflix",
        "amazon", "binance", "metamask", "coinbase", "trustwallet", "steam", "roblox", "viettel", "vnpt", "mobifone",
        "vinaphone", "evn", "vneid", "dichvucong", "baohiemxahoi", "giaohangnhanh", "ghtk", "viettelpost", "vnpost",
        "grab", "dhl", "fedex", "usps", "visa", "mastercard", "vietjet", "vietnamairlines", "bamboo", "fptshop",
        "thegioididong", "dienmayxanh", "chotot", "batdongsan", "linkedin", "twitter", "discord", "meta",
    )
    val LURE_VI = listOf(
        "hotro", "cskh", "chamsockhachhang", "nhanqua", "quatang", "trian", "tangqua", "sukien", "khuyenmai",
        "trungthuong", "nhanthuong", "phanthuong", "xacminh", "xacthuc", "khoataikhoan", "motaikhoan", "mokhoa",
        "baomat", "capnhat", "dangnhap", "taikhoan", "napthe", "thecao", "kimcuong", "quanhuy", "vaytien", "giaingan",
        "hoantien", "nhantien", "ruttien", "vieclam", "tuyendung", "congtacvien", "lamthem", "kiemtien", "dinhdanh",
        "khieunai", "khangcao", "minhoa", "phatnguoi", "nopphat", "hoanthue", "baohiem", "nangcap", "kichhoat",
        "vongquay", "freefire", "mienphi", "lixi", "thuong",
    )
    val LURE_EN = listOf(
        "login", "signin", "logon", "verify", "verification", "secure", "security", "account", "update", "confirm",
        "unlock", "suspend", "suspended", "restore", "recovery", "support", "helpdesk", "help", "billing", "payment",
        "invoice", "wallet", "claim", "reward", "gift", "bonus", "free", "prize", "airdrop", "refund", "appeal",
        "violation", "copyright", "authentication", "auth", "session", "password", "webscr", "cmd", "validate",
        "connect", "sync", "dapp", "seed", "redeem", "event", "delivery", "parcel", "tracking", "official", "service",
        "center", "customer", "admin", "portal",
    )
    val SUSP_EXT = listOf(
        ".php", ".html", ".htm", ".asp", ".aspx", ".exe", ".apk", ".zip", ".js", ".cgi",
    )
    const val VI_FROM = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    const val VI_TO = "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd"
}
