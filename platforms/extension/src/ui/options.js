// @ts-check
/**
 * Trang cài đặt của tiện ích, giao diện y như cửa sổ ứng dụng Desktop (bảng điều khiển: thanh bên, đầu trang, ảnh bìa
 * trượt, thẻ ảnh): Tổng quan, Kiểm tra link, Nhật ký, Cài đặt.
 * Dữ liệu lấy từ service worker qua ``chrome.runtime.sendMessage`` (status, log, test, settings, update-now...).
 * Mọi chữ lấy từ dữ liệu đều đi qua ``textContent`` hoặc ``esc``; không bao giờ gán thẳng vào innerHTML.
 */

const LEVEL_NAMES = Object.freeze({ WARN: "Đáng ngờ", HIGH: "Rất nguy hiểm", BLOCKED: "Danh sách đen" });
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

/**
 * @param {Record<string, unknown>} message
 * @returns {Promise<any>}
 * @throws {Error} Service worker trả lỗi.
 */
async function ask(message) {
  const reply = await chrome.runtime.sendMessage(message);
  if (!reply || reply.ok !== true) throw new Error(reply?.error ?? "Không có phản hồi từ CHOTTO");
  return reply.value;
}

/**
 * @param {number | undefined | null} ms
 * @returns {string}
 */
function formatTime(ms) {
  return typeof ms === "number" ? new Date(ms).toLocaleString("vi-VN") : "chưa có";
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
 * "Hôm nay, 15:20" / "Hôm qua, 15:20" / "12/11, 15:20".
 * @param {number} ms
 * @returns {string}
 */
function when(ms) {
  const d = new Date(ms);
  const hm = d.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" });
  const days = Math.round((new Date(new Date().toDateString()).getTime() - new Date(d.toDateString()).getTime()) / 86400000);
  if (days === 0) return `Hôm nay, ${hm}`;
  if (days === 1) return `Hôm qua, ${hm}`;
  return `${d.toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" })}, ${hm}`;
}

/**
 * Nhãn của một quyết định trong nhật ký, cùng ngôn ngữ nhãn với app Desktop.
 * @param {{level: string, choice: string}} d
 * @returns {string}
 */
function chip(d) {
  if (d.choice === "blocked_back") return '<span class="chip high">Đã chặn</span>';
  const label = d.level === "SAFE" ? "An toàn" : d.choice === "proceed" ? "Bạn vẫn mở" : "Bạn đã đóng";
  const tone = d.level === "SAFE" ? "ok" : d.level === "WARN" ? "warn" : "high";
  return `<span class="chip ${tone}">${label}</span>`;
}

/**
 * @param {{ts: number, domain: string, level: string, choice: string}[]} rows
 * @returns {string}
 */
function rowsHTML(rows) {
  if (!rows.length) return '<p class="empty">Chưa có link nào.</p>';
  return rows.map((r) => `<div class="row"><span class="d">${esc(r.domain)}</span><span class="t">${esc(when(r.ts))}</span>${chip(r)}</div>`).join("");
}

/**
 * Dòng trạng thái dưới tên app ở đầu trang (như app Desktop).
 * @param {any} status
 */
function renderGuard(status) {
  const bl = status.blacklist;
  $("#tbStatus").textContent = bl
    ? `Zalo Web đang được bảo vệ · ${bl.count.toLocaleString("vi-VN")} link lừa đảo, cập nhật ${when(bl.builtAt).toLowerCase()}`
    : "Zalo Web đang được bảo vệ · Chưa có danh sách lừa đảo";
}

/** Nạp trạng thái và đổ vào giao diện. */
async function refreshStatus() {
  const status = await ask({ type: "status" });
  $("#version").textContent = status.version;
  renderGuard(status);
  for (const sw of $$(".switch[data-key]")) sw.setAttribute("aria-checked", String(Boolean(status.settings[sw.dataset.key ?? ""])));
  for (const input of $$("input.num[data-key]")) /** @type {HTMLInputElement} */ (input).value = String(status.settings[input.dataset.key ?? ""]);
  for (const b of $$("#seconds button")) b.setAttribute("aria-pressed", String(Number(b.dataset.s) === status.settings.frictionSeconds));
  const bl = status.blacklist;
  $("#blacklist").textContent = bl
    ? `${bl.count.toLocaleString("vi-VN")} mục · dựng lúc ${formatTime(bl.builtAt)} (${bl.origin === "seed" ? "danh sách khởi tạo" : "đã cập nhật"})`
    : "Chưa có danh sách đen.";
  const update = status.update;
  $("#update").textContent = `Nguồn: ${status.sources.join(", ")}. Cập nhật thành công gần nhất: ${formatTime(update?.lastSuccess)}.`;
  return status.settings;
}

/** Mục Nhật ký (Tổng quan không còn số liệu tuần/gần đây, như app Desktop). */
async function refreshLog(logging = true) {
  const { decisions } = await ask({ type: "log", limit: 300 });
  $("#recentFull").innerHTML = logging ? rowsHTML(decisions) : '<p class="empty">Nhật ký đang tắt.</p>';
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
 * @param {Record<string, boolean | number>} changes
 * @returns {Promise<boolean>}
 */
async function save(changes) {
  try {
    await ask({ type: "settings", changes });
    toast("Đã lưu");
    return true;
  } catch (error) {
    toast(`Không lưu được cài đặt: ${message(error)}`, true);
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
  button.textContent = "Đang cập nhật…";
  try {
    const outcome = await ask({ type: "update-now" });
    toast(outcome.log?.at(-1) ?? "Đã cập nhật");
    await refreshStatus();
  } catch (error) {
    toast(`Cập nhật lỗi: ${message(error)}`, true);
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
    out.innerHTML = `${verdictHTML("ok", "An toàn", domain.registered, r.score)}`
      + `<div class="compare" style="margin-top:0;padding-top:0;border:0">${OK_ICON}<span>Không thấy dấu hiệu lừa đảo.</span></div>`;
    return;
  }
  const warn = r.level === "WARN";
  const parts = (domain.prefix ? `<span class="part ${domain.decoyPrefix ? "decoy" : "dim"}"><code>${esc(domain.prefix)}</code></span>` : "")
    + `<span class="part ${warn ? "warnpart" : "real"}"><code>${esc(domain.registered)}</code></span>`;
  const reasons = /** @type {{text: string}[]} */ (r.view.details).map((x) => `<li>${esc(x.text)}</li>`).join("");
  out.innerHTML = `${verdictHTML(warn ? "warn" : "high", warn ? "Đáng ngờ" : "Nguy hiểm", r.view.headline, r.score)}`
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
  out.innerHTML = '<p class="busy">Đang kiểm tra…</p>';
  button.disabled = true;
  try {
    renderCheck(await ask({ type: "test", url }));
  } catch (error) {
    out.innerHTML = `<div class="top"><span class="chip warn">Không kiểm tra được</span> <b>${esc(message(error))}</b></div>`;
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
    toast("Đã xóa nhật ký");
    await refreshLog(true);
  } catch (error) {
    toast(`Không xóa được: ${message(error)}`, true);
  }
});

tab(location.hash.slice(1), false);
window.addEventListener("hashchange", () => tab(location.hash.slice(1)));
refreshAll().catch((error) => toast(`Không nạp được trạng thái: ${message(error)}`, true));
