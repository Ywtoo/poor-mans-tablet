#!/usr/bin/env bash
# Updates poor-mans-tablet: --check only reports, otherwise pulls and reinstalls.
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
cd "$SRC"

if ! git rev-parse --abbrev-ref '@{u}' >/dev/null 2>&1; then
  # Covers both "not a git repo" and "repo without a remote": a tarball install
  # has nothing to pull, so the only honest answer is to reinstall by hand.
  echo "No upstream configured (a plain clone sets one): nothing to pull, run ./install.sh" >&2
  if [ "${1:-}" = "--check" ]; then
    exit 1
  fi
else
  # No argument: `git fetch @{u}` would only refresh FETCH_HEAD, leaving the
  # remote-tracking ref (and the count below) stale.
  git fetch --quiet
  behind=$(git rev-list --count "HEAD..@{u}")
  if [ "${1:-}" = "--check" ]; then
    if [ "$behind" -eq 0 ]; then
      echo "up to date ($(git describe --tags --always))"
    else
      echo "$behind commit(s) behind $(git rev-parse --short '@{u}'): run ./update.sh"
    fi
    exit 0
  fi
  if [ "$behind" -gt 0 ]; then
    git pull --ff-only
  fi
fi

./install.sh
