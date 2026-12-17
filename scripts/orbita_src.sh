#!/bin/sh
# Exports the committed tree of an Orbita checkout to a clean folder, for the local build of the image:
#   export ORBITA_SRC=$(scripts/orbita_src.sh ../Orbita-odd)
#   export ORBITA_DOCKERFILE=orbita-app/Dockerfile.local
#   docker compose build orbita
# The commit goes to the file COMMIT in that folder, and `k6/run_all.py` records it in meta.json.
set -eu
checkout="${1:?usage: orbita_src.sh <orbita checkout>}"
dest="${2:-${TMPDIR:-/tmp}/orbita-src}"
rm -rf "$dest"
mkdir -p "$dest"
git -C "$checkout" archive HEAD | tar -x -C "$dest"
git -C "$checkout" rev-parse HEAD > "$dest/COMMIT"
printf '%s\n' "$dest"
