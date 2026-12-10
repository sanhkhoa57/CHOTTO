/* Layered, local Canvas scenes. No video, network service or animation library. */
(() => {
  "use strict";
  const WIDTH = 1448, HEIGHT = 1086;
  const SCENES = {
    "chotto-link": {
      name: "hold-on", kind: "forest", foot: [1000, 1040],
      eyes: [[998, 300, 24, 27, -.10], [1087, 319, 22, 25, .27]],
      skin: "#f5c9ae",
    },
    "chotto-multitasking": {
      name: "multitasking", kind: "office", foot: [1060, 1020], eyes: [],
    },
    "chotto-learning": {
      name: "learning", kind: "library", foot: [1050, 1020],
      eyes: [[1024, 296, 25, 26, -.10], [1105, 307, 21, 24, .28]],
      skin: "#f7d4b9",
    },
  };

  function imageAt(url) {
    return new Promise((resolve, reject) => {
      const image = new Image();
      image.onload = () => resolve(image);
      image.onerror = () => reject(new Error(`Scene image unavailable: ${url}`));
      image.src = url;
    });
  }

  class LauncherScene {
    constructor() {
      this.canvas = document.getElementById("hero-scene");
      this.context = this.canvas.getContext("2d", { alpha: false });
      this.button = document.getElementById("scene-toggle");
      this.host = this.canvas.parentElement;
      this.cache = new Map();
      this.motion = matchMedia("(prefers-reduced-motion: reduce)");
      this.pointer = matchMedia("(hover: hover) and (pointer: fine)");
      this.target = { x: 0, y: 0 };
      this.position = { x: 0, y: 0 };
      this.velocity = { x: 0, y: 0 };
      this.time = 0;
      this.frame = 0;
      this.sequence = 0;
      this.blurred = false;
      this.lang = "vi";
      try { this.paused = localStorage.getItem("chotto-scene-paused") === "true"; }
      catch { this.paused = false; }
      this.tick = this.tick.bind(this);
      this.button.addEventListener("click", () => this.setPaused(!this.paused));
      this.motion.addEventListener("change", () => this.sync());
      this.pointer.addEventListener("change", () => this.resetPointer());
      document.addEventListener("visibilitychange", () => this.sync());
      window.addEventListener("blur", () => { this.blurred = true; this.resetPointer(); this.sync(); });
      window.addEventListener("focus", () => { this.blurred = false; this.sync(); });
      document.addEventListener("pointermove", event => {
        if (!this.pointer.matches || !this.running || event.pointerType === "touch") return;
        const rect = this.host.getBoundingClientRect();
        this.target.x = Math.max(-1, Math.min(1, (event.clientX - rect.left) / rect.width * 2 - 1));
        this.target.y = Math.max(-1, Math.min(1, (event.clientY - rect.top) / rect.height * 2 - 1));
      }, { passive: true });
      document.documentElement.addEventListener("pointerleave", () => this.resetPointer());
      this.resizeObserver = new ResizeObserver(() => this.resize());
      this.resizeObserver.observe(this.host);
      this.overlayObserver = new MutationObserver(() => this.sync());
      for (const id of ["modal-backdrop", "image-viewer"]) {
        this.overlayObserver.observe(document.getElementById(id), { attributes: true, attributeFilter: ["class", "hidden"] });
      }
      window.addEventListener("pagehide", () => this.stop());
      window.addEventListener("pageshow", () => this.sync());
      this.updateButton();
    }

    async select(appId) {
      const config = SCENES[appId];
      if (!config || this.appId === appId) return;
      const sequence = ++this.sequence;
      this.appId = appId;
      this.stop();
      this.scene = null;
      this.canvas.classList.remove("ready");
      this.canvas.dataset.state = "loading";
      this.updateButton();
      if (!this.context) { this.canvas.dataset.state = "error"; this.updateButton(); return; }
      try {
        if (!this.cache.has(appId)) {
          const pending = Promise.all([
            imageAt(`assets/scenes/${config.name}-background.png`),
            imageAt(`assets/scenes/${config.name}-character.png`),
          ]).then(([background, character]) => ({ config, background, character }));
          this.cache.set(appId, pending);
          pending.catch(() => this.cache.delete(appId));
        }
        const scene = await this.cache.get(appId);
        // A slower previous selection must never overwrite the current app.
        if (sequence !== this.sequence) return;
        this.scene = scene;
        this.time = 0;
        this.position = { x: 0, y: 0 };
        this.velocity = { x: 0, y: 0 };
        this.resetPointer();
        this.resize();
        this.canvas.classList.add("ready");
        this.sync();
      } catch (error) {
        if (sequence !== this.sequence) return;
        this.canvas.dataset.state = "error";
        this.updateButton();
        console.warn("Using the static launcher artwork.", error);
      }
    }

    setLanguage(lang) { this.lang = lang; this.updateButton(); }
    setPaused(value) {
      this.paused = Boolean(value);
      try { localStorage.setItem("chotto-scene-paused", String(this.paused)); } catch { /* Optional preference. */ }
      this.sync();
    }
    resetPointer() { this.target.x = 0; this.target.y = 0; }
    get occluded() {
      return document.getElementById("modal-backdrop").classList.contains("open") ||
        !document.getElementById("image-viewer").hidden;
    }
    updateButton() {
      const still = this.paused || this.motion.matches;
      const vi = this.lang === "vi";
      const label = this.motion.matches ? (vi ? "Đang giảm chuyển động theo hệ thống" : "System reduced motion enabled") :
        still ? (vi ? "Bật scene động" : "Play animated scene") : (vi ? "Tạm dừng scene động" : "Pause animated scene");
      this.button.title = label;
      this.button.setAttribute("aria-label", label);
      this.button.setAttribute("aria-pressed", String(still));
      this.button.disabled = !this.scene || this.motion.matches;
      this.button.innerHTML = still ? '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="m8 5 11 7-11 7Z"/></svg>' :
        '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 5h4v14H6zm8 0h4v14h-4z"/></svg>';
    }
    stop() {
      cancelAnimationFrame(this.frame);
      this.frame = 0;
      this.running = false;
      this.last = 0;
    }
    sync() {
      this.stop();
      this.updateButton();
      if (!this.scene) return;
      const reduced = this.motion.matches;
      const suspended = document.hidden || this.blurred || this.occluded;
      this.canvas.dataset.state = reduced ? "reduced" : this.paused ? "paused" : suspended ? "suspended" : "running";
      if (reduced) {
        this.position.x = this.position.y = 0;
        this.render(0);
      } else {
        // Never leave the mascot frozen halfway through a blink.
        this.render(this.time, this.paused || suspended);
      }
      if (reduced || this.paused || suspended) return;
      this.running = true;
      this.frame = requestAnimationFrame(this.tick);
    }
    resize() {
      const rect = this.host.getBoundingClientRect();
      const dpr = Math.min(devicePixelRatio || 1, 1.5);
      this.canvas.width = Math.max(1, Math.round(rect.width * dpr));
      this.canvas.height = Math.max(1, Math.round(rect.height * dpr));
      if (this.scene) this.render(this.motion.matches ? 0 : this.time, !this.running);
    }
    tick(now) {
      if (!this.running) return;
      this.frame = requestAnimationFrame(this.tick);
      if (!this.last) { this.last = now; return; }
      const elapsed = (now - this.last) / 1000;
      if (elapsed < 1 / 30) return;
      this.last = now;
      const dt = Math.min(elapsed, .08);
      this.time += dt;
      // Damped pointer spring; integrate in small steps after a delayed frame.
      const steps = Math.ceil(dt / .016);
      for (let n = 0; n < steps; n++) {
        const step = dt / steps;
        for (const axis of ["x", "y"]) {
          this.velocity[axis] += (100 * (this.target[axis] - this.position[axis]) - 20 * this.velocity[axis]) * step;
          this.position[axis] += this.velocity[axis] * step;
        }
      }
      this.render(this.time);
    }

    render(time, noBlink = false) {
      if (!this.scene || !this.context) return;
      const g = this.context;
      const { config, background, character } = this.scene;
      const w = this.canvas.width, h = this.canvas.height;
      // Overscan prevents empty edges even at maximum pointer travel.
      const scale = Math.max(w / WIDTH, h / HEIGHT) * 1.018;
      g.setTransform(scale, 0, 0, scale, (w - WIDTH * scale) / 2, (h - HEIGHT * scale) / 2);
      g.imageSmoothingEnabled = true;
      g.imageSmoothingQuality = "high";
      const px = this.position.x, py = this.position.y;
      g.save();
      g.translate(-px * 3, -py * 2);
      g.drawImage(background, 0, 0, WIDTH, HEIGHT);
      this.drawAtmosphere(g, config.kind, time);
      g.restore();

      // Fit the full mascot independently of the background cover crop.
      // Wide/maximized windows must not crop her head or feet.
      const characterScale = Math.min(w / WIDTH, h / HEIGHT);
      const characterX = (w - WIDTH * characterScale) * .72;
      const characterY = h - HEIGHT * characterScale;
      g.setTransform(characterScale, 0, 0, characterScale, characterX, characterY);
      g.save();
      const breath = Math.sin(time * Math.PI * 2 / 4.8);
      const [fx, fy] = config.foot;
      g.translate(fx + px * 5, fy + py * 2);
      g.rotate(Math.sin(time * Math.PI * 2 / 7.2) * .0015);
      g.scale(1 + breath * .0013, 1 + breath * .003);
      g.translate(-fx, -fy);
      g.drawImage(character, 0, 0, WIDTH, HEIGHT);
      if (!noBlink && config.eyes.length) {
        const phase = (time + (config.kind === "library" ? 1.3 : 0)) % 5.7;
        const blink = phase > 4.9 && phase < 5.14 ? Math.sin((phase - 4.9) / .24 * Math.PI) : 0;
        if (blink > .08) this.drawBlink(g, config, blink);
      }
      g.restore();
      if (config.kind === "forest") {
        g.setTransform(scale, 0, 0, scale, (w - WIDTH * scale) / 2, (h - HEIGHT * scale) / 2);
        this.drawLeaves(g, time, px);
      }
    }

    drawBlink(g, config, close) {
      // Two cel poses, like a drawn anime blink; no rubbery iris scaling.
      if (close < .45) return;
      for (const [x, y, rx, ry, angle] of config.eyes) {
        g.save();
        g.translate(x, y);
        g.rotate(angle);
        g.beginPath();
        g.ellipse(0, 0, rx + 3, ry + 3, 0, 0, Math.PI * 2);
        g.fillStyle = config.skin;
        g.fill();
        g.strokeStyle = "#282332";
        g.lineWidth = 3.5;
        g.lineCap = "round";
        g.beginPath();
        g.moveTo(-rx + 2, 1);
        g.quadraticCurveTo(0, 14, rx - 2, 1);
        g.moveTo(-rx + 5, 3);
        g.lineTo(-rx + 1, 7);
        g.moveTo(rx - 5, 3);
        g.lineTo(rx - 1, 7);
        g.stroke();
        g.restore();
      }
    }

    drawAtmosphere(g, kind, time) {
      g.save();
      if (kind === "forest") {
        // Small warm changes inside the lantern; keep the flat anime palette.
        g.fillStyle = `rgba(255,216,136,${.055 + .025 * Math.sin(time * 1.8)})`;
        g.fillRect(1252, 240, 44, 69);
      } else if (kind === "office") {
        // Three wisps rising from the desk cup.
        g.strokeStyle = "rgba(231,226,217,.24)";
        g.lineWidth = 2;
        for (let i = 0; i < 3; i++) {
          const phase = (time * .19 + i / 3) % 1;
          const y = 568 - phase * 63;
          const x = 553 + i * 11;
          g.globalAlpha = Math.sin(phase * Math.PI);
          g.beginPath();
          g.moveTo(x, y);
          g.bezierCurveTo(x - 8, y - 10, x + 10 + Math.sin(time + i) * 4, y - 17, x + 1, y - 29);
          g.stroke();
        }
      } else {
        // Sparse dust in daylight, away from the reading panels.
        g.fillStyle = "#e6ddbe";
        for (let i = 0; i < 7; i++) {
          const phase = (time * .025 + i * .143) % 1;
          g.globalAlpha = Math.sin(phase * Math.PI) * .28;
          const x = 820 + ((i * 83) % 520) + Math.sin(time * .26 + i) * 10;
          const y = 500 - phase * 370;
          g.beginPath();
          g.arc(x, y, 1.4, 0, Math.PI * 2);
          g.fill();
        }
      }
      g.restore();
    }
    drawLeaves(g, time, pointer) {
      for (let i = 0; i < 4; i++) {
        const phase = (time / 25 + i * .26) % 1;
        const x = 270 + i * 310 + Math.sin(time * .6 + i * 2) * 20 + pointer * 9;
        const y = -50 + phase * 1180;
        g.save();
        g.translate(x, y);
        g.rotate(Math.sin(time * .8 + i) * .6 + .5);
        g.scale(.7 + i * .12, .65);
        g.fillStyle = i % 2 ? "#82936c" : "#647f69";
        g.globalAlpha = .8;
        g.beginPath();
        g.moveTo(-9, 0);
        g.quadraticCurveTo(0, -8, 10, 0);
        g.quadraticCurveTo(0, 8, -9, 0);
        g.fill();
        g.restore();
      }
    }
  }
  window.launcherScene = new LauncherScene();
})();
