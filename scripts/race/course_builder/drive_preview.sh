#!/bin/bash
# Run from the fresh project produced by stage_unreal.py.
set -eu
cd "$(dirname "$0")"
engine="/Users/Shared/Epic Games/UE_5.9/Engine"
project="$PWD/unreal/TayeletRacer.uproject"
id=$(python3 -c 'import json; print(json.load(open("preview.json"))["id"])')
if [[ ! -f unreal/Content/Race/CoursePreview.umap ]]; then
    bash scripts/ue.sh build
    bash scripts/ue.sh python bake_preview.py
fi
mode=(-game -windowed -ResX=1280 -ResY=720)
if [[ ${1:-} == editor ]]; then mode=(-NoSplash); shift; fi
exec "$engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$project" /Game/Race/CoursePreview \
    "${mode[@]}" "-RaceDrive=$id" -RaceField=1 -RacePure -RaceNoHud -NoCount -NoAnalytics -NoLiveCoding \
    -nosound -NoZenAutoLaunch -ddc=RacerLocal -nop4 "$@"
