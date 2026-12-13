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
    use_pro: "Dùng Pro",
    use_free: "Dùng Free",
    switched_pro: "Đang dùng Pro.",
    switched_free: "Đang dùng Free. Key vẫn còn, đổi lại lúc nào cũng được.",
    key_remove: "Gỡ key khỏi máy này",
    key_remove_title: "Gỡ key Pro?",
    key_remove_sub: "Mọi app Chotto trên máy này sẽ về gói Free. Muốn dùng lại Pro thì phải nhập lại key.",
    key_remove_go: "Gỡ key",
    key_removed: "Đã gỡ key.",
    err_key_not_removed: "Không gỡ được key. Hãy thử lại.",
    err_no_key: "Máy này chưa có key Pro.",
    err_plan_not_saved: "Không đổi được gói. Hãy thử lại.",
    key_label: "Key Pro",
    pc_label: "Mã máy của bạn",
    pc_copy: "Chép mã",
    pc_copied: "Đã chép mã máy.",
    key_left: "Còn {n} ngày · hết hạn {d}",
    key_today: "Hết hạn hôm nay ({d})",
    key_forever: "Không có hạn",
    key_over: "Key đã hết hạn ngày {d}",
    err_key_expired: "Key này đã hết hạn. Hãy xin key mới.",
    key_go: "Kích hoạt",
    key_enter: "Nhập key",
    key_title: "Nhập key Pro",
    key_sub: "Gửi mã máy bên dưới tới chotto.support@gmail.com để nhận key. Mỗi key chỉ dùng trên một máy.",
    key_done: "Đã mở khóa Pro cho mọi app Chotto!",
    err_bad_key: "Key không đúng hoặc không dành cho máy này. Hãy chép trọn key, từ CHOTTO- tới hết.",
    err_key_not_saved: "Không lưu được key trên máy này. Hãy thử lại.",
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
    use_pro: "Use Pro",
    use_free: "Use Free",
    switched_pro: "Now using Pro.",
    switched_free: "Now using Free. Your key stays, switch back any time.",
    key_remove: "Remove key from this PC",
    key_remove_title: "Remove the Pro key?",
    key_remove_sub: "Every Chotto app on this PC goes back to Free. You will need the key to use Pro again.",
    key_remove_go: "Remove key",
    key_removed: "Key removed.",
    err_key_not_removed: "Couldn't remove the key. Please try again.",
    err_no_key: "There is no Pro key on this PC.",
    err_plan_not_saved: "Couldn't switch plans. Please try again.",
    key_label: "Pro key",
    pc_label: "Your PC code",
    pc_copy: "Copy code",
    pc_copied: "PC code copied.",
    key_left: "{n} days left · expires {d}",
    key_today: "Expires today ({d})",
    key_forever: "No expiry",
    key_over: "Your key expired on {d}",
    err_key_expired: "That key has expired. Ask for a new one.",
    key_go: "Activate",
    key_enter: "Enter key",
    key_title: "Enter your Pro key",
    key_sub: "Send the PC code below to chotto.support@gmail.com to get a key. Each key works on one PC.",
    key_done: "Pro is unlocked in every Chotto app!",
    err_bad_key: "That key is not valid or is for another PC. Copy the whole key, from CHOTTO- to the end.",
    err_key_not_saved: "Couldn't save the key on this PC. Please try again.",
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
  // Đúng với bản thật: Free chỉ khóa Tầng 2.5; Guardian không khóa. Pro mở bằng key nhập ngay ở đây, mọi app Chotto trên máy cùng nhận.
  {
    tier: "free",
    name: "Free",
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
      "Nhân vật taskbar tự tạo từ 4 ảnh của bạn",
      "Mở khóa Pro cho mọi app Chotto",
    ],
    en: [
      "On-device AI link scoring (Tier 2.5) catches scams no list has yet",
      "Your own taskbar character from 4 images",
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
let keyDialog = "";      // popup key: "enter" | "remove" | ""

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

function openModal(tab = "account") {
  modalTab = tab;
  modalOpen = true;
  document.getElementById("modal-backdrop").classList.add("open");
  renderModal();
}

function closeModal() {
  modalOpen = false;
  editingProfile = false;
  keyDialog = "";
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

  // Đang sửa hồ sơ hay nhập key thì không vẽ lại, kẻo mất chữ đang gõ.
  if (modalOpen && !editingProfile && !keyDialog) renderModal();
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

  const step = editingProfile ? "profile" : keyDialog ? "key" : "tabs";
  document.getElementById("modal-box").dataset.step = step;
  document.getElementById("modal-tabs").hidden = step !== "tabs";
  // Popup đã có nút Hủy, không cần dấu X.
  document.getElementById("modal-close-btn").hidden = step !== "tabs";

  if (step === "key") { renderKeyDialog(body); return; }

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
    const usingPro = appState.tier === "pro";
    body.innerHTML = `<div class="m-plans">${PLANS.map((p) => {
      const pro = p.tier === "pro", cur = pro === usingPro;
      const L = (k) => p[`${k}_${lang}`];
      const list = lang === "vi" ? p.vi : p.en;
      return `
        <div class="m-plan ${cur ? "current" : ""}">
          <div class="m-plan-top">
            <div class="m-plan-name">${p.name}</div>
          </div>
          <p class="m-plan-tag">${L("tag")}</p>
          <button class="m-btn ${pro && !cur ? "primary" : ""}" type="button" ${cur ? "disabled" : appState.has_key ? `data-use="${p.tier}"` : "data-enter-key"}>
            ${t(cur ? "current_plan" : !appState.has_key ? "key_enter" : pro ? "use_pro" : "use_free")}
          </button>
          ${pro ? keyExpiry() : ""}
          ${L("plus") ? `<p class="m-plan-plus">${L("plus")}</p>` : ""}
          <ul>${list.map((x) => `<li>${CHECK}<span>${x}</span></li>`).join("")}</ul>
        </div>`;
    }).join("")}</div>${appState.has_key ? `<button class="m-link danger" id="m-key-remove" type="button">${t("key_remove")}</button>` : ""}`;
    body.querySelector("[data-enter-key]")?.addEventListener("click", () => { keyDialog = "enter"; renderModal(); });
    body.querySelector("#m-key-remove")?.addEventListener("click", () => { keyDialog = "remove"; renderModal(); });
    body.querySelector("[data-use]")?.addEventListener("click", async (event) => {      // đã có key: đổi qua lại hai gói
      const usePro = event.currentTarget.dataset.use === "pro";
      event.currentTarget.disabled = true;
      const res = await window.pywebview.api.set_plan(usePro);
      applyResponse(res);
      if (res.ok) showToast(t(usePro ? "switched_pro" : "switched_free"));
    });
  }
}

