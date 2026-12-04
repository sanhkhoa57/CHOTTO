// @ts-check
/**
 * Trang cài đặt của tiện ích, giao diện y như cửa sổ ứng dụng Desktop (bảng điều khiển: thanh bên, đầu trang, ảnh bìa
 * trượt, thẻ ảnh): Tổng quan, Kiểm tra link, Nhật ký, Cài đặt.
 * Dữ liệu lấy từ service worker qua ``chrome.runtime.sendMessage`` (status, log, test, settings, update-now...).
 * Mọi chữ lấy từ dữ liệu đều đi qua ``textContent`` hoặc ``esc``; không bao giờ gán thẳng vào innerHTML.
 */

export {};

const OK_ICON = '<span class="ok" aria-hidden="true"><svg viewBox="0 0 16 16"><path d="m3.5 8.4 2.8 2.8 6.2-6.4"/></svg></span>';
const ICO = {
  ok: '<svg viewBox="0 0 24 24"><path d="M12 3l8 3v6c0 4.5-3.3 8-8 9-4.7-1-8-4.5-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/></svg>',
  warn: '<svg viewBox="0 0 24 24"><path d="M12 3.5 22 20.5H2z"/><path d="M12 10v4.5M12 17.4h.01"/></svg>',
  high: '<svg viewBox="0 0 24 24"><path d="M8.2 3h7.6L21 8.2v7.6L15.8 21H8.2L3 15.8V8.2z"/><path d="M12 7.5v5.5M12 16.5h.01"/></svg>',
};

/**
 * @param {string} selector
 * @returns {HTMLElement}
 */
function $(selector) {
  const node = /** @type {HTMLElement | null} */ (document.querySelector(selector));
  if (!node) throw new Error(`Thiếu phần tử ${selector}`);
  return node;
}

/**
 * @param {string} selector
 * @returns {HTMLElement[]}
 */
function $$(selector) {
  return /** @type {HTMLElement[]} */ ([...document.querySelectorAll(selector)]);
}

/**
 * @param {unknown} value
 * @returns {string}
 */
function esc(value) {
  return String(value).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c] ?? c);
}

