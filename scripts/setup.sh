#!/usr/bin/env bash
# First install on a machine: root step once (password) + user install.
# Re-running it is safe: the root step is skipped when the input group is active.
set -eu
SRC="$(cd "$(dirname "$0")/.." && pwd)"

if ! id -nG "$USER" | grep -qw input; then
  pkexec "$SRC/scripts/root_setup.sh"
fi
"$SRC/scripts/install.sh"
