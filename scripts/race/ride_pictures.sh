#!/bin/bash
# The menu tiles of racers 9 to 15: each vehicle with its rider, photographed in the game and cropped close to the rider.
# ride_pictures.sh <scratch folder>. Each line below: racer, left, top and side of the crop in the 1024 pixel photograph.
set -eu
cd "$(dirname "$0")/../.."
to="$1"; ui=unreal/Content/Survey/UI; mkdir -p "$to"
LOG=rides W=640 H=360 scripts/ue.sh play -NoCount -RaceTour -RaceAuto=eilat -RaceRidePictures="$to" -RaceOut="$to" > "$to/out.txt" 2>&1
while read -r racer x y side; do
  magick "$to/ride_$racer.png" -crop "${side}x$side+$x+$y" +repage -resize 384x384 "PNG32:$ui/Ride_$racer.png"
done <<'LIST'
9 305 184 490
10 314 264 558
11 239 300 500
12 278 186 546
13 275 350 467
14 405 214 592
15 375 226 546
LIST