// ---------- ngôn ngữ: chữ tĩnh trong options.html viết bằng tiếng Việt, bản tiếng Anh tra theo nguyên văn ----------
/** @type {Readonly<Record<string, string>>} */
const EN = Object.freeze({
  "CHOTTO – Cài đặt": "CHOTTO – Settings",
  "Mục chính": "Main sections",
  "Tổng quan": "Overview",
  "Kiểm tra link": "Check a link",
  "Nhật ký": "Log",
  "Ẩn thẻ này": "Hide this card",
  "Bắt đầu": "Get started",
  "Mở Zalo Web và bấm link như thường. Chotto kiểm tra trước khi trang mở ra.": "Open Zalo Web and click links as usual. Chotto checks each one before the page opens.",
  "Mở Zalo Web": "Open Zalo Web",
  "Cài đặt": "Settings",
  "Zalo Web đang được bảo vệ": "Zalo Web is protected",
  "Chế độ tối": "Dark mode",
  "Ngôn ngữ": "Language",
  "Tự động": "Auto",
  "Phiên bản": "Version",
  "Được phát triển bởi": "Developed by",
  "Cập nhật danh sách": "Update list",
  "Chotto kiểm tra trước": "Chotto checks first",
  "Mọi link bấm trong Zalo Web đều được kiểm tra trước khi mở.": "Every link you click in Zalo Web is checked before it opens.",
  "Có cả bản cho máy tính": "Also on your computer",
  "Bản Windows và macOS kiểm tra cả link trong app Zalo, kèm nhân vật nhỏ trên taskbar.": "The Windows and macOS versions also check links in the Zalo app, with a little mascot on your taskbar.",
  "Tải về": "Download",
  "Nhật ký nằm trên máy bạn": "Your log stays on your device",
  "Chỉ lưu tên miền, không lưu đường dẫn hay nội dung tin nhắn.": "Only domain names are saved, never full links or message content.",
  "Xem nhật ký": "View log",
  "Chọn ảnh bìa": "Choose slide",
  "Tìm hiểu Chotto": "Learn about Chotto",
  "Mở chotto.id.vn": "Open chotto.id.vn",
  "Dán link bất kỳ để xem nó thật sự dẫn tới đâu trước khi bấm.": "Paste any link to see where it really goes before you click.",
  "Trang Chotto": "Chotto website",
  "Tải bản Windows, macOS, Android và xem hướng dẫn. Bấm nút hoa để bật giao diện Sakura.": "Get the Windows, macOS and Android versions and read the guides. Tap the flower button for the Sakura theme.",
  "Cây cộng đồng": "Community tree",
  "Mỗi chiếc lá là một tên miền lừa đảo có thật. Kéo để xoay cây, chạm vào lá để xem.": "Each leaf is a real scam domain. Drag to turn the tree, tap a leaf to see it.",
  "Dán link ai đó gửi bạn. Chotto kiểm tra mà không mở trang.": "Paste a link someone sent you. Chotto checks it without opening the page.",
  "Link cần kiểm tra": "Link to check",
  "Dán link vào đây": "Paste a link here",
  "Kiểm tra": "Check",
  "Chỉ lưu tên miền trên máy bạn, không lưu đường dẫn hay nội dung.": "Only domain names are kept on your device, never full links or content.",
  "Xóa nhật ký": "Clear log",
  "Thay đổi được lưu ngay.": "Changes are saved right away.",
  "Quyền riêng tư": "Privacy",
  "Tra tuổi tên miền": "Look up domain age",
  "Tắt đi thì Chotto chạy hoàn toàn ngoại tuyến.": "Turn this off to keep Chotto fully offline.",
  "Ghi nhật ký": "Keep a log",
  "Chỉ lưu tên miền để bạn xem lại.": "Saves only domain names so you can look back.",
  "Giữ nhật ký": "Keep the log for",
  "số ngày": "days",
  "Số ngày giữ nhật ký": "Days to keep the log",
  "Chính sách quyền riêng tư": "Privacy policy",
  "Những gì nằm trên máy và những gì gửi lên mạng": "What stays on your device and what goes online",
  "Đọc": "Read",
  "Link đáng ngờ": "Suspicious links",
  "Hiện lời khuyên": "Show advice",
  "Gợi ý việc nên làm, tạo ngay trên máy bạn.": "Tips on what to do, written on your device.",
  "Tầng 2.5: AI trên máy": "Tier 2.5: on-device AI",
  "Model nhỏ chấm địa chỉ link ngay trong trình duyệt, không gửi đi đâu.": "A small model rates the link address inside your browser; nothing is sent anywhere.",
  "Thời gian chờ mở": "Wait before opening",
  "Để bạn kịp nghĩ lại. Link nguy hiểm chờ thêm 3 đến 5 giây.": "Gives you time to think. Dangerous links wait 3 to 5 seconds longer.",
  "Thời gian chờ": "Wait time",
  "3 giây": "3 s", "5 giây": "5 s", "8 giây": "8 s", "15 giây": "15 s",
  "Danh sách lừa đảo": "Scam list",
  "Tự cập nhật mỗi ngày": "Update every day",
  "Xóa nhật ký?": "Clear the log?",
  "Toàn bộ nhật ký quyết định trên máy này sẽ bị xóa.": "Every decision logged on this device will be deleted.",
  "Giữ lại": "Keep",
  "Xóa": "Clear",
});
const TRANSLATED_ATTRS = ["aria-label", "data-tip", "placeholder", "title"];
/** Nguyên văn tiếng Việt của từng nút chữ / thuộc tính đã dịch (để đổi qua lại). */
const originals = new Map();

