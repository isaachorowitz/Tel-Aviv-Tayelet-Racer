#!/bin/bash
# The browser version, built from a lightened copy of the project so the Mac game's content is never touched.
#   build.sh all            copy, light, cook: everything that has changed since the last time
#   build.sh stage          code, settings and page only; the content as it was last cooked
#   build.sh copy | light | cook   one step
# New and changed content is found by itself, and only that is lightened. FRESH=1 starts again from the originals, which is needed after a change to lighten.py. NAMES='C_ D_' redoes the models whose names start like that.
# COPY and OUT are the browser copy and the finished build. Both live in ~/Library/Caches/tayelet-racer/web, as game and out.
set -euo pipefail
cd "$(dirname "$0")/../.."; root="$PWD"
engine="/Users/Shared/Epic Games/UE_5.9/Engine"; home="$HOME/Library/Caches/tayelet-racer"; web="$home/web"; copy="${COPY:-$web/game}"; out="${OUT:-$web/out}"
export WASM_EMSDK_ROOT="$home/emsdk" DOTNET_PROCESSOR_COUNT=8 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=2 RAYON_NUM_THREADS=4 WEB_SCRIPTS="$root/scripts/web"
logs="$HOME/Cleanup/Tel-Aviv-Tayelet-Racer/$(date +%F)-web"; mkdir -p "$logs" "$web"
editor() { # editor <script> <log> <line that says it finished>
  "$engine/Binaries/Mac/UnrealEditor-Cmd" "$copy/TayeletRacer.uproject" -run=pythonscript -script="$root/scripts/web/$1" -RenderOffscreen -AllowCommandletRendering -unattended -nop4 -nosplash -nosound -RacerBatch -NoTrace -NoTraceServer -NoLiveCoding -NoZenAutoLaunch -ddc=RacerLocal -corelimit=8 -NoAnalytics -stdout -FullStdOutLogOutput > "$logs/$2.log" 2>&1 || true
  grep -hE "$3|LogPython: Error|Traceback" "$logs/$2.log" | tail -5; grep -q "$3" "$logs/$2.log"
}
code() { # Code, settings and the page are refreshed on every run.
  for d in Source Config Shaders; do rm -rf "${copy:?}/$d"; cp -cR "unreal/$d" "$copy/$d"; done
  mkdir -p "$copy/Binaries"; rm -rf "${copy:?}/Binaries/Mac"; cp -cR unreal/Binaries/Mac "$copy/Binaries/Mac"   # the editor half of the game
  cp unreal/TayeletRacer.uproject "$copy/"; cp -R scripts/web/project/. "$copy/"; for f in scripts/web/append/*.ini; do cat "$f" >> "$copy/Config/${f##*/}"; done
  # Local packaging still checks the Shipping binary, both texture sets and
  # Brotli round trips. Only compression effort changes in the disposable copy.
  if [[ "${LOCAL_WEB_STAGE:-0}" == 1 ]]; then
    printf '\n[/Script/WasmTargetPlatform.WasmTargetSettings]\nBrotliQualityRelease=5\n' >> "$copy/Platforms/Wasm/Config/WasmEngine.ini"
  fi
  if [[ -s "$copy/Build/Joined.txt" ]]; then { printf '\n[RaceJoined]\n; Pieces of the city that scripts/web/join.py made part of something larger.\nPlatforms="Wasm"\nbExcludeFromPaks=true\nbOverrideChunkManifest=true\n'; sed 's|^/Game/\(.*\)$|+Files=".../Content/\1.*"|' "$copy/Build/Joined.txt"; } >> "$copy/Platforms/Wasm/Config/WasmPakFileRules.ini"; fi
  # Procedural scenery samples this route at runtime. A code-only restage
  # still needs the current survey so the road lines up with its buildings.
  cp unreal/Content/Survey/courses.json "$copy/Content/Survey/courses.json"
  cp site/public/quick/audience.js "$copy/Build/Wasm/Template/shell/"
  cp site/public/{hero.webp,rubik450.woff2,rubik760.woff2,ziplyne.webp} "$copy/Build/Wasm/Template/shell/"; cp site/public/icon.png "$copy/Build/Wasm/icon.png"; python3 -I scripts/web/page.py unreal/Source unreal/Content/Survey/UI "$copy/Build/Wasm/Template/shell"; touch "$copy/BROWSER_COPY"
}
step() {
  case "$1" in
    copy) # An instant copy on this disk the first time, and after that only what is new or different.
      if [[ ! -d "$copy/Content" || -n "${FRESH:-}" ]]; then mkdir -p "$copy"; for d in Content Build DerivedDataCache; do rm -rf "${copy:?}/$d"; cp -cR "unreal/$d" "$copy/$d"; done; rm -f "${copy:?}"/{light.json,world.json,originals.json,changed.txt}; fi
      code; python3 -I scripts/web/sync.py unreal/Content "$copy" ;;
    light)
      [[ -f "$copy/light.json" && -f "$copy/world.json" && ! -s "$copy/changed.txt" && scripts/web/menu.txt -ot "$copy/world.json" && scripts/web/world.py -ot "$copy/world.json" && scripts/web/join.py -ot "$copy/world.json" ]] && { echo "nothing to lighten"; return; }
      new=; [[ -f "$copy/light.json" && -f "$copy/world.json" && -s "$copy/changed.txt" ]] && new="$copy/changed.txt"   # with no list, everything
      if [[ ! -f "$copy/light.json" ]]; then CHANGED= editor lighten.py light LIGHT_READY; elif [[ -s "$copy/changed.txt" ]]; then CHANGED="$copy/changed.txt" editor lighten.py light LIGHT_READY; fi
      cp -c unreal/Content/Race/Tayelet.umap "$copy/Content/Race/Tayelet.umap"; rm -f "${copy:?}/world.json"   # the map is cut in two, always from the whole one
      CHANGED="$new" editor world.py world WORLD_READY; rm -f "${copy:?}/changed.txt" ;;
    cook|stage) code; [[ -f "$copy/Build/LateChunk.txt" ]] || { echo "run build.sh light first" >&2; exit 1; }
      maps=$(cd "$copy/Content" && find Race -name '*.umap' | sort | sed "s|^|/Game/|;s|\.umap$||" | paste -sd+ -)
      cook=(-cook); [[ "$1" == cook ]] || cook=(-skipcook)
      # A single origin can offer BC and ASTC. Only the matching texture set is fetched.
      texture=()
      if [[ "${MOBILE_TEXTURES:-1}" == 1 ]]; then
        # Both sets need the same executable, even on a code-only restage.
        mobile_cook=("${cook[@]}")
        if [[ ! -d "$copy/Saved/Cooked/Wasm_ASTC" ]]; then mobile_cook=(-cook); fi
        "$engine/Build/BatchFiles/RunUAT.sh" -NoP4 -nocompile -utf8output BuildCookRun -project="$copy/TayeletRacer.uproject" -unrealexe=UnrealEditor-Cmd -target=TayeletRacer -platform=Wasm -cookflavor=ASTC -clientconfig=${CONFIG:-Shipping} \
          -build -skipbuildeditor -NoCompileEditor -unattended -map="$maps" "${mobile_cook[@]}" "-AdditionalCookerOptions=-ddc=RacerLocal -NoZenAutoLaunch -NoTrace -NoTraceServer -NoLiveCoding -corelimit=8 -SkipZenStore" -stage -pak -iostore -package -nodebuginfo -archive -archivedirectory="$out" "-ubtargs=-MaxParallelActions=8 -WaitMutex" > "$logs/astc.log" 2>&1 || { tail -25 "$logs/astc.log"; exit 1; }
        texture=("-WasmAddTextureSet=$out/Wasm_ASTC")
      fi
      tries=0 compile=-build; unset UE_SDKS_ROOT UE_SKIP_UBT_SDK_SETUP; while :; do
        "$engine/Build/BatchFiles/RunUAT.sh" -NoP4 -nocompile -utf8output BuildCookRun -project="$copy/TayeletRacer.uproject" -unrealexe=UnrealEditor-Cmd -target=TayeletRacer -platform=Wasm -clientconfig=${CONFIG:-Shipping} \
          $compile "${texture[@]}" -skipbuildeditor -NoCompileEditor -unattended -map="$maps" "${cook[@]}" "-AdditionalCookerOptions=-ddc=RacerLocal -NoZenAutoLaunch -NoTrace -NoLiveCoding -corelimit=8 -SkipZenStore" -stage -pak -iostore -package -nodebuginfo -archive -archivedirectory="$out" "-ubtargs=-MaxParallelActions=8 -WaitMutex" > "$logs/$1.log" 2>&1 && break
        # Unreal cannot check its browser tools while somebody else on this computer is compiling. Nothing is wrong then, and the build before
        # this has just used those tools: try the rest again, without that check. A platform with no folder under UE_SDKS_ROOT is not checked.
        grep -q "Failed to SetupSDK for platform 'Wasm'" "$logs/$1.log" && (( ++tries < 20 )) || { grep -E "Error|ERROR|error:" "$logs/$1.log" | tail -20; exit 1; }; compile=-skipbuild; mkdir -p "$copy/Intermediate/NoSdks"; export UE_SDKS_ROOT="$copy/Intermediate/NoSdks" UE_SKIP_UBT_SDK_SETUP=1; sleep 10
      done
      python3 -I scripts/web/own.py "$out/Wasm"
      python3 -I "$engine/Platforms/Wasm/Build/Tools/deploy/check_stage.py" "$out/Wasm" | tail -8; du -sh "$out/Wasm" ;;
    all) step copy; step light; step cook ;;
    *) echo 'Expected copy, light, cook, stage or all' >&2; exit 2 ;;
  esac
}
step "${1:-all}"
