// Browser check for the home page story.
//
//   python -m http.server 8123   (in the site root, or a staged copy)
//   NODE_PATH=<dir holding puppeteer> node tools/story/check.js http://localhost:8123/ [screenshot-dir]
//
// Exits 1 if anything fails. Real iPhones and Android phones still need a hand.
const assert = require('node:assert');
const puppeteer = require('puppeteer');
const [url = 'http://localhost:8123/', shots] = process.argv.slice(2);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const SIZES = {
  desktop: { width: 1440, height: 900 },
  // A 4K monitor as Windows drives it, at 150%.
  '4k': { width: 2560, height: 1440, deviceScaleFactor: 1.5 },
  phone: { width: 390, height: 844, isMobile: true, hasTouch: true, deviceScaleFactor: 2 },
};

// width, height with the browser's bar showing, height without it
const SCREENS = {
  'small phone': [320, 480, 568], android: [360, 592, 648], iphone: [390, 664, 745], tablet: [768, 954, 1024],
  'small phone on its side': [667, 331, 375], 'iphone on its side': [844, 340, 390],
};

async function open(browser, size, { calm, js = true, path = '', before } = {}) {
  const page = await browser.newPage();
  page.films = [];
  page.faults = [];
  page.on('request', (r) => /film-/.test(r.url()) && page.films.push(r.url()));
  page.on('pageerror', (e) => page.faults.push(String(e)));
  await page.setViewport(SIZES[size]);
  await page.setJavaScriptEnabled(js);
  if (calm) await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }]);
  if (before) await before(page);
  await page.goto(url + path, { waitUntil: 'load' });
  return page;
}
const state = (page) => page.evaluate(() => {
  const s = document.getElementById('story');
  const v = s.querySelector('video');
  return {
    on: s.classList.contains('story--on'), film: s.classList.contains('story--film'),
    scene: [...s.querySelectorAll('.scene')].findIndex((x) => x.classList.contains('is-on')),
    seen: [...s.querySelectorAll('.scene__copy')].map((x) => +getComputedStyle(x).opacity),
    at: v && v.currentTime / v.duration, paused: v && v.paused,
    wide: document.documentElement.scrollWidth - innerWidth,
  };
});
// n is a position in scenes: 0 is the top, 6 the end of the film.
const go = async (page, n, ms = 1100) => {
  await page.evaluate((k) => { const s = document.getElementById('story'); scrollTo(0, (s.offsetHeight - innerHeight) * k / 6); }, n);
  await wait(ms);
};

