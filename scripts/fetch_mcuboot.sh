#!/usr/bin/env bash
# Fetch the MCUboot sources the trailer model reads (mcuboot/SOURCES.md), at the pinned commit, and
# check their SHA-256. The sources are references only: they are not compiled and not committed.
# They are placed in third_party/mcuboot, which is gitignored.
#
# Usage: scripts/fetch_mcuboot.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/third_party/mcuboot"
COMMIT="725d63c9d5bc1bb572d802e7a768daf504186daf"

if [ ! -d "$DEST/.git" ]; then
  git clone --filter=blob:none --no-checkout https://github.com/mcu-tools/mcuboot "$DEST"
fi
cd "$DEST"
git sparse-checkout init --cone >/dev/null 2>&1 || true
git sparse-checkout set docs boot/bootutil/src >/dev/null
git checkout --quiet "$COMMIT"

cd "$ROOT"
sha256sum --quiet --check "$ROOT/mcuboot/upstream-files.sha256"
echo "MCUboot sources at $COMMIT verified"