/** @type {"vi" | "en"} */
let lang = /^vi\b/i.test(chrome.i18n.getUILanguage()) ? "vi" : "en";
/** Cài đặt ngôn ngữ đang lưu (``auto`` | ``vi`` | ``en``). */
let langSetting = "auto";

/**
 * @param {string} vi
 * @param {string} en
 * @returns {string}
 */
function t(vi, en) {
  return lang === "en" ? en : vi;
}

/** Locale cho số và ngày giờ. */
function locale() {
  return lang === "en" ? "en-US" : "vi-VN";
}

/** Dịch toàn bộ chữ tĩnh của trang theo ``lang``. */
function translatePage() {
  document.documentElement.lang = lang;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const source = originals.has(node) ? originals.get(node) : (node.nodeValue ?? "").trim();
    if (!Object.prototype.hasOwnProperty.call(EN, source)) continue;
    if (!originals.has(node)) originals.set(node, source);
    node.nodeValue = (node.nodeValue ?? "").replace(/\S(.*\S)?/s, lang === "en" ? EN[source] : source);
  }
  for (const el of document.querySelectorAll(TRANSLATED_ATTRS.map((a) => `[${a}]`).join(","))) {
    for (const attr of TRANSLATED_ATTRS) {
      const key = `${attr}\u0000`;
      let store = originals.get(el);
      if (!store) { store = {}; originals.set(el, store); }
      const source = store[key] ?? el.getAttribute(attr);
      if (source === null || !Object.prototype.hasOwnProperty.call(EN, source)) continue;
      store[key] = source;
      el.setAttribute(attr, lang === "en" ? EN[source] : source);
    }
  }
  document.title = t("CHOTTO – Cài đặt", "CHOTTO – Settings");
  for (const b of $$("#langSeg button")) b.setAttribute("aria-pressed", String(b.dataset.lang === langSetting));
}

/**
 * Áp dụng cài đặt ngôn ngữ (từ trạng thái service worker).
 * @param {string} setting
 * @param {"vi" | "en"} resolved
 */
function applyLanguage(setting, resolved) {
  langSetting = setting;
  const changed = resolved !== lang;
  lang = resolved;
  translatePage();
  return changed;
}

/**
 * @param {Record<string, unknown>} message
 * @returns {Promise<any>}
 * @throws {Error} Service worker trả lỗi.
 */
async function ask(message) {
  const reply = await chrome.runtime.sendMessage(message);
  if (!reply || reply.ok !== true) throw new Error(reply?.error ?? t("Không có phản hồi từ CHOTTO", "No response from CHOTTO"));
  return reply.value;
}

/**
 * @param {number | undefined | null} ms
 * @returns {string}
 */
function formatTime(ms) {
  return typeof ms === "number" ? new Date(ms).toLocaleString(locale()) : t("chưa có", "never");
}

/**
 * @param {unknown} error
 * @returns {string}
 */
function message(error) {
  return error instanceof Error ? error.message : String(error);
}

let toastTimer = 0;
/**
 * @param {string} text
 * @param {boolean} [isError]
 */
function toast(text, isError = false) {
  const el = $("#toast");
  el.textContent = text;
  el.classList.toggle("err", isError);
  el.classList.add("on");
  clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => el.classList.remove("on"), isError ? 5000 : 2200);
}

/**
 * "Hôm nay, 15:20" / "Hôm qua, 15:20" / "12/11, 15:20" (bản tiếng Anh: "Today, 3:20 PM"...).
 * @param {number} ms
 * @returns {string}
 */
function when(ms) {
  const d = new Date(ms);
  const hm = d.toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" });
  const days = Math.round((new Date(new Date().toDateString()).getTime() - new Date(d.toDateString()).getTime()) / 86400000);
  if (days === 0) return `${t("Hôm nay", "Today")}, ${hm}`;
  if (days === 1) return `${t("Hôm qua", "Yesterday")}, ${hm}`;
  return `${d.toLocaleDateString(locale(), { day: "2-digit", month: "2-digit" })}, ${hm}`;
}