const checks = {
  async story(browser, size) {
    const page = await open(browser, size);
    await wait(400);
    let s = await state(page);
    assert(s.on && s.seen[0] === 1 && !page.films.length, 'pinned, first words up, no film before a scroll');
    if (shots) await page.screenshot({ path: `${shots}/${size}-0.png` });
    await page.evaluate(() => document.querySelector('.consent .btn--ghost')?.click());
    await go(page, 0.5, 2500);
    assert((await state(page)).film, 'film shown after the first scroll');
    for (const n of [0, 1, 2, 3, 4, 5, 4, 1]) {
      await go(page, n + 0.55);
      s = await state(page);
      assert.equal(s.scene, n);
      assert(s.seen[n] > 0.95 && s.seen.every((o, i) => i === n || o < 0.05), `only scene ${n} speaks: ${s.seen}`);
      assert(Math.abs(s.at - (n + 0.55) / 6) < 0.01 && s.paused, `film follows: ${s.at}`);
      assert(s.wide <= 0, 'no sideways scroll');
      if (shots) await page.screenshot({ path: `${shots}/${size}-${n + 1}.png` });
    }
    const want = size === '4k' ? ['desktop', '4k'] : [size];   // a 4K screen starts on the lighter film
    assert.deepEqual(page.films.map((u) => u.match(/film-(\w+)/)[1]), want, 'the right films, each once');
    assert.equal(await page.evaluate(() => document.querySelectorAll('.story video').length), 1, 'one film left');
    // Skip lands on the next section, clear of the navigation, with focus.
    await page.click('.story__foot a');
    await wait(500);
    const skip = await page.evaluate(() => ({
      focus: document.activeElement.id,
      gap: document.querySelector('#about .label').getBoundingClientRect().top - document.getElementById('nav').getBoundingClientRect().bottom,
      solid: document.getElementById('nav').classList.contains('nav--solid'),
    }));
    assert(skip.focus === 'about' && skip.gap > 0 && skip.solid, JSON.stringify(skip));
    // Asking for less motion part-way through is honoured at once.
    await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }]);
    await page.waitForFunction(() => !document.querySelector('.story--on'), { timeout: 3000 });
    s = await state(page);
    assert(!s.on && !s.film && s.at === null, `reduced motion unpins it: ${JSON.stringify(s)}`);
    assert.deepEqual(page.faults, []);
  },
  async stills(browser, size) {
    for (const opts of [{ calm: true }, { js: false },
      { before: (p) => p.evaluateOnNewDocument(() => Object.defineProperty(navigator, 'connection', { value: { saveData: true } })) }]) {
      const page = await open(browser, size, opts);
      if (opts.js === false) {
        // evaluate() still works with page scripts off
        const hidden = await page.evaluate(() => [...document.querySelectorAll('.r')].filter((x) => getComputedStyle(x).opacity === '0').length);
        assert.equal(hidden, 0, 'nothing invisible without JavaScript');
      }
      await page.evaluate(() => scrollTo(0, 1500));
      await wait(600);
      const s = await state(page);
      assert(!s.on && s.seen.every((o) => o === 1) && !page.films.length, JSON.stringify(s));
      if (shots && opts.calm) await page.screenshot({ path: `${shots}/${size}-stills.png`, fullPage: false });
    }
  },
  async broken(browser, size) {
    const page = await open(browser, size, { before: async (p) => {
      await p.setRequestInterception(true);
      p.on('request', (r) => (/film-/.test(r.url()) ? r.respond({ status: 404 }) : r.continue()));
    } });
    await go(page, 2.5, 1500);
    const s = await state(page);
    assert(s.on && !s.film && s.scene === 2 && s.seen[2] > 0.95, JSON.stringify(s));
    assert(await page.evaluate(() => { const i = document.querySelector('.scene.is-on img'); return i.complete && i.naturalWidth > 0; }), 'the still is there');
    assert.deepEqual(page.faults, []);
  },
  // Phones and a tablet, first with the browser's bar showing, then hidden. Headless
  // Chrome has no such bar, so its two heights are written into the stylesheet.
  async fit(browser, size) {
    const [width, small, large] = SCREENS[size];
    const page = await browser.newPage();
    const films = [];
    const view = (height) => page.setViewport({ width, height, isMobile: true, hasTouch: true, deviceScaleFactor: 3 });
    await view(small);
    await page.setRequestInterception(true);
    page.on('request', async (r) => {
      if (/film-/.test(r.url())) { films.push(r.url().match(/film-(\w+)/)[1]); return r.respond({ status: 404 }); }
      if (!/styles\.css/.test(r.url())) return r.continue();
      const px = (h) => (_, n) => `${n * h / 100}px`;
      const css = (await (await fetch(r.url())).text()).replace(/([\d.]+)lvh/g, px(large)).replace(/([\d.]+)svh/g, px(small));
      return r.respond({ contentType: 'text/css', body: css });
    });
    await page.goto(url, { waitUntil: 'load' });
    const look = () => page.evaluate(() => {
      const box = (s) => document.querySelector(s).getBoundingClientRect();
      const words = [...document.querySelectorAll('.scene.is-on .scene__copy > *')].filter((x) => x.offsetHeight).map((x) => x.getBoundingClientRect());
      const ask = document.querySelector('.consent')?.getBoundingClientRect();
      return {
        on: !!document.querySelector('.story--on'),
        menu: words[0].top - box('#nav .logo').bottom, foot: box('.story__foot').top - words.at(-1).bottom,
        ask: ask && words.some((w) => w.bottom > ask.top && w.right > ask.left),
        below: box('.story__foot').bottom - innerHeight, strip: innerHeight - box('.story__stage').bottom,
        wide: document.documentElement.scrollWidth - innerWidth,
      };
    });
    await page.waitForSelector('.consent');
    await wait(300);
    const fits = (s, when) => assert(s.on && s.menu > 0 && s.foot >= 0 && !s.ask && s.below <= 1 && s.strip <= 1 && s.wide <= 0, `${when}: ${JSON.stringify(s)}`);
    fits(await look(), 'asking for consent');
    await page.click('.consent .btn--ghost');
    await wait(200);
    fits(await look(), 'first words');
    await view(large);
    for (let n = 1; n < 6; n++) { await go(page, n + 0.55); fits(await look(), `scene ${n}`); }
    assert.deepEqual([...new Set(films)], [width > large ? 'desktop' : 'phone'], 'never the 4K film on a phone');
  },
  async jump(browser, size) {
    const page = await open(browser, size, { path: '#contact' });
    await wait(700);
    const top = await page.evaluate(() => document.getElementById('contact').getBoundingClientRect().top);
    assert(Math.abs(top) < 200, `lands on the section: ${top}`);
    assert.equal(page.films.length, 0, 'no film for a visitor who went straight past');
  },
};

async function run(c, s) {
  const browser = await puppeteer.launch({ headless: true });
  try { await checks[c](browser, s); console.log(`ok    ${c} ${s}`); }
  catch (e) { process.exitCode = 1; console.log(`FAIL  ${c} ${s}: ${e.message}`); }
  finally { await browser.close(); }
}

(async () => {
  const { story, fit, ...rest } = checks;
  await Promise.all(Object.keys(rest).flatMap((c) => Object.keys(SIZES).map((s) => run(c, s))));
  await Promise.all(Object.keys(SCREENS).map((s) => run('fit', s)));
  // The film has 1.1 seconds to come to rest, so nothing else may be decoding.
  for (const s of Object.keys(SIZES)) await run('story', s);
})();
