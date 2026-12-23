#!/bin/bash
# sheet.sh <out.png> model.glb ... : front and back of each model on one sheet.
out="$1"; shift; d="$(mktemp -d)"; i=0
for f in "$@"; do i=$((i+1)); n=$(printf %02d $i)
 /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 -P "$(dirname "$0")/../look.py" -- "$f" "$d/$n.png" 35,215 2>&1 | grep -E '^BOUNDS|Error' | sed "s|^|$(basename "$f") |" &
 (( i % 4 == 0 )) && wait; done; wait
magick montage "$d"/*.png -tile 6x -geometry 320x320+0+0 "$out" 2>/dev/null || { cd "$d"; ls *.png | xargs -n 6 sh -c 'magick "$@" +append "row_$1"' _; magick row_*.png -append -resize 1920x "$out"; }
