#!/usr/bin/env bash
# Turn film.py's frames into one film and its six stills.
#
#   tools/story/encode.sh <frames-dir> <desktop|4k|phone> <width> <crf>
#
# Writes assets/story/film-NAME.mp4 and still-1..6-NAME.webp. A short GOP and no
# B-frames make every position quick to seek to. The 4K film is HEVC, which holds
# the same detail in two thirds of the size; browsers without it keep the 1080p one.
set -euo pipefail
IN="${1:?frames}"; NAME="${2:?desktop, 4k or phone}"; WIDTH="${3:?width}"; CRF="${4:?crf}"
OUT="$(dirname "$0")/../../assets/story"
SUB=$(( $(ls "$IN" | grep -c '^F') / 264 ))          # film.py --sub
CODEC=(-c:v libx264 -preset slow -g 8 -bf 0)
[ "$NAME" = 4k ] && CODEC=(-c:v libx265 -preset medium -tag:v hvc1 -x265-params log-level=error:keyint=12:min-keyint=12:bframes=0:scenecut=0:aq-mode=3)
ffmpeg -v error -y -framerate 24 -i "$IN/F%04d.png" -vf "scale=$WIDTH:-2:flags=lanczos,format=yuv420p" \
  -an "${CODEC[@]}" -crf "$CRF" -movflags +faststart "$OUT/film-$NAME.mp4"
n=0
for f in 1 78 116 156 206 264; do                    # one from the middle of each scene, and both ends
  n=$((n + 1))
  ffmpeg -v error -y -i "$IN/F$(printf %04d $(( (f - 1) * SUB + 1 ))).png" -vf "scale=$WIDTH:-2:flags=lanczos" -quality 78 "$OUT/still-$n-$NAME.webp"
done
ffprobe -v error -count_frames -select_streams v -show_entries stream=width,height,nb_read_frames:format=size -of default=nw=1 "$OUT/film-$NAME.mp4"
