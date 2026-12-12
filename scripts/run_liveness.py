"""Check L1 with both checkers and compare them, and show that L1 is not vacuous.

For each row and environment the explorer decides L1 by a search for a fair cycle
(refmodel/liveness.py, weak fairness on the Reset and BootOK actions) and TLC checks
the property L1Fair of spec/OtaRollback.tla, where the same fairness is written in its
state-based form. Both run without ghost variables. They must agree on the verdict,
the number of distinct states and the depth of the search (TLC counts the initial
state as depth 1, the explorer as depth 0).

With --nonvacuity it runs the cases of docs/expected.md, section 4.2, in which L1 must
fail: the planted fault that keeps PENDING entries at boot, and each part of fair
booting left out. Both checkers must find the violation.

Usage:
  python3 -I scripts/run_liveness.py --envs E0,E1,E2
  python3 -I scripts/run_liveness.py --nonvacuity
"""

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "refmodel"))

import explore  # noqa: E402
import liveness  # noqa: E402

JAR = ROOT / "tools" / "tla2tools.jar"
SPEC = ROOT / "spec" / "OtaRollback.tla"

# The explorer's planted fault and its twin in the specification.
SPEC_FAULT = {"no_abort": "keep_pending"}
# The TLC property that matches each fairness setting of the explorer.
PROPERTY = {"both": "L1Fair", "reset": "L1ResetOnly", "boot": "L1BootOnly", "none": "L1"}

# row, env, explorer mutant, fairness, why L1 must fail
NONVACUITY = [
    ("R1A0S1", "E0", "no_abort", "both", "the bootloader keeps PENDING entries: a pending app reboots for ever"),
    ("R1A1S1", "E1t", "no_abort", "both", "the same fault under torn writes"),
    ("R1A0S1", "E0", "", "none", "without fairness a running pending app may stay up for ever"),
    ("R1A0S1", "E1", "", "reset", "without BootOK fairness power may fail before every boot completes"),
    ("R1A1S1", "E0", "", "boot", "without Reset fairness a pending app may stay up for ever"),
]


def tla_bool(b):
    return "TRUE" if b else "FALSE"


def tlc(row, env, fault, prop, tag):
    cfg = explore.parse_row(row, env, ghosts=())
    work = ROOT / "build" / "tlc" / tag
    work.mkdir(parents=True, exist_ok=True)
    cfg_path = work / "MC.cfg"
    faults = f'"{fault}"' if fault else ""
    cfg_path.write_text("\n".join([
        "CONSTANTS", f"  R = {tla_bool(cfg.R)}", f"  A = {tla_bool(cfg.A)}", f"  S = {tla_bool(cfg.S)}",
        f'  Env = "{env}"', "  ChipInit = 0", "  Ghosts = {}", f"  Faults = {{{faults}}}",
        "SPECIFICATION Spec", f"PROPERTY {prop}"]) + "\n")
    # TLC 1.7.4 resolves an absolute -config path wrongly, so paths are given relative to spec/
    cmd = ["java", "-XX:+UseParallelGC", "-cp", str(JAR), "tlc2.TLC", "-workers", "1",
           "-metadir", os.path.relpath(work / "meta", SPEC.parent),
           "-config", os.path.relpath(cfg_path, SPEC.parent), SPEC.name]
    out = subprocess.run(cmd, cwd=SPEC.parent, capture_output=True, text=True, check=False).stdout
    (work / "tlc.out").write_text(out)
    res = {"states": None, "depth": None, "holds": None}
    mm = re.search(r"(\d+) states generated, (\d+) distinct states found, 0 states left on queue", out)
    if mm:
        res["states"] = int(mm.group(2))
    md = re.search(r"The depth of the complete state graph search is (\d+)", out)
    if md:
        res["depth"] = int(md.group(1)) - 1
    if "Error: Temporal properties were violated" in out:
        res["holds"] = False
    elif "Model checking completed. No error has been found." in out:
        res["holds"] = True
    else:
        raise RuntimeError(f"TLC did not finish for {tag}, see {work / 'tlc.out'}")
    return res


