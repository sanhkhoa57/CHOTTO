// Cửa sổ ứng dụng (Tổng quan, Kiểm tra link, Nhật ký, Cài đặt). Cầu nối Python: chotto/webhost.AppApi.
//   api.state()  api.save(values)  api.check(url)  api.action(name)  api.window(op)  api.mascot()
// Ngôn ngữ: settings.ui_language ("en" mặc định | "vi"), chữ lấy từ i18n.js.
// Mở bằng trình duyệt thường với ?demo để xem với dữ liệu mẫu (?demo&vi để xem tiếng Việt).
"use strict";
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const I18N = window.CHOTTO_I18N;
  const themeBtn = $("#themeBtn");
  const langBtn = $("#langBtn");
  const t = I18N.t;
  const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const okIcon = '<span class="ok" aria-hidden="true"><svg viewBox="0 0 16 16"><path d="m3.5 8.4 2.8 2.8 6.2-6.4"/></svg></span>';
  let api = null;
  let state = null;
  const running = new Set();     // tác vụ đang chạy: không cho bấm lần hai, renderState không bật lại nút giữa chừng
  let lastCheck = null;
  let pendingSave = Promise.resolve();
  let activeReveal = null;

  // ---------- tiện ích ----------
  let toastTimer = 0;
  function toast(text, isError, ms) {
    const el = $("#toast");
    el.textContent = text;
    el.classList.toggle("err", !!isError);
    el.classList.add("on");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("on"), ms || (isError ? 5000 : 2200));
  }
  const fmt = (n) => Number(n).toLocaleString(I18N.locale());
  function when(ts) {
    const d = new Date(ts * 1000), now = new Date();
    const hm = d.toLocaleTimeString(I18N.locale(), { hour: "2-digit", minute: "2-digit" });
    const days = Math.round((new Date(now.toDateString()) - new Date(d.toDateString())) / 86400000);
    if (days === 0) return t("today", { t: hm });
    if (days === 1) return t("yesterday", { t: hm });
    return `${d.toLocaleDateString(I18N.locale(), { day: "2-digit", month: "2-digit" })}, ${hm}`;
  }
  const TONE = { auto_open: "ok", ui_failed_blocked: "high", ui_failed_open: "warn" };
  function chip(row) {
    const label = t(`dec.${row.decision}`);
    const tone = TONE[row.decision] || (row.level === "WARN" ? "warn" : row.level === "SAFE" ? "ok" : "high");
    return `<span class="chip ${tone}">${esc(label)}</span>`;
  }
  // Đẩy lên Cây Canh Gác: chỉ dòng điểm LỚN HƠN ngưỡng (backend gửi trong state; danh sách đen tính 100) mới chọn được.
  const pushMin = () => (state && Number.isFinite(state.push_min_score) ? state.push_min_score : 80);
  const pushScore = (r) => (r.level === "BLOCKED" ? 100 : Number(r.score) || 0);
  // Backend xét dòng điểm CAO NHẤT của tên miền (như lúc gửi); bản demo không có danh sách thì xét dòng đang hiện.
  const pushable = (r) => (state && Array.isArray(state.push_hosts) ? state.push_hosts.includes(r.host) : pushScore(r) > pushMin());
  function rowsHTML(rows) {
    if (!rows.length) return `<p class="empty">${esc(t("recent.empty"))}</p>`;
    return rows.map((r) => {
      const ok = pushable(r);
      const why = ok ? t("log.pushPick") : t("log.pushLow", { score: pushScore(r), min: pushMin() });
      return `<div class="row row--pick"><label class="pick" title="${esc(why)}"><input type="checkbox" data-host="${esc(r.host)}"`
        + `${ok ? "" : " disabled"} aria-label="${esc(`${r.host}: ${why}`)}"></label>`
        + `<span class="d">${esc(r.host)}</span><span class="t">${esc(when(r.ts))}</span>${chip(r)}</div>`;
    }).join("");
  }
  const partsHTML = (parts) => parts.map((p) =>
    `<span class="part ${esc(p.kind)}"><code>${esc(p.text)}</code>${p.label ? `<small>${esc(p.label)}</small>` : ""}</span>`).join("");
  const officialHTML = (v) => (v.official
    ? `<div class="compare">${okIcon}<span>${t("official", { brand: esc(v.brand), domain: esc(v.official) })}</span></div>` : "");

  // ---------- giao diện ----------
  function applyTheme(theme) {
    const dark = theme === "dark";
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    themeBtn.setAttribute("aria-checked", dark);
  }

  function applyLanguage(lang) {
    I18N.apply(lang);
    $("#credit").innerHTML = esc(t("footer")).replace("AECCUS", "<b>AECCUS</b>");
    langBtn.dataset.lang = I18N.lang;
    langBtn.setAttribute("aria-label", t("lang.switch"));
    $$("#seconds button").forEach((b) => { b.textContent = t("sec", { n: b.dataset.s }); });
    buddyRows();
    if (state) renderState(state);
    lastCheck = null;                                    // kết quả cũ viết bằng ngôn ngữ trước: kiểm tra lại
    $("#checkResult").hidden = true;
  }

  const ICO = {
    ok: '<svg viewBox="0 0 24 24"><path d="M12 3l8 3v6c0 4.5-3.3 8-8 9-4.7-1-8-4.5-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/></svg>',
    warn: '<svg viewBox="0 0 24 24"><path d="M12 3.5 22 20.5H2z"/><path d="M12 10v4.5M12 17.4h.01"/></svg>',
    high: '<svg viewBox="0 0 24 24"><path d="M8.2 3h7.6L21 8.2v7.6L15.8 21H8.2L3 15.8V8.2z"/><path d="M12 7.5v5.5M12 16.5h.01"/></svg>',
  };
  // Tem tròn có viền lượn sóng (như nhãn "Get your mental health in order" ở ảnh mẫu).
  const BURST = (() => {
    let d = "";
    for (let i = 0; i <= 120; i++) {
      const a = (i / 120) * Math.PI * 2, r = 45 + 3.6 * Math.cos(a * 12);
      d += `${i ? "L" : "M"}${(50 + r * Math.cos(a)).toFixed(1)} ${(50 + r * Math.sin(a)).toFixed(1)}`;
    }
    return `<svg viewBox="0 0 100 100"><path class="burst" d="${d}Z"/></svg>`;
  })();
  const GLYPH = {
    ok: '<svg class="glyph" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
    warn: '<svg class="glyph" viewBox="0 0 24 24"><path d="M12 5v9M12 18.5h.01"/></svg>',
  };
  const verdictHTML = (tone, title, sub, score) => `<div class="verdict verdict--${tone} in">${ICO[tone === "ok" ? "ok" : tone]}`
    + `<div class="verdict-t">${esc(title)}<small>${esc(sub)}</small></div>`
    + `<div class="verdict-s" role="img" aria-label="${score}/100">${score}<small>/100</small></div></div>`;

  // ---------- hiển thị trạng thái ----------
  function renderState(s) {
    state = s;
    const protectedNow = s.default_handler !== false;
    $("#guard").classList.toggle("off", !protectedNow);
    $("#guardTitle").textContent = t(protectedNow ? "guard.on" : "guard.off");
    const status = $("#tbStatus");                               // dòng trạng thái dưới tên app ở đầu trang
    status.className = `tb-status ${protectedNow ? "ok" : "off"}`;
    status.textContent = protectedNow ? [t("guard.on"), s.blacklist_text].filter(Boolean).join(" · ") : t("guard.off");
    $("#guardText").textContent = protectedNow ? s.blacklist_text : t("guard.offText");
    $("#guardInstall").hidden = protectedNow;
    guardianRender(s);
    $("#guardIco").innerHTML = BURST + (protectedNow ? GLYPH.ok : GLYPH.warn);
    // Đã là trình mở link mặc định: báo thành công (giống bản Android) thay cho nút cài.
    $("#guardBadge").hidden = s.default_handler !== true;
    const setInstall = $("#setInstall");
    if (!running.has("install")) {                                 // đang cài: giữ chữ "Đang xử lý" và nút khóa
      setInstall.textContent = t(s.default_handler === true ? "act.installed" : "act.install");
      setInstall.disabled = s.default_handler === true;
    }
    const recent = s.settings.log_decisions ? rowsHTML(s.recent) : `<p class="empty">${esc(t("log.off"))}</p>`;
    if (recent !== renderState.recent) { renderState.recent = recent; $("#recentFull").innerHTML = recent; syncPicks(); }   // không đổi thì khỏi dựng lại DOM
    $$(".switch[data-key]").forEach((sw) => {
      const k = sw.dataset.key;
      sw.setAttribute("aria-checked", k === "unknown_source_policy" ? s.settings[k] === "inspect" : !!s.settings[k]);
    });
    renderBrowsers(s);
    $("#bgCard").hidden = !s.background_toggle;
    $("#bgNote").hidden = s.settings.agent_enabled !== false;
    $("#mlNote").hidden = s.ml_available !== false;               // bản cài chưa kèm model: nút vẫn lưu được
    licenseRender(s);
    $$("#seconds button").forEach((b) => b.setAttribute("aria-pressed", Number(b.dataset.s) === s.settings.friction_seconds));
    $$("#buddyStartup button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === (s.settings.mascot_startup || "login")));
    SLIDERS.forEach((x) => { if (document.activeElement !== x.input) x.show(s.settings[x.key] || x.fallback); });   // đang kéo thì không giật thanh về chỗ cũ
    buddySync(s);
    buddyPlaceUI();
    aiRender();
    const dl = s.mascot_ai && s.mascot_ai.local && s.mascot_ai.local.download;
    if (dl && dl.active && !AI.wasActive) { AI.wasActive = true; aiWatch(); }   // mở lại cửa sổ giữa lúc đang tải
  }
  async function refresh() {
    if (!api) return;
    const saved = pendingSave;
    await saved;
    const s = await api.state();
    if (saved !== pendingSave) return refresh();
    applyTheme(s.settings.ui_theme);
    if (s.settings.ui_language !== I18N.lang) { state = s; applyLanguage(s.settings.ui_language); }
    else renderState(s);
    tourMaybe(s);
    prefetchBuddy();
  }
  // Nạp sẵn ảnh nhân vật (~1,1 MB qua cầu nối pywebview + giải mã + đọc điểm ảnh) lúc app rảnh, để mở tab Nhân vật không bị đứng hình.
  let buddyQueued = false;
  function prefetchBuddy() {
    if (buddyQueued) return;
    buddyQueued = true;
    const idle = window.requestIdleCallback || ((f) => setTimeout(f, 1));
    setTimeout(() => idle(() => buddyLoad(), { timeout: 4000 }), 1500);
  }

  // ---------- điều hướng ----------
  function tab(name) {
    $$("[data-tab]").forEach((a) => {
      if (a.dataset.tab !== name) return a.removeAttribute("aria-current");
      a.setAttribute("aria-current", "page");
    });
    $$("[data-pane]").forEach((p) => (p.hidden = p.dataset.pane !== name));
    // Đang chạy tour: không kéo focus sang ô nhập link (phím Esc/mũi tên phải tới được bong bóng tour).
    if (name === "check") setTimeout(() => { if (!document.documentElement.classList.contains("touring")) $("#checkInput").focus(); }, 30);
    // làm mới dữ liệu SAU hiệu ứng chuyển tab (.34s): dựng lại DOM giữa lúc trang đang trượt là nguồn giật chính
    clearTimeout(tab.refreshT);
    if (name !== "check") tab.refreshT = setTimeout(refresh, 380);
    if (name === "mascot") setTimeout(buddyLoad, 360);          // tô màu nhân vật nặng: đợi hiệu ứng chuyển tab xong cho khỏi giật
  }
  $$("[data-tab]").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); tab(a.dataset.tab); }));
  $$("[data-goto]").forEach((b) => b.addEventListener("click", () => { tab(b.dataset.goto); $(".main").scrollTop = 0; }));
  // Thẻ trang web: host mở bằng trình duyệt thật (giao diện chỉ gửi tên trang, không gửi URL).
  $$("[data-site]").forEach((b) => b.addEventListener("click", () => api && api.open_site(b.dataset.site)));
  $("#sideCardX").addEventListener("click", () => ($("#sideCard").hidden = true));

  // Menu cạnh tên app: công tắc sáng/tối và ngôn ngữ.
  const menuBtn = $("#appMenuBtn"), menu = $("#appMenu");
  const setMenu = (open) => { menu.hidden = !open; menuBtn.setAttribute("aria-expanded", open); };
  menuBtn.addEventListener("click", () => setMenu(menu.hidden));
  document.addEventListener("pointerdown", (e) => { if (!menu.hidden && !e.target.closest(".app-id")) setMenu(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !menu.hidden) { setMenu(false); menuBtn.focus(); } });

  // Ảnh bìa trượt: tự chuyển 6 giây một lần; dừng khi rê chuột / đang focus / ẩn trang / người dùng giảm chuyển động.
  const hero = $("#hero"), slides = $$(".slide", hero), dots = $$("#heroDots button");
  const SLIDE_MS = 6000;
  let slideAt = 0, slideTimer = 0;
  function showSlide(n) {
    slideAt = (n + slides.length) % slides.length;
    slides.forEach((el, i) => { el.toggleAttribute("data-on", i === slideAt); el.inert = i !== slideAt; });
    dots.forEach((d, i) => d.setAttribute("aria-current", i === slideAt));
  }
  function playSlides() {
    clearTimeout(slideTimer);
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const paused = still || document.hidden || hero.matches(":hover") || hero.contains(document.activeElement);
    hero.toggleAttribute("data-paused", paused);
    if (!paused) slideTimer = setTimeout(() => { if (hero.offsetParent) showSlide(slideAt + 1); playSlides(); }, SLIDE_MS);
  }
  dots.forEach((d, i) => d.addEventListener("click", () => { showSlide(i); playSlides(); }));
  ["pointerenter", "pointerleave", "focusin", "focusout"].forEach((ev) => hero.addEventListener(ev, () => setTimeout(playSlides, 0)));
  document.addEventListener("visibilitychange", playSlides);
  playSlides();
  $$("[data-win]").forEach((b) => b.addEventListener("click", () => api && api.window(b.dataset.win)));

  // Cửa sổ không viền: tự vẽ mép kéo giãn (độ dời tính bằng điểm ảnh vật lý, gộp theo khung hình).
  $$(".rz").forEach((grip) => {
    grip.addEventListener("pointerdown", (e) => {
      if (!api || e.button !== 0) return;
      e.preventDefault();
      grip.setPointerCapture(e.pointerId);
      const x0 = e.screenX, y0 = e.screenY, dpr = window.devicePixelRatio || 1;
      let pending = null, queued = false;
      api.resize_begin(grip.dataset.edge);
      const flush = () => { queued = false; if (pending) { api.resize_move(pending[0], pending[1]); pending = null; } };
      const move = (ev) => {
        pending = [(ev.screenX - x0) * dpr, (ev.screenY - y0) * dpr];
        if (!queued) { queued = true; requestAnimationFrame(flush); }
      };
      const end = () => {
        grip.removeEventListener("pointermove", move);
        grip.removeEventListener("pointerup", end);
        grip.removeEventListener("pointercancel", end);
      };
      grip.addEventListener("pointermove", move);
      grip.addEventListener("pointerup", end);
      grip.addEventListener("pointercancel", end);
    });
  });

  // ---------- cài đặt: lưu ngay ----------
  const G = window.ChottoGuardian;
  function guardianRender(s) {
    const on = !!s.settings.guardian_enabled;
    $("#gdFlag").hidden = !on;
    $("#gdSwitch").setAttribute("aria-checked", on);
    $("#gdExtra").hidden = !on;
    const hasPin = !!s.guardian?.has_pin;
    $("#gdChange").hidden = !hasPin;
    $("#gdForgot").hidden = !hasPin;
    $$("#gdPolicy button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === (s.settings.guardian_warn_policy || "pin")));
    if (document.activeElement !== $("#gdContact")) $("#gdContact").value = s.settings.guardian_contact || "";
  }

  // Backend trả need_pin cho thay đổi được bảo vệ: hỏi PIN rồi gửi lại kèm PIN. Hủy = {ok: false, cancelled: true}.
  async function withPin(reply, attempt) {
    if (!reply.need_pin) return reply;
    const result = await G.askPin(api, { title: t("g.ask"), attempt });
    return result ? result.reply : { ok: false, cancelled: true };
  }

  // Gói Free: Tầng 2.5 tắt (máy không chạy nó) và nút bị khóa xám; dòng #mlPro + chú thích "i" giải thích vì sao.
  function licenseRender(s) {
    const lic = s.license || { pro: true, sold: true, ml_locked: false };
    buddyOwnUI();                                                // nhân vật tự tạo khóa/mở theo gói
    const ml = $('.switch[data-key="ml_enabled"]');
    if (lic.ml_locked) ml.setAttribute("aria-checked", "false");
    ml.disabled = lic.ml_locked;
    $("#mlPro").hidden = !lic.ml_locked;
    const tip = $('[data-i18n-tip^="tip.ml"]');                  // macOS không bán Pro: chú thích không nhắc tới gói
    tip.dataset.i18nTip = lic.sold ? "tip.mlSold" : "tip.ml";
    tip.dataset.tip = t(tip.dataset.i18nTip);
    tip.setAttribute("aria-label", tip.dataset.tip);
    const plan = $("#tbPlan");                                   // nhãn gói cạnh tên Chotto ở đầu trang
    plan.textContent = t(lic.pro ? "set.planPro" : "set.planFree");
    plan.classList.toggle("pro", !!lic.pro);
    plan.hidden = !lic.sold;
    plan.title = t("tip.plan");
    $("#planCard").hidden = !lic.sold;
    $("#planName").textContent = t(lic.pro ? "set.planPro" : "set.planFree");
    const k = lic.key;                                           // hạn key (chỉ xem: nhập/gỡ ở Chotto Launcher)
    const sub = t(lic.pro ? (lic.paused ? "plan.guardSub" : "plan.proSub") : lic.has_key ? "plan.pausedSub" : "plan.freeSub");
    const until = k ? t(k.forever ? "plan.keyForever" : k.expired ? "plan.keyOver" : k.days_left ? "plan.keyLeft" : "plan.keyToday")
      .replace("{n}", k.days_left).replace("{d}", k.until.split("-").reverse().join("/")) : "";
    $("#planSub").textContent = until ? `${until}. ${sub}` : sub;
  }
  function goPlan() {
    tab("settings");
    $("#planCard").scrollIntoView({ block: "center" });
  }
  $("#tbPlan").addEventListener("click", goPlan);
  $("#tbPlan").addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); goPlan(); } });

  // Đưa các nút gạt về đúng cấu hình đã lưu. Hộp PIN mở lâu thì lượt làm mới định kỳ có thể đã vẽ lại nút theo cấu hình CŨ
  // trong lúc chờ, nên lưu xong phải vẽ lại, không thì nút kẹt ở trạng thái cũ (đã gặp với "Chạy ngầm" khi Guardian bật).
  function syncSwitches() {
    if (!state) return;
    $$(".switch[data-key]").forEach((sw) => {
      const k = sw.dataset.key;
      if (k in state.settings) sw.setAttribute("aria-checked", k === "unknown_source_policy" ? state.settings[k] === "inspect" : !!state.settings[k]);
    });
    $("#bgNote").hidden = state.settings.agent_enabled !== false;
    licenseRender(state);
  }

  async function save(patch, revert) {
    if (!api) return true;
    const request = pendingSave.then(() => api.save(patch));
    pendingSave = request.catch(() => {});
    try {
      const reply = await withPin(await request, (pin) => api.save(patch, pin));
      if (reply.cancelled) { revert(); return false; }
      if (reply.ok) { if (state) { state.settings = reply.settings; syncSwitches(); } toast(t("saved")); return true; }
      revert(); toast(reply.error || t("saveFail"), true);
    } catch (err) {
      revert(); toast(t("saveFail"), true);
    }
    return false;
  }
  let guardianBusy = false;
  $("#gdSwitch").addEventListener("click", async () => {
    if (!api || !state || guardianBusy) return;
    guardianBusy = true;
    try {
      if (state.settings.guardian_enabled) await save({ guardian_enabled: false }, () => {});
      else if (state.guardian && state.guardian.has_pin) await save({ guardian_enabled: true }, () => {});
      else {
        const made = await G.createPin(api, state.settings.guardian_contact);   // lần đầu: PIN + mã khôi phục
        if (made) {
          const reply = await api.save({ guardian_enabled: true, guardian_contact: made.contact }, made.pin);
          toast(reply.ok ? t("g.on") : reply.error || t("saveFail"), !reply.ok);
        }
      }
    } catch (err) {
      toast(t("saveFail"), true);
    } finally {
      guardianBusy = false;
      refresh();
    }
  });
  $$("#gdPolicy button").forEach((b) => b.addEventListener("click", async () => {
    if (b.getAttribute("aria-pressed") === "true") return;
    await save({ guardian_warn_policy: b.dataset.v }, () => {});
    refresh();
  }));
  $("#gdContact").addEventListener("change", async (e) => {
    await save({ guardian_contact: e.target.value.trim() }, () => {});
    e.target.blur();
    refresh();
  });
  $("#gdContact").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); e.target.blur(); } });
  for (const [selector, action, success] of [
    ["#gdChange", G.changePin, "g.changed"],
    ["#gdForgot", G.resetPin, "g.reset"],
  ]) {
    $(selector).addEventListener("click", async () => {
      if (!api || guardianBusy) return;
      guardianBusy = true;
      try {
        if (await action(api)) toast(t(success));
      } finally {
        guardianBusy = false;
      }
    });
  }
  $$(".switch[data-key]").forEach((sw) => sw.addEventListener("click", () => {
    const on = sw.getAttribute("aria-checked") !== "true";
    sw.setAttribute("aria-checked", on);
    const k = sw.dataset.key;
    buddyPlaceUI();
    const showBgNote = () => { $("#bgNote").hidden = $('.switch[data-key="agent_enabled"]').getAttribute("aria-checked") === "true"; };
    showBgNote();
    save({ [k]: k === "unknown_source_policy" ? (on ? "inspect" : "forward") : on }, () => { sw.setAttribute("aria-checked", !on); buddyPlaceUI(); showBgNote(); });
  }));
  // "Trình duyệt mở link": "" = tự động (trình duyệt trước khi cài CHOTTO), còn lại là một trình duyệt đã cài.
  let browsersKey = "";
  function renderBrowsers(s) {
    const list = s.browsers || [];
    const saved = s.settings.browser_pick || "";
    const gone = !!saved && !list.some((b) => b.id === saved);     // đã gỡ: backend tự lùi về tự động, nút "Tự động" sáng
    const pick = gone ? "" : saved;
    $("#browserCard").hidden = !list.length;
    $("#browserGone").hidden = !gone;
    const key = JSON.stringify([list, pick, I18N.lang]);
    if (key === browsersKey) return;                               // không đổi thì khỏi dựng lại DOM
    browsersKey = key;
    const box = $("#browserPick");
    box.innerHTML = [{ id: "", name: t("set.browserAuto") }, ...list].map((b) =>
      `<button type="button" data-id="${esc(b.id)}" aria-pressed="${b.id === pick}">${esc(b.name)}</button>`).join("");
    box.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      const before = box.querySelector("[aria-pressed=true]");
      box.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
      save({ browser_pick: b.dataset.id }, () => box.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === before)));
    }));
  }
  $$("#seconds button").forEach((b) => b.addEventListener("click", () => {
    const before = $("#seconds [aria-pressed=true]");
    $$("#seconds button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    save({ friction_seconds: Number(b.dataset.s) }, () => $$("#seconds button").forEach((x) => x.setAttribute("aria-pressed", x === before)));
  }));
  // lời giải thích (i) gần mép phải: dịch hộp sang trái cho khỏi tràn ra ngoài cửa sổ (210 px + lề 24 px)
  const fitTip = (e) => {
    const t = e.target.closest && e.target.closest(".tip");
    if (!t || t.closest(".tile")) return;
    const left = t.getBoundingClientRect().left - 8;
    const width = t.classList.contains("buddy-tipwide") ? 290 : 234;      // khớp max-width của ::after (app.html)
    t.style.setProperty("--tip-dx", Math.min(0, document.documentElement.clientWidth - 12 - (left + width)) + "px");
  };
  document.addEventListener("mouseover", fitTip);
  document.addEventListener("focusin", fitTip);
  $$("#buddyStartup button").forEach((b) => b.addEventListener("click", () => {
    const before = $("#buddyStartup [aria-pressed=true]");
    $$("#buddyStartup button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    save({ mascot_startup: b.dataset.v }, () => $$("#buddyStartup button").forEach((x) => x.setAttribute("aria-pressed", x === before)));
  }));
  // thanh kéo của nhân vật: kéo thì cập nhật số ngay, thả tay mới lưu (agent đọc lại và áp ngay, không cần khởi động lại)
  function slider(id, key, fallback, label) {
    const input = $(id);
    const show = (v) => {
      input.value = v;
      input.style.setProperty("--p", `${((input.value - input.min) / (input.max - input.min)) * 100}%`);
      $(`${id}Out`).textContent = label(Number(input.value));
    };
    input.addEventListener("input", () => show(input.value));
    input.addEventListener("change", () => {
      const before = state && state.settings[key] || fallback;
      save({ [key]: Number(input.value) }, () => show(before));
    });
    show(fallback);
    return { input, key, fallback, show };
  }
  const duration = (s) => (s < 60 ? `${s} s` : `${Math.floor(s / 60)} min${s % 60 ? ` ${s % 60} s` : ""}`);
  const SLIDERS = [
    slider("#buddyFps", "mascot_fps", 60, (v) => `${v} fps`),
    slider("#buddySleep", "mascot_sleep_s", 3, duration),
    slider("#buddyRun", "mascot_run_s", 3, duration),
  ];
  async function revealPreference(button, apply, fromPointer) {
    if (activeReveal) await activeReveal.finished.catch(() => {});
    if (!fromPointer || !document.startViewTransition || matchMedia("(prefers-reduced-motion: reduce)").matches) {
      apply();
      return;
    }

    const { left, top, width, height } = button.getBoundingClientRect();
    const x = left + width / 2, y = top + height / 2;
    const origin = `${x}px ${y}px`;
    const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    // Chỉ loang bằng clip-path trên ảnh chụp (GPU lo). Bản cũ 1,6 giây + vòng mực vẽ bằng biến CSS phải tô lại cả cửa sổ
    // mỗi khung trên luồng chính, nên đổi theme/ngôn ngữ bị giật.
    const transition = document.startViewTransition(apply);
    const cleanup = () => { activeReveal = null; };
    activeReveal = transition;
    transition.ready.then(() => {
      document.documentElement.animate(
        { clipPath: [`circle(0px at ${origin})`, `circle(${radius}px at ${origin})`] },
        { duration: 460, easing: "cubic-bezier(.22, 1, .36, 1)", pseudoElement: "::view-transition-new(root)" }
      );
    }).catch(() => transition.skipTransition());
    transition.finished.then(cleanup, cleanup);
    return transition.updateCallbackDone;
  }

  function bindPreference(button, key, read, apply, first, second) {
    button.addEventListener("click", async (event) => {
      if (button.getAttribute("aria-disabled") === "true") return;
      const before = read();
      const next = before === first ? second : first;
      button.setAttribute("aria-disabled", "true");
      await revealPreference(button, () => apply(next), event.detail > 0);
      const saved = await save({ [key]: next }, () => apply(before));
      button.removeAttribute("aria-disabled");
      if (activeReveal) await activeReveal.finished.catch(() => {});   // dựng lại trang SAU hiệu ứng, không chen vào giữa
      if (saved && key === "ui_language") refresh();
    });
  }
  bindPreference(themeBtn, "ui_theme", () => document.documentElement.dataset.theme, applyTheme, "light", "dark");
  bindPreference(langBtn, "ui_language", () => I18N.lang, applyLanguage, "en", "vi");

  // ---------- nhân vật taskbar: xem trước + tô màu (chotto/web/mascot.js), lưu vào mascot_colors ----------
  // Agent nhận tín hiệu config_changed nên nhân vật trên taskbar đổi màu/ẩn hiện ngay, không cần khởi động lại.
  const BUDDY = { P: null, px: [], cvs: [], cur: null, timer: 0, loading: false, own: [null, null, null, null], msg: "", err: false };
  const validColors = (c) => Array.isArray(c) && c.length === 6 && c.every((x) => /^#[0-9a-f]{6}$/i.test(x));
  function buddyRender() {
    if (!BUDDY.P || !BUDDY.cur) return;
    const key = BUDDY.cur.join();                            // tô màu cả 4 tư thế rất nặng: màu không đổi thì bỏ qua (renderState chạy mỗi lần chuyển tab)
    if (key === BUDDY.drawn) return;
    BUDDY.drawn = key;
    BUDDY.px.forEach((p, n) => {
      const cv = BUDDY.cvs[n], ctx = cv.getContext("2d"), out = ctx.createImageData(p.w, p.h);
      window.CHOTTO_MASCOT.recolor(p.a.data, p.m.data, out.data, BUDDY.cur, BUDDY.P);
      ctx.putImageData(out, 0, 0);
    });
  }
  function buddyMark() {
    if (!BUDDY.cur) return;
    $$("#buddyRows .buddy-sw").forEach((w) => {
      const c = BUDDY.cur[Number(w.dataset.g)].toLowerCase();
      let hit = false;
      $$("button", w).forEach((b) => { const on = b.dataset.c === c; hit = hit || on; b.setAttribute("aria-pressed", on); });
      const lab = $("label", w);
      lab.classList.toggle("on", !hit);
      $("input", w).value = c;
      if (!hit) lab.style.background = c; else lab.style.removeProperty("background");
    });
  }
  function buddyRows() {
    const box = $("#buddyRows");
    if (!BUDDY.P) { box.innerHTML = ""; return; }
    box.innerHTML = BUDDY.P.default.map((def, g) => {
      const name = esc(t(`buddy.g${g}`));
      const sw = [def].concat(BUDDY.P.swatches[g]).map((c, i) =>
        `<button style="background:${esc(c)}" data-c="${esc(c.toLowerCase())}" aria-pressed="false" title="${i ? esc(c) : esc(t("buddy.default"))}"
          aria-label="${name}: ${i ? esc(c) : esc(t("buddy.default"))}"></button>`).join("");
      return `<div class="buddy-row"><span>${name}</span><div class="buddy-sw" data-g="${g}">${sw}`
        + `<label title="${esc(t("buddy.pick"))}"><input type="color" aria-label="${name}: ${esc(t("buddy.pick"))}"></label></div></div>`;
    }).join("");
    $$("#buddyRows .buddy-sw").forEach((w) => {
      const g = Number(w.dataset.g);
      $$("button", w).forEach((b) => b.addEventListener("click", () => buddySet(g, b.dataset.c)));
      $("input", w).addEventListener("input", (e) => buddySet(g, e.target.value.toLowerCase(), 150));
    });
    $$("#buddyStage figcaption").forEach((f, n) => { f.textContent = t(`buddy.p${n}`); });
    buddyMark();
    buddyOwnUI();
  }
  function buddySave(delay = 0) {                            // ô màu mẫu/Ngẫu nhiên/Đặt lại: lưu ngay; kéo bảng chọn màu: gộp 150 ms
    clearTimeout(BUDDY.timer);
    const run = () => {
      BUDDY.timer = 0;
      const before = state && state.settings.mascot_colors;
      save({ mascot_colors: BUDDY.cur.slice() }, () => { if (validColors(before)) { BUDDY.cur = before.slice(); buddyRender(); buddyMark(); } });
    };
    if (delay > 0) BUDDY.timer = setTimeout(run, delay);
    else run();                                              // gửi lệnh lưu TRƯỚC khi vẽ lại bản xem trước (vẽ tốn vài chục ms)
  }
  function buddySet(g, c, delay = 0) {
    if (!BUDDY.cur) return;
    BUDDY.cur[g] = c;
    buddySave(delay);
    buddyRender(); buddyMark();
  }
  function buddySync(s) {
    $("#buddyNote").hidden = s.mascot_supported !== false;
    const unNote = $(".uninstall-note"); if (unNote) unNote.hidden = !s.uninstall_opens_browser;
    if (BUDDY.timer) return;                                 // đang chờ lưu: giữ màu người dùng vừa chọn
    const colors = validColors(s.settings.mascot_colors) ? s.settings.mascot_colors : (BUDDY.P && BUDDY.P.default);
    if (!colors) return;
    BUDDY.cur = colors.map((c) => c.toLowerCase());
    buddyRender(); buddyMark();
    buddyOwnUI();
  }
  // giải mã ảnh ngoài luồng chính (decode) rồi mới vẽ: không chặn khung hình
  const loadImg = (src) => { const i = new Image(); i.decoding = "async"; i.src = src; return i.decode().then(() => i); };
  function pixels(img) {
    const c = document.createElement("canvas");
    c.width = img.width; c.height = img.height;
    const x = c.getContext("2d", { willReadFrequently: true });   // canvas CPU: getImageData không phải chờ đọc ngược từ GPU (~70 ms/lần trước đây)
    x.drawImage(img, 0, 0);
    return x.getImageData(0, 0, img.width, img.height);
  }
  async function buddyLoad() {
    if (BUDDY.P || BUDDY.loading) return;
    BUDDY.loading = true;
    try {
      let data;
      if (api && api.mascot) data = await api.mascot();
      else {                                                 // ?demo: đọc thẳng file (cần máy chủ http cục bộ để đọc được điểm ảnh)
        const palette = await (await fetch("../mascot/assets/palette.json")).json();
        data = { ok: true, palette, poses: [0, 1, 2, 3].map((n) => ({ img: `../mascot/assets/pose_${n}.png`, mask: `../mascot/assets/mask_${n}.png` })) };
      }
      if (!data || !data.ok) throw new Error("no assets");
      const pairs = await Promise.all(data.poses.map((p) => Promise.all([loadImg(p.img), loadImg(p.mask)])));
      const stage = $("#buddyStage");
      stage.innerHTML = "";
      BUDDY.px = pairs.map(([img, mask]) => ({ a: pixels(img), m: pixels(mask), w: img.width, h: img.height }));
      BUDDY.cvs = pairs.map(([img], n) => {
        const fig = document.createElement("figure"), cv = document.createElement("canvas");
        cv.width = img.width; cv.height = img.height;
        cv.setAttribute("aria-hidden", "true");
        fig.append(cv, document.createElement("figcaption"));
        stage.append(fig);
        return cv;
      });
      BUDDY.P = data.palette;
      if (Array.isArray(data.custom)) BUDDY.own = data.custom;
      if (state) state.mascot_supported = data.supported !== false;
      buddyRows();
      if (state) buddySync(state);
    } catch (err) {
      $("#buddyStage").hidden = true;                        // không có asset: vẫn bật/tắt được, chỉ thiếu phần xem trước
    } finally {
      BUDDY.loading = false;
    }
  }
  function buddyRandom() {
    if (!BUDDY.P) return;
    BUDDY.cur = BUDDY.P.default.map((def, g) => { const l = [def].concat(BUDDY.P.swatches[g]); return l[Math.floor(Math.random() * l.length)]; });
    buddySave();
    buddyRender(); buddyMark();
  }
  function buddyReset() {
    if (!BUDDY.P) return;
    BUDDY.cur = BUDDY.P.default.slice();
    buddySave();
    buddyRender(); buddyMark();
  }
  // ---------- nhân vật tự tạo: 4 ảnh tách nền (chotto/mascot/custom.py), bật bằng mascot_custom ----------
  function buddyOwnUI() {
    const locked = !!(state && state.license && state.license.mascot_locked);     // gói Free: chỉ nhân vật Chotto
    const kind = state && state.settings.mascot_custom && !locked ? "custom" : "chotto";
    segMark("#buddyKind", kind);
    const own = $('#buddyKind [data-v="custom"]');
    own.disabled = locked;
    $("#buddyPro").hidden = !locked;
    $(".buddy-look").dataset.kind = kind;
    $("#buddyOwn").hidden = kind !== "custom";
    const slots = $("#buddySlots");
    slots.innerHTML = BUDDY.own.map((src, n) => {
      const pose = t(`buddy.p${n}`);
      return `<figure><button type="button" class="buddy-slot${src ? " has" : ""}" data-n="${n}" aria-label="${esc(t("buddy.ownPick", { pose }))}">`
        + (src ? `<img src="${esc(src)}" alt="">` : '<span aria-hidden="true">+</span>') + `</button><figcaption>${esc(pose)}</figcaption></figure>`;
    }).join("");
    $$(".buddy-slot", slots).forEach((b) => b.addEventListener("click", () => buddyPick(Number(b.dataset.n), b)));
    const missing = BUDDY.own.filter((x) => !x).length;
    const msg = $("#buddyOwnMsg");
    msg.textContent = BUDDY.msg || (missing ? t("buddy.ownNeed", { n: missing }) : t("buddy.ownReady"));
    msg.classList.toggle("err", BUDDY.err);
    $("#buddyClear").disabled = missing === 4;
  }
  async function buddyPick(n, btn) {
    if (!api || !api.mascot_custom_pick || btn.getAttribute("aria-busy") === "true") return;
    btn.setAttribute("aria-busy", "true");
    try {
      const r = await api.mascot_custom_pick(n);
      if (r && r.cancel) return;
      BUDDY.err = !(r && r.ok);
      BUDDY.msg = BUDDY.err ? t(`buddy.err.${(r && r.error) || "failed"}`) : "";
      if (r && r.custom) BUDDY.own = r.custom;
    } finally {
      buddyOwnUI();
    }
  }
  $$("#buddyKind button").forEach((b) => b.addEventListener("click", () => {
    const on = b.dataset.v === "custom";
    if (!state || Boolean(state.settings.mascot_custom) === on || (on && state.license && state.license.mascot_locked)) return;
    state.settings.mascot_custom = on;
    BUDDY.msg = ""; BUDDY.err = false;
    buddyOwnUI();
    save({ mascot_custom: on }, () => { state.settings.mascot_custom = !on; buddyOwnUI(); });
  }));
  $("#buddyClear").addEventListener("click", async () => {
    if (!api || !api.mascot_custom_clear) return;
    const r = await api.mascot_custom_clear();
    if (r && r.custom) BUDDY.own = r.custom;
    BUDDY.msg = ""; BUDDY.err = false;
    buddyOwnUI();
  });

  // "Chọn vị trí": agent cho kéo nhân vật bằng chuột; chỉ dùng được khi nhân vật đang hiện và đã bật "cố định".
  let placing = false;
  const switchOn = (key) => { const sw = $(`.switch[data-key="${key}"]`); return !!sw && sw.getAttribute("aria-checked") === "true"; };
  function buddyPlaceUI() {
    const ok = switchOn("mascot_enabled") && switchOn("mascot_pinned") && (!state || state.mascot_supported !== false);
    if (!ok && placing) { placing = false; if (api && api.mascot_place) api.mascot_place(false); }
    const open = switchOn("mascot_enabled") && (!state || state.mascot_supported !== false);
    const fold = $("#buddyFold");
    fold.dataset.open = open;
    fold.inert = !open;                      // thu lại thì không focus/bấm được các nút bên trong
    const btn = $("#buddyPlace");
    btn.disabled = !ok;
    btn.setAttribute("aria-pressed", placing);
    btn.textContent = t(placing ? "buddy.placeDone" : "buddy.placeBtn");
    $("#buddyPlaceHint").classList.toggle("on", placing);
  }
  $("#buddyPlace").addEventListener("click", () => {
    placing = !placing;
    if (api && api.mascot_place) api.mascot_place(placing);
    buddyPlaceUI();
  });
  $("#buddyRandom").addEventListener("click", buddyRandom);
  $("#buddyReset").addEventListener("click", buddyReset);

  // ---------- hỏi đáp của nhân vật: Miễn phí | API riêng (khóa mã hóa DPAPI phía Python) | AI Local (llama.cpp) ----------
  // Khóa API không bao giờ quay về đây: Python chỉ trả has_api_key. AI Local: tải chạy nền ở Python, trang hỏi lại mỗi 500 ms.
  const AI = { poll: 0, wasActive: false };
  const aiOf = () => (state && state.mascot_ai) || { has_api_key: false, presets: {}, local: null };
  function segMark(sel, v) { $$(`${sel} button`).forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === v)); }
  function foldSet(sel, open) { const f = $(sel); f.dataset.open = open; f.inert = !open; }
  function aiRender() {
    if (!state) return;
    const st = state.settings, mode = st.mascot_ai_mode || "free", info = aiOf();
    segMark("#buddyAi", mode);
    foldSet("#byokFold", mode === "byok");
    foldSet("#localFold", mode === "local");
    const prov = st.mascot_byok_provider || "gemini", preset = info.presets[prov] || { url: "", model: "" };
    segMark("#byokProvider", prov);
    $("#byokUrlRow").hidden = prov !== "custom";
    if (document.activeElement !== $("#byokUrl")) $("#byokUrl").value = st.mascot_byok_base_url || "";
    const model = $("#byokModel");
    model.placeholder = preset.model || "model-name";
    if (document.activeElement !== model) model.value = st.mascot_byok_model || "";
    // đã có khóa: ô xanh "✓ Đã lưu khóa ••••abcd" + nút Xóa khóa; ô nhập ghi khóa đang dùng (không bao giờ có khóa thật ở đây)
    const has = !!info.has_api_key, hint = info.api_key_hint || "••••";
    $("#byokKeyState").textContent = t(has ? "buddy.byokSaved" : "buddy.byokNone");
    $("#byokKeyOk").hidden = !has;
    $("#byokKeyOk .buddy-keyok-t").innerHTML = esc(t("buddy.byokSavedAs")).replace("{hint}", `<code>${esc(hint)}</code>`);
    $("#byokKey").placeholder = has ? t("buddy.byokReplacePh", { hint }) : t("buddy.byokKeyPh");
    localRender();
  }
  function localRender() {
    const L = aiOf().local;
    if (!L || !state) return;
    const cur = state.settings.mascot_local_model || "qwen2.5-3b", dl = L.download || {};
    const box = $("#localModel");
    if (box.childElementCount !== L.models.length) {
      box.innerHTML = L.models.map((m) => `<button data-v="${esc(m.id)}" aria-pressed="false">${esc(m.short)}</button>`).join("");
      $$("button", box).forEach((b) => b.addEventListener("click", () => {
        if (b.dataset.v === state.settings.mascot_local_model) return;
        const before = state.settings.mascot_local_model;
        state.settings.mascot_local_model = b.dataset.v;
        localRender();
        save({ mascot_local_model: b.dataset.v }, () => { state.settings.mascot_local_model = before; localRender(); });
      }));
    }
    segMark("#localModel", cur);
    const m = L.models.find((x) => x.id === cur) || L.models[0];
    const gb = (n) => `~${n.toLocaleString(I18N.locale(), { maximumFractionDigits: 1 })} GB`;
    $("#localInfo").innerHTML = `<div><span>${esc(t("buddy.localFormat"))}</span><b>${esc(m.format)} · ${esc(m.quant)}</b></div>`
      + `<div><span>${esc(t("buddy.localSize"))}</span><b>${gb(m.size_gb)}</b></div>`
      + `<div><span>${esc(t("buddy.localRam"))}</span><b>${gb(m.ram_gb)}</b></div>`
      + `<div><span>${esc(t("buddy.localStatus"))}</span><b class="${m.downloaded ? "ok" : ""}">${esc(t(m.downloaded ? "buddy.localReady" : "buddy.localMissing"))}</b></div>`
      + `<p>${esc(m.name)}: ${esc(t(`buddy.localDesc.${m.id}`))}${!L.engine_ready && !m.downloaded ? ` ${esc(t("buddy.localEngine"))}` : ""}</p>`;
    const act = $("#localAct");
    if (dl.active) {
      const pct = dl.total ? Math.floor((dl.done / dl.total) * 100) : 0, mb = (n) => fmt(Math.round(n / 1048576));
      const what = t(dl.phase === "engine" ? "buddy.localPhaseEngine" : "buddy.localPhaseModel");
      const mine = dl.model === m.id ? "" : ` (${esc((L.models.find((x) => x.id === dl.model) || {}).short || dl.model)})`;
      act.innerHTML = `<div class="buddy-prog" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="--p:${pct}%"></i></div>`
        + `<small>${esc(what)}${mine}: ${dl.total ? `${pct}% · ${mb(dl.done)} / ${mb(dl.total)} MB` : esc(t("buddy.localStarting"))}</small>`
        + `<button class="btn btn--secondary" id="localCancel">${esc(t("buddy.localCancel"))}</button>`;
      $("#localCancel").onclick = async () => { if (api) aiLocal(await api.local_ai_cancel()); };
    } else if (m.downloaded) {
      act.innerHTML = `<button class="link-danger" id="localDelete">${esc(t("buddy.localDelete"))}</button>`;
      $("#localDelete").onclick = async () => {
        if (!api || !(await ask("delmodel"))) return;
        const r = await api.local_ai_delete(m.id);
        aiLocal(r);
        toast(t(r.ok ? "buddy.localDeleted" : "saveFail"), !r.ok);
      };
    } else {
      act.innerHTML = `<button class="btn btn--secondary" id="localDownload"${L.supported === false ? " disabled" : ""}>${esc(t("buddy.localDownload"))}</button>`;
      $("#localDownload").onclick = async () => { if (api) { aiLocal(await api.local_ai_download(m.id)); aiWatch(); } };
    }
  }
  function aiLocal(status) {
    if (!state || !status || !status.models) return;
    state.mascot_ai = Object.assign({}, aiOf(), { local: status });
    const dl = status.download || {};
    if (AI.wasActive && !dl.active) toast(dl.error ? t(`buddy.localErr.${dl.error}`) : t("buddy.localDone"), !!dl.error && dl.error !== "cancelled");
    AI.wasActive = !!dl.active;
    localRender();
  }
  function aiWatch() {                         // hỏi lại tiến trình tải cho tới khi xong
    clearInterval(AI.poll);
    AI.poll = setInterval(async () => {
      if (!api) return clearInterval(AI.poll);
      const s = await api.local_ai_status();
      aiLocal(s);
      if (!s.download || !s.download.active) clearInterval(AI.poll);
    }, 500);
  }
  function segSave(sel, key, after) {
    $$(`${sel} button`).forEach((b) => b.addEventListener("click", () => {
      const before = state ? state.settings[key] : null;
      if (b.dataset.v === before) return;
      if (state) state.settings[key] = b.dataset.v;
      aiRender();
      if (after) after(b.dataset.v);
      save({ [key]: b.dataset.v }, () => { if (state) state.settings[key] = before; aiRender(); });
    }));
  }
  segSave("#buddyAi", "mascot_ai_mode", (v) => { if (v === "local" && api) api.local_ai_status().then(aiLocal); });
  segSave("#byokProvider", "mascot_byok_provider");
  const URL_OK = /^(https:\/\/[^\s/?#]+|http:\/\/(127\.0\.0\.1|localhost|\[::1\])(:\d+)?)(\/[^\s?#]*)?$/;
  $("#byokUrl").addEventListener("change", (e) => {
    const v = e.target.value.trim().replace(/\/+$/, "");
    if (v && !URL_OK.test(v)) { toast(t("buddy.byokUrlBad"), true); return; }
    const before = state ? state.settings.mascot_byok_base_url : "";
    save({ mascot_byok_base_url: v }, () => { e.target.value = before; });
  });
  $("#byokModel").addEventListener("change", (e) => {
    const before = state ? state.settings.mascot_byok_model : "";
    save({ mascot_byok_model: e.target.value.trim() }, () => { e.target.value = before; });
  });
  $("#byokShow").addEventListener("click", (e) => {
    const k = $("#byokKey"), show = k.type === "password";
    k.type = show ? "text" : "password";
    e.currentTarget.textContent = t(show ? "buddy.byokHide" : "buddy.byokShow");
  });
  async function saveKey(value) {
    if (!api) return;
    const k = $("#byokKey");
    try {
      const r = await api.byok_save_key(value);
      if (!r.ok) { toast(r.error || t("saveFail"), true); return; }
      k.value = "";                                   // không giữ khóa trong trang; ô xanh bên dưới cho biết đã lưu khóa nào
      k.type = "password";
      $("#byokShow").textContent = t("buddy.byokShow");
      if (state) state.mascot_ai = Object.assign({}, aiOf(), { has_api_key: r.has_api_key, api_key_hint: r.api_key_hint });
      aiRender();
      toast(t(value ? "buddy.byokKeyOk" : "buddy.byokKeyGone"));
    } catch (err) { toast(t("saveFail"), true); }
  }
  $("#byokSave").addEventListener("click", () => {
    const value = $("#byokKey").value.trim();
    if (!value) { $("#byokKey").focus(); toast(t("buddy.byokKeyPh"), true); return; }   // ô trống không còn là "xóa": dùng nút Xóa khóa
    saveKey(value);
  });
  $("#byokRemove").addEventListener("click", async () => { if (await ask("delkey")) saveKey(""); });
  $("#byokKey").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); $("#byokSave").click(); } });

  // Hộp xác nhận tự vẽ: mặc định focus vào "Giữ lại"; Esc hoặc bấm ra ngoài = hủy.
  // ``kind`` là tiền tố khóa i18n, hoặc { title, body, yes, no } chữ có sẵn (vd. từ messages.py).
  function ask(kind = "confirm") {
    const box = $("#sheet"), yes = $("#sheetYes"), no = $("#sheetNo");
    const text = typeof kind === "object" ? kind : { title: t(`${kind}.title`), body: t(`${kind}.body`), yes: t(`${kind}.yes`) };
    $("#sheetT").textContent = text.title;
    $("#sheetP").textContent = text.body;
    yes.textContent = text.yes;
    no.textContent = text.no || t("confirm.keep");
    return new Promise((resolve) => {
      const done = (value) => {
        box.removeAttribute("data-open");
        document.removeEventListener("keydown", onKey, true);
        resolve(value);
      };
      const onKey = (e) => { if (e.key === "Escape") { e.preventDefault(); done(false); } };
      yes.onclick = () => done(true);
      no.onclick = () => done(false);
      box.onclick = (e) => { if (e.target === box) done(false); };
      document.addEventListener("keydown", onKey, true);
      box.setAttribute("data-open", "");
      no.focus();
    });
  }
  // ---------- đẩy lên Cây Canh Gác (tab Nhật ký) ----------
  // Chọn theo tên miền: tick một dòng = chọn mọi dòng đủ điều kiện của tên miền đó (đẩy lên thì nhật ký của nó bị xóa hết).
  const picked = new Set();
  function syncPicks() {
    const boxes = $$("#recentFull input[data-host]");
    const alive = new Set(boxes.filter((b) => !b.disabled).map((b) => b.dataset.host));
    [...picked].forEach((h) => { if (!alive.has(h)) picked.delete(h); });
    boxes.forEach((b) => { b.checked = !b.disabled && picked.has(b.dataset.host); });
    const btn = $("#pushBtn");
    if (btn && !running.has("push")) {
      btn.disabled = !picked.size;
      btn.textContent = picked.size ? t("log.pushN", { n: picked.size }) : t("log.push");
    }
  }
  $("#recentFull").addEventListener("change", (e) => {
    const box = e.target.closest("input[data-host]");
    if (!box || box.disabled) return;
    if (box.checked) picked.add(box.dataset.host); else picked.delete(box.dataset.host);
    syncPicks();
  });
  $("#pushBtn").addEventListener("click", async () => {
    if (!api || running.has("push") || !picked.size) return;
    const btn = $("#pushBtn");
    running.add("push");
    btn.disabled = true;
    try {
      const prep = await api.push_prepare([...picked]);              // chưa gửi gì: chỉ kiểm và lấy chữ hộp xác nhận
      if (!prep.ok) { toast(prep.message || t("saveFail"), true, 7000); return; }
      if (!(await ask({ title: prep.title, body: prep.body, yes: prep.yes, no: prep.no }))) {
        await api.push_cancel();                                     // Hủy: không gửi, không xóa gì
        return;
      }
      btn.textContent = t("act.busy");
      const reply = await withPin(await api.push(prep.token), (pin) => api.push(prep.token, pin));
      if (reply.cancelled) { await api.push_cancel(); return; }
      if (reply.message) toast(reply.message, !reply.ok, 9000);
      if (reply.accepted) picked.clear();
    } catch (err) {
      toast(t("saveFail"), true);
    } finally {
      running.delete("push");
      syncPicks();
      refresh().catch(() => {});
    }
  });

  $("#pushReset").addEventListener("click", async () => {
    if (!api) return;
    try { await api.push_reset_device(); toast(t("log.pushResetOk")); } catch (err) { toast(t("saveFail"), true); }
  });

  // ---------- tác vụ ----------
  async function runAction(name, button) {
    if (!api || running.has(name)) return;
    if (name === "uninstall" && !(await ask("confirm"))) return;
    if (name === "clear_log" && !(await ask("clear"))) return;
    if (running.has(name)) return;
    running.add(name);
    const label = button ? button.textContent : "";
    if (button) { button.disabled = true; button.textContent = t("act.busy"); }
    try {
      const reply = await withPin(await api.action(name), (pin) => api.action(name, pin));
      if (reply.message) toast(reply.message, !reply.ok);
    } catch (err) {
      toast(t("saveFail"), true);
    } finally {
      running.delete(name);
      if (button) { button.disabled = false; button.textContent = button.dataset.i18n ? t(button.dataset.i18n) : label; }
      refresh().catch(() => {});
      if (name === "install" || name === "uninstall") watchHandler();
    }
  }
  // Hệ điều hành hỏi xác nhận trong cửa sổ riêng (Windows: chọn cho HTTP và HTTPS; macOS: hộp thoại): hỏi lại trạng thái
  // tới khi đổi, tối đa 90 giây. Lần hỏi lỗi vẫn tính vào hạn chót (không hỏi mãi).
  let handlerWatch = 0;
  function watchHandler() {
    clearInterval(handlerWatch);
    const before = state && state.default_handler;
    const deadline = Date.now() + 90000;                       // hạn chót theo đồng hồ, không theo số lần hỏi xong
    let inFlight = false;
    const timer = setInterval(async () => {
      if (inFlight) return;                                    // mỗi lúc chỉ một lần hỏi
      inFlight = true;
      try { await refresh(); } catch (err) { /* thử lại ở nhịp sau */ } finally { inFlight = false; }
      if (Date.now() >= deadline || (state && state.default_handler !== before)) clearInterval(timer);
    }, 1000);
    handlerWatch = timer;                                      // bộ hẹn giờ cũ chỉ tự dừng chính nó
  }
  $$("[data-action]").forEach((b) => b.addEventListener("click", () => runAction(b.dataset.action, b)));
  $("#guardInstall").addEventListener("click", (e) => runAction("install", e.currentTarget));

  // ---------- kiểm tra link ----------
  function renderCheck(r) {
    const out = $("#checkResult");
    out.hidden = false;
    if (!r.ok) {
      out.innerHTML = `<div class="top"><span class="chip warn">${esc(t("check.fail"))}</span><b>${esc(r.error || t("check.error"))}</b></div>`;
    } else if (r.level === "SAFE") {
      out.innerHTML = `${verdictHTML("ok", t("check.safe"), r.domain, r.score)}
        <div class="compare" style="margin-top:0;padding-top:0;border:0">${okIcon}<span>${esc(t("check.safeText"))}</span></div>`;
    } else {
      const v = r.view;
      const warn = v.level === "WARN";
      out.innerHTML = `${verdictHTML(warn ? "warn" : "high", t(warn ? "check.suspicious" : "check.danger"), v.title, v.score)}
        <div class="parts">${partsHTML(v.parts)}</div>${officialHTML(v)}
        ${v.tiers ? `<p><strong>${esc(v.tiers)}</strong></p>` : ""}
        ${v.reasons.length ? `<ul>${v.reasons.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}`;
    }
  }
  $("#checkForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const url = $("#checkInput").value.trim();
    if (!url || !api) return;
    const out = $("#checkResult");
    out.hidden = false;
    out.innerHTML = `<p class="busy">${esc(t("check.busy"))}</p>`;
    $("#checkBtn").disabled = true;
    try {
      lastCheck = await api.check(url);
    } catch (err) {
      lastCheck = { ok: false, error: t("check.error") };
    } finally {
      $("#checkBtn").disabled = false;
    }
    renderCheck(lastCheck);
  });

  // ---------- khởi động ----------
  const now = Date.now() / 1000;
  const DEMO = {
    browsers: [{ id: "Google Chrome", name: "Google Chrome" }, { id: "Microsoft Edge", name: "Microsoft Edge" }, { id: "Coc Coc", name: "Cốc Cốc" }],
    default_handler: !location.search.includes("off"), blacklist_text: location.search.includes("vi") ? "Danh sách lừa đảo cập nhật lúc 07:42 hôm nay" : "Scam list updated at 07:42 today",
    guardian: { has_pin: location.search.includes("guard"), locked_for: 0 },
    ml_available: !location.search.includes("noml"),
    license: { pro: !location.search.includes("free"), has_key: !location.search.includes("free"), ml_locked: location.search.includes("free"), mascot_locked: location.search.includes("free"), sold: !location.search.includes("nosale") },
    background_toggle: true,
    settings: { browser_pick: location.search.includes("gone") ? "Vivaldi" : "", guardian_enabled: location.search.includes("guard"), guardian_warn_policy: "pin", guardian_contact: "", agent_enabled: !location.search.includes("nobg"), tier3_enabled: true, ml_enabled: true, ai_advice: true, log_decisions: true, unknown_source_policy: "forward", friction_seconds: 5,
      ui_language: location.search.includes("vi") ? "vi" : "en",
      ui_theme: new URLSearchParams(location.search).get("theme") === "dark" ? "dark" : "light",
      mascot_enabled: true, mascot_startup: "login", mascot_fps: 60, mascot_sleep_s: 3, mascot_run_s: 3, mascot_pinned: false, mascot_colors: ["#3c3840", "#503065", "#f8d5c0", "#342928", "#25242b", "#bc8e3f"],
      mascot_ai_mode: /ai=(free|byok|local)/.test(location.search) ? location.search.match(/ai=(\w+)/)[1] : "local",
      mascot_byok_provider: "gemini", mascot_byok_base_url: "", mascot_byok_model: "", mascot_local_model: "qwen2.5-3b" },
    mascot_ai: { has_api_key: location.search.includes("key"), api_key_hint: "••••x7Qa", presets: { gemini: { url: "", model: "gemini-3.5-flash-lite" }, openai: { url: "", model: "gpt-5-mini" },
      deepseek: { url: "", model: "deepseek-flash" }, custom: { url: "", model: "" } },
      local: { supported: true, engine_ready: false, download: { active: location.search.includes("dl"), model: "qwen2.5-3b", phase: "model", done: 880803840, total: 1929903264, error: "" },
        models: [["qwen2.5-0.5b", "Qwen2.5-0.5B-Instruct", "Qwen 0.5B", 0.4, 1, false], ["qwen2.5-1.5b", "Qwen2.5-1.5B-Instruct", "Qwen 1.5B", 1.1, 2, true],
          ["qwen2.5-3b", "Qwen2.5-3B-Instruct", "Qwen 3B", 2, 3.5, false], ["gemma-2-2b", "Gemma-2-2B-it", "Gemma 2B", 1.6, 3, false]]
          .map(([id, name, short, size_gb, ram_gb, downloaded]) => ({ id, name, short, format: "GGUF", quant: "Q4_K_M", size_gb, ram_gb, downloaded })) } },
    summary: { total: 128, safe: 121, warned: 7, closed: 6, blocked: 2 },
    recent: [
      { ts: now - 3600, host: "xacthuc-tk.top", level: "BLOCKED", decision: "cancel" },
      { ts: now - 90000, host: "shopee-khuyenmai247.com", level: "HIGH", decision: "cancel" },
      { ts: now - 95000, host: "vnexpress.net", level: "SAFE", decision: "auto_open" },
      { ts: now - 200000, host: "bit.ly", level: "WARN", decision: "proceed" },
    ],
  };
  // ---------- tour hướng dẫn lần đầu: làm tối màn hình, khoét sáng đúng chỗ đang giới thiệu, bong bóng chữ bên cạnh ----------
  // Xem xong hoặc bỏ qua thì lưu ui_tour_done (localStorage của pywebview không giữ qua lần mở sau). Menu cạnh tên app có nút xem lại.
  // tab: tab phải bật trước khi chỉ vào (mục ở thanh bên thì tự suy ra từ data-tab; mục trên thanh trên cùng ở lại tab đang mở)
  const TOUR = [
    { sel: '[data-tab="home"]', key: "home" },
    { sel: "#appMenuBtn", key: "menu", tab: "home" },
    { sel: '[data-tab="check"]', key: "check" },
    { sel: "#checkForm", key: "checkField", tab: "check" },
    { sel: '[data-tab="log"]', key: "log" },
    { sel: '[data-pane="log"] .list', key: "logList", tab: "log" },
    { sel: '[data-tab="guide"]', key: "guide" },
    { sel: '[data-pane="guide"] .guide-step', key: "guideStep", tab: "guide" },
    { sel: '[data-tab="guardian"]', key: "guardian" },
    { sel: "#gdGroup", key: "guardianCard", tab: "guardian" },
    { sel: '[data-tab="mascot"]', key: "mascot" },
    { sel: ".buddy-look", key: "mascotLook", tab: "mascot" },
    { sel: '[data-tab="settings"]', key: "settings" },
    { sel: "#setInstall", key: "setInstall", tab: "settings" },
    { sel: '[data-pane="settings"] .group', key: "setPrivacy", tab: "settings" },
    { sel: null, key: "done" },
  ];
  const tourEl = { root: null, hole: null, pop: null, i: 0, last: null };
  const visible = (el) => { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  function tourStart() {
    setMenu(false);
    if (!tourEl.root) {
      const root = document.createElement("div");
      root.className = "tour";
      root.innerHTML = '<div class="tour-hole" aria-hidden="true"></div><div class="tour-pop" role="dialog" aria-modal="true" aria-labelledby="tourT" tabindex="-1">'
        + '<div class="tour-bar" id="tourBar"></div><h2 id="tourT"></h2><p id="tourD"></p>'
        + '<div class="tour-act"><button type="button" class="tour-skip" id="tourSkip"></button><span></span>'
        + '<button type="button" class="btn btn--secondary" id="tourBack"></button><button type="button" class="btn btn--primary" id="tourNext"></button></div></div>';
      document.body.append(root);
      Object.assign(tourEl, { root, hole: $(".tour-hole", root), pop: $(".tour-pop", root) });
      $("#tourSkip").addEventListener("click", () => tourEnd());
      $("#tourBack").addEventListener("click", () => tourGo(tourEl.i - 1, -1));
      $("#tourNext").addEventListener("click", () => (tourEl.i >= TOUR.length - 1 ? tourEnd(true) : tourGo(tourEl.i + 1, 1)));
      // Esc đóng tour dù focus đang ở đâu (bắt ở document, trước các phần khác của trang).
      document.addEventListener("keydown", (e) => {
        if (e.key !== "Escape" || tourEl.root.hidden || !document.documentElement.classList.contains("touring")) return;
        if (root.contains(e.target)) return;                       // trong bong bóng: để trình nghe của root xử lý
        e.preventDefault();
        e.stopPropagation();
        tourEnd();
      }, true);
      root.addEventListener("keydown", (e) => {
        if (e.key === "Escape") tourEnd();
        else if (e.key === "ArrowRight") $("#tourNext").click();
        else if (e.key === "ArrowLeft" && tourEl.i > 0) $("#tourBack").click();
        else if (e.key === "Tab") {                              // giữ focus trong bong bóng
          const f = $$("button", tourEl.pop).filter((b) => !b.hidden), a = f[0], z = f[f.length - 1];
          if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
          else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
        }
      });
      window.addEventListener("resize", () => { if (!tourEl.root.hidden) tourPlace(); });
    }
    tourEl.last = document.activeElement;
    tourEl.root.hidden = false;
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) tourEl.root.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 220, easing: "ease-out" });
    document.documentElement.classList.add("touring");
    tourGo(0, 1);
  }
  const paneOf = (step) => step.tab || ((/data-tab="(\w+)"/.exec(step.sel || "") || [])[1]);
  // phần tử bị ẩn vì lý do khác ngoài "tab chưa mở" (thẻ đã đóng, cửa sổ thấp...) thì bỏ qua bước đó
  const usable = (el) => !!el && !el.closest("[hidden]:not([data-pane])") && getComputedStyle(el).display !== "none";
  const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  function tourGo(i, dir) {
    while (i > 0 && i < TOUR.length - 1 && TOUR[i].sel && !usable($(TOUR[i].sel))) i += dir;
    tourEl.i = Math.max(0, Math.min(i, TOUR.length - 1));
    const step = TOUR[tourEl.i], at = tourEl.i;
    // giới thiệu tab nào thì BẬT tab đó; chỉ chuyển khi khác tab đang mở (khỏi chạy lại hiệu ứng trượt)
    const want = paneOf(step), cur = $("[data-tab][aria-current]");
    const moved = !!want && (!cur || cur.dataset.tab !== want);
    if (moved) { tab(want); $(".main").scrollTop = 0; }
    const n = TOUR.length - 1;
    const bar = $("#tourBar");
    bar.innerHTML = step.sel ? Array.from({ length: n }, (_, k) => `<i class="${k < at ? "on" : k === at ? "now" : ""}"></i>`).join("") : "";
    bar.setAttribute("role", "img");
    bar.setAttribute("aria-label", step.sel ? `${at + 1} / ${n}` : "");
    $("#tourT").textContent = t(`tour.${step.key}.t`);
    $("#tourD").textContent = t(`tour.${step.key}.d`);
    $("#tourSkip").textContent = t("tour.skip");
    $("#tourSkip").hidden = !step.sel;
    $("#tourBack").textContent = t("tour.back");
    $("#tourBack").hidden = at === 0;
    $("#tourNext").textContent = t(step.sel ? (at === 0 ? "tour.start" : "tour.next") : "tour.go");
    const show = () => {
      if (tourEl.i !== at || tourEl.root.hidden) return;
      const target = step.sel && $(step.sel);
      if (target && target.closest(".main")) target.scrollIntoView({ block: "nearest", inline: "nearest" });
      tourPlace();
      tourEl.pop.style.visibility = "";
      if (!reduced()) tourEl.pop.animate([{ opacity: 0, transform: "scale(.96)" }, { opacity: 1, transform: "none" }], { duration: 200, easing: "cubic-bezier(.23, 1, .32, 1)" });
      $("#tourNext").focus({ preventScroll: true });
      // mục thanh bên vừa chọn phóng to dần: đo lại khi xong để khung ôm vừa (chỉnh vài px, không thấy khựng)
      setTimeout(() => { if (tourEl.i === at && !tourEl.root.hidden) tourPlace(); }, 360);
    };
    // Khung sáng đi CÙNG LÚC với hiệu ứng chuyển tab (cùng .34s, cùng đường cong): không chờ trang trượt xong.
    // tourPlace tự trừ đoạn dịch 8px của trang đang trượt nên đo ngay vẫn ra vị trí cuối.
    show();
  }
  function tourPlace() {
    const step = TOUR[tourEl.i], target = step.sel && $(step.sel), hole = tourEl.hole, pop = tourEl.pop;
    const W = document.documentElement.clientWidth, H = document.documentElement.clientHeight, gap = 14, pad = 6, edge = 12;
    pop.classList.toggle("center", !target);
    if (!target) {                                                   // bước cuối: bong bóng giữa màn hình, khoét về 0
      hole.style.cssText = `left:${W / 2}px;top:${H / 2}px;width:0;height:0`;
      pop.style.left = `${(W - pop.offsetWidth) / 2}px`; pop.style.top = `${(H - pop.offsetHeight) / 2}px`;
      pop.dataset.side = "";
      return;
    }
    const b = target.getBoundingClientRect();
    // trang vừa chuyển đang trượt lên 8px (zRise trong zeno.css): trừ phần dịch đó để khung tới thẳng vị trí cuối
    const pane = target.closest("[data-pane]");
    const shift = pane ? new DOMMatrixReadOnly(getComputedStyle(pane).transform).m42 : 0;
    const r = { left: b.left, right: b.right, top: Math.max(b.top - shift, edge), bottom: Math.min(b.bottom - shift, H - edge) };   // thẻ cao hơn màn hình: chỉ khoét phần đang thấy
    r.width = r.right - r.left; r.height = r.bottom - r.top;
    hole.style.cssText = `left:${r.left - pad}px;top:${r.top - pad}px;width:${r.width + 2 * pad}px;height:${r.height + 2 * pad}px`;
    const pw = pop.offsetWidth, ph = pop.offsetHeight, cy = r.top + r.height / 2 - ph / 2, cx = r.left + r.width / 2 - pw / 2;
    // thử lần lượt: phải, dưới, trên, trái; không chỗ nào đủ thì đè lên góc dưới-phải của mục (vẫn thấy được phần lớn mục)
    const fits = {
      right: r.right + pad + gap + pw <= W - edge, bottom: r.bottom + pad + gap + ph <= H - edge,
      top: r.top - pad - gap - ph >= edge, left: r.left - pad - gap - pw >= edge,
    };
    let side = ["right", "bottom", "top", "left"].find((s) => fits[s]) || "inside";
    let x, y;
    if (side === "right") { x = r.right + pad + gap; y = cy; }
    else if (side === "left") { x = r.left - pad - gap - pw; y = cy; }
    else if (side === "bottom") { x = cx; y = r.bottom + pad + gap; }
    else if (side === "top") { x = cx; y = r.top - pad - gap - ph; }
    else { x = r.right - pw - 16; y = r.bottom - ph - 16; side = ""; }
    x = Math.max(edge, Math.min(x, W - pw - edge));
    y = Math.max(edge, Math.min(y, H - ph - edge));
    pop.style.left = `${x}px`; pop.style.top = `${y}px`;
    pop.dataset.side = side;
    const ay = Math.max(16, Math.min(ph - 16, r.top + r.height / 2 - y)), ax = Math.max(16, Math.min(pw - 16, r.left + r.width / 2 - x));
    // mũi nhọn chỉ đúng tâm mục được giới thiệu dù bong bóng bị đẩy vào trong màn hình; bong bóng phóng ra từ phía đó
    pop.style.setProperty("--arrow", side === "right" || side === "left" ? `${ay}px` : `${ax}px`);
    pop.style.setProperty("--origin", { right: `0 ${ay}px`, left: `100% ${ay}px`, bottom: `${ax}px 0`, top: `${ax}px 100%` }[side] || "50% 50%");
  }
  function tourEnd(toGuide = false) {
    const root = tourEl.root;                                         // thoát nhanh hơn vào (120 ms, chỉ mờ đi)
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      root.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 120, easing: "ease-out" }).finished.then(() => { root.hidden = true; }, () => { root.hidden = true; });
    } else root.hidden = true;
    document.documentElement.classList.remove("touring");
    if (state && !state.settings.ui_tour_done) {
      state.settings.ui_tour_done = true;
      save({ ui_tour_done: true }, () => { if (state) state.settings.ui_tour_done = false; });   // lưu lỗi: lần mở sau vẫn hiện tour
    }
    if (toGuide) { tab("guide"); $(".main").scrollTop = 0; }
    else if (tourEl.last && tourEl.last.focus) tourEl.last.focus({ preventScroll: true });
  }
  $("#tourBtn").addEventListener("click", tourStart);
  let tourChecked = false;
  function tourMaybe(s) {                                             // chỉ lần đầu mở app (ui_tour_done chưa bật); ?demo&tour để xem thử
    if (tourChecked || !s || !s.settings) return;
    tourChecked = true;
    if (!s.settings.ui_tour_done && (api || location.search.includes("tour"))) {
      setTimeout(() => {
        tourStart();
        const at = !api && /[?&]tour=(\d+)/.exec(location.search);       // ?demo&tour=N: mở thẳng bước N để chụp xem thử
        if (at) tourGo(Number(at[1]), 1);
      }, 500);
    }
  }

  function boot() {
    if (window.pywebview && window.pywebview.api && window.pywebview.api.state) {
      api = window.pywebview.api;
      refresh();
    } else if (location.search.includes("demo")) {
      state = DEMO;
      if (/[?&]own\b/.test(location.search)) {                 // ?demo&own: xem phần nhân vật tự tạo (2 ảnh mẫu, còn thiếu 2)
        DEMO.settings.mascot_custom = true;
        BUDDY.own = ["../mascot/assets/web/pose_0.png", null, "../mascot/assets/web/pose_2.png", null];
      }
      applyTheme(DEMO.settings.ui_theme);
      applyLanguage(DEMO.settings.ui_language);
      tourMaybe(DEMO);
      prefetchBuddy();
    }
    const start = (location.hash || "").slice(1);
    if (["home", "check", "log", "guide", "guardian", "mascot", "settings"].includes(start)) tab(start);
  }
  applyLanguage("en");
  window.CHOTTO = { refresh, tab };
  if (window.pywebview && window.pywebview.api) boot();
  else window.addEventListener("pywebviewready", boot);
  if (location.search.includes("demo")) window.addEventListener("DOMContentLoaded", boot);
  window.addEventListener("focus", refresh);
})();
