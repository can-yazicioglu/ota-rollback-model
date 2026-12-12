"""Check the MCUboot trailer model with both the explorer and TLC, and show the properties are not
vacuous.

It runs, for the real model and for the model with a possibly invalid update:
  - M1: the swap-type table matches the design document (mcuboot/check_swap_table.py),
  - the explorer and TLC, which must agree on the number of reachable states and on every property
    verdict (TLC counts the initial state as depth 1, the explorer as depth 0),
  - non-vacuity: one planted fault per property, which both checkers must find.

Usage:
  python3 -I mcuboot/run.py
"""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import explore  # noqa: E402
import model as mb  # noqa: E402

JAR = ROOT / "tools" / "tla2tools.jar"
SPEC = HERE / "MCUbootTrailer.tla"
PROPS = ("M2", "M3", "M4", "M5")
# A planted fault per property: the fault, and the property both checkers must then find violated.
NONVACUITY = [("drop_revert_row", "M4"), ("revert_any_ok", "M3"),
              ("erase_secondary", "M2"), ("boot_invalid", "M5")]


def tlc(corrupt, mutants, invariants, tag):
    work = ROOT / "build" / "tlc" / tag
    work.mkdir(parents=True, exist_ok=True)
    muts = ", ".join(f'"{m}"' for m in mutants)
    (work / "MC.cfg").write_text("\n".join(
        ["CONSTANTS", f"  CorruptUpdate = {'TRUE' if corrupt else 'FALSE'}", f"  Mutants = {{{muts}}}",
         "SPECIFICATION Spec"] + [f"INVARIANT {p}" for p in invariants]) + "\n")
    (work / "MCUbootTrailer.tla").write_text(SPEC.read_text())
    out = subprocess.run(["java", "-cp", str(JAR), "tlc2.TLC", "-workers", "1", "-config", "MC.cfg",
                          "MCUbootTrailer.tla"], cwd=work, capture_output=True, text=True, check=False).stdout
    res = {"states": None, "depth": None, "violated": None}
    mm = re.search(r"(\d+) states generated, (\d+) distinct states found, 0 states left on queue", out)
    if mm:
        res["states"] = int(mm.group(2))
    md = re.search(r"The depth of the complete state graph search is (\d+)", out)
    if md:
        res["depth"] = int(md.group(1)) - 1
    mv = re.search(r"Invariant (M\d) is violated", out)
    if mv:
        res["violated"] = mv.group(1)
    elif "No error has been found" not in out:
        raise RuntimeError(f"TLC did not finish for {tag}:\n{out[-1500:]}")
    return res


def compare(corrupt):
    cfg = mb.Config(corrupt_update=corrupt)
    ex = explore.explore(cfg)
    holding = [p for p in PROPS if ex["verdicts"][p]["holds"]]
    tl = tlc(corrupt, (), holding, f"mcuboot_{cfg.name}")
    problems = []
    if tl["violated"]:
        problems.append(f"TLC finds {tl['violated']} violated, the explorer says it holds")
    if tl["states"] != ex["states"]:
        problems.append(f"states: TLC {tl['states']}, explorer {ex['states']}")
    if tl["depth"] != ex["depth"]:
        problems.append(f"depth: TLC {tl['depth']}, explorer {ex['depth']}")
    verdicts = " ".join(f"{p}:{'H' if ex['verdicts'][p]['holds'] else 'F'}" for p in PROPS)
    print(f"{'AGREE' if not problems else 'DIFFER'} {cfg.name:14} states={ex['states']:>3} "
          f"depth={ex['depth']} {verdicts}", flush=True)
    for p in problems:
        print("   ", p)
    return not problems


def main():
    bad = 0
    # M1: the swap-type table.
    r = subprocess.run([sys.executable, "-I", str(HERE / "check_swap_table.py")], cwd=ROOT,
                       capture_output=True, text=True, check=False)
    print(r.stdout.strip().splitlines()[-1])
    bad += r.returncode != 0
    # Explorer vs TLC on the two configurations.
    for corrupt in (False, True):
        bad += not compare(corrupt)
    # Non-vacuity: each fault must break its property in both checkers.
    for fault, prop in NONVACUITY:
        ex = explore.explore(mb.Config(corrupt_update=True, mutants=frozenset({fault})))
        ex_fail = not ex["verdicts"][prop]["holds"]
        tl = tlc(True, (fault,), PROPS, f"mcuboot_nv_{fault}")
        tl_fail = tl["violated"] == prop
        ok = ex_fail and tl_fail
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'} non-vacuity {prop} fails under {fault} in both checkers")
    print(f"{'FAIL' if bad else 'PASS'} MCUboot trailer model: explorer and TLC agree, the swap table "
          f"matches the design document, and every property is non-vacuous")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
