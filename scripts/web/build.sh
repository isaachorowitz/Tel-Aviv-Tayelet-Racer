#!/bin/bash
# The browser version, built from a lightened copy of the project so the Mac game's content is never touched.
# build.sh copy | light | cook | stage | all     LIGHT=pictures or LIGHT=meshes repeats one half of the lightening. NAMES='C_ D_' with LIGHT=meshes redoes just those models from the originals. Copy and output live in ~/Library/Caches/tayelet-racer/web.
set -euo pipefail
cd "$(dirname "$0")/../.."; root="$PWD"
engine="/Users/Shared/Epic Games/UE_5.9/Engine"; home="$HOME/Library/Caches/tayelet-racer"; web="$home/web"; copy="$web/game"
export WASM_EMSDK_ROOT="$home/emsdk" DOTNET_PROCESSOR_COUNT=8 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=2 RAYON_NUM_THREADS=4
logs="$HOME/Cleanup/Tel-Aviv-Tayelet-Racer/$(date +%F)-web"; mkdir -p "$logs" "$web"
step() {
  case "$1" in
    copy) # An instant copy on this disk. Code and settings are refreshed on every run; content only when asked for.
      if [[ ! -d "$copy/Content" || -n "${FRESH:-}" ]]; then mkdir -p "$copy"; for d in Content Build DerivedDataCache; do rm -rf "${copy:?}/$d"; cp -cR "unreal/$d" "$copy/$d"; done; rm -f "${copy:?}/light.json"; fi
      for d in Source Config Shaders; do rm -rf "${copy:?}/$d"; cp -cR "unreal/$d" "$copy/$d"; done
      mkdir -p "$copy/Binaries"; rm -rf "${copy:?}/Binaries/Mac"; cp -cR unreal/Binaries/Mac "$copy/Binaries/Mac"   # the editor half of the game
      cp unreal/TayeletRacer.uproject "$copy/"; cp -R scripts/web/project/. "$copy/"; cp site/public/{hero.webp,rubik450.woff2,rubik760.woff2} "$copy/Build/Wasm/Template/shell/"; cp site/public/icon.png "$copy/Build/Wasm/icon.png"; touch "$copy/BROWSER_COPY" ;;
    light) # Reducing a reduced model again would only make it worse, so the named ones start from the originals.
      for n in ${NAMES:-}; do (cd unreal/Content && find . -name "$n*.uasset" -type f ! -path './__External*' -print0) | while IFS= read -r -d '' f; do cp -c "unreal/Content/$f" "$copy/Content/$f"; done; done
      [[ -f "$copy/light.json" && -z "${LIGHT:-}" ]] || "$engine/Binaries/Mac/UnrealEditor-Cmd" "$copy/TayeletRacer.uproject" -run=pythonscript -script="$root/scripts/web/lighten.py" -RenderOffscreen -AllowCommandletRendering -unattended -nop4 -nosplash -nosound -RacerBatch -NoTrace -NoTraceServer -NoLiveCoding -NoZenAutoLaunch -ddc=RacerLocal -corelimit=8 -NoAnalytics -stdout -FullStdOutLogOutput > "$logs/light.log" 2>&1 || true
      grep -hE "LIGHT_READY|LogPython: Error|Traceback" "$logs/light.log" | tail -5; [[ -f "$copy/light.json" ]] ;;
    cook|stage) FRESH= step copy   # Always pack the current code and page; the lightened content stays.
      cook=(-cook); [[ "$1" == cook ]] || cook=(-skipcook)
      "$engine/Build/BatchFiles/RunUAT.sh" -NoP4 -nocompile -utf8output BuildCookRun -project="$copy/TayeletRacer.uproject" -unrealexe=UnrealEditor-Cmd -target=TayeletRacer -platform=Wasm -clientconfig=${CONFIG:-Shipping} \
        -build -skipbuildeditor -NoCompileEditor -unattended -map=/Game/Race/Tayelet "${cook[@]}" "-AdditionalCookerOptions=-ddc=RacerLocal -NoZenAutoLaunch -NoTrace -NoLiveCoding -corelimit=8 -SkipZenStore" -stage -pak -iostore -package -nodebuginfo -archive -archivedirectory="$web/out" > "$logs/$1.log" 2>&1 || { grep -E "Error|ERROR" "$logs/$1.log" | tail -20; exit 1; }
      python3 -I "$engine/Platforms/Wasm/Build/Tools/deploy/check_stage.py" "$web/out/Wasm" | tail -8; du -sh "$web/out/Wasm" ;;
    all) step copy; step light; step cook ;;
    *) echo 'Expected copy, light, cook, stage or all' >&2; exit 2 ;;
  esac
}
step "${1:-all}"
