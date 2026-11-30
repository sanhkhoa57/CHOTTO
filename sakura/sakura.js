// Giao diện Sakura (hoa anh đào) cho trang tải: hiệu ứng khi bật, cánh hoa rơi, và nút nhún kiểu sakuga.
// Đổi giao diện thật nằm trong index.html (cần inkReveal); file này chỉ trang trí, tắt hết vẫn dùng được.
// Dựa trên Sakuga VFX core (sakuga-core.js): nét phẳng hai tông + viền, rời đi bằng cách co lại chứ không mờ dần.
(function () {
  'use strict';
  var fx = window.SakugaFX;
  if (!fx) return;
  var root = document.documentElement, TAU = Math.PI * 2;
  var calm = function () { return fx.calm; };
  var isOn = function () { return root.hasAttribute('data-sakura'); };
  var night = function () { return root.getAttribute('data-theme') !== 'light'; };

  // Bảng màu hiệu ứng: trắng + hồng phấn + viền hồng mận. Hiệu ứng chỉ chạy ở chế độ Sakura nên đặt luôn một lần.
  // Ban đêm đổi nét viền sang hồng nhạt để hiệu ứng nổi trên nền tối. Gọi paint() ngay trước mỗi lần vẽ hiệu ứng.
  var P = fx.P;
  function paint() {
    var n = night();
    P.fill = '#fff7fa'; P.shade = n ? '#f39abd' : '#ffb8cf'; P.line = n ? '#ffd6e5' : '#9c2f5e'; P.accent = '#ff5c97'; P.ink = '#5a1838'; P.sfx = ['#ff6fa3', '#5a1838'];
  }

  // ---------- hình cánh hoa (đỉnh có khía chữ V như hoa anh đào thật) ----------
  function petalPath(s) {
    var p = new Path2D();
    p.moveTo(0, s);
    p.bezierCurveTo(s * 0.95, s * 0.35, s * 0.8, -s * 0.7, s * 0.24, -s);
    p.lineTo(0, -s * 0.74);
    p.lineTo(-s * 0.24, -s);
    p.bezierCurveTo(-s * 0.8, -s * 0.7, -s * 0.95, s * 0.35, 0, s);
    p.closePath();
    return p;
  }

  // Cánh hoa bung ra từ một điểm: bay theo sức bật, chậm dần vì gió, rơi lả tả, lật mặt, rồi co lại biến mất.
  function petals(x, y, o) {
    o = o || {};
    var n = o.n || 12, speed = o.speed || 210, size = o.size || 7, life = o.life || 1.2, dir = o.dir == null ? -Math.PI / 2 : o.dir, arc = o.arc || TAU;
    for (var i = 0; i < n; i++) (function () {
      var a = dir + (Math.random() - 0.5) * arc, v = speed * fx.rnd(0.45, 1.1), s = size * fx.rnd(0.7, 1.3);
      var vx = Math.cos(a) * v, vy = Math.sin(a) * v, spin = fx.rnd(-6, 6), flipW = fx.rnd(5, 11), ph = fx.rnd(TAU), L = life * fx.rnd(0.75, 1.05), drag = 3.2;
      var path = petalPath(s), h = fx.persist(function (k, t) {
        if (t >= L) { h.dead = true; return; }
        var e = (1 - Math.exp(-drag * t)) / drag, g = fx.g;
        var px = x + vx * e + Math.sin(t * 4 + ph) * 10 * t, py = y + vy * e + 70 * t * t;
        var shrink = 1 - Math.pow(fx.clamp((t / L - 0.6) / 0.4), 3);
        if (shrink < 0.04) return;
        var flip = Math.cos(t * flipW + ph);                     // lật mặt: dẹt theo một trục, phẳng như giấy
        g.translate(px, py); g.rotate(a + Math.PI / 2 + spin * t);
        g.scale(shrink, shrink * (0.25 + 0.75 * Math.abs(flip)));
        fx.shape(path, 0.85, s * 0.35, flip > 0 ? P.fill : '#ffe0ea');
      });
    })();
  }

  // ---------- khi bật / tắt giao diện ----------
  var btn = document.getElementById('sakuraBtn');
  var spin = new fx.Spring(0, 170, 13), pop = new fx.Spring(1, 520, 11), press = new fx.Spring(1, 520, 15);
  var driving = false, lastT = 0;
  function drive() {
    if (driving || !btn) return;
    driving = true; lastT = performance.now();
    requestAnimationFrame(function step(ms) {
      var dt = Math.min(0.034, Math.max(0, (ms - lastT) / 1000)); lastT = ms;
      var r = spin.step(dt), s = pop.step(dt), y = press.step(dt);
      btn.style.transform = 'scale(' + ((1 + (1 - y) * 0.5) * s).toFixed(3) + ',' + (y * s).toFixed(3) + ')';
      btn.style.setProperty('--r', r.toFixed(1) + 'deg');
      var still = Math.abs(r - spin.to) < 0.2 && Math.abs(spin.v) < 1 && Math.abs(s - 1) < 0.002 && Math.abs(pop.v) < 0.02 && Math.abs(y - 1) < 0.002 && Math.abs(press.v) < 0.02;
      if (still) { driving = false; btn.style.transform = ''; return; }
      requestAnimationFrame(step);
    });
  }
  if (btn) {
    btn.addEventListener('pointerdown', function () { press.to = 0.78; drive(); });
    ['pointerup', 'pointerleave', 'pointercancel', 'blur'].forEach(function (e) { btn.addEventListener(e, function () { press.to = 1; drive(); }); });
  }

  // Nhịp: nhấn (co dẹt) → khoảnh khắc nở (hoa bật to, xoay 144°, cánh hoa tung ra, chữ ポン) → cánh hoa trôi đi → lắng.
  function celebrate(on) {
    if (!btn) return;
    spin.to += on ? 144 : -72; pop.x = on ? 0.35 : 0.7; drive();
    if (calm()) return;
    paint();
    var c = fx.at(btn);
    if (!on) { fx.puff(c.x, c.y + 4, { size: 7, n: 3, life: 0.45 }); return; }   // tắt thì lặng lẽ
    petals(c.x, c.y, { n: 16, speed: 260, size: 7.5, life: 1.4, dir: Math.PI * 0.6, arc: Math.PI * 1.5 });
    fx.ticks(c.x, c.y, { n: 5, r: 22, len: 12, dir: Math.PI * 0.75, fan: 0.42, life: 0.45 });
    fx.later(90, function () { fx.kira(c.x - 26, c.y - 14, { r: 9, life: 0.55 }); });
    fx.later(200, function () { fx.kira(c.x + 18, c.y + 26, { r: 6, life: 0.5 }); });
    fx.sfx('pon', c.x - 70, c.y + 64, { size: 74, rot: -0.18, col: '#ffffff', edge: '#9c2f5e' });
  }

  // ---------- nút bấm kiểu sakuga (chỉ ở chế độ Sakura) ----------
  // Co dẹt khi giữ (rộng ra để giữ thể tích), bật nảy khi thả; khoảnh khắc bấm có cánh hoa + lấp lánh.
  var jelly = [];
  // soft: nhún nông hơn (dùng cho công tắc, vốn đã có chuyển động riêng bên trong).
  function bindJelly(el, soft) {
    if (el.__sk) return;
    var j = el.__sk = { el: el, s: new fx.Spring(1, 560, soft ? 22 : 15), p: new fx.Spring(1, 320, soft ? 18 : 12), live: false, low: soft ? 0.94 : 0.84, pop: soft ? 1.025 : 1.07, wide: soft ? 0.3 : 0.45 };
    jelly.push(j);
    el.addEventListener('pointerdown', function () { if (isOn() && !calm()) { j.s.to = j.low; wake(j); } });
    ['pointerup', 'pointerleave', 'pointercancel', 'blur'].forEach(function (e) { el.addEventListener(e, function () { if (j.live) j.s.to = 1; }); });
    el.addEventListener('click', function (ev) {
      if (!isOn() || calm()) return;
      j.p.x = j.pop; wake(j);
      if (el.__skQuiet) return;                                    // công tắc có hiệu ứng riêng
      paint();
      var r = el.getBoundingClientRect(), cx = ev.clientX && ev.detail ? ev.clientX : r.left + r.width / 2, cy = ev.clientY && ev.detail ? ev.clientY : r.top + r.height / 2;
      var x = cx + scrollX, y = cy + scrollY, big = el.classList.contains('btn-w');
      petals(x, y, { n: big ? 10 : 6, speed: big ? 200 : 150, size: big ? 6.5 : 5.5, life: 1, dir: -Math.PI / 2, arc: Math.PI * 1.3 });
      fx.kira(r.right + scrollX - 6, r.top + scrollY + 4, { r: big ? 9 : 7, life: 0.5 });
      if (big) fx.ticks(r.left + scrollX + 4, r.top + scrollY + 2, { n: 3, r: 10, len: 9, dir: -2.3, fan: 0.45, life: 0.4 });
    });
  }
  var ticking = false, jlast = 0;
  function wake(j) {
    j.live = true;
    if (ticking) return;
    ticking = true; jlast = performance.now();
    requestAnimationFrame(function step(ms) {
      var dt = Math.min(0.034, Math.max(0, (ms - jlast) / 1000)); jlast = ms;
      var any = false;
      jelly.forEach(function (q) {
        if (!q.live) return;
        var y = q.s.step(dt), p = q.p.step(dt);
        var still = Math.abs(y - 1) < 0.002 && Math.abs(q.s.v) < 0.02 && Math.abs(p - 1) < 0.002 && Math.abs(q.p.v) < 0.02 && q.s.to === 1;
        if (still) { q.live = false; q.el.style.transform = ''; return; }
        any = true;
        q.el.style.transform = 'scale(' + ((1 + (1 - y) * q.wide) * p).toFixed(3) + ',' + (y * p).toFixed(3) + ')';
      });
      if (any) requestAnimationFrame(step); else ticking = false;
    });
  }
  function bindAll() {
    document.querySelectorAll('.btn, .cap, #platforms [data-p="cta"]').forEach(bindJelly);
  }

  // ---------- hai công tắc kiểu anime (chỉ ở chế độ Sakura) ----------
  // Nghe ở pha capture để đọc trạng thái CŨ trước khi index.html đổi giao diện. Cả hai cùng nhịp:
  // nhấn (co dẹt) → bật đi (vệt tốc độ sau lưng) → khoảnh khắc đến nơi (tia nhấn + một chữ) → dư âm (sao hoặc mây) → lắng.
  function toggleFx(el, fn) {
    el.__skQuiet = true; bindJelly(el, true);
    el.addEventListener('click', function () { if (isOn() && !calm()) { paint(); fn(el.getBoundingClientRect()); } }, true);
  }
  var themeBtn = document.getElementById('themeBtn'), langBtn = document.getElementById('langBtn'), moveT = 0;
  if (themeBtn) toggleFx(themeBtn, function (r) {
    var toNight = !night(), y = r.top + scrollY + r.height / 2;
    var x1 = toNight ? r.right + scrollX - 16 : r.left + scrollX + 16, out = toNight ? 0 : Math.PI;
    themeBtn.classList.remove('sk-move'); void themeBtn.offsetWidth; themeBtn.classList.add('sk-move');
    clearTimeout(moveT); moveT = setTimeout(function () { themeBtn.classList.remove('sk-move'); }, 950);
    // Bản dịu: không vệt tốc độ; đến nơi (~0,3 giây, lúc nút tròn thật sự chạm mép) chỉ 3 tia ngắn + dư âm nhỏ + chữ nhỏ.
    fx.later(300, function () {
      fx.ticks(x1, y, { n: 3, r: 16, len: 7, dir: out, fan: 0.55, life: 0.42 });
      if (toNight) fx.kira(x1 + 16, y - 15, { r: 6, life: 0.6, col: '#fff0f6' });   // vào đêm: một ngôi sao lấp lánh cạnh trăng
      else fx.puff(x1 - 6, y + 4, { size: 5, n: 3, vx: 14, vy: -6, life: 0.55 });  // ra ngày: một cụm mây nhỏ
      fx.sfx('shu', x1 + (toNight ? -40 : 34), y + 40, { size: 42, rot: toNight ? -0.08 : 0.08, life: 0.8, col: '#ffffff', edge: '#9c2f5e' });
    });
  });
  if (langBtn) toggleFx(langBtn, function (r) {
    var toVi = langBtn.getAttribute('data-lang') !== 'vi', y = r.top + scrollY + r.height / 2;
    var x1 = toVi ? r.right + scrollX - 18 : r.left + scrollX + 18, out = toVi ? 0 : Math.PI;
    fx.later(120, function () {
      fx.ticks(x1, y, { n: 3, r: 15, len: 9, dir: out, fan: 0.55, life: 0.38 });
      fx.sfx('kachi', x1 + (toVi ? -10 : 10), y + 40, { size: 50, rot: toVi ? 0.12 : -0.12, col: '#ffffff', edge: '#9c2f5e' });
    });
  });
  bindAll();
  // Thẻ tải xuống được dựng lại bằng JS (đổi ngôn ngữ/nền tảng): gắn lại cho nút mới.
  // CHỈ canh #platforms: canh cả body thì demo gõ link ở đầu trang (đổi DOM ~25 lần/giây) làm quét lại liên tục.
  var plats = document.getElementById('platforms');
  if (plats) new MutationObserver(function () { plats.querySelectorAll('.btn, [data-p="cta"]').forEach(bindJelly); }).observe(plats, { childList: true, subtree: true });

  // ---------- cánh hoa rơi trên nền ----------
  // Một canvas phủ màn hình. Mỗi cánh vẽ sẵn thành ảnh nhỏ (ngày/đêm × mặt trước/sau), mỗi khung chỉ dán ảnh.
  // Đã thử CSS animation (transform) thay canvas: đo ra tốn CPU GẤP 3 (trình duyệt tính lại style mỗi khung), nên giữ canvas.
  var FPS = 30;
  var sky = null, sg = null, flakes = [], raf = 0, slast = 0, dpr = 1;
  function makeSky() {
    sky = document.createElement('canvas');
    sky.className = 'sakura-sky'; sky.setAttribute('aria-hidden', 'true');
    document.body.appendChild(sky); sg = sky.getContext('2d'); fit();
  }
  function fit() {
    if (!sky) return;
    dpr = Math.min(2, devicePixelRatio || 1);
    sky.width = innerWidth * dpr; sky.height = innerHeight * dpr;
  }
  addEventListener('resize', fit);
  function flake(top) {
    var s = fx.rnd(6, 10.5);
    return { x: Math.random() * innerWidth, y: top ? -fx.rnd(10, innerHeight * 0.9) : Math.random() * innerHeight, s: s, path: petalPath(s), img: {},
      vy: fx.rnd(26, 52), sway: fx.rnd(14, 34), sw: fx.rnd(0.6, 1.3), ph: fx.rnd(TAU), rot: fx.rnd(TAU), vr: fx.rnd(-1.2, 1.2), flipW: fx.rnd(1.4, 3.2) };
  }
  // [viền, tông bóng, mặt sáng, mặt sau]. Ban đêm: cánh hồng sáng hơn trên nền tối, viền hồng nhạt thay vì mực đậm.
  var DAY = ['rgba(156,47,94,.55)', '#ffb8cf', '#fff4f8', '#ffd9e6'], NIGHT = ['rgba(255,214,229,.5)', '#e27fa6', '#ffd6e5', '#f6b6cd'];
  function sprite(f, key, c, front) {
    if (f.img[key]) return f.img[key];
    var half = Math.ceil(f.s + 3), cv = document.createElement('canvas'), x = cv.getContext('2d');
    cv.width = cv.height = half * 2 * dpr;
    x.scale(dpr, dpr); x.translate(half, half);
    x.lineWidth = 1.6; x.strokeStyle = c[0]; x.stroke(f.path);
    x.save(); x.clip(f.path); x.fillStyle = c[1]; x.fillRect(-20, -20, 40, 40);
    x.translate(-f.s * 0.22, -f.s * 0.3); x.fillStyle = front ? c[2] : c[3]; x.fill(f.path); x.restore();
    cv.half = half;
    return (f.img[key] = cv);
  }
  // Lật mặt = dẹt theo trục dọc của cánh (giống giấy xoay trong gió).
  function drawFlake(f, t, n) {
    var flip = Math.cos(t * f.flipW + f.ph), x = f.x + Math.sin(t * f.sw + f.ph) * f.sway, front = flip > 0;
    var img = sprite(f, (n ? 'n' : 'd') + (front ? 1 : 0) + dpr, n ? NIGHT : DAY, front), a = f.rot + Math.sin(t * f.sw) * 0.5, sy = 0.22 + 0.78 * Math.abs(flip);
    var cs = Math.cos(a), sn = Math.sin(a);
    sg.setTransform(cs, sn, -sn * sy, cs * sy, x * dpr, f.y * dpr);     // = dịch → xoay → dẹt, ảnh đã ở độ phân giải dpr
    sg.drawImage(img, -img.half * dpr, -img.half * dpr);
  }
  var skyT = 0;                                                    // đồng hồ riêng: dừng rồi chạy lại thì cánh hoa không nhảy ngang
  function loop(ms) {
    if (!isOn() || document.hidden || root.classList.contains('idle')) { raf = 0; return; }
    raf = requestAnimationFrame(loop);
    if (ms - slast < 1000 / FPS - 2) return;                        // giới hạn khung hình (màn 120/144 Hz không vẽ gấp đôi)
    var dt = Math.min(0.05, (ms - slast) / 1000); slast = ms;
    skyT += dt;
    var t = skyT, n = night();
    sg.setTransform(1, 0, 0, 1, 0, 0); sg.clearRect(0, 0, sky.width, sky.height);
    for (var i = 0; i < flakes.length; i++) {
      var f = flakes[i];
      f.y += f.vy * dt; f.rot += f.vr * dt;
      if (f.y > innerHeight + 20) { flakes[i] = flake(false); flakes[i].y = -20; continue; }
      drawFlake(f, t, n);
    }
  }
  function startSky(rainIn) {
    if (calm() || raf) return;
    if (!sky) makeSky();
    var n = innerWidth < 600 ? 9 : 18;
    if (rainIn || flakes.length !== n) { flakes = []; for (var i = 0; i < n; i++) flakes.push(flake(rainIn)); }
    sky.hidden = false; slast = performance.now(); raf = requestAnimationFrame(loop);
  }
  function stopSky() {
    if (raf) cancelAnimationFrame(raf); raf = 0;
    if (sky) { sg.setTransform(1, 0, 0, 1, 0, 0); sg.clearRect(0, 0, sky.width, sky.height); sky.hidden = true; }
  }
  document.addEventListener('visibilitychange', function () { if (!document.hidden && isOn()) startSky(false); });
  window.addEventListener('chotto:wake', function () { if (isOn()) startSky(false); });   // có thao tác lại: chạy tiếp ngay

  function sync(rainIn) {
    if (btn) btn.setAttribute('aria-pressed', isOn() ? 'true' : 'false');
    if (isOn()) startSky(rainIn); else stopSky();
  }
  sync(false);
  window.ChottoSakura = { celebrate: celebrate, sync: sync };
})();
