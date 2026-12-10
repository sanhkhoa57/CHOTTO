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
  },
};

const APP_MEDIA = {
  "chotto-link": {
    hero: "assets/hero-hold-on.png",
    icon: "assets/logo.png",
    logo: true,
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
    icon: "assets/hero-multitasking.png",
    iconPos: "90% 12%",
    characterIcon: true,
    previews: ["assets/hero-multitasking.png"],
    features_vi: [],
    features_en: [],
  },
  "chotto-learning": {
    hero: "assets/hero-learning.png",
    icon: "assets/hero-learning.png",
    iconPos: "88% 12%",
    characterIcon: true,
    previews: ["assets/hero-learning.png"],
    features_vi: [],
    features_en: [],
  },
};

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
    vi: ["Full mọi app Chotto", "1 thiết bị duy nhất", "Token Ed25519 30 ngày"],
    en: ["All Chotto apps", "1 device only", "30-day Ed25519 token"],
  },
  {
    tier: "ultra",
    name: "Ultra",
    price: "Ultra",
    vi: ["Full mọi app Chotto", "1 thiết bị duy nhất", "Ưu tiên tính năng AI"],
    en: ["All Chotto apps", "1 device only", "Priority AI features"],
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
      const isReady = item.status === "installed" || item.status === "dev";
      row.innerHTML = `
        <div class="app-row-icon ${media.logo ? "is-logo" : ""} ${media.characterIcon ? "is-character" : ""}" style="background-image:url('${media.icon}');background-position:${media.iconPos || "center"}"></div>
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
    crossfadeHero(media.hero, media.heroPos);
    document.getElementById("hero-title").textContent = app.name;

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

  // Right Column (Matches "Friends That Play" compact 3-row list)
  const quickList = document.getElementById("quick-list");
  quickList.innerHTML = `
    <button class="quick-row" data-modal="plans">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 3l2.6 5.3L20 9.1l-4 3.9.9 5.5L12 15.8 7.1 18.5 8 13 4 9.1l5.4-.8L12 3Z"/></svg>

      <div>
        <div class="quick-title">${appState.tier.toUpperCase()}</div>
        <div class="quick-sub">${t("plan_sub")}</div>
      </div>
    </button>
    <button class="quick-row" data-modal="devices">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg>

      <div>
        <div class="quick-title">${appState.current_device_name}</div>
        <div class="quick-sub">${appState.is_current_device_registered ? t("device_sub_reg") : t("device_sub_none")}</div>
      </div>
    </button>
    <button class="quick-row" data-modal="account">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 2l-2 2m-7.6 7.6a5.5 5.5 0 1 1-7.8 7.8 5.5 5.5 0 0 1 7.8-7.8Zm0 0L15.5 7.5m0 0 3 3L22 7l-3-3m-3.5 3.5L19 4"/></svg>

      <div>
        <div class="quick-title">${t("token_title")}</div>
        <div class="quick-sub">${appState.last_token ? t("token_valid") : t("token_none")}</div>
      </div>
    </button>
  `;
  quickList.querySelectorAll("[data-modal]").forEach((btn) => {
    btn.addEventListener("click", () => openModal(btn.getAttribute("data-modal")));
  });

  if (modalOpen) renderModal();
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
            ? `<div class="muted">Local Dev Account</div>
               <div class="m-input-row">
                 <input id="m-email" type="email" placeholder="you@example.com" />
                 <button class="m-btn primary" id="m-login">${t("sign_in")}</button>
               </div>`
            : `<div class="m-row">
                 <div><strong>${appState.user.email}</strong><div class="muted">${appState.tier.toUpperCase()} · 1 Device</div></div>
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
        const res = await window.pywebview.api.login(document.getElementById("m-email").value);
        applyResponse(res);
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
            <strong>${appState.current_device_name}</strong>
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
                <div><div>${d.name}</div><div class="mono muted">${d.machine_id}</div></div>
                <button class="m-btn danger" data-rem="${d.machine_id}">${t("remove")}</button>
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
  if (res.ok === false && res.error) showToast(res.error, true);
  render();
}

// Events
document.getElementById("win-close-btn").addEventListener("click", () => window.pywebview.api.close_window());
document.getElementById("win-min-btn").addEventListener("click", () => window.pywebview.api.minimize_window());
document.getElementById("lang-toggle").addEventListener("click", () => {
  lang = lang === "vi" ? "en" : "vi";
  render();
});
document.getElementById("search-input").addEventListener("input", (e) => {
  searchQuery = e.target.value;
  render();
});
document.getElementById("user-chip-btn").addEventListener("click", () => openModal("account"));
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
});
