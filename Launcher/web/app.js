const I18N = {
  vi: {
    library: "Thư viện",
    search: "Tìm ứng dụng...",
    guest: "Khách",
    play: "Mở app",
    install: "Tải về",
    coming_soon: "Sắp ra mắt",
    status_installed: "Đã cài",
    status_dev: "Sẵn sàng",
    status_coming_soon: "Chưa cài",
    status_not_installed: "Chưa cài",
    stat_version: "Phiên bản",
    stat_privacy: "Quyền riêng tư",
    stat_offline: "Ngoại tuyến",
    stat_status: "Trạng thái",
    highlights_heading: "Tính năng",
    desc_heading: "Mô tả",
    tab_account: "Tài khoản",
    tab_plans: "Gói",
    privacy_link: "Chính sách quyền riêng tư",
    current_plan: "Gói hiện tại",
    plan_to_pro: "Mua Pro",
    use_pro: "Dùng Pro",
    use_free: "Dùng Free",
    plan_switched_pro: "Đang dùng Pro.",
    plan_switched_free: "Đang dùng Free. Pro vẫn là của bạn, bật lại bất cứ lúc nào.",
    err_not_owned: "Tài khoản này chưa mua Pro.",
    free_included: "Có sẵn trong Pro",
    price_once: "Mua một lần",
    price_once_note: "dùng vĩnh viễn",
    price_once_full: "mua một lần",
    price_owned: "Đã mua",
    price_soon: "Sắp mở bán",
    restore: "Đã mua rồi? Kiểm tra lại",
    restore_none: "Tài khoản Microsoft này chưa mua Pro.",
    pro_thanks: "Đã mở khóa Pro. Cảm ơn bạn!",
    dev_label: "Nhà phát triển:",
    proto_label: "Giao thức:",
    profile_edit: "Sửa hồ sơ",
    profile_sub: "Chọn avatar và đặt nickname. Chỉ lưu trên máy này.",
    profile_edit_btn: "Sửa hồ sơ",
    nickname: "Nickname",
    nickname_ph: "Tên bạn muốn hiện",
    continue: "Tiếp tục",
    cancel: "Hủy",
    err_bad_profile: "Hãy chọn avatar và nhập nickname.",
    title_account: "Tài khoản của tôi",
    title_plans: "Gói sử dụng",
    edit: "Sửa",
    plan_label: "Gói",
    plan_change: "Đổi gói",
    err_offline: "Không kết nối được Microsoft Store. Kiểm tra mạng.",
    err_store_error: "Microsoft Store đang lỗi, thử lại sau.",
    err_not_on_sale: "Pro chưa mở bán.",
    err_not_from_store: "Chỉ bản cài từ Microsoft Store mới mua được Pro.",
    err_grant_failed: "Chưa lưu được quyền Pro trên máy này. Hãy mở lại Launcher.",
  },
  en: {
    library: "Library",
    search: "Search",
    guest: "Guest",
    play: "Play",
    install: "Install",
    coming_soon: "Coming Soon",
    status_installed: "Installed",
    status_dev: "Ready",
    status_coming_soon: "Not Installed",
    status_not_installed: "Not Installed",
    stat_version: "Version",
    stat_privacy: "Privacy",
    stat_offline: "Offline-First",
    stat_status: "Status",
    highlights_heading: "Features",
    desc_heading: "Description",
    tab_account: "Account",
    tab_plans: "Plans",
    privacy_link: "Privacy policy",
    current_plan: "Current plan",
    plan_to_pro: "Buy Pro",
    use_pro: "Use Pro",
    use_free: "Use Free",
    plan_switched_pro: "Now using Pro.",
    plan_switched_free: "Now using Free. Pro is still yours, switch back any time.",
    err_not_owned: "This account has not bought Pro.",
    free_included: "Included in Pro",
    price_once: "One-time",
    price_once_note: "yours forever",
    price_once_full: "one-time purchase",
    price_owned: "Owned",
    price_soon: "Coming soon",
    restore: "Already bought it? Check again",
    restore_none: "This Microsoft account has not bought Pro.",
    pro_thanks: "Pro is unlocked. Thank you!",
    dev_label: "Developer:",
    proto_label: "Protocol:",
    profile_edit: "Edit profile",
    profile_sub: "Pick an avatar and a nickname. Stored on this PC only.",
    profile_edit_btn: "Edit profile",
    nickname: "Nickname",
    nickname_ph: "Name to show",
    continue: "Continue",
    cancel: "Cancel",
    err_bad_profile: "Pick an avatar and enter a nickname.",
    title_account: "My account",
    title_plans: "Plans",
    edit: "Edit",
    plan_label: "Plan",
    plan_change: "Change plan",
    err_offline: "Cannot reach the Microsoft Store. Check your connection.",
    err_store_error: "Microsoft Store error, please try again later.",
    err_not_on_sale: "Pro is not on sale yet.",
    err_not_from_store: "Pro can only be bought in the Microsoft Store version of the Launcher.",
    err_grant_failed: "Could not save Pro on this PC. Please reopen the Launcher.",
  },
};

