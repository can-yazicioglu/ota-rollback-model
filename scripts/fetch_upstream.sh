#!/usr/bin/env bash
# Fetch the pinned ESP-IDF sources that this repository reads and compiles.
# Shallow, blobless, sparse clone of the tag in third_party/PINS.tsv, then a
# check of the commit and of the SHA-256 of every file listed in
# third_party/upstream-files.sha256. Nothing fetched here is committed.
#
# Usage: scripts/fetch_upstream.sh [DEST]   (default: third_party/esp-idf)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:-$ROOT/third_party/esp-idf}"
TAG="v6.1.1"
COMMIT="$(awk -F'\t' '$1=="esp-idf"{print $5}' "$ROOT/third_party/PINS.tsv")"
URL="$(awk -F'\t' '$1=="esp-idf"{print $3}' "$ROOT/third_party/PINS.tsv")"

PATTERNS=(
  '/LICENSE'
  '/tools/cmake/version.cmake'
  '/components/bootloader_support/'
  '/components/app_update/'
  '/components/bootloader/'
  '/components/esp_app_format/'
  '/components/esp_bootloader_format/'
  '/components/esp_partition/'
  '/components/efuse/'
  '/components/spi_flash/include/'
  '/components/spi_flash/Kconfig'
  '/components/log/'
  '/components/esp_common/'
  '/components/esp_rom/include/'
  '/components/esp_rom/linux/'
  '/docs/en/api-reference/system/ota.rst'
  '/docs/en/api-guides/bootloader.rst'
  '/docs/en/security/secure-boot-v2.rst'
  '/docs/en/api-reference/system/efuse.rst'
  '/docs/en/api-guides/partition-tables.rst'
)

if [ -d "$DEST/.git" ]; then
  echo "found existing checkout in $DEST"
else
  mkdir -p "$(dirname "$DEST")"
  git clone --quiet --depth 1 --branch "$TAG" --filter=blob:none --no-checkout "$URL" "$DEST"
  git -C "$DEST" sparse-checkout set --no-cone "${PATTERNS[@]}"
  git -C "$DEST" -c advice.detachedHead=false checkout --quiet "$TAG"
fi

HEAD="$(git -C "$DEST" rev-parse HEAD)"
if [ "$HEAD" != "$COMMIT" ]; then
  echo "FAIL upstream commit is $HEAD, expected $COMMIT" >&2
  exit 1
fi
echo "PASS upstream commit $HEAD ($TAG)"

MANIFEST="$ROOT/third_party/upstream-files.sha256"
if [ -f "$MANIFEST" ]; then
  (cd "$DEST" && sha256sum --quiet --check "$MANIFEST")
  echo "PASS upstream file hashes ($(wc -l < "$MANIFEST") files)"
fi
