#!/bin/sh
# Compile the schemas in rime/ in a scratch directory and query them with librime
# (the copy inside Squirrel.app). Usage: scripts/probe.sh SCHEMA_ID KEYS... 
# Example: scripts/probe.sh SmallSeal_Pinyin zhongguo
# Environment: SQUIRREL (path to Squirrel.app), WORK (scratch dir, default: a fresh mktemp -d)
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
SQUIRREL=${SQUIRREL:-"/Library/Input Methods/Squirrel.app"}
SHARED="$SQUIRREL/Contents/SharedSupport"
LIB="$SQUIRREL/Contents/Frameworks"
WORK=${WORK:-$(mktemp -d)}
USER_DIR=$WORK/user

if [ ! -d "$USER_DIR/build" ]; then
  mkdir -p "$USER_DIR"
  cp -R "$ROOT"/rime/* "$USER_DIR"/
  printf 'patch:\n  schema_list:\n    - schema: SmallSeal_Pinyin\n    - schema: SmallSeal_Bopomofo\n' > "$USER_DIR/default.custom.yaml"
  "$SQUIRREL/Contents/MacOS/rime_deployer" --build "$USER_DIR" "$SHARED" "$USER_DIR/build"
fi

if [ ! -x "$WORK/rime_probe" ]; then
  HDR=$WORK/include
  if [ ! -f "$HDR/rime_api.h" ]; then
    mkdir -p "$HDR"
    for f in rime_api.h rime_api_deprecated.h rime_api_stdbool.h; do
      curl -fsSL -o "$HDR/$f" "https://raw.githubusercontent.com/rime/librime/master/src/$f"
    done
  fi
  cc -I"$HDR" "$ROOT/scripts/rime_probe.c" -L"$LIB" -lrime.1 -Wl,-rpath,"$LIB" -o "$WORK/rime_probe"
fi

SCHEMA=$1; shift
exec "$WORK/rime_probe" "$USER_DIR" "$SHARED" "$USER_DIR/build" "$SCHEMA" "$@"
