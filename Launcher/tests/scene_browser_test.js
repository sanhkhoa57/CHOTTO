/* Loaded by the local browser QA harness, never by the launcher. */
(async () => {
  const results = [];
  const assert = (condition, label) => {
    if (!condition) throw new Error(label);
    results.push(label);
  };
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  const waitFor = async predicate => {
    for (let i = 0; i < 500; i++) { if (predicate()) return; await sleep(20); }
    throw new Error("Scene did not become ready");
  };
  try {
    await waitFor(() => window.launcherScene?.scene);
    const scene = window.launcherScene;
    const originalPause = scene.paused;
    assert(document.querySelectorAll('.store-shot').length === 0, 'gallery shows one image without thumbnail strip');
    const firstCounter = document.querySelector('.gallery-counter').textContent;
    const mediaQuery = window.matchMedia;
    window.matchMedia = query => query.includes('prefers-reduced-motion') ? {matches:true} : mediaQuery(query);
    document.querySelector('.gallery-arrow.next').click();
    await waitFor(() => document.querySelector('.gallery-counter').textContent !== firstCounter);
    window.matchMedia = mediaQuery;
    assert(document.querySelectorAll('.gallery-featured img').length === 1, 'next slide settles on one image');
    document.querySelector('[data-modal-tab="plans"]').click();
    assert(document.querySelectorAll('.m-plan').length === 2 && document.querySelectorAll('#m-buy').length === 1, 'plans offer Free and Pro, only Pro can be bought');
    const details = document.querySelector(".detail-grid").getBoundingClientRect();
    const action = document.querySelector(".action-bar").getBoundingClientRect();
    const title = document.querySelector(".hero-logo-title").getBoundingClientRect();
    assert(details.left >= 0 && details.right <= innerWidth && details.bottom <= innerHeight,
      "details stay inside the resized viewport");
    assert(action.right <= innerWidth && action.bottom <= innerHeight && details.right < action.left,
      "launch button remains visible without overlapping details");
    assert(title.bottom < details.top, "title and details do not overlap at this window size");
    scene.setPaused(false);
    const keys = ["chotto-link", "chotto-multitasking", "chotto-learning"];
    for (const key of keys) {
      await scene.select(key);
      assert(scene.scene?.character.complete && scene.canvas.classList.contains("ready"), `${key}: both layers loaded`);
      scene.stop();
      scene.render(1);
      const first = scene.context.getImageData(0, 0, scene.canvas.width, scene.canvas.height).data;
      scene.render(3);
      const second = scene.context.getImageData(0, 0, scene.canvas.width, scene.canvas.height).data;
      let differences = 0;
      for (let i = 0; i < first.length; i += 16) if (first[i] !== second[i]) differences++;
      assert(differences > 100, `${key}: visible motion between frames`);
      const character = document.createElement("canvas");
      character.width = 1448; character.height = 1086;
      const context = character.getContext("2d");
      context.drawImage(scene.scene.character, 0, 0);
      assert(context.getImageData(30, 30, 1, 1).data[3] === 0, `${key}: character has real transparency`);
    }
    // A later selection wins even when earlier image promises complete afterward.
    await Promise.all([scene.select(keys[0]), scene.select(keys[1]), scene.select(keys[2])]);
    assert(scene.appId === keys[2] && scene.scene.config.name === "learning", "rapid selection keeps the last scene");
    scene.setPaused(true);
    assert(!scene.running && !scene.frame && scene.canvas.dataset.state === "paused", "pause cancels the animation loop");
    assert(localStorage.getItem("chotto-scene-paused") === "true", "pause preference persists");
    scene.setPaused(false);
    assert(scene.running, "resume restarts animation");
    window.dispatchEvent(new Event("blur"));
    assert(!scene.running && !scene.frame, "blur cancels the animation loop");
    window.dispatchEvent(new Event("focus"));
    assert(scene.running, "focus resumes animation");
    document.getElementById("modal-backdrop").classList.add("open");
    await sleep(20);
    assert(!scene.running, "modal suspends scene");
    document.getElementById("modal-backdrop").classList.remove("open");
    await sleep(20);
    assert(scene.running, "closing modal resumes scene");
    // Exercise the same branch used by the OS media-query change event.
    const actualMotion = scene.motion;
    scene.motion = { matches: true };
    scene.sync();
    assert(!scene.running && scene.button.disabled && scene.canvas.dataset.state === "reduced", "reduced motion renders a still frame");
    scene.motion = actualMotion;
    scene.sync();
    // Reject an asset load and ensure the existing static hero stays usable.
    scene.cache.set(keys[0], Promise.reject(new Error("Simulated missing asset")));
    await scene.select(keys[0]);
    assert(scene.canvas.dataset.state === "error" && !scene.canvas.classList.contains("ready"), "load error falls back to the static hero");
    scene.cache.delete(keys[0]);
    await scene.select(keys[1]);
    await scene.select(keys[0]);
    assert(scene.canvas.classList.contains("ready"), "scene recovers after returning to the app");
    scene.setPaused(originalPause);
    assert(!(window.sceneErrors || []).length, "no uncaught browser errors");
    document.body.dataset.qa = "passed";
  } catch (error) {
    results.push(`FAILED: ${error.message}`);
    document.body.dataset.qa = "failed";
  }
  const output = document.createElement("pre");
  output.id = "scene-test-results";
  output.textContent = JSON.stringify(results, null, 2);
  document.body.append(output);
})();
