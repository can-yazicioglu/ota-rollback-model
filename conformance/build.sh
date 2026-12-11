#!/bin/sh
# Builds the conformance harness for one row of the configuration table.
#
# usage: conformance/build.sh R A S OUTPUT [compiler flags...]
#
# The upstream files are compiled unchanged from third_party/esp-idf (scripts/fetch_upstream.sh).
# bootloader_utility.c is compiled with BOOTLOADER_BUILD, as in the bootloader. The other
# upstream files are compiled as in an app. Warnings in upstream files are not ours to fix,
# so they are silenced there and kept for the shim and the harness.
set -eu

if [ $# -lt 4 ]; then
    echo "usage: $0 R A S OUTPUT [compiler flags...]" >&2
    exit 2
fi
R=$1
A=$2
S=$3
OUT=$4
shift 4

ROOT=$(cd "$(dirname "$0")/.." && pwd)
U=$ROOT/third_party/esp-idf/components
if [ ! -f "$U/bootloader_support/src/bootloader_utility.c" ]; then
    echo "upstream sources missing, run scripts/fetch_upstream.sh first" >&2
    exit 2
fi

INC="-I$ROOT/conformance/shim/include -I$ROOT/conformance/shim"
for d in bootloader_support/include bootloader_support/private_include bootloader_support/bootloader_flash/include \
         app_update/include esp_app_format/include esp_bootloader_format/include esp_partition/include \
         efuse/include efuse/esp32c3/include efuse/private_include efuse/esp32c3/private_include \
         esp_common/include esp_rom/include; do
    INC="$INC -I$U/$d"
done
DEFS="-DOTA_R=$R -DOTA_A=$A -DOTA_S=$S"

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

# shellcheck disable=SC2086 # INC and DEFS are lists of flags
gcc -std=gnu17 -O1 -g "$@" -w -DBOOTLOADER_BUILD=1 $DEFS $INC -c "$U/bootloader_support/src/bootloader_utility.c" \
    -o "$WORK/bootloader_utility.o"
for f in bootloader_support/src/bootloader_common_loader.c app_update/esp_ota_ops.c efuse/src/esp_efuse_fields.c \
         esp_rom/linux/esp_rom_crc.c; do
    # shellcheck disable=SC2086
    gcc -std=gnu17 -O1 -g "$@" -w $DEFS $INC -c "$U/$f" -o "$WORK/$(basename "$f" .c).o"
done
for f in shim/shim.c harness.c; do
    # shellcheck disable=SC2086
    gcc -std=gnu17 -O1 -g "$@" -Wall -Wextra -Werror $DEFS $INC -c "$ROOT/conformance/$f" \
        -o "$WORK/$(basename "$f" .c)_own.o"
done
gcc "$@" "$WORK"/*.o -o "$OUT"
