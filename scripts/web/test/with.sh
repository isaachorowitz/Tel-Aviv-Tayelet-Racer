#!/bin/bash
# with.sh <port> <net> <folder> <command...>: serves the folder only while the command runs
python3 -I "/Users/Shared/Epic Games/UE_5.9/Engine/Platforms/Wasm/Build/Tools/web/serve.py" --root "$3" --port "$1" --net "$2" --serve-any-file > /dev/null 2>&1 & S=$!; trap 'kill $S' EXIT; sleep 1.2; shift 3; "$@"
