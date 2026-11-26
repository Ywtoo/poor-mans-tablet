#!/usr/bin/env bash
# Builds a release tarball that installs without git or a compiler:
#   ./scripts/package.sh            -> dist/poor-mans-tablet-<tag>.tar.gz
#   VERSION=v0.2.0 ./scripts/package.sh
set -eu
SRC="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${VERSION:-$(git -C "$SRC" describe --tags --abbrev=0 2>/dev/null || echo v0.0.0)}"
NAME="poor-mans-tablet-$VERSION"
DIST="$SRC/dist"

if [ -n "$(git -C "$SRC" status --porcelain 2>/dev/null || true)" ]; then
  echo "WARNING: working tree has uncommitted changes; the archive uses them anyway." >&2
fi

mkdir -p "$DIST"
STAGE=$(mktemp -d "$DIST/.stage.XXXXXX")
trap 'rm -rf "$STAGE"' EXIT
ROOT="$STAGE/$NAME"
mkdir -p "$ROOT"

cp -r "$SRC/src" "$ROOT/src"
cp -r "$SRC/scripts" "$ROOT/scripts"
mkdir -p "$ROOT/docs"
cp -r "$SRC/docs/assets" "$ROOT/docs/assets"
cp "$SRC/docs/USAGE.md" "$SRC/docs/MAINTAINING.md" "$ROOT/docs/"
mkdir -p "$ROOT/media/demos"
cp "$SRC/media/README.md" "$SRC/media/config.png" "$ROOT/media/"
cp "$SRC"/media/demos/*.gif "$ROOT/media/demos/"
for file in README.md README.pt-BR.md LICENSE CHANGELOG.md requirements.txt Makefile; do
  [ -f "$SRC/$file" ] && cp "$SRC/$file" "$ROOT/"
done
find "$ROOT" -name __pycache__ -type d -prune -exec rm -rf {} +

# install.sh prefers this marker over `git describe`: the archive is not a repo.
printf '%s\n' "$VERSION" > "$ROOT/VERSION"

TARBALL="$DIST/$NAME.tar.gz"
tar -czf "$TARBALL" -C "$STAGE" "$NAME"
( cd "$DIST" && sha256sum "$NAME.tar.gz" > "$NAME.tar.gz.sha256" )

echo "$TARBALL"
echo "version: $VERSION"
echo "Install on the other machine:"
echo "  tar -xzf $NAME.tar.gz && cd $NAME && ./scripts/setup.sh"
