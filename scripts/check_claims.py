"""Check the quantitative claims in docs/claims.md against freshly computed values.

docs/claims.md has one row per factual claim in the README and the docs, with the value and the
check that backs it. The rows whose check is "automatic" carry a machine-readable key in the last
column, and this script recomputes each such key and fails if the stated value differs. The other rows
point to a source or a document and are checked by reading, not here.

Usage: python3 -I scripts/check_claims.py
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "refmodel"))
sys.path.insert(0, str(ROOT / "scripts"))

import explore  # noqa: E402
import ota_model as m  # noqa: E402
import planted_faults  # noqa: E402


def values():
    """The ground truth for every automatic key, computed from the model and the scripts."""
    return {
        "rows": len(explore.ROWS),
        "environments": len(m.ENVIRONMENTS),
        "properties": len(m.PROPERTIES),
        "configurations": len(explore.ROWS) * len(m.ENVIRONMENTS),
        "versions": len(m.VERSIONS),
        "planted-faults": len(planted_faults.FAULTS),
        "planted-explorer": sum(1 for f in planted_faults.FAULTS if f[1] == "explorer"),
        "planted-spec": sum(1 for f in planted_faults.FAULTS if f[1] == "spec"),
        "planted-shim": sum(1 for f in planted_faults.FAULTS if f[1] == "shim"),
        "planted-liveness": sum(1 for f in planted_faults.FAULTS if f[1] == "liveness"),
        "planted-proof": sum(1 for f in planted_faults.FAULTS if f[1] == "proof"),
        "planted-ext": sum(1 for f in planted_faults.FAULTS if f[1] == "ext"),
    }


def main():
    text = (ROOT / "docs" / "claims.md").read_text()
    ground = values()
    seen = set()
    bad = 0
    # rows of the form: | ... | <value> | ... | `key=NUMBER` |
    for key, stated in re.findall(r"`([a-z-]+)=(\d+)`", text):
        seen.add(key)
        if key not in ground:
            print(f"FAIL unknown claim key {key}")
            bad += 1
        elif int(stated) != ground[key]:
            print(f"FAIL {key}: docs/claims.md says {stated}, computed {ground[key]}")
            bad += 1
        else:
            print(f"PASS {key} = {ground[key]}")
    missing = set(ground) - seen
    if missing:
        print(f"FAIL docs/claims.md does not state: {', '.join(sorted(missing))}")
        bad += len(missing)
    if bad:
        print(f"FAIL claims: {bad} problems")
        return 1
    print(f"PASS claims: {len(seen)} automatic claims match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
