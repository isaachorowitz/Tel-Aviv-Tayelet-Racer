#!/bin/bash
# Drive whole races with no picture: drive.sh <out folder> [course ...]. The clock is fixed, so results repeat.
set -u
cd "$(dirname "$0")/../.."; out="$1"; shift; mkdir -p "$out"; [ $# -eq 0 ] && set -- boardwalk street mixed
for c in "$@"; do
  LOG="drive_$c" scripts/ue.sh play -NullRHI -UseFixedTimeStep -FPS=60 -benchmark -RaceAuto=$c -RaceOut="$out" ${EXTRA:-} > "$out/$c.log" 2>&1 &
done
wait
for c in "$@"; do echo "== $c"; grep -oE "RACE_(BEGIN|RESULT|FINISH).*" "$out/$c.log" | head -14; echo "recoveries: $(grep -c RACE_RECOVER "$out/$c.log")"; grep -oE "RACE_RECOVER.*" "$out/$c.log" | sort | uniq -c | sort -rn | head -12; grep -E "Fatal|Assertion|appError|Ensure" "$out/$c.log" | head -3; done
