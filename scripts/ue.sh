#!/bin/bash
# One local development action for Tel Aviv Tayelet Racer.
set -eu
cd "$(dirname "$0")/.."
root="$PWD"
engine="/Users/Shared/Epic Games/UE_5.9/Engine"
project="$root/unreal/TayeletRacer.uproject"
editor="$engine/Binaries/Mac/UnrealEditor-Cmd"
logs="$HOME/Cleanup/Tel-Aviv-Tayelet-Racer/$(date +%F)-unreal"
mkdir -p "$logs" unreal/Saved/UnrealBuildTool
cp unreal/Config/UnrealBuildTool/BuildConfiguration.xml unreal/Saved/UnrealBuildTool/
export DOTNET_PROCESSOR_COUNT=8 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4
common=(-unattended -nop4 -nosplash ${SOUND:+-NonRealtimeAudio} $([[ -n "${SOUND:-}" ]] || echo -nosound) -NoLoadingScreen -NoScreenMessages -NoLiveCoding -NoAnalytics -NoCrashDialog -stdout -FullStdOutLogOutput -NoTrace -NoTraceServer -NoZenAutoLaunch -ddc=RacerLocal -NoEditorAnalytics -corelimit=8 -RacerBatch -oversubscriptionratio=1.5 -asyncassetcompilationmaxconcurrency=4 -asyncstaticmeshcompilationmaxconcurrency=4 -ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocol.ModelContextProtocolSettings]:bAutoStartServer=False -NoSplashScreen)
action="$1"; shift
case "$action" in
  build|game)
    target=TayeletRacer; config=${CONFIG:-Development}
    if [[ "$action" = build ]]; then target=TayeletRacerEditor; config=Development; set -- -NoEngineChanges "$@"; fi
    # Several builds may start at once: they take turns.
    turn="$HOME/Library/Caches/tayelet-racer/build.turn"; mkdir -p "${turn%/*}"
    until mkdir "$turn" 2>/dev/null; do if ! kill -0 "$(cat "$turn/pid" 2>/dev/null || echo $$)" 2>/dev/null; then rm -f "$turn/pid"; rmdir "$turn" 2>/dev/null || true; else sleep 2; fi; done
    echo $$ > "$turn/pid"; trap 'rm -f "$turn/pid"; rmdir "$turn"' EXIT
    "$engine/Build/BatchFiles/Mac/Build.sh" "$target" Mac "${config}" -Project="$project" -architecture=arm64 -MaxParallelActions=8 -NoHotReloadFromIDE -WaitMutex -Log="$logs/$target-build.log" "$@" ;;
  python)
    script="$1"; shift
    exec "$editor" "$project" -run=pythonscript -script="$root/$script" -NullRHI "${common[@]}" -abslog="$logs/$(basename "$script" .py).log" "$@" ;;
  rendered)
    script="$1"; shift
    exec "$editor" "$project" -run=pythonscript -script="$root/$script" -RenderOffscreen -AllowCommandletRendering "${common[@]}" -abslog="$logs/$(basename "$script" .py).log" "$@" ;;
  play)
    # An offscreen editor-binary run of the race. Extra switches choose the harness mode.
    exec "$editor" "$project" /Game/Race/Tayelet -game -RenderOffscreen -windowed -ResX=${W:-1600} -ResY=${H:-900} -ForceRes -NoVSync "${common[@]}" -abslog="$logs/${LOG:-play}.log" "$@" ;;
  *) echo 'Expected build, game, python, rendered or play' >&2; exit 2 ;;
esac
