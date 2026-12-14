#!/bin/sh
# Builds Debian packages of a VLC 3.0.x tree with the native JumpSkip
# integration applied.
#
# Usage: ./scripts/build-deb.sh [VLC_SOURCE_DIR]
#
# Without an argument the script runs "apt-get source vlc" in a temporary
# directory (a Debian source tree is required for debian/ packaging) and
# builds there.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TMP=
SRC_DIR=

usage() {
    cat <<USAGE
usage: $(basename -- "$0") [VLC_SOURCE_DIR]

  VLC_SOURCE_DIR  existing VLC 3.0.x source tree that contains debian/
                  (for example the result of "apt-get source vlc").
                  Default: fetch it with apt-get source into a temp dir.

Requirements: dpkg-dev, fakeroot, deb-src entries in apt, and the usual VLC
build dependencies ("apt-get build-dep vlc").
USAGE
}

cleanup() {
    status=$?
    if [ "$status" -ne 0 ] && [ -n "$TMP" ] && [ -d "$TMP" ]; then
        echo "build failed, removing temporary sources: $TMP" >&2
        rm -rf "$TMP"
    fi
    exit "$status"
}
trap cleanup EXIT

case ${1:-} in
    -h|--help) usage; exit 0 ;;
    '') ;;
    -*) echo "error: unknown option: $1" >&2; usage >&2; exit 1 ;;
    *) SRC_DIR=$1 ;;
esac

if ! command -v dpkg-buildpackage >/dev/null 2>&1 || ! command -v fakeroot >/dev/null 2>&1; then
    echo "error: missing build tools" >&2
    echo "run: sudo apt-get install dpkg-dev fakeroot && sudo apt-get build-dep vlc" >&2
    exit 1
fi

if [ -z "$SRC_DIR" ]; then
    TMP=$(mktemp -d "${TMPDIR:-/tmp}/vlc-jumpskip-deb.XXXXXX")
    ( cd "$TMP" && apt-get source vlc )
    SRC_DIR=$(find "$TMP" -maxdepth 1 -type d -name 'vlc-*' | head -n 1)
    if [ -z "$SRC_DIR" ]; then
        echo "error: apt-get source did not produce a VLC tree" >&2
        exit 1
    fi
fi

if [ ! -d "$SRC_DIR" ]; then
    echo "error: VLC source directory not found: $SRC_DIR" >&2
    usage >&2
    exit 1
fi

TARGET="$SRC_DIR/modules/gui/qt/jumpskip"
mkdir -p "$TARGET"
cp -R "$ROOT/vendor/include" "$ROOT/vendor/src" "$ROOT/vendor/third_party" "$TARGET/"

for patch in "$ROOT"/patches/*.patch; do
    [ -e "$patch" ] || continue
    ( cd "$SRC_DIR" && patch -p1 --batch --dry-run < "$patch" && patch -p1 --batch < "$patch" )
    echo "applied $(basename "$patch")"
done

if [ ! -d "$SRC_DIR/debian" ]; then
    echo "error: $SRC_DIR has no debian/ directory; a Debian source tree is required" >&2
    echo "hint: run 'apt-get source vlc' (needs deb-src entries) and pass that directory" >&2
    exit 1
fi

PARENT=$(dirname -- "$SRC_DIR")
(
    cd "$SRC_DIR"
    # VLC refuses to run its self-test as root; skip it unless overridden.
    DEB_BUILD_OPTIONS="${DEB_BUILD_OPTIONS:-nocheck}" \
        dpkg-buildpackage -b -us -uc -j"$(nproc 2>/dev/null || echo 2)"
)

echo
echo "built packages:"
ls "$PARENT"/*.deb 2>/dev/null || true
echo
echo "install with:"
echo "  sudo apt install $PARENT/<package>.deb"
if [ -n "$TMP" ]; then
    echo
    echo "source tree kept at: $SRC_DIR"
    echo "remove with: rm -rf $TMP"
fi
