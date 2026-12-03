#!/bin/sh
# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

# Remove development caches and build output. Never touches ~/.trading-r1 or tracked files.
#   scripts/clean.sh            remove caches
#   scripts/clean.sh -n         list what would be removed
#   scripts/clean.sh --deps     also remove .venv and tui/node_modules
set -eu

dry=0
deps=0
for arg in "$@"; do
  case "$arg" in
    -n | --dry-run) dry=1 ;;
    --deps) deps=1 ;;
    -h | --help) sed -n '5,8p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

cd "$(dirname "$0")/.."

remove() {
  if [ "$dry" -eq 1 ]; then echo "would remove $1"; else rm -rf -- "$1"; echo "removed $1"; fi
}

# Directory caches anywhere in the tree, skipping the environments themselves.
find . \( -path ./.git -o -path ./.venv -o -path ./tui/node_modules \) -prune -o \
  -type d \( -name __pycache__ -o -name .pytest_cache -o -name .ruff_cache \) -print |
  while IFS= read -r path; do remove "$path"; done

for path in .coverage htmlcov build dist ./*.egg-info; do
  [ -e "$path" ] && remove "$path"
done

if [ "$deps" -eq 1 ]; then
  for path in .venv tui/node_modules; do
    [ -e "$path" ] && remove "$path"
  done
fi

exit 0