const APP_MEDIA = {
  "chotto-link": {
    hero: "assets/hero-hold-on.png",
    heroPos: "center",
    icon: "assets/icons/hold-on-102.png",
    previews: ["assets/banner-mascot.webp", "assets/banner-guard.webp", "assets/banner-check.webp"],
    features_vi: [
      ["Chặn link lừa đảo", "Kiểm link Zalo ngay trên máy."],
      ["Bảo vệ Gia đình", "Khóa link nguy hiểm bằng PIN."],
      ["Chạy cả khi mất mạng", "Kiểm link và bản quyền ngay trên máy."],
    ],
    features_en: [
      ["Blocks scam links", "Checks Zalo links on your PC."],
      ["Guardian Mode", "Locks risky links with a PIN."],
      ["Works offline", "Links and license are checked on your PC."],
    ],
  },
  "chotto-multitasking": {
    hero: "assets/hero-multitasking.png",
    heroPos: "center",
    icon: "assets/icons/multitasking-102.png",
    previews: ["assets/hero-multitasking.png"],
    features_vi: [],
    features_en: [],
  },
  "chotto-learning": {
    hero: "assets/hero-learning.png",
    heroPos: "center",
    icon: "assets/icons/learning-102.png",
    previews: ["assets/hero-learning.png"],
    features_vi: [],
    features_en: [],
  },
};

const STORE_SHOTS = [
  ["assets/store-1-warning.png", "Warning"],
  ["assets/store-2-overview.png", "Overview"],
  ["assets/store-3-check-link.png", "Check a link"],
  ["assets/store-4-settings.png", "Settings"],
];

// Theo đúng thứ tự tính năng của chotto-link: link, khóa, ngoại tuyến.
const FEATURE_ICONS = [
  '<path d="M10 14a4 4 0 0 0 6 .4l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-6-.4l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  '<path d="M3 3l18 18M8.5 16.4a5 5 0 0 1 7 0M5 12.9a10 10 0 0 1 5-2.7M19 12.9a10 10 0 0 0-2-1.5M2 8.8a15 15 0 0 1 4.2-2.6M22 8.8a15 15 0 0 0-11.3-3.7M12 20h.01"/>',
];

