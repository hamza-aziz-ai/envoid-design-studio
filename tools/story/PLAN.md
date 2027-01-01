# Homepage scroll story: agreed plan and state

Agreed by Claude and Codex in council on 2027-01-01, from two reels the owner sent (a scroll-driven construction film, and a building whose floor lifts out into a cutaway model). We copy the technique, not the design or wording. Nothing is pushed or deployed without the owner's approval.

## State

- Done: this plan, and `film.py`, a first draft of the Blender scene. Three low-resolution test frames of shot A rendered without errors. Shots B and C have never been run.
- Not started: page markup, styles, `story.js`, encoding, stills, the browser test, the decision record.

## Film

- One original house modelled in Blender and rendered locally, labelled "Illustration". No paid service and no upload.
- Six equal chapters: empty plot at sunrise, structure, finished house at dusk, the house opens into an unfurnished cutaway, bare living room, the same room furnished. `film.py` currently furnishes the cutaway; the council agreed on unfurnished.
- Judge one still per chapter by eye first, then a short cutaway sample, then render everything. Start near 264 to 288 frames per rendition.
- H.264 MP4, no audio, no B-frames, fast start. Compare GOP 1 with GOP 6 on the real footage. Desktop 1280x720, target 6 MiB, ceiling 8. Phone 640x960, composed separately, target 2 MiB, ceiling 3. Opening still at most 120 KiB desktop, 60 KiB phone.
- Raw renders and .blend files stay out of the repository.

## Page

- Replaces only the hero. The h1, its line and both buttons stay on the first screen, without `.r`. The hero metadata moves below the stage. Everything from the marquee down stays.
- CSS sticky stage inside a tall wrapper, with normal scrolling. Move `overflow:hidden` from `.hero` to the media layer or sticky fails.
- Without JavaScript, or with reduced motion, Save-Data, 2g or failed media: six stills with their text in normal flow. `story.js` enables pinning only after it has initialised, then re-applies any URL hash.
- The film is fetched into a Blob after the first scroll and only while the story is on screen, because Python's http.server serves no byte ranges. Check `response.ok`, allow one outstanding seek with the newest position winning, and keep the still until a frame is presented. Chapters are `video.duration / 6`.
- Visible "Skip the story" link to `#about`, with focus moved there and clear of the fixed nav.
- `.r` content must be visible without JavaScript: `main.js` turns on the hidden state once its observer exists, and reduced motion must still win.
- Fixed file names in `assets/story/`, with one pattern added to `tools/stage.sh` to stamp them, and `tools/check_site.py` extended to any deferred media attribute. New footage can then be swapped in without page edits.

## Copy

1. The existing h1 block, unchanged.
2. Drawn first, then *built*. Working drawings and structural coordination your contractor can build from.
3. From first sketch to *handover*. Architecture, interiors and execution from one studio.
4. Every room, *planned together*. Layouts resolved as one plan, before work starts on site.
5. Light comes before *finishes*. Sun path and daylight studies guide openings, shading and orientation.
6. A space *ready to use*. Joinery, materials, lighting and styling, managed to handover.

## Proof

Existing gates at their current thresholds, plus one Puppeteer check at desktop and phone size: all six scenes, reverse scrolling, hash links, skip focus, the consent panel on the first screen, no film request in excluded modes, and media failure. Real iOS Safari and Android need a device test before any claim of smoothness.

## Later, if the owner wants it

Clickable floors and rooms, as in the second reel, behind the existing lazy three.js boundary (D-026, D-027).
