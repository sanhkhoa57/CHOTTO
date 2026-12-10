const I18N = {
  vi: {
    library: "Thư viện",
    search: "Tìm ứng dụng...",
    guest: "Đăng nhập",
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
    right_heading: "Tài khoản",
    tab_account: "Tài khoản & Token",
    tab_plans: "Gói Pro / Ultra",
    tab_devices: "Thiết bị (1/1)",
    plan_sub: "Dùng cho 1 máy",
    device_sub_reg: "Đã đăng ký",
    device_sub_none: "Chưa đăng ký",
    token_title: "Mã bản quyền",
    token_valid: "Còn hiệu lực",
    token_none: "Chưa tạo",
    sign_in: "Đăng nhập",
    sign_out: "Đăng xuất",
    issue_token: "Tạo / Làm mới Token",
    copy_token: "Sao chép Token",
    copied: "Đã sao chép License Token.",
    register_device: "Đăng ký máy này",
    registered: "Đã đăng ký",
    remove: "Gỡ",
    current_plan: "Đang dùng",
    choose_plan: "Chọn gói",
    dev_label: "Nhà phát triển:",
    proto_label: "Giao thức:",
    lic_label: "Bản quyền:",
    sign_in_google: "Đăng nhập bằng Google",
    login_wait: "Đăng nhập trên trình duyệt vừa mở...",
    err_offline: "Không kết nối được máy chủ. Kiểm tra mạng.",
    err_device_conflict: "Tài khoản đang dùng trên máy khác. Vào tab Thiết bị để gỡ máy đó.",
    err_device_change_limit: "Bạn đã đổi máy quá số lần cho phép trong 30 ngày.",
    err_device_mismatch: "Danh sách thiết bị đã đổi, hãy thử lại.",
    err_signed_out: "Phiên đăng nhập đã hết, hãy đăng nhập lại.",
    err_not_signed_in: "Hãy đăng nhập trước.",
    err_login_cancelled: "Chưa đăng nhập.",
    err_login_timeout: "Hết thời gian chờ đăng nhập.",
    err_login_failed: "Đăng nhập không thành công.",
    err_plan_switch_disabled: "Hiện chưa đổi gói được.",
    err_bad_token: "Mã bản quyền không hợp lệ. Kiểm tra ngày giờ của máy.",
    err_server_error: "Máy chủ đang lỗi, thử lại sau.",
  },
  en: {
    library: "Library",
    search: "Search",
    guest: "Sign In",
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
    right_heading: "Account",
    tab_account: "Account & Token",
    tab_plans: "Plans",
    tab_devices: "Device (1/1)",
    plan_sub: "For 1 device",
    device_sub_reg: "Registered",
    device_sub_none: "Not registered",
    token_title: "License key",
    token_valid: "Active",
    token_none: "Not issued",
    sign_in: "Sign In",
    sign_out: "Sign Out",
    issue_token: "Issue / Refresh Token",
    copy_token: "Copy Token",
    copied: "License Token copied.",
    register_device: "Register This Device",
    registered: "Registered",
    remove: "Remove",
    current_plan: "Current",
    choose_plan: "Select",
    dev_label: "Developer:",
    proto_label: "Protocol:",
    lic_label: "License:",
    sign_in_google: "Sign in with Google",
    login_wait: "Finish signing in in your browser...",
    err_offline: "Cannot reach the server. Check your connection.",
    err_device_conflict: "This account is used on another PC. Remove it in the Device tab.",
    err_device_change_limit: "Too many device changes in the last 30 days.",
    err_device_mismatch: "The device list changed, please try again.",
    err_signed_out: "Your session ended, please sign in again.",
    err_not_signed_in: "Please sign in first.",
    err_login_cancelled: "Sign-in was not completed.",
    err_login_timeout: "Sign-in timed out.",
    err_login_failed: "Sign-in failed.",
    err_plan_switch_disabled: "Changing plans is not available right now.",
    err_bad_token: "Invalid license token. Check your PC's date and time.",
    err_server_error: "Server error, please try again later.",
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
      ["Không cần tài khoản", "Bản quyền kiểm tra ngoại tuyến."],
    ],
    features_en: [
      ["Blocks scam links", "Checks Zalo links on your PC."],
      ["Guardian Mode", "Locks risky links with a PIN."],
      ["No account needed", "License is checked offline."],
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
  {
    tier: "free",
    name: "Free",
    price: "$0",
    vi: ["Tính năng cơ bản", "100% offline", "1 thiết bị duy nhất"],
    en: ["Core protection", "100% offline", "1 device only"],
  },
  {
    tier: "pro",
    name: "Pro",
    price: "Pro",
    vi: ["Full mọi app Chotto", "1 thiết bị duy nhất", "Bản quyền tự gia hạn"],
    en: ["All Chotto apps", "1 device only", "License renews itself"],
  },

];

let lang = "vi";
let selectedAppId = "chotto-link";
let searchQuery = "";
let appState = null;
let appCatalog = [];
let activeBgLayer = "a";
let currentBgUrl = "";
let modalOpen = false;
let modalTab = "account";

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

function openModal(tab = "account") {
  modalTab = tab;
  modalOpen = true;
  document.getElementById("modal-backdrop").classList.add("open");
  renderModal();
}

function closeModal() {
  modalOpen = false;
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
  const email = appState.user ? appState.user.email : null;
  document.getElementById("user-chip-name").textContent = email ? email.split("@")[0] : t("guest");
  document.getElementById("user-avatar").textContent = email ? email[0].toUpperCase() : "C";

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
              <div><strong>${t("lic_label")}</strong> Offline Ed25519 (1 Device)</div>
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

  if (modalOpen) renderModal();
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
  document.querySelectorAll(".m-tab").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-modal-tab") === modalTab);
  });
  const body = document.getElementById("modal-body");

  if (modalTab === "account") {
    body.innerHTML = `
      <div class="m-card">
        ${
          !appState.user
            ? `<button class="m-btn primary" id="m-login">${t("sign_in_google")}</button>`
            : `<div class="m-row">
                 <div><strong>${esc(appState.user.email)}</strong><div class="muted">${appState.tier.toUpperCase()} · 1 Device</div></div>
                 <button class="m-btn danger" id="m-logout">${t("sign_out")}</button>
               </div>`
        }
      </div>
      <div class="m-card">
        <div class="m-row">
          <strong>${t("token_title")}</strong>
          <div class="m-actions">
            <button class="m-btn" id="m-issue" ${appState.user ? "" : "disabled"}>${t("issue_token")}</button>
            <button class="m-btn primary" id="m-copy" ${appState.last_token ? "" : "disabled"}>${t("copy_token")}</button>
          </div>
        </div>
        <div class="token-box mono">${appState.last_token || "—"}</div>
      </div>
    `;
    const loginBtn = document.getElementById("m-login");
    if (loginBtn) {
      loginBtn.addEventListener("click", async () => {
        showToast(t("login_wait"));
        applyResponse(await window.pywebview.api.login());
      });
    }
    const logoutBtn = document.getElementById("m-logout");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", async () => applyResponse(await window.pywebview.api.logout()));
    }
    document.getElementById("m-issue").addEventListener("click", async () => {
      applyResponse(await window.pywebview.api.issue_token());
    });
    document.getElementById("m-copy").addEventListener("click", async () => {
      if (!appState.last_token) return;
      await navigator.clipboard.writeText(appState.last_token);
      showToast(t("copied"));
    });
  } else if (modalTab === "plans") {
    body.innerHTML = `<div class="m-plans">${PLANS.map((p) => {
      const cur = appState.tier === p.tier;
      const list = lang === "vi" ? p.vi : p.en;
      return `
        <div class="m-plan ${cur ? "current" : ""}">
          <div class="m-plan-name">${p.name}${p.price === p.name ? "" : `<span>${p.price}</span>`}</div>
          <ul>${list.map((x) => `<li>${x}</li>`).join("")}</ul>
          <button class="m-btn ${cur ? "" : "primary"}" ${cur ? "disabled" : ""} data-pick-plan="${p.tier}">
            ${cur ? t("current_plan") : t("choose_plan")}
          </button>
        </div>`;
    }).join("")}</div>`;
    body.querySelectorAll("[data-pick-plan]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        applyResponse(await window.pywebview.api.set_plan(btn.getAttribute("data-pick-plan")));
      });
    });
  } else if (modalTab === "devices") {
    body.innerHTML = `
      <div class="m-card">
        <div class="m-row">
          <div>
            <strong>${esc(appState.current_device_name)}</strong>
            <div class="mono muted">${appState.current_machine_id}</div>
          </div>
          <button class="m-btn primary" id="m-reg" ${!appState.user || appState.is_current_device_registered ? "disabled" : ""}>
            ${appState.is_current_device_registered ? t("registered") : t("register_device")}
          </button>
        </div>
      </div>
      <div class="m-card">
        <div class="m-row"><strong>${t("tab_devices")}</strong><span class="muted">${appState.devices.length}/${appState.device_limit}</span></div>
        ${
          !appState.devices.length
            ? `<div class="muted">${t("device_sub_none")}</div>`
            : appState.devices
                .map(
                  (d) => `
              <div class="m-row">
                <div><div>${esc(d.name)}</div><div class="mono muted">${esc(d.machine_id)}</div></div>
                <button class="m-btn danger" data-rem="${esc(d.machine_id)}">${t("remove")}</button>
              </div>`
                )
                .join("")
        }
      </div>
    `;
    document.getElementById("m-reg").addEventListener("click", async () => {
      applyResponse(await window.pywebview.api.register_device());
    });
    body.querySelectorAll("[data-rem]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        applyResponse(await window.pywebview.api.remove_device(btn.getAttribute("data-rem")));
      });
    });
  }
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
document.getElementById("gallery-tool").addEventListener("click", () => document.querySelector(".gallery-featured")?.click());
document.getElementById("image-viewer-close").addEventListener("click", closeImageViewer);
document.getElementById("image-viewer").addEventListener("click", (event) => {
  if (event.target.id === "image-viewer") closeImageViewer();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !document.getElementById("image-viewer").hidden) closeImageViewer();
});
document.querySelectorAll(".m-tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    modalTab = btn.getAttribute("data-modal-tab");
    renderModal();
  });
});
document.getElementById("modal-close-btn").addEventListener("click", closeModal);
document.getElementById("modal-backdrop").addEventListener("click", (e) => {
  if (e.target.id === "modal-backdrop") closeModal();
});
document.getElementById("main-cta-btn").addEventListener("click", async () => {
  const app = getSelectedApp();
  if (!app || app.coming_soon) return;
  const res = await window.pywebview.api.launch_app(app.app_id);
  if (!res.ok) showToast(res.error || "Failed", true);
});

window.addEventListener("pywebviewready", async () => {
  const data = await window.pywebview.api.bootstrap();
  appState = data.state;
  appCatalog = data.apps;
  render();
  if (appState.user) applyResponse(await window.pywebview.api.sync());
});
