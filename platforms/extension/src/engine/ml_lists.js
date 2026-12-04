// @ts-check
/**
 * Danh sách cố định sinh từ ``chotto/ml/url_features.py`` (đừng sửa tay: lệch một mục là model nhận
 * feature khác lúc train).
 * @module engine/ml_lists
 */

export const FEATURE_VERSION = 2;
export const CHAR_VERSION = 2;
export const FEATURE_COUNT = 59;

export const MULTI_SUFFIXES = new Set([
  "ac.uk", "ac.vn", "biz.vn", "co.id", "co.in", "co.jp", "co.kr", "co.nz", "co.th", "co.uk", "co.za", "com.ar",
  "com.au", "com.br", "com.cn", "com.hk", "com.mx", "com.my", "com.ph", "com.pk", "com.ru", "com.sg", "com.tr",
  "com.tw", "com.ua", "com.vn", "edu.vn", "gov.uk", "gov.vn", "health.vn", "info.vn", "int.vn", "name.vn",
  "ne.jp", "net.au", "net.vn", "or.jp", "or.kr", "org.au", "org.uk", "org.vn", "pro.vn",
]);

export const SUBDOMAIN_PLATFORMS = new Set([
  "000webhostapp.com", "4everland.app", "appspot.com", "azurewebsites.net", "blogspot.com", "carrd.co",
  "ddns.net", "duckdns.org", "firebaseapp.com", "fly.dev", "framer.app", "framer.website", "gitbook.io",
  "github.io", "glitch.me", "godaddysites.com", "herokuapp.com", "ipfs.dweb.link", "jimdosite.com", "ladi.me",
  "ladipage.me", "mailchimpsites.com", "myshopify.com", "mystrikingly.com", "netlify.app", "ngrok-free.app",
  "ngrok.io", "no-ip.org", "notion.site", "on-fleek.app", "onrender.com", "page.link", "pages.dev", "r2.dev",
  "repl.co", "replit.app", "s3.amazonaws.com", "site123.me", "square.site", "surge.sh", "tilda.ws",
  "translate.goog", "trycloudflare.com", "vercel.app", "web.app", "web.core.windows.net", "webflow.io",
  "webnode.page", "weebly.com", "weeblysite.com", "wixsite.com", "wordpress.com", "workers.dev", "yolasite.com",
]);

export const FORM_HOSTS = new Set([
  "docs.google.com", "form.jotform.com", "forms.gle", "forms.office.com",
]);

export const SHORTENERS = new Set([
  "1drv.ms", "bit.ly", "cutt.ly", "goo.gl", "is.gd", "ow.ly", "page.link", "rb.gy", "rebrand.ly", "s.id",
  "shorte.st", "shorturl.at", "t.ly", "tiny.cc", "tinyurl.com", "v.gd",
]);

export const RISKY_TLDS = new Set([
  "app", "asia", "beauty", "bid", "bond", "buzz", "cc", "cf", "cfd", "click", "club", "cyou", "dev", "fun",
  "ga", "gq", "hair", "icu", "info", "io", "life", "link", "live", "loan", "lol", "me", "ml", "monster",
  "online", "pw", "quest", "rest", "sbs", "shop", "site", "store", "su", "tk", "today", "top", "vip", "win",
  "work", "ws", "xyz",
]);

export const TOKEN_ONLY_BRANDS = new Set([
  "acb", "apple", "bamboo", "bidv", "dhl", "evn", "fedex", "ghtk", "gmail", "grab", "meta", "momo", "ocb",
  "office", "sendo", "shb", "steam", "tiki", "usps", "vcb", "vib", "visa", "vneid", "vnpt", "zalo",
]);

export const NO_SCORE_HOSTS = new Set([
  "1drv.ms", "bit.ly", "chat.zalo.me", "cutt.ly", "discord.gg", "fb.me", "goo.gl", "is.gd", "m.me", "ow.ly",
  "page.link", "rb.gy", "rebrand.ly", "s.id", "shorte.st", "shorturl.at", "t.ly", "t.me", "telegram.dog",
  "telegram.me", "tiny.cc", "tinyurl.com", "v.gd", "wa.me", "zalo.me",
]);

