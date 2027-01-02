// The home page story: pins the six scenes and ties a film to the scroll.
//
// Without this file, or for a visitor who asked for less motion or less data,
// the scenes are six stills with their words, one after another.
(() => {
  const story = document.getElementById('story');
  if (!story) return;
  const stage = story.querySelector('.story__stage');
  const scenes = [...story.querySelectorAll('.scene')];
  const dots = story.querySelectorAll('.story__rail i');
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const tall = matchMedia('(min-height: 300px)');
  const mouse = matchMedia('(pointer: fine)');
  const wide = matchMedia('(min-aspect-ratio: 1/1)');
  const net = navigator.connection || {};
  const clamp = (n) => Math.min(1, Math.max(0, n));

  let on = false;
  let video = null;  // the film on show
  let coming = null; // the newest film asked for: null until the visitor starts scrolling
  let refused = false; // the browser will not play it, as in iOS low power mode: seek instead
  let pace = 0;     // how fast it is moving, in scenes a second
  let at = 0;       // where the film is, in scenes: 0 to scenes.length
  let frame = 0;
  let then = 0;     // when the last step was taken

  const where = () => clamp(-story.getBoundingClientRect().top / (story.offsetHeight - stage.offsetHeight)) * scenes.length;
  // Real pixels, so a 4K screen gets the 4K film unless its connection is slow
  // or the browser cannot play HEVC. Phones and tablets, whose small screens count
  // as many pixels, are spared the download.
  // It starts on the lighter one, which is there in a fraction of the time.
  const hevc = document.createElement('video').canPlayType('video/mp4; codecs="hvc1.1.6.L150.B0"');
  const films = () => (!wide.matches ? [story.dataset.filmPhone]
    : mouse.matches && innerWidth * devicePixelRatio > 2200 && hevc && net.effectiveType !== '3g' ? [story.dataset.film, story.dataset['film-4k']] : [story.dataset.film]);
  const inView = () => story.getBoundingClientRect().bottom > 0;

  function words() {
    const now = Math.min(scenes.length - 1, Math.floor(at));
    scenes.forEach((scene, i) => {
      const into = i ? clamp((at - i - 0.04) / 0.2) : 1;
      const out = i < scenes.length - 1 ? clamp((i + 0.96 - at) / 0.2) : 1;
      scene.style.setProperty('--seen', Math.min(into, out).toFixed(3));
      scene.classList.toggle('is-on', i === now);
      dots[i].classList.toggle('is-on', i === now);
    });
  }

  // Going down, the film plays at whatever speed catches up with the scroll:
  // decoding in order is far smoother than jumping, above all in 4K. Going up, or
  // after a long jump, it seeks: one at a time, and the seeked event brings us
  // back here for the newest position.
  function follow() {
    if (!video || !(video.duration > 0) || video.seeking) return;
    const gap = Math.min(at / scenes.length * video.duration, video.duration - 0.03) - video.currentTime;
    const speed = pace / scenes.length * video.duration;
    // While the scroll is moving, being a little ahead means slowing down, not
    // stopping: every stop and start costs several frames.
    if (gap < 3 && gap > (speed > 0.2 ? -0.3 : 0.03) && !refused) {
      // The scroll's own speed, corrected to trail it by two frames.
      const rate = Math.min(16, Math.max(speed > 0.2 ? 0.25 : 1, speed + (gap - 0.08) * 5));
      if (Math.abs(rate / video.playbackRate - 1) > 0.15) video.playbackRate = rate;
      if (video.paused) video.play().catch(() => { refused = true; });
      return;
    }
    if (!video.paused) video.pause();
    if (gap < -0.03 || gap > 0.03) video.currentTime += gap;
  }

  // Glide towards the scroll position, so a mouse wheel's steps do not show. The
  // same glide at 60 and 144 Hz, and no skipping ahead while the film is in view.
  function tick(now) {
    const gap = where() - at;
    const ms = Math.min(Math.max(now - then, 1), 50);
    const move = Math.abs(gap) < 0.002 || !inView() ? gap : gap * (1 - Math.exp(-ms / 130));
    then = now;
    at += move;
    pace += (move / ms * 1000 - pace) * 0.15;
    words();
    follow();
    frame = Math.abs(where() - at) > 0 || (video && !video.paused) ? requestAnimationFrame(tick) : 0;
  }

  // The whole file, then a blob: seeking then never depends on the server
  // answering byte ranges. Any failure simply leaves what is there in place.
  // With more than one film, each better one takes over once it can be drawn.
  async function load([src, ...better]) {
    const mine = coming = document.createElement('video');
    Object.assign(mine, { className: 'story__film', muted: true, playsInline: true, preload: 'auto', tabIndex: -1 });
    mine.setAttribute('aria-hidden', 'true');
    try {
      const res = await fetch(src);
      if (!res.ok) return;
      const url = URL.createObjectURL(await res.blob());
      if (coming !== mine) return URL.revokeObjectURL(url);
      const show = () => {
        if (coming !== mine) return;
        const old = video;
        if (old) mine.style.transition = 'none';
        mine.classList.add('is-drawn');
        story.classList.add('story--film');
        video = mine;
        drop(old);
        follow();
        if (better.length) load(better);
      };
      mine.addEventListener('seeked', () => { if (video === mine) follow(); });
      mine.addEventListener('error', () => { if (video === mine) unload(); else drop(mine); });
      mine.addEventListener('loadedmetadata', async () => {
        // iOS paints nothing until a video has played, so play it for an instant.
        try { await mine.play(); } catch { /* refused: seeking may still work */ }
        mine.pause();
        // Uncover it only once a frame has really been drawn.
        if (mine.requestVideoFrameCallback) mine.requestVideoFrameCallback(show);
        else mine.addEventListener('seeked', show, { once: true });
        mine.currentTime = Math.min(at / scenes.length * mine.duration + 0.03, mine.duration - 0.03);
      }, { once: true });
      mine.src = url;
      scenes[0].before(mine);
    } catch { /* offline or blocked */ }
  }

  function drop(film) {
    if (!film) return;
    film.remove();
    if (film.src) URL.revokeObjectURL(film.src);
  }

  function unload() {
    story.classList.remove('story--film');
    drop(video);
    if (coming !== video) drop(coming);
    video = coming = null;
  }

  function onScroll() {
    if (!on) return;
    if (!frame) { then = performance.now(); frame = requestAnimationFrame(tick); }
    if (!coming && where() > 0 && where() < scenes.length && inView()) load(films());
  }

  function apply() {
    on = !calm.matches && tall.matches && !net.saveData && !/2g/.test(net.effectiveType || '');
    story.classList.toggle('story--on', on);
    if (!on) unload();
    dispatchEvent(new Event('scroll')); // the navigation and the scenes re-read the page
  }

  addEventListener('scroll', onScroll, { passive: true });
  addEventListener('resize', onScroll);
  calm.addEventListener('change', apply);
  tall.addEventListener('change', apply);
  wide.addEventListener('change', () => { unload(); onScroll(); });
  // A faded-out scene keeps its buttons in the tab order: bring it back into view.
  scenes[0].addEventListener('focusin', () => { if (on && at > 0.7) scrollTo(0, 0); });

  apply();
  // Pinning made the page longer, so a link straight to a section needs redoing.
  if (on && location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
})();