/**
 * Nhãn của một quyết định trong nhật ký, cùng ngôn ngữ nhãn với app Desktop.
 * @param {{level: string, choice: string}} d
 * @returns {string}
 */
function chip(d) {
  if (d.choice === "blocked_back") return `<span class="chip high">${t("Đã chặn", "Blocked")}</span>`;
  const label = d.level === "SAFE" ? t("An toàn", "Safe") : d.choice === "proceed" ? t("Bạn vẫn mở", "You opened it") : t("Bạn đã đóng", "You closed it");
  const tone = d.level === "SAFE" ? "ok" : d.level === "WARN" ? "warn" : "high";
  return `<span class="chip ${tone}">${label}</span>`;
}

/**
 * @param {{ts: number, domain: string, level: string, choice: string}[]} rows
 * @returns {string}
 */
function rowsHTML(rows) {
  if (!rows.length) return `<p class="empty">${t("Chưa có link nào.", "No links yet.")}</p>`;
  return rows.map((r) => `<div class="row"><span class="d">${esc(r.domain)}</span><span class="t">${esc(when(r.ts))}</span>${chip(r)}</div>`).join("");
}

/**
 * Dòng trạng thái dưới tên app ở đầu trang (như app Desktop).
 * @param {any} status
 */
function renderGuard(status) {
  const bl = status.blacklist;
  $("#tbStatus").textContent = bl
    ? t(`Zalo Web đang được bảo vệ · ${bl.count.toLocaleString(locale())} link lừa đảo, cập nhật ${when(bl.builtAt).toLowerCase()}`,
      `Zalo Web is protected · ${bl.count.toLocaleString(locale())} scam links, updated ${when(bl.builtAt).toLowerCase()}`)
    : t("Zalo Web đang được bảo vệ · Chưa có danh sách lừa đảo", "Zalo Web is protected · No scam list yet");
}

/** Nạp trạng thái và đổ vào giao diện. */
async function refreshStatus() {
  const status = await ask({ type: "status" });
  applyLanguage(status.settings.language, status.lang === "en" ? "en" : "vi");
  $("#version").textContent = status.version;
  renderGuard(status);
  for (const sw of $$(".switch[data-key]")) sw.setAttribute("aria-checked", String(Boolean(status.settings[sw.dataset.key ?? ""])));
  for (const input of $$("input.num[data-key]")) /** @type {HTMLInputElement} */ (input).value = String(status.settings[input.dataset.key ?? ""]);
  for (const b of $$("#seconds button")) b.setAttribute("aria-pressed", String(Number(b.dataset.s) === status.settings.frictionSeconds));
  const bl = status.blacklist;
  $("#blacklist").textContent = bl
    ? t(`${bl.count.toLocaleString(locale())} mục · dựng lúc ${formatTime(bl.builtAt)} (${bl.origin === "seed" ? "danh sách khởi tạo" : "đã cập nhật"})`,
      `${bl.count.toLocaleString(locale())} entries · built ${formatTime(bl.builtAt)} (${bl.origin === "seed" ? "starter list" : "updated"})`)
    : t("Chưa có danh sách đen.", "No blocklist yet.");
  const update = status.update;
  $("#update").textContent = t(`Nguồn: ${status.sources.join(", ")}. Cập nhật thành công gần nhất: ${formatTime(update?.lastSuccess)}.`,
    `Sources: ${status.sources.join(", ")}. Last successful update: ${formatTime(update?.lastSuccess)}.`);
  return status.settings;
}

/** Mục Nhật ký (Tổng quan không còn số liệu tuần/gần đây, như app Desktop). */
async function refreshLog(logging = true) {
  const { decisions } = await ask({ type: "log", limit: 300 });
  $("#recentFull").innerHTML = logging ? rowsHTML(decisions) : `<p class="empty">${t("Nhật ký đang tắt.", "The log is turned off.")}</p>`;
}

