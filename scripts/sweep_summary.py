"""Summarise the saved checker results (build/results) as one table.

It reads every result written by scripts/run_checks.py and prints, per configuration, the number of
distinct states, the search depth, each property's verdict (H holds, F fails with the shortest trace
length) and how far TLC cross-checked that configuration:

  full     TLC and the explorer agree on the state count, the depth, every holding verdict and the
           shortest trace of every failing verdict.
  state    TLC and the explorer agree on the state count, the depth and every holding verdict. The
           failing verdicts rest on the explorer and the conformance check (used for the slow E3
           adversary, run with --no-prop-reruns).
  none     no TLC result on disk for this configuration (the explorer result stands alone).

Usage: python3 -I scripts/sweep_summary.py [--dir build/results]
"""

import argparse
import json
import pathlib
import sys

ROWS = ("R0A0S0", "R0A0S1", "R1A0S0", "R1A0S1", "R1A1S0", "R1A1S1")
ENVS = ("E0", "E1", "E1t", "E2", "E3")
PROPS = ("S1", "S2", "S3a", "S3b", "S4", "S5", "D")


def verdict(v):
    if v is None:
        return "-"
    if v["holds"]:
        return "H"
    return "F" + str(v.get("trace_states", "")) if "trace_states" in v else "F"


def coverage(r):
    if r.get("tlc") is None:
        return "explorer"  # no TLC pass on disk, the explorer result stands alone
    if not any(not v["holds"] for v in r["explorer"]["verdicts"].values()):
        return "full"  # nothing fails, so the full TLC pass settled everything
    return "full" if r.get("prop_reruns", True) else "state"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", default="build/results")
    ap.add_argument("--require-full", action="store_true",
                    help="fail unless all 6 rows x 5 environments are present (used by make sweep)")
    args = ap.parse_args()
    d = pathlib.Path(args.dir)
    results = {}
    for f in sorted(d.glob("*.json")):
        r = json.loads(f.read_text())
        results[(r["row"], r["env"], "-".join(r["ghosts"]) or "none")] = r

    print("| Row | Env | Ghosts | States | Depth | " + " | ".join(PROPS) + " | TLC |")
    print("|" + "---|" * (6 + len(PROPS) + 1))
    agree = diff = 0
    for env in ENVS:
        for row in ROWS:
            for key in sorted(k for k in results if k[0] == row and k[1] == env):
                r = results[key]
                ex = r["explorer"]
                vs = {p: ex["verdicts"].get(p) for p in PROPS}
                cov = coverage(r)
                ok = r.get("agree", True)
                agree += ok
                diff += not ok
                cells = " | ".join(verdict(vs[p]) for p in PROPS)
                print(f"| {row} | {env} | {key[2]} | {ex['states']} | {ex['depth']} | {cells} | "
                      f"{cov}{'' if ok else ' DIFFER'} |")
    print(f"\n{len(results)} configuration runs, {agree} agree, {diff} differ.")
    missing = [(row, env) for env in ENVS for row in ROWS
               if not any(k[0] == row and k[1] == env for k in results)]
    if args.require_full and missing:
        print(f"FAIL coverage: {len(missing)} row and environment cells have no result: "
              + ", ".join(f"{r} {e}" for r, e in missing))
        return 1
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main())
