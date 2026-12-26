#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
race=../../../unreal/Source/TayeletRacer/Race
scratch="$HOME/Cleanup/Tel-Aviv-Tayelet-Racer/$(date +%F)-feel/scorecard"
mkdir -p "$scratch"
work=$(mktemp -d "$scratch/run.XXXXXX")
trap 'rm -f "${work:?}/drive" "${work:?}/simulation" "${work:?}/original-keys"; rmdir "$work"' EXIT
# Compile one translation unit to avoid three compiler launches on a busy machine.
clang++ -std=c++17 -O2 -ffp-contract=off -Wall -Wextra -I. -I"$race" \
  -include KartSim.cpp -include Hands.cpp drive.cpp -o "$work/drive"
python3 score.py "$work/drive" ../../../unreal/Content/Survey/courses.json