async function refreshAll() {
  const settings = await refreshStatus();
  await refreshLog(settings.logDecisions);
}

// ---------- điều hướng ----------
/** @param {string} name */
function tab(name, refresh = true) {
  const tabs = $$("[data-tab]");
  if (!tabs.some((a) => a.dataset.tab === name)) name = "home";
  tabs.forEach((a, i) => {
    if (a.dataset.tab !== name) { a.removeAttribute("aria-current"); return; }
    a.setAttribute("aria-current", "page");
    $(".nav").style.setProperty("--i", String(i));
  });
  for (const p of $$("[data-pane]")) p.hidden = p.dataset.pane !== name;
  if (name === "check") window.setTimeout(() => $("#checkInput").focus(), 30);
  $(".main").scrollTop = 0;
  if (refresh && (name === "home" || name === "log")) refreshAll().catch((error) => toast(message(error), true));
}
for (const a of $$("[data-tab]")) {
  a.addEventListener("click", (event) => {
    event.preventDefault();
    history.replaceState(null, "", `#${a.dataset.tab}`);
    tab(a.dataset.tab ?? "home");
  });
}

for (const b of $$("[data-goto]")) {
  b.addEventListener("click", () => {
    history.replaceState(null, "", `#${b.dataset.goto}`);
    tab(b.dataset.goto ?? "home");
  });
}

// ---------- đầu trang: menu cạnh tên app (sáng/tối, phiên bản) ----------
const menuBtn = $("#appMenuBtn");
const menu = $("#appMenu");
/** @param {boolean} open */
function setMenu(open) {
  menu.hidden = !open;
  menuBtn.setAttribute("aria-expanded", String(open));
}
menuBtn.addEventListener("click", () => setMenu(menu.hidden));
document.addEventListener("pointerdown", (e) => {
  if (!menu.hidden && !(/** @type {Element} */ (e.target)).closest(".app-id")) setMenu(false);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !menu.hidden) { setMenu(false); menuBtn.focus(); }
});

const themeBtn = $("#themeBtn");
/** @param {string} theme */
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  themeBtn.setAttribute("aria-checked", String(theme === "dark"));
}
applyTheme(document.documentElement.dataset.theme === "dark" ? "dark" : "light");
themeBtn.addEventListener("click", (event) => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem("chottoTheme", next); } catch { /* chế độ riêng tư: chỉ đổi lần này */ }
  const doc = /** @type {any} */ (document);
  if (!event.detail || !doc.startViewTransition || matchMedia("(prefers-reduced-motion: reduce)").matches) {
    applyTheme(next);
    return;
  }
  // Loang tròn từ công tắc như app Desktop (revealPreference: 460 ms trên ảnh chụp, GPU lo).
  const r = themeBtn.getBoundingClientRect();
  const x = r.left + r.width / 2, y = r.top + r.height / 2;
  const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  const transition = doc.startViewTransition(() => applyTheme(next));
  transition.ready.then(() => {
    document.documentElement.animate(
      { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
      { duration: 460, easing: "cubic-bezier(.22, 1, .36, 1)", pseudoElement: "::view-transition-new(root)" },
    );
  }).catch(() => transition.skipTransition());
});

// ---------- thẻ "Bắt đầu" ở thanh bên: đóng thì nhớ ----------
try { if (localStorage.getItem("chottoSideCard") === "0") $("#sideCard").hidden = true; } catch { /* bỏ qua */ }
$("#sideCardX").addEventListener("click", () => {
  $("#sideCard").hidden = true;
  try { localStorage.setItem("chottoSideCard", "0"); } catch { /* bỏ qua */ }
});