def compare(row, env, mutant="", fairness="both"):
    cfg = explore.parse_row(row, env, mutants=[mutant] if mutant else [], ghosts=())
    t0 = time.time()
    ex = liveness.check_l1(cfg, fairness)
    t1 = time.time()
    fault = SPEC_FAULT.get(mutant, "")
    tag = f"L1_{row}_{env}_{fairness}_{fault or 'clean'}"
    tl = tlc(row, env, fault, PROPERTY[fairness], tag)
    problems = []
    if tl["holds"] != ex["holds"]:
        problems.append(f"L1: TLC says {'holds' if tl['holds'] else 'fails'}, "
                        f"the explorer {'holds' if ex['holds'] else 'fails'}")
    # A failing run may stop before the whole state space is built, so sizes are compared only
    # when TLC finished the search.
    if tl["holds"]:
        if tl["states"] != ex["states"]:
            problems.append(f"states: TLC {tl['states']}, explorer {ex['states']}")
        if tl["depth"] != ex["depth"]:
            problems.append(f"depth: TLC {tl['depth']}, explorer {ex['depth']}")
    return {"row": row, "env": env, "mutant": mutant, "fairness": fairness, "explorer": ex, "tlc": tl,
            "agree": not problems, "problems": problems,
            "seconds": {"explorer": round(t1 - t0, 1), "tlc": round(time.time() - t1, 1)}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--envs", default="E0,E1,E2")
    ap.add_argument("--rows", default=",".join(explore.ROWS))
    ap.add_argument("--out", default=str(ROOT / "build" / "liveness"))
    ap.add_argument("--skip-existing", action="store_true", help="reuse results already in --out")
    ap.add_argument("--explorer-only", action="store_true",
                    help="run only the explorer (for cells whose TLC pass does not fit the time available)")
    ap.add_argument("--nonvacuity", action="store_true", help="run the cases in which L1 must fail")
    args = ap.parse_args()
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    bad = 0
    if args.nonvacuity:
        for row, env, mutant, fairness, why in NONVACUITY:
            r = compare(row, env, mutant, fairness)
            fails_both = r["explorer"]["holds"] is False and r["tlc"]["holds"] is False
            bad += not fails_both
            extra = f" +{mutant}" if mutant else ""
            print(f"{'PASS' if fails_both else 'FAIL'} L1 fails in {row} {env} fairness={fairness}{extra} "
                  f"in both checkers ({why})", flush=True)
        print(f"{'FAIL' if bad else 'PASS'} L1 non-vacuity: "
              f"{len(NONVACUITY) - bad} of {len(NONVACUITY)} cases fail where predicted")
        return 1 if bad else 0
    for env in args.envs.split(","):
        for row in args.rows.split(","):
            path = out_dir / f"{row}_{env}.json"
            if args.skip_existing and path.exists():
                r = json.loads(path.read_text())
            elif args.explorer_only:
                t0 = time.time()
                ex = liveness.check_l1(explore.parse_row(row, env, ghosts=()))
                r = {"row": row, "env": env, "mutant": "", "fairness": "both", "explorer": ex, "tlc": None,
                     "agree": True, "problems": [], "seconds": {"explorer": round(time.time() - t0, 1)}}
                path.write_text(json.dumps(r, indent=1) + "\n")
            else:
                r = compare(row, env)
                path.write_text(json.dumps(r, indent=1) + "\n")
            status = "EXPLORER" if r["tlc"] is None else ("AGREE" if r["agree"] else "DIFFER")
            timing = f"explorer {r['seconds']['explorer']} s"
            if "tlc" in r["seconds"]:
                timing += f", TLC {r['seconds']['tlc']} s"
            print(f"{status} {liveness.summary_line(r['explorer'])} [{timing}]", flush=True)
            for p in r["problems"]:
                print("   ", p)
            bad += not r["agree"]
    print(f"{'FAIL' if bad else 'PASS'} L1: both checkers agree on {'all' if not bad else 'not all'} "
          f"configurations with a TLC result")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
