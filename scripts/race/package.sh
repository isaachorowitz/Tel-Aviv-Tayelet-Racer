#!/bin/bash
# Build the playable Mac game. No arguments: compile, cook, stage. --cook: skip compiling. --stage: reuse the last cook.
# RELEASE=1 builds the public version (no console, no log) into unreal/Release instead; scripts/release/mac.sh signs it.
set -euo pipefail
cd "$(dirname "$0")/../.."
root="$PWD"
engine="/Users/Shared/Epic Games/UE_5.9/Engine"
export DOTNET_PROCESSOR_COUNT=8 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=2 RAYON_NUM_THREADS=4
config=Development; out=Output; if [[ -n "${RELEASE:-}" ]]; then config=Shipping; out=Release; export CONFIG=Shipping; fi
case "${1:-}" in "") scripts/ue.sh build; scripts/ue.sh game ;; --cook|--stage) ;; *) echo 'Expected no arguments, --cook or --stage' >&2; exit 2 ;; esac
cook=(-cook); if [[ "${1:-}" == --stage ]]; then cook=(-skipcook); fi
maps=$(cd unreal/Content && find Race -name '*.umap' | sort | sed "s|^|/Game/|;s|\.umap$||" | paste -sd+ -)   # every course's level; one that isn't named here is left out without a word
opts="-ddc=RacerLocal -NoZenAutoLaunch -NoTrace -NoTraceServer -NoLiveCoding -NoEditorAnalytics -NoAnalytics -RacerBatch -corelimit=8 -oversubscriptionratio=1.5 -asyncassetcompilationmaxconcurrency=4 -asyncstaticmeshcompilationmaxconcurrency=4 -SkipZenStore"
"$engine/Build/BatchFiles/RunUAT.sh" -NoP4 -nocompile -utf8output BuildCookRun \
    -project="$root/unreal/TayeletRacer.uproject" -unrealexe=UnrealEditor-Cmd -target=TayeletRacer -platform=Mac \
    -clientconfig=$config -architecture=arm64 -skipbuild -skipbuildeditor -unattended -NoCompileEditor \
    -map="$maps" "${cook[@]}" "-AdditionalCookerOptions=$opts" -stage -pak -iostore -package -nodebuginfo \
    -archive -archivedirectory="$root/unreal/$out"