// ---------- ảnh bìa trượt: 6 giây một lần; dừng khi rê chuột / focus / ẩn trang / giảm chuyển động ----------
(() => {
  const hero = $("#hero");
  const slides = $$(".slide");
  const dots = $$("#heroDots button");
  const SLIDE_MS = 6000;
  let at = 0;
  let timer = 0;
  /** @param {number} n */
  function show(n) {
    at = (n + slides.length) % slides.length;
    slides.forEach((el, i) => { el.toggleAttribute("data-on", i === at); el.inert = i !== at; });
    dots.forEach((d, i) => d.setAttribute("aria-current", String(i === at)));
  }
  function play() {
    clearTimeout(timer);
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const paused = still || document.hidden || hero.matches(":hover") || hero.contains(document.activeElement);
    hero.toggleAttribute("data-paused", paused);
    if (!paused) timer = window.setTimeout(() => { if (hero.offsetParent) show(at + 1); play(); }, SLIDE_MS);
  }
  dots.forEach((d, i) => d.addEventListener("click", () => { show(i); play(); }));
  for (const type of ["pointerenter", "pointerleave", "focusin", "focusout"]) hero.addEventListener(type, () => setTimeout(play, 0));
  document.addEventListener("visibilitychange", play);
  play();
})();

// ---------- cài đặt: lưu ngay mỗi khi đổi ----------
/**
 * @param {Record<string, boolean | number | string>} changes
 * @returns {Promise<boolean>}
 */
async function save(changes) {
  try {
    await ask({ type: "settings", changes });
    toast(t("Đã lưu", "Saved"));
    return true;
  } catch (error) {
    toast(`${t("Không lưu được cài đặt", "Couldn't save the setting")}: ${message(error)}`, true);
    await refreshStatus().catch(() => undefined);   // trả giao diện về giá trị thật
    return false;
  }
}
for (const sw of $$(".switch[data-key]")) {
  sw.addEventListener("click", async () => {
    const on = sw.getAttribute("aria-checked") !== "true";
    sw.setAttribute("aria-checked", String(on));
    if (await save({ [sw.dataset.key ?? ""]: on }) && sw.dataset.key === "logDecisions") await refreshLog(on);
  });
}
for (const b of $$("#seconds button")) {
  b.addEventListener("click", async () => {
    for (const x of $$("#seconds button")) x.setAttribute("aria-pressed", String(x === b));
    await save({ frictionSeconds: Number(b.dataset.s) });
  });
}
for (const b of $$("#langSeg button")) {
  b.addEventListener("click", async () => {
    if (await save({ language: b.dataset.lang ?? "auto" })) await refreshAll().catch((error) => toast(message(error), true));
  });
}
for (const input of $$("input.num[data-key]")) {
  input.addEventListener("change", async () => {
    await save({ [input.dataset.key ?? ""]: Number(/** @type {HTMLInputElement} */ (input).value) });
  });
}

/** @param {Event} event */
async function updateNow(event) {
  const button = /** @type {HTMLButtonElement} */ (event.currentTarget);
  const label = button.textContent;
  const buttons = /** @type {HTMLButtonElement[]} */ ([$("#updateNow"), $("#ctaUpdate")]);
  for (const b of buttons) b.disabled = true;
  button.textContent = t("Đang cập nhật…", "Updating…");
  try {
    const outcome = await ask({ type: "update-now" });
    toast(lang === "vi" ? outcome.log?.at(-1) ?? "Đã cập nhật" : "List updated");
    await refreshStatus();
  } catch (error) {
    toast(`${t("Cập nhật lỗi", "Update failed")}: ${message(error)}`, true);
  } finally {
    for (const b of buttons) b.disabled = false;
    button.textContent = label;
  }
}
$("#updateNow").addEventListener("click", updateNow);
$("#ctaUpdate").addEventListener("click", updateNow);

// ---------- kiểm tra link ----------
/**
 * @param {"ok" | "warn" | "high"} tone
 * @param {string} title
 * @param {string} sub
 * @param {number} score
 * @returns {string}
 */
function verdictHTML(tone, title, sub, score) {
  return `<div class="verdict verdict--${tone} in">${ICO[tone]}<div class="verdict-t">${esc(title)}<small>${esc(sub)}</small></div>`
    + `<div class="verdict-s" role="img" aria-label="${score}/100">${score}<small>/100</small></div></div>`;
}