const PLANS = [
  // Đúng với bản thật: Free chỉ khóa Tầng 2.5; Guardian không khóa. Giá Pro lấy từ Microsoft Store (planPrice).
  {
    tier: "free",
    name: "Free",
    price_vi: "0đ", price_en: "Free",
    tag_vi: "Chặn link lừa đảo quen mặt", tag_en: "Block known scam links",
    vi: [
      "Kiểm mọi link bấm trong Zalo",
      "Danh sách đen hơn 400.000 trang lừa đảo, tự cập nhật mỗi ngày",
      "Bảo vệ Gia đình: khóa link nguy hiểm bằng PIN",
      "Kiểm ngay trên máy, mất mạng vẫn chạy",
    ],
    en: [
      "Checks every link you click in Zalo",
      "400,000+ known scam sites, updated daily",
      "Guardian Mode: lock risky links with a PIN",
      "Checks on your PC, works offline",
    ],
  },
  {
    tier: "pro",
    name: "Pro",
    tag_vi: "Bắt cả link lừa đảo mới tinh", tag_en: "Catch brand-new scam links too",
    plus_vi: "Mọi thứ trong Free, thêm:", plus_en: "Everything in Free, plus:",
    vi: [
      "AI chấm link trên máy (Tầng 2.5): bắt trang lừa đảo chưa có trong danh sách đen",
      "Mở khóa Pro cho mọi app Chotto",
    ],
    en: [
      "On-device AI link scoring (Tier 2.5) catches scams no list has yet",
      "Pro in every Chotto app",
    ],
  },
];
const CHECK = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>`;

let lang = "vi";
let selectedAppId = "chotto-link";
let searchQuery = "";
let appState = null;
let appCatalog = [];
let activeBgLayer = "a";
let currentBgUrl = "";
let modalOpen = false;
let modalTab = "account";
let editingProfile = false;
let buying = false;

// Phải khớp AVATARS trong Launcher/profile.py.
const AVATARS = [
  ["hold-on", "assets/icons/hold-on-102.png"],
  ["learning", "assets/icons/learning-102.png"],
  ["multitasking", "assets/icons/multitasking-102.png"],
  ["mascot", "assets/chotto-mascot-logo-small.png"],
  ["security", "assets/chotto-security-logo-small.png"],
];
function avatarSrc(id) {
  return (AVATARS.find((a) => a[0] === id) || AVATARS[0])[1];
}

function t(key) {
  return (I18N[lang] && I18N[lang][key]) || key;
}

function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

function showToast(message, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.className = `toast show ${isError ? "error" : "ok"}`;
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => {
    el.className = "toast";
  }, 2800);
}

function crossfadeHero(url, pos = "center") {
  if (url === currentBgUrl) return;
  currentBgUrl = url;
  const next = activeBgLayer === "a" ? "b" : "a";
  const curEl = document.getElementById(`hero-bg-${activeBgLayer}`);
  const nextEl = document.getElementById(`hero-bg-${next}`);
  nextEl.style.backgroundImage = `url('${url}')`;
  nextEl.style.backgroundPosition = pos;
  nextEl.classList.add("active");
  curEl.classList.remove("active");
  activeBgLayer = next;
}

function getSelectedApp() {
  return appCatalog.find((a) => a.app_id === selectedAppId) || appCatalog[0] || null;
}

function profile() {
  return appState.profile || { nickname: t("guest"), avatar: AVATARS[0][0] };
}

/** [giá, chú thích] của gói Pro. */
function planPrice() {
  if (appState.owned) return [t("price_owned"), t("price_once_note")];
  if (appState.price) return [appState.price, t("price_once_full")];
  return appState.on_sale ? [t("price_once"), t("price_once_note")] : [t("price_soon"), ""];
}

function openModal(tab = "account") {
  modalTab = tab;
  modalOpen = true;
  document.getElementById("modal-backdrop").classList.add("open");
  renderModal();
}

function closeModal() {
  modalOpen = false;
  editingProfile = false;
  document.getElementById("modal-backdrop").classList.remove("open");
}

function render() {
  if (!appState) return;

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (key) el.textContent = t(key);
  });
  document.getElementById("lang-toggle").textContent = lang.toUpperCase();
  document.getElementById("search-input").placeholder = t("search");

  // User chip
  const prof = profile();
  document.getElementById("user-chip-name").textContent = prof.nickname;
  const av = document.getElementById("user-avatar");
  av.textContent = "";
  av.classList.add("has-img");
  av.style.backgroundImage = `url('${avatarSrc(prof.avatar)}')`;

  // Left Library list
  const listEl = document.getElementById("app-list");
  listEl.innerHTML = "";
  const q = searchQuery.trim().toLowerCase();
  appCatalog
    .filter((item) => !q || item.name.toLowerCase().includes(q))
    .forEach((item) => {
      const media = APP_MEDIA[item.app_id] || APP_MEDIA["chotto-link"];
      const row = document.createElement("button");
      row.className = `app-row ${item.app_id === selectedAppId ? "selected" : ""}`;
      row.title = item.name;
      row.setAttribute("aria-label", item.name);
      row.setAttribute("aria-pressed", String(item.app_id === selectedAppId));
      const isReady = item.status === "installed" || item.status === "dev";
      row.innerHTML = `
        <div class="app-row-icon ${media.logo ? "is-logo" : ""} ${media.characterIcon ? "is-character" : ""} ${media.faceIcon ? "is-face" : ""}" style="background-image:url('${media.icon}');background-position:${media.iconPos || "center"}"></div>
        <div class="app-row-text">
          <div class="app-row-name">${item.name}</div>
          <div class="app-row-status">${isReady ? "" : t(`status_${item.status}`)}</div>
        </div>
      `;
      row.addEventListener("click", () => {
        selectedAppId = item.app_id;
        render();
      });
      listEl.appendChild(row);
    });

  // Hero & Action Bar
  const app = getSelectedApp();
  if (app) {
    const media = APP_MEDIA[app.app_id] || APP_MEDIA["chotto-link"];
    document.body.classList.toggle("is-ready", app.status === "installed" || app.status === "dev");
    document.body.classList.toggle("is-coming-soon", Boolean(app.coming_soon));
    crossfadeHero(media.hero, media.heroPos);
    window.launcherScene?.select(app.app_id);
    window.launcherScene?.setLanguage(lang);
    const title = document.getElementById("hero-title");
    title.replaceChildren();
    title.setAttribute("aria-label", app.name);
    const brand = document.createElement("span");
    brand.className = "hero-brand";
    brand.textContent = "CHOTTO";
    const subtitle = document.createElement("span");
    subtitle.className = "hero-subtitle";
    subtitle.textContent = app.name.replace(/^Chotto\s*-?\s*/i, "");
    title.append(brand, subtitle);

    const isReady = app.status === "installed" || app.status === "dev";
    const ctaBtn = document.getElementById("main-cta-btn");
    const ctaIcon = document.getElementById("cta-icon");
    const ctaLabel = document.getElementById("cta-label");
    ctaBtn.disabled = app.coming_soon;
    ctaBtn.className = `cta-btn ${isReady ? "ready" : "install"}`;
    if (isReady) {
      ctaIcon.innerHTML = `<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>`;
      ctaLabel.textContent = t("play");
    } else {
      ctaIcon.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 3v12m0 0 4-4m-4 4-4-4M4 19h16"/></svg>`;
      ctaLabel.textContent = app.coming_soon ? t("coming_soon") : t("install");
    }

    document.getElementById("stat-version").textContent = app.version_hint;
    document.getElementById("stat-status").textContent = t(`status_${app.status}`);

    // Left Detail Column (Ready = Stray-style list, Not installed = Mass Effect-style description + previews)
    const detailLeft = document.getElementById("detail-left");
    const feats = lang === "vi" ? media.features_vi : media.features_en;
    if (isReady && feats.length) {
      detailLeft.innerHTML = `
        <div class="section-heading">${t("highlights_heading")}</div>
        <div class="feature-list">
          ${feats
            .map(
              ([title, sub], i) => `
            <div class="feature-row">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round">${FEATURE_ICONS[i]}</svg>
              <div>
                <div class="feature-title">${title}</div>
                <div class="feature-sub">${sub}</div>
              </div>
            </div>`
            )
            .join("")}
        </div>
      `;
    } else {
      const desc = lang === "vi" ? app.tagline_vi : app.tagline_en;
      detailLeft.innerHTML = `
        <div class="section-heading">${t("desc_heading")}</div>
        <div class="desc-split">
          <div>
            <p class="desc-text">${desc}</p>
            ${app.coming_soon ? "" : `<div class="meta-lines">
              <div><strong>${t("dev_label")}</strong> CHOTTO Ecosystem</div>
              <div><strong>${t("proto_label")}</strong> ${app.scheme}://</div>
            </div>`}
          </div>
          <div class="preview-stack">
            ${media.previews.map((p) => `<div class="preview-thumb" style="background-image:url('${p}')"></div>`).join("")}
          </div>
        </div>
      `;
    }
  }

  const storeGallery = document.getElementById("store-gallery");
  storeGallery.replaceChildren();
  const isStoreApp = app?.app_id === "chotto-link";
  document.getElementById("gallery-heading").textContent = isStoreApp
    ? (lang === "vi" ? "Ảnh trên Microsoft Store" : "Microsoft Store screenshots")
    : (lang === "vi" ? "Ảnh giới thiệu" : "Preview artwork");
  const shots = isStoreApp ? STORE_SHOTS : [[APP_MEDIA[app?.app_id]?.hero, app?.name]];
  storeGallery.classList.toggle("single", !isStoreApp);
  window.launcherGallery.mount(storeGallery, shots, app?.app_id, lang, openImageViewer);

  // Đang sửa hồ sơ thì không vẽ lại: câu trả lời muộn của Store sẽ xóa mất chữ đang gõ.
  if (modalOpen && !editingProfile) renderModal();
}

