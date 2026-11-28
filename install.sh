#!/bin/sh
# Copy the Small Seal schemas into a Rime user directory.
# Usage: ./install.sh [USER_DIR]
# Default USER_DIR: ~/Library/Rime (Squirrel on macOS). Other front ends:
#   ibus-rime ~/.config/ibus/rime, fcitx5-rime ~/.local/share/fcitx5/rime, Weasel %APPDATA%\Rime
# It only adds files; it never edits default.custom.yaml. Add the schemas yourself (see README),
# then redeploy (Squirrel menu: 重新部署).
set -eu
ROOT=$(cd "$(dirname "$0")" && pwd)
DEST=${1:-"$HOME/Library/Rime"}
[ -d "$DEST" ] || { echo "no such directory: $DEST" >&2; exit 1; }
mkdir -p "$DEST/opencc"
cp "$ROOT"/rime/small_seal.dict.yaml "$ROOT"/rime/small_seal_essay.txt \
   "$ROOT"/rime/SmallSeal_Pinyin.schema.yaml "$ROOT"/rime/SmallSeal_Bopomofo.schema.yaml "$DEST"/
cp "$ROOT"/rime/opencc/small_seal_modern.* "$DEST"/opencc/
echo "Installed into $DEST. Next: list the schemas in default.custom.yaml and redeploy."
