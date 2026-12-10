/* One screenshot at a time, with a single timer across app/language changes. */
window.launcherGallery = {
  indices: new Map(),
  mount(host, shots, key, lang, open) {
    clearInterval(this.timer);
    if (!shots.length || !shots[0][0]) return;
    let index = this.indices.get(key) ?? (shots.length > 1 ? 1 : 0);
    let busy = false, start = null, suppressClick = false;
    host.classList.add('carousel');
    const stage = document.createElement('button');
    stage.type = 'button'; stage.className = 'gallery-featured';
    const counter = document.createElement('span'); counter.className = 'gallery-counter';
    const draw = () => {
      const img = new Image(); img.src = shots[index][0]; img.alt = shots[index][1]; img.draggable = false;
      stage.replaceChildren(img);
      stage.setAttribute('aria-label', `${lang === 'vi' ? 'Xem ảnh' : 'View image'} ${index+1}/${shots.length}: ${img.alt}`);
      counter.textContent = `${index+1} / ${shots.length}`;
    };
    const restart = () => {
      clearInterval(this.timer);
      if (shots.length > 1) this.timer = setInterval(() => {
        if (!document.hidden && !host.matches(':hover') && !host.querySelector(':focus-visible') && start === null &&
            !document.querySelector('.modal-backdrop.open') && document.getElementById('image-viewer').hidden) move(1);
      }, 10000);
    };
    const move = async direction => {
      if (busy || shots.length < 2) return;
      busy = true;
      const old = stage.querySelector('img');
      index = (index + direction + shots.length) % shots.length;
      this.indices.set(key, index);
      const next = new Image(); next.src = shots[index][0]; next.alt = shots[index][1]; next.draggable = false;
      try { await next.decode(); } catch { /* Keep native broken-image alt if unavailable. */ }
      if (!stage.isConnected) return;
      stage.append(next);
      if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
        const options = {duration:280,easing:'cubic-bezier(0.23,1,0.32,1)'};
        const out = old.animate({transform:['translateX(0)', `translateX(${-direction*100}%)`]}, options);
        const incoming = next.animate({transform:[`translateX(${direction*100}%)`, 'translateX(0)']}, options);
        await Promise.all([out.finished, incoming.finished]);
      }
      if (!stage.isConnected) return;
      draw(); busy = false; restart();
    };
    stage.addEventListener('click', () => {
      if (suppressClick) { suppressClick = false; return; }
      if (!busy) open(shots[index][0], shots[index][1], stage);
    });
    stage.addEventListener('pointerdown', event => {
      if (event.button !== 0) return;
      start = {x:event.clientX,y:event.clientY}; suppressClick = false;
      stage.setPointerCapture(event.pointerId);
    });
    stage.addEventListener('pointerup', event => {
      if (!start) return;
      const dx = event.clientX-start.x, dy = event.clientY-start.y; start = null;
      if (Math.abs(dx)>35 && Math.abs(dx)>Math.abs(dy)) { suppressClick = true; move(dx<0 ? 1 : -1); }
      restart();
    });
    stage.addEventListener('pointercancel', () => {start=null; suppressClick=true; restart();});
    stage.addEventListener('keydown', event => {
      if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
        event.preventDefault(); move(event.key === 'ArrowRight' ? 1 : -1);
      }
    });
    host.append(stage);
    if (shots.length > 1) {
      for (const [direction, label, symbol] of [[-1,lang==='vi'?'Ảnh trước':'Previous image','‹'],[1,lang==='vi'?'Ảnh tiếp':'Next image','›']]) {
        const button = document.createElement('button'); button.type='button';
        button.className=`gallery-arrow ${direction<0?'previous':'next'}`;
        button.textContent=symbol; button.setAttribute('aria-label',label);
        button.onclick=()=>move(direction); host.append(button);
      }
      host.append(counter);
    }
    draw(); restart();
  },
};