let imageViewerTrigger = null;
function openImageViewer(src, label, trigger) {
  imageViewerTrigger = trigger;
  const viewer = document.getElementById("image-viewer");
  const img = document.getElementById("image-viewer-img");
  img.src = src;
  img.alt = label;
  viewer.hidden = false;
  document.getElementById("image-viewer-close").focus();
}

function closeImageViewer() {
  const viewer = document.getElementById("image-viewer");
  viewer.hidden = true;
  document.getElementById("image-viewer-img").removeAttribute("src");
  imageViewerTrigger?.focus();
  imageViewerTrigger = null;
}

function renderModal() {
  if (!appState) return;
  document.querySelectorAll(".m-tab[data-modal-tab]").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-modal-tab") === modalTab);
  });
  const body = document.getElementById("modal-body");

  const step = editingProfile ? "profile" : "tabs";
  document.getElementById("modal-box").dataset.step = step;
  document.getElementById("modal-tabs").hidden = step !== "tabs";
  // Sửa hồ sơ đã có nút Hủy, không cần dấu X.
  document.getElementById("modal-close-btn").hidden = step === "profile";

  if (step === "profile") {
    const cur = profile();
    let pick = cur.avatar;
    body.innerHTML = `
      <div class="m-profile">
        <h3>${t("profile_edit")}</h3>
        <p class="muted">${t("profile_sub")}</p>
        <div class="m-avatars" role="radiogroup" aria-label="Avatar">
          ${AVATARS.map(([id, src]) => `
            <button type="button" class="m-avatar-opt" role="radio" data-avatar="${id}" aria-checked="${id === pick}">
              <img src="${src}" alt="" draggable="false" /></button>`).join("")}
        </div>
        <label class="m-field"><span>${t("nickname")}</span>
          <input id="m-nick" type="text" maxlength="24" autocomplete="off" value="${esc(appState.profile ? cur.nickname : "")}" placeholder="${t("nickname_ph")}" />
        </label>
        <div class="m-actions">
          <button class="m-btn" id="m-cancel" type="button">${t("cancel")}</button>
          <button class="m-btn primary" id="m-save" type="button">${t("continue")}</button>
        </div>
      </div>`;
    const nick = document.getElementById("m-nick");
    const save = document.getElementById("m-save");
    const sync = () => { save.disabled = !nick.value.trim(); };
    sync();
    nick.addEventListener("input", sync);
    nick.addEventListener("keydown", (e) => { if (e.key === "Enter" && !save.disabled) save.click(); });
    body.querySelectorAll("[data-avatar]").forEach((b) => b.addEventListener("click", () => {
      pick = b.dataset.avatar;
      body.querySelectorAll("[data-avatar]").forEach((x) => x.setAttribute("aria-checked", String(x === b)));
    }));
    document.getElementById("m-cancel").addEventListener("click", () => { editingProfile = false; renderModal(); });
    save.addEventListener("click", async () => {
      if (save.disabled) return;
      save.disabled = true;
      try {
        const res = await window.pywebview.api.save_profile(nick.value, pick);
        if (res.ok) { editingProfile = false; modalTab = "account"; }
        applyResponse(res);
      } finally { sync(); }
    });
    if (!nick.value) nick.focus();
    return;
  }

  const p = profile();
  const tierName = appState.tier === "pro" ? "Pro" : "Free";
  document.getElementById("m-side-me").innerHTML = `
    <img src="${avatarSrc(p.avatar)}" alt="" draggable="false" />
    <div><strong>${esc(p.nickname)}</strong><span>${tierName}</span></div>`;
  document.getElementById("modal-title").textContent =
    t(modalTab === "account" ? "title_account" : "title_plans");

  if (modalTab === "account") {
    body.innerHTML = `
      <div class="m-account">
        <div class="m-banner" aria-hidden="true"></div>
        <div class="m-account-head">
          <img class="m-me-avatar" src="${avatarSrc(p.avatar)}" alt="" draggable="false" />
          <div class="m-account-name"><strong>${esc(p.nickname)}</strong><span class="m-tier ${appState.tier}">${tierName}</span></div>
          <button class="m-btn primary" type="button" data-edit>${t("profile_edit_btn")}</button>
        </div>
        <dl class="m-fields">
          <div><dt>${t("nickname")}</dt><dd>${esc(p.nickname)}</dd><button class="m-btn" type="button" data-edit>${t("edit")}</button></div>
          <div><dt>${t("plan_label")}</dt><dd>${tierName}</dd><button class="m-btn" type="button" data-goto="plans">${t("plan_change")}</button></div>
        </dl>
        <button class="m-link" type="button" data-privacy>${t("privacy_link")}</button>
      </div>
    `;
    body.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => { editingProfile = true; renderModal(); }));
    body.querySelector("[data-goto]").addEventListener("click", () => { modalTab = "plans"; renderModal(); });
  } else if (modalTab === "plans") {
    const owned = appState.owned, usingPro = appState.tier === "pro";
    body.innerHTML = `<div class="m-plans">${PLANS.map((p) => {
      const pro = p.tier === "pro", cur = pro === usingPro;
      const switchable = owned && !cur;   // bought: either plan can be picked
      const L = (k) => p[`${k}_${lang}`];
      const list = lang === "vi" ? p.vi : p.en;
      const [price, note] = pro ? planPrice() : [L("price"), ""];
      return `
        <div class="m-plan ${cur ? "current" : ""}">
          <div class="m-plan-top">
            <div class="m-plan-name">${p.name}</div>
          </div>
          <p class="m-plan-tag">${L("tag")}</p>
          <div class="m-plan-price"><strong>${esc(price)}</strong>${note ? `<span>${note}</span>` : ""}</div>
          <button class="m-btn ${pro && !cur ? "primary" : ""}" type="button" ${switchable ? `data-use="${pro ? "pro" : "free"}"` : pro && !cur ? `id="m-buy" ${buying ? "disabled" : ""}` : "disabled"}>
            ${cur ? t("current_plan") : switchable ? t(pro ? "use_pro" : "use_free") : pro ? t("plan_to_pro") : t("free_included")}
          </button>
          ${L("plus") ? `<p class="m-plan-plus">${L("plus")}</p>` : ""}
          <ul>${list.map((x) => `<li>${CHECK}<span>${x}</span></li>`).join("")}</ul>
        </div>`;
    }).join("")}</div>${owned ? "" : `<button class="m-link" id="m-restore" type="button">${t("restore")}</button>`}`;
    body.querySelectorAll("[data-use]").forEach((b) => b.addEventListener("click", async () => {
      b.disabled = true;
      const usePro = b.dataset.use === "pro";
      const res = await window.pywebview.api.set_plan(usePro);
      applyResponse(res);
      if (res.ok) showToast(t(usePro ? "plan_switched_pro" : "plan_switched_free"));
    }));
    document.getElementById("m-buy")?.addEventListener("click", async () => {
      buying = true;
      renderModal();
      let res;
      try { res = await window.pywebview.api.buy_pro(); } finally { buying = false; render(); }
      applyResponse(res);
      if (res.ok) showToast(t("pro_thanks"));
    });
    document.getElementById("m-restore")?.addEventListener("click", async (e) => {
      e.currentTarget.disabled = true;
      const res = await window.pywebview.api.sync();
      applyResponse(res);
      if (res.ok) showToast(t(res.state.owned ? "pro_thanks" : "restore_none"), !res.state.owned);
    });
  }
}

