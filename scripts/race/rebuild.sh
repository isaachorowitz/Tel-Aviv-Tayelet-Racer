#!/bin/bash
# Course data to playable map: rebuild.sh [--from course|track|dress|import] ; log in ~/Cleanup.
set -e; cd "$(dirname "$0")/../.."; PY=.venv/bin/python; F=${2:-course}; LOGD=~/Cleanup/Tel-Aviv-Tayelet-Racer/2026-12-23-build
case $F in course) $PY scripts/course_data.py | tail -3; $PY scripts/plan_level.py | head -1; /Applications/Blender.app/Contents/MacOS/Blender -b -P scripts/race/pavilions.py 2>&1 | grep -E 'BEACH_DONE|Error|error' | cut -c1-200;; esac
case $F in course|track) $PY scripts/race/track.py; $PY scripts/race/frontage.py | tail -4 | cut -c1-600; $PY scripts/race/landmarks.py; $PY scripts/race/palms.py;; esac
case $F in course|track|dress) $PY scripts/race/dress.py | tail -3 | cut -c1-900;; esac
RACE_STEPS=${STEPS:-materials,import_art,import_track,bake_race} scripts/ue.sh rendered scripts/race/steps.py > $LOGD/rebuild.log 2>&1 || true
grep -hE "MAT_OK|ART_READY|TRACK_READY|RACE_READY|STEP_FAIL|LogPython: Error" $LOGD/rebuild.log | cut -c1-400 | tail -12
