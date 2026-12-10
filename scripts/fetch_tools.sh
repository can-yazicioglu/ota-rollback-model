#!/usr/bin/env bash
# Fetch the pinned TLA+ tools jar into tools/ and check its SHA-256.
# Usage: scripts/fetch_tools.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/tools"
JAR="$ROOT/tools/tla2tools.jar"
URL="$(awk -F'\t' '$1=="tla2tools"{print $3}' "$ROOT/third_party/PINS.tsv")"
SHA="$(awk -F'\t' '$1=="tla2tools"{print $5}' "$ROOT/third_party/PINS.tsv")"
if [ ! -f "$JAR" ]; then
  curl -sSfL --max-time 300 -o "$JAR.part" "$URL"
  mv "$JAR.part" "$JAR"
fi
echo "$SHA  $JAR" | sha256sum --quiet --check
echo "PASS tla2tools.jar $SHA"
