"""Structural checks of the documentation used by the gates.

sources: every row of every table in docs/sources.md carries one of the marks
"read in full", "read in part" or "not read".
expected: docs/expected.md has a section for every property and lists every
property in its non-vacuity table.

Usage: python3 scripts/check_docs.py sources|expected
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROPS = ["S1", "S2", "S3a", "S3b", "S4", "S5", "D"]
MARKS = ("read in full", "read in part", "not read")


def sources():
    bad, rows = [], 0
    for n, line in enumerate((ROOT / "docs" / "sources.md").read_text(encoding="utf-8").splitlines(), 1):
        header = line.startswith(("| Source |", "| File |"))
        if not line.startswith("|") or set(line) <= set("|- ") or header:
            continue
        rows += 1
        if not any(m in line for m in MARKS):
            bad.append(f"sources.md:{n}: no mark")
    return bad, f"{rows} sources marked"


def expected():
    text = (ROOT / "docs" / "expected.md").read_text(encoding="utf-8")
    bad = []
    for p in PROPS:
        if not re.search(rf"^### {re.escape(p)}\. ", text, re.M):
            bad.append(f"expected.md: no section for {p}")
        if not re.search(rf"^\| {re.escape(p)} \|", text, re.M):
            bad.append(f"expected.md: {p} missing from the non-vacuity table")
    return bad, f"{len(PROPS)} properties predicted"


def main():
    what = sys.argv[1]
    bad, summary = {"sources": sources, "expected": expected}[what]()
    if bad:
        print("\n".join(bad))
        print(f"FAIL {what}: {len(bad)} problem(s)")
        return 1
    print(f"PASS {what}: {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