/** Dòng hạn key dưới nút của thẻ Pro. */
function keyExpiry() {
  const k = appState.key;
  if (!k) return "";
  const d = k.until.split("-").reverse().join("/");
  const text = t(k.forever ? "key_forever" : k.expired ? "key_over" : k.days_left ? "key_left" : "key_today").replace("{n}", k.days_left).replace("{d}", d);
  return `<p class="m-key-until ${!k.forever && (k.expired || k.days_left <= 3) ? "soon" : ""}">${esc(text)}</p>`;
}

/** Popup nhập key hoặc hỏi lại trước khi gỡ key. */
function renderKeyDialog(body) {
  const enter = keyDialog === "enter";
  body.innerHTML = `
    <form class="m-profile" id="m-key-form">
      <h3>${t(enter ? "key_title" : "key_remove_title")}</h3>
      <p class="muted">${t(enter ? "key_sub" : "key_remove_sub")}</p>
      ${enter ? `<div class="m-pc"><span>${t("pc_label")}</span><code id="m-pc-code">${esc(appState.pc_code)}</code>
        <button class="m-btn" id="m-pc-copy" type="button">${t("pc_copy")}</button></div>` : ""}
      ${enter ? `<label class="m-field"><span>${t("key_label")}</span>
        <input id="m-key" type="text" maxlength="400" autocomplete="off" spellcheck="false" placeholder="CHOTTO-…" aria-describedby="m-key-error" /></label>` : ""}
      <p class="m-key-error" id="m-key-error" role="alert"></p>
      <div class="m-actions">
        <button class="m-btn" id="m-key-cancel" type="button">${t("cancel")}</button>
        <button class="m-btn ${enter ? "primary" : "danger"}" id="m-key-go" type="submit">${t(enter ? "key_go" : "key_remove_go")}</button>
      </div>
    </form>`;
  const input = document.getElementById("m-key"), go = document.getElementById("m-key-go");
  const error = document.getElementById("m-key-error");
  const back = () => { keyDialog = ""; renderModal(); };
  document.getElementById("m-key-cancel").addEventListener("click", back);
  document.getElementById("m-pc-copy")?.addEventListener("click", () => {
    getSelection().selectAllChildren(document.getElementById("m-pc-code"));
    if (document.execCommand("copy")) showToast(t("pc_copied"));
  });
  document.getElementById("m-key-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (go.disabled) return;
    if (enter && !input.value.trim()) { input.focus(); return; }
    go.disabled = true;
    error.textContent = "";
    let res;
    try {
      res = await (enter ? window.pywebview.api.activate_key(input.value) : window.pywebview.api.remove_key());
    } catch {
      res = { ok: false, error: enter ? "key_not_saved" : "key_not_removed" };
    }
    go.disabled = false;
    if (!res.ok) {                                 // giữ popup và key đang gõ để sửa
      if (res.state) { appState = res.state; render(); }
      error.textContent = t(`err_${res.error}`);
      input?.focus();
      return;
    }
    if (go.isConnected) keyDialog = "";            // đóng popup giữa chừng rồi thì thôi
    applyResponse(res);
    showToast(t(enter ? "key_done" : "key_removed"));
  });
  (input || document.getElementById("m-key-cancel")).focus();
}

async function openApp(appId) {
  const res = await window.pywebview.api.launch_app(appId);
  if (!res.ok) showToast(res.error || "Failed", true);
}

function applyResponse(res) {
  if (res.state) appState = res.state;
  if (res.apps) appCatalog = res.apps;
  if (res.ok === false && res.error) {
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
  openApp(app.app_id);
});

// Cài/gỡ app rồi quay lại, hoặc gói đổi: cập nhật nút "Tải về" / "Mở app" và gói đang dùng.
window.addEventListener("focus", async () => {
  if (!appState) return;
  const data = await window.pywebview.api.bootstrap();
  if (JSON.stringify(data) === JSON.stringify({ state: appState, apps: appCatalog })) return;
  applyResponse(data);
});

window.addEventListener("pywebviewready", async () => {
  applyResponse(await window.pywebview.api.bootstrap());
});
