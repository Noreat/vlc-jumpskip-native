#!/bin/sh
# Applies the native JumpSkip integration to a VLC source tree.
set -eu

VLC_DIR=${1:-}
if [ -z "$VLC_DIR" ] || [ ! -d "$VLC_DIR" ]; then
    echo "usage: $0 /path/to/vlc-source" >&2
    exit 1
fi

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TARGET="$VLC_DIR/modules/gui/qt/jumpskip"

mkdir -p "$TARGET"
cp -R "$ROOT/vendor/include" "$ROOT/vendor/src" "$ROOT/vendor/third_party" "$TARGET/"

for patch in "$ROOT"/patches/*.patch; do
    [ -e "$patch" ] || continue
    if [ -d "$VLC_DIR/.git" ]; then
        ( cd "$VLC_DIR" && git apply --check "$patch" && git apply "$patch" )
    else
        ( cd "$VLC_DIR" && patch -p1 --dry-run < "$patch" && patch -p1 < "$patch" )
    fi
    echo "applied $(basename "$patch")"
done

echo "native JumpSkip integration applied to $VLC_DIR"