/** @param {any} r Trả lời của thông điệp ``test``. */
function renderCheck(r) {
  const out = $("#checkResult");
  out.hidden = false;
  const domain = r.view.domain;
  if (r.level === "SAFE") {
    out.innerHTML = `${verdictHTML("ok", t("An toàn", "Safe"), domain.registered, r.score)}`
      + `<div class="compare" style="margin-top:0;padding-top:0;border:0">${OK_ICON}<span>${t("Không thấy dấu hiệu lừa đảo.", "No signs of a scam.")}</span></div>`;
    return;
  }
  const warn = r.level === "WARN";
  const parts = (domain.prefix ? `<span class="part ${domain.decoyPrefix ? "decoy" : "dim"}"><code>${esc(domain.prefix)}</code></span>` : "")
    + `<span class="part ${warn ? "warnpart" : "real"}"><code>${esc(domain.registered)}</code></span>`;
  const reasons = /** @type {{text: string}[]} */ (r.view.details).map((x) => `<li>${esc(x.text)}</li>`).join("");
  out.innerHTML = `${verdictHTML(warn ? "warn" : "high", warn ? t("Đáng ngờ", "Suspicious") : t("Nguy hiểm", "Dangerous"), r.view.headline, r.score)}`
    + `<div class="parts">${parts}</div>`
    + (r.view.officialLine ? `<div class="compare">${OK_ICON}<span>${esc(r.view.officialLine)}</span></div>` : "")
    + (reasons ? `<ul>${reasons}</ul>` : "");
}

$("#checkForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const url = /** @type {HTMLInputElement} */ ($("#checkInput")).value.trim();
  if (!url) return;
  const out = $("#checkResult");
  const button = /** @type {HTMLButtonElement} */ ($("#checkBtn"));
  out.hidden = false;
  out.innerHTML = `<p class="busy">${t("Đang kiểm tra…", "Checking…")}</p>`;
  button.disabled = true;
  try {
    renderCheck(await ask({ type: "test", url }));
  } catch (error) {
    out.innerHTML = `<div class="top"><span class="chip warn">${t("Không kiểm tra được", "Couldn't check")}</span> <b>${esc(message(error))}</b></div>`;
  } finally {
    button.disabled = false;
  }
});

// ---------- nhật ký: xóa (có hộp xác nhận tự vẽ) ----------
/** @returns {Promise<boolean>} */
function confirmClear() {
  const box = $("#sheet");
  const yes = $("#sheetYes");
  const no = $("#sheetNo");
  return new Promise((resolve) => {
    /** @param {boolean} value */
    const done = (value) => {
      box.removeAttribute("data-open");
      yes.onclick = no.onclick = box.onclick = null;
      document.removeEventListener("keydown", onKey);
      resolve(value);
    };
    /** @param {KeyboardEvent} e */
    const onKey = (e) => { if (e.key === "Escape") done(false); };
    yes.onclick = () => done(true);
    no.onclick = () => done(false);
    box.onclick = (e) => { if (e.target === box) done(false); };
    document.addEventListener("keydown", onKey);
    box.setAttribute("data-open", "");
    no.focus();
  });
}
$("#logClear").addEventListener("click", async () => {
  if (!(await confirmClear())) return;
  try {
    await ask({ type: "log-clear" });
    toast(t("Đã xóa nhật ký", "Log cleared"));
    await refreshLog(true);
  } catch (error) {
    toast(`${t("Không xóa được", "Couldn't clear")}: ${message(error)}`, true);
  }
});

translatePage();
tab(location.hash.slice(1), false);
window.addEventListener("hashchange", () => tab(location.hash.slice(1)));
refreshAll().catch((error) => toast(`${t("Không nạp được trạng thái", "Couldn't load status")}: ${message(error)}`, true));
