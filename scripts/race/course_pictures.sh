#!/bin/bash
# The small picture of each course on the menu: photographed in the game from the road, then cropped to the tile.
# course_pictures.sh <scratch folder> [course ...]. Each line below: course, metres between photographs, which one, where the crop starts.
set -eu
cd "$(dirname "$0")/../.."
to="$1"; shift; ui=unreal/Content/Survey/UI
while read -r id gap nth top; do
  if [[ $# -gt 0 && " $* " != *" $id "* ]]; then continue; fi
  mkdir -p "$to/$id"
  LOG="pictures-$id" W=1280 H=720 scripts/ue.sh play -NoCount -RaceViews="$id" -RaceViewGap="$gap" -RaceOut="$to/$id" < /dev/null > "$to/$id/out.txt" 2>&1
  from=$(find "$to/$id" -name "${id}_*.png" | sort -V | sed -n "${nth}p")
  magick "$from" -crop "1280x518+0+$top" +repage -resize 480x -modulate 104,112 -dither FloydSteinberg -colors 256 "PNG8:$ui/Course_$id.png"
  echo "$id from $(basename "$from")"
done <<'LIST'
boardwalk 441 7 110
street 435 5 40
mixed 439 5 60
uman 217 2 60
jerusalem 266 4 0
haifa 302 8 90
rothschild 279 3 40
eilat 248 3 70
deadsea 296 3 40
intercity 505 3 90
LIST
