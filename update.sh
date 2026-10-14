#!/usr/bin/env bash
# Atualiza: puxa o git (se houver remote) e roda o install.sh.
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
cd "$SRC"
if git remote >/dev/null 2>&1 && [ -n "$(git remote)" ]; then
  git pull --ff-only
fi
./install.sh