function applyResponse(res) {
  if (res.state) appState = res.state;
  if (res.apps) appCatalog = res.apps;
  // cancelled = người dùng tự đóng hộp thoại mua: không phải lỗi.
  if (res.ok === false && res.error && res.error !== "cancelled") {
    const key = `err_${res.error}`;
    showToast(t(key) === key ? res.error : t(key), true);
  }
  render();
}

// Events
document.getElementById("lang-toggle").addEventListener("click", async (event) => {
  if (document.documentElement.classList.contains("language-transition")) return;
  const update = () => { lang = lang === "vi" ? "en" : "vi"; render(); };
  if (!document.startViewTransition || matchMedia("(prefers-reduced-motion: reduce)").matches) { update(); return; }
  const rect = event.currentTarget.getBoundingClientRect();
  const x = rect.left + rect.width / 2, y = rect.top + rect.height / 2;
  const radius = Math.hypot(Math.max(x, innerWidth-x), Math.max(y, innerHeight-y));
  document.documentElement.classList.add("language-transition");
  window.launcherScene?.stop();
  try {
    const transition = document.startViewTransition(update);
    await transition.ready;
    document.documentElement.animate({clipPath:[`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`]},
      {duration:650,easing:"ease-in-out",pseudoElement:"::view-transition-new(root)"});
    await transition.finished;
  } finally {
    document.documentElement.classList.remove("language-transition");
    window.launcherScene?.sync();
  }
});
document.getElementById("search-input").addEventListener("input", (e) => {
  searchQuery = e.target.value;
  render();
});
document.getElementById("user-chip-btn").addEventListener("click", () => openModal("account"));
document.getElementById("settings-tool").addEventListener("click", () => openModal("account"));
document.getElementById("image-viewer-close").addEventListener("click", closeImageViewer);
document.getElementById("image-viewer").addEventListener("click", (event) => {
  if (event.target.id === "image-viewer") closeImageViewer();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !document.getElementById("image-viewer").hidden) closeImageViewer();
});
document.querySelectorAll(".m-tab[data-modal-tab]").forEach((btn) => {
  btn.addEventListener("click", () => {
    modalTab = btn.getAttribute("data-modal-tab");
    renderModal();
  });
});
document.getElementById("modal-close-btn").addEventListener("click", closeModal);
document.getElementById("modal-body").addEventListener("click", (e) => {
  if (e.target.closest("[data-privacy]")) window.pywebview.api.open_privacy();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && modalOpen && document.getElementById("image-viewer").hidden) closeModal();
});
document.getElementById("modal-backdrop").addEventListener("click", (e) => {
  if (e.target.id === "modal-backdrop") closeModal();
});
document.getElementById("main-cta-btn").addEventListener("click", async () => {
  const app = getSelectedApp();
  if (!app || app.coming_soon) return;
  const res = await window.pywebview.api.launch_app(app.app_id);
  if (!res.ok) showToast(res.error || "Failed", true);
});

// Cài/gỡ app ở Microsoft Store rồi quay lại: cập nhật nút "Tải về" / "Mở app".
window.addEventListener("focus", async () => {
  if (!appState) return;
  const { apps } = await window.pywebview.api.bootstrap();
  if (JSON.stringify(apps) === JSON.stringify(appCatalog)) return;
  appCatalog = apps;
  render();
});

window.addEventListener("pywebviewready", async () => {
  const data = await window.pywebview.api.bootstrap();
  appState = data.state;
  appCatalog = data.apps;
  render();
  // Hỏi Microsoft Store ở nền; mất mạng hay Store lỗi thì giữ gói đang có, không báo.
  applyResponse({ ...(await window.pywebview.api.sync()), ok: true });
});
