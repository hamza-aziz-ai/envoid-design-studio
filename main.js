// nav: solid on scroll + mobile toggle
const nav = document.getElementById('nav');
const burger = document.getElementById('burger');

// On the home page it stays clear over the pinned story and turns solid after it.
const onScroll = () => {
  const story = document.querySelector('.story--on');
  nav.classList.toggle('nav--solid', window.scrollY > (story ? story.offsetHeight - 80 : 40));
};
onScroll();
addEventListener('scroll', onScroll, { passive: true });

burger.addEventListener('click', () => {
  const open = nav.classList.toggle('nav--open');
  burger.setAttribute('aria-expanded', String(open));
  burger.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
});
document.getElementById('menu').addEventListener('click', e => {
  if (e.target.tagName === 'A') burger.click();
});

// reveal on scroll
const io = new IntersectionObserver((entries) => {
  entries.forEach(e => {
    if (!e.isIntersecting) return;
    e.target.classList.add('in');
    io.unobserve(e.target);
  });
}, { rootMargin: '0px 0px -8% 0px' });
document.querySelectorAll('.r').forEach((el, i) => {
  el.style.transitionDelay = `${Math.min(i % 4, 3) * 70}ms`;
  io.observe(el);
});

document.getElementById('yr').textContent = String(new Date().getFullYear());

// Gallery lightbox.
//
// The tiles are plain links to the full image, so without JavaScript, or
// before this runs, clicking one still works — it just leaves the page. This
// upgrades that to an overlay using a native <dialog>, which brings the focus
// trap, Escape handling and inertness of the rest of the page for free.
const grid = document.querySelector('.gal__grid');
if (grid && typeof HTMLDialogElement === 'function') {
  const shots = [...document.querySelectorAll('.shot')];

  const box = document.createElement('dialog');
  box.className = 'lb';
  box.setAttribute('aria-label', 'Project image');
  box.innerHTML =
    '<button class="lb__x" type="button" aria-label="Close">&times;</button>' +
    '<button class="lb__nav lb__nav--prev" type="button" aria-label="Previous image">&#8249;</button>' +
    '<button class="lb__nav lb__nav--next" type="button" aria-label="Next image">&#8250;</button>' +
    '<figure class="lb__fig"><img alt=""><figcaption class="lb__cap"></figcaption></figure>';
  document.body.append(box);

  const shown = box.querySelector('img');
  const caption = box.querySelector('.lb__cap');
  let at = 0;

  const show = (i) => {
    at = (i + shots.length) % shots.length;
    const link = shots[at];
    const thumb = link.querySelector('img');
    // The href is the JPEG, so the link still works without JavaScript; in the
    // overlay prefer the widest WebP the tile already offers.
    const source = link.querySelector('source');
    const widest = source && source.srcset.split(',').pop().trim().split(' ')[0];
    shown.src = widest || link.href;
    shown.alt = thumb.alt;
    caption.textContent = thumb.alt;
  };

  shots.forEach((link, i) => link.addEventListener('click', (e) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;  // let people open it in a tab
    e.preventDefault();
    show(i);
    box.showModal();
  }));

  box.querySelector('.lb__x').addEventListener('click', () => box.close());
  box.querySelector('.lb__nav--prev').addEventListener('click', () => show(at - 1));
  box.querySelector('.lb__nav--next').addEventListener('click', () => show(at + 1));

  box.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowLeft') { e.preventDefault(); show(at - 1); }
    if (e.key === 'ArrowRight') { e.preventDefault(); show(at + 1); }
  });

  // A click that lands on the dialog itself is a click on its backdrop: the
  // figure and buttons sit above it and stop the event there.
  box.addEventListener('click', (e) => { if (e.target === box) box.close(); });

  // Returning focus to the tile that was opened keeps keyboard order sensible.
  box.addEventListener('close', () => shots[at].focus());
}

/* Client testimonials.
   Reads /testimonials.json, written by tools/sync-testimonials.mjs from reviews
   a client left in the mobile app and a human approved. The section ships
   hidden and only reveals itself when there is something to show, so the page
   is never a heading above an empty space.

   SECURITY: every string in that file was typed by a member of the public.
   It is written with textContent and createTextNode only — never innerHTML,
   never concatenated into markup. The sync script strips control characters
   and caps lengths, which limits damage but is not an escaping layer.

   No Review or AggregateRating structured data is emitted here, deliberately:
   Google's policy disallows self-serving reviews on a business's own pages and
   the penalty is a manual action. See docs/REVIEWS-CONTRACT.md. */
const wall = document.getElementById('testimonials');
// tools/stage.sh adds data-src at deploy time, and only when testimonials.json
// is actually present. Without it we do not fetch at all: a 404 is logged to
// the console by the browser whatever the code does with the response, and
// that costs the whole Lighthouse best-practices score on every page load.
if (wall && wall.dataset.src) {
  const list = wall.querySelector('.says');

  const card = ({ name, rating, body, project, date }) => {
    const item = document.createElement('li');
    item.className = 'say r';

    if (Number.isInteger(rating) && rating >= 1 && rating <= 5) {
      const stars = document.createElement('p');
      stars.className = 'say__stars';
      stars.textContent = '★'.repeat(rating) + '☆'.repeat(5 - rating);
      stars.setAttribute('role', 'img');
      stars.setAttribute('aria-label', `${rating} out of 5`);
      item.append(stars);
    }

    const quote = document.createElement('blockquote');
    quote.className = 'say__body';
    quote.textContent = body;              // never innerHTML
    item.append(quote);

    const who = document.createElement('p');
    who.className = 'say__who';
    who.append(document.createTextNode(name || 'Client'));
    const meta = [project, date].filter(Boolean).join(' · ');
    if (meta) {
      const small = document.createElement('span');
      small.textContent = meta;
      who.append(small);
    }
    item.append(who);
    return item;
  };

  // A missing file is the normal state until the first review is approved, so
  // failure here is silent by design: no console noise, no empty section.
  fetch(wall.dataset.src, { cache: 'no-cache' })
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      // reviews.json (left on Google) and testimonials.json (written in the
      // app) have the same row shape under different keys.
      const src = data && (Array.isArray(data.reviews) ? data.reviews : data.testimonials);
      const rows = (Array.isArray(src) ? src : [])
        .filter((t) => t && typeof t.body === 'string' && t.body.trim().length >= 10);
      if (!rows.length) return;
      // Six fills two rows of three and one row of two cleanly at every
      // breakpoint; a seventh leaves a hole in the grid that reads as a blank
      // card. The rest stay in the file for the app, and the link below goes
      // to the full set.
      rows.slice(0, 6).forEach((t) => list.append(card(t)));

      // Say where they came from. Attribution is the honest part and the part
      // Google's terms care about; the link sends readers to the real profile,
      // where the reviews are complete and current.
      if (data.source === 'google') {
        const note = document.createElement('p');
        note.className = 'says__from r';
        note.append(document.createTextNode('These reviews were left on Google. '));
        if (typeof data.profile === 'string' && data.profile.startsWith('https://')) {
          const a = document.createElement('a');
          a.href = data.profile;              // href, never innerHTML
          a.target = '_blank';
          a.rel = 'noopener';
          a.textContent = 'Read them all, or add your own';
          note.append(a);
        }
        list.insertAdjacentElement('afterend', note);
      }

      wall.hidden = false;
      // The reveal observer has already run by now, so show these directly.
      list.querySelectorAll('.r').forEach((el) => el.classList.add('in'));
    })
    .catch(() => {});
}
