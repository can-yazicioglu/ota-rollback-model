"""Check every line reference to the upstream sources in the documentation.

A reference looks like "`util.c` lines 392 to 401" or "`ota.c` lines 673 and 1356".
Each referenced line or range must lie inside the file at the pinned tag and must
contain at least one anchor from scripts/citations.tsv. An anchor names a file, a
line and a piece of text that must appear on that line. So a reference that drifts
from the code it describes makes this check fail.

Usage: python3 scripts/check_citations.py [UPSTREAM_DIR]
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
UP = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "third_party" / "esp-idf"

SHORT = {
    "util.c": "components/bootloader_support/src/bootloader_utility.c",
    "loader.c": "components/bootloader_support/src/bootloader_common_loader.c",
    "parts.h": "components/bootloader_support/include/esp_flash_partitions.h",
    "ota.c": "components/app_update/esp_ota_ops.c",
    "efuse.c": "components/efuse/src/esp_efuse_fields.c",
    "image.c": "components/bootloader_support/src/esp_image_format.c",
    "start.c": "components/bootloader/subproject/main/bootloader_start.c",
    "ota.rst": "docs/en/api-reference/system/ota.rst",
}

REF = re.compile(
    r"`(?P<file>[A-Za-z0-9_./-]+)` lines? (?P<spec>\d+(?: to \d+)?(?:(?:, | and )\d+(?: to \d+)?)*)"
)


def ranges(spec):
    out = []
    for part in re.split(r", | and ", spec):
        a, _, b = part.partition(" to ")
        out.append((int(a), int(b or a)))
    return out


def resolve(name):
    path = SHORT.get(name, name)
    return path if (UP / path).is_file() else None


def main():
    anchors = {}
    bad = []
    for n, line in enumerate((ROOT / "scripts" / "citations.tsv").read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        name, lineno, text = line.split("\t", 2)
        path = resolve(name)
        if path is None:
            bad.append(f"citations.tsv:{n}: unknown file {name}")
            continue
        src = (UP / path).read_text(encoding="utf-8").splitlines()
        k = int(lineno)
        if k > len(src) or text not in src[k - 1]:
            bad.append(f"citations.tsv:{n}: {name} line {k} does not contain {text!r}")
            continue
        anchors.setdefault(path, set()).add(k)
    refs = 0
    for doc in sorted((ROOT / "docs").glob("*.md")) + [ROOT / "README.md"]:
        if not doc.is_file():
            continue
        for m in REF.finditer(doc.read_text(encoding="utf-8")):
            path = resolve(m.group("file"))
            if path is None:
                continue
            length = len((UP / path).read_text(encoding="utf-8").splitlines())
            for a, b in ranges(m.group("spec")):
                refs += 1
                if not 1 <= a <= b <= length:
                    bad.append(f"{doc.name}: {m.group(0)} is outside {path} ({length} lines)")
                elif not any(a <= k <= b for k in anchors.get(path, ())):
                    bad.append(f"{doc.name}: {m.group(0)} has no anchor in lines {a} to {b}")
    if bad:
        print("\n".join(bad))
        print(f"FAIL citations: {len(bad)} problem(s) in {refs} references")
        return 1
    print(f"PASS citations: {refs} references, {sum(len(v) for v in anchors.values())} anchors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
