#!/bin/bash
# Race the packaged public game off screen: try.sh <app> <out folder> [course ...]. One race at a time, real clock, with pictures.
# TIER=1 or 2 tests the lighter picture settings. EXTRA adds options, for example EXTRA=-RaceTour for a picture of every screen.
set -u
app="$1"; out="$2"; shift 2; [ $# -eq 0 ] && set -- boardwalk street mixed
bin="$app/Contents/MacOS/$(plutil -extract CFBundleExecutable raw "$app/Contents/Info.plist")"
for c in "$@"; do
  mkdir -p "$out/$c"; rm -f "$out/$c/result.txt"
  "$bin" -RenderOffscreen -windowed -ResX=1920 -ResY=1080 -ForceRes -nosound -unattended -NoCount "-RaceAuto=$c" "-RaceOut=$out/$c" "-RaceTier=${TIER:-0}" ${EXTRA:-} > "$out/$c/out.txt" 2>&1 & pid=$!
  # A race takes about three minutes; a hung game is stopped after eight.
  for _ in $(seq 96); do sleep 5; kill -0 $pid 2>/dev/null || break; done
  if kill -0 $pid 2>/dev/null; then kill $pid; echo "$c: stopped after eight minutes"; fi
  wait $pid; echo "$c exit=$?"; cat "$out/$c/result.txt" 2>/dev/null || echo "$c: no result"
done
