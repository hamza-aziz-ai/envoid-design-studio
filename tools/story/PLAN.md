# Homepage scroll story

The reasoning is in `docs/DECISIONS.md` D-030. This is how to remake the footage.

1. Render the take at both sizes, outside the repository. Each run skips frames that already exist, so it can be stopped and resumed. Desktop, 3840 x 2160: `blender -b --factory-startup --python tools/story/film.py -- --fmt d --tex "$PWD/assets/textures" --out <frames>/desktop --spp 32 --scale 300 --sub 3`. Phone, 1280 x 1920: the same with `--fmt m --out <frames>/phone --spp 40 --scale 200`. Add `--scale 40 --spp 16 --sub 1` instead for a quick look.
2. Encode: `tools/story/encode.sh <frames>/desktop 4k 3840 28`, `tools/story/encode.sh <frames>/desktop desktop 1920 29` and `tools/story/encode.sh <frames>/phone phone 900 29`.
3. Check: serve the site root on port 8123, with a browser that plays HEVC, and run `tools/story/check.js`; the command is at the top of that file.

Limits: 4K film 27 MiB, desktop film 12 MiB, phone film 6 MiB, opening still 300 KiB, 120 KiB and 65 KiB. Any other footage works under the same file names as long as it runs through six equal chapters.