/** @type {ReadonlyMap<string, number>} */
export const PATH_PLATFORMS = new Map([
  ["sites.google.com", 2], ["docs.google.com", 4], ["drive.google.com", 2], ["storage.googleapis.com", 1],
  ["forms.gle", 1], ["forms.office.com", 2], ["form.jotform.com", 1], ["linktr.ee", 1], ["t.me", 1],
  ["zalo.me", 1], ["bit.ly", 1], ["tinyurl.com", 1], ["rb.gy", 1], ["cutt.ly", 1], ["is.gd", 1],
  ["shorturl.at", 1], ["s.id", 1], ["t.ly", 1], ["rebrand.ly", 1], ["ipfs.io", 2], ["dweb.link", 2],
  ["github.com", 2], ["gitlab.com", 2], ["dropbox.com", 2], ["onedrive.live.com", 1], ["1drv.ms", 2],
  ["canva.site", 1], ["canva.com", 2], ["my.canva.site", 1], ["wixsite.com", 1], ["heyzine.com", 2],
]);

export const BRANDS = Object.freeze([
  "garena", "freefire", "lienquan", "zalopay", "zalo", "momo", "vnpay", "viettelpay", "shopeepay",
  "vietcombank", "techcombank", "vietinbank", "agribank", "sacombank", "vpbank", "tpbank", "mbbank", "hdbank",
  "ocb", "shb", "seabank", "bidv", "acb", "vib", "eximbank", "lienvietpostbank", "vcb", "shopee", "lazada",
  "tiki", "tiktok", "sendo", "facebook", "messenger", "instagram", "whatsapp", "telegram", "google", "gmail",
  "youtube", "apple", "icloud", "microsoft", "outlook", "office", "onedrive", "sharepoint", "paypal", "netflix",
  "amazon", "binance", "metamask", "coinbase", "trustwallet", "steam", "roblox", "viettel", "vnpt", "mobifone",
  "vinaphone", "evn", "vneid", "dichvucong", "baohiemxahoi", "giaohangnhanh", "ghtk", "viettelpost", "vnpost",
  "grab", "dhl", "fedex", "usps", "visa", "mastercard", "vietjet", "vietnamairlines", "bamboo", "fptshop",
  "thegioididong", "dienmayxanh", "chotot", "batdongsan", "linkedin", "twitter", "discord", "meta",
]);

export const LURE_VI = Object.freeze([
  "hotro", "cskh", "chamsockhachhang", "nhanqua", "quatang", "trian", "tangqua", "sukien", "khuyenmai",
  "trungthuong", "nhanthuong", "phanthuong", "xacminh", "xacthuc", "khoataikhoan", "motaikhoan", "mokhoa",
  "baomat", "capnhat", "dangnhap", "taikhoan", "napthe", "thecao", "kimcuong", "quanhuy", "vaytien", "giaingan",
  "hoantien", "nhantien", "ruttien", "vieclam", "tuyendung", "congtacvien", "lamthem", "kiemtien", "dinhdanh",
  "khieunai", "khangcao", "minhoa", "phatnguoi", "nopphat", "hoanthue", "baohiem", "nangcap", "kichhoat",
  "vongquay", "freefire", "mienphi", "lixi", "thuong",
]);

export const LURE_EN = Object.freeze([
  "login", "signin", "logon", "verify", "verification", "secure", "security", "account", "update", "confirm",
  "unlock", "suspend", "suspended", "restore", "recovery", "support", "helpdesk", "help", "billing", "payment",
  "invoice", "wallet", "claim", "reward", "gift", "bonus", "free", "prize", "airdrop", "refund", "appeal",
  "violation", "copyright", "authentication", "auth", "session", "password", "webscr", "cmd", "validate",
  "connect", "sync", "dapp", "seed", "redeem", "event", "delivery", "parcel", "tracking", "official", "service",
  "center", "customer", "admin", "portal",
]);

export const SUSP_EXT = Object.freeze([
  ".php", ".html", ".htm", ".asp", ".aspx", ".exe", ".apk", ".zip", ".js", ".cgi",
]);

export const VI_FROM = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ";
export const VI_TO = "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd";
