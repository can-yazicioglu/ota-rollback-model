"""Run both checkers on every configuration and compare their results.

For each row, environment and set of ghost variables this script runs the Python
explorer and TLC on the TLA+ specification. TLC first explores the whole state
space with every property the explorer found to hold, then once more for each
property the explorer found to fail, stopping at the first violation (one worker,
so that the trace is a shortest one). The two checkers must agree exactly on the
number of distinct states, the depth of the search, every verdict and the length
of every shortest trace. TLC counts the initial state as depth 1, the explorer as
depth 0.

Usage:
  python3 -I scripts/run_checks.py [--envs E0,E1] [--rows R1A1S1] [--out DIR]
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
import ota_model as m  # noqa: E402

JAR = ROOT / "tools" / "tla2tools.jar"
SPEC = ROOT / "spec" / "OtaRollback.tla"
ALL = "S3b,S4,D"
# E3 runs are split by ghost variables so that each run stays small.
GHOST_SETS = {"E0": [ALL], "E1": [ALL], "E1t": [ALL], "E2": [ALL], "E3": ["", "S3b", "S4", "D"]}


def tla_bool(b):
    return "TRUE" if b else "FALSE"


def write_cfg(path, cfg, invariants, prop_s3a):
    ghosts = ", ".join(f'"{g}"' for g in sorted(cfg.ghosts))
    faults = ", ".join(f'"{f}"' for f in sorted(cfg.mutants))
    lines = ["CONSTANTS",
             f"  R = {tla_bool(cfg.R)}", f"  A = {tla_bool(cfg.A)}", f"  S = {tla_bool(cfg.S)}",
             f'  Env = "{cfg.env}"', f"  ChipInit = {cfg.chip_init}",
             f"  Ghosts = {{{ghosts}}}", f"  Faults = {{{faults}}}",
             "INIT Init", "NEXT Next"]
    if invariants:
        lines.append("INVARIANT " + " ".join(invariants))
    if prop_s3a:
        lines.append("PROPERTY S3a")
    path.write_text("\n".join(lines) + "\n")


def tlc(cfg, invariants, prop_s3a, workers, tag):
    work = ROOT / "build" / "tlc" / tag
    work.mkdir(parents=True, exist_ok=True)
    cfg_path = work / "MC.cfg"
    write_cfg(cfg_path, cfg, invariants, prop_s3a)
    # TLC 1.7.4 resolves an absolute -config path wrongly, so paths are given relative to spec/
    rel = os.path.relpath(cfg_path, SPEC.parent)
    cmd = ["java", "-XX:+UseParallelGC", "-cp", str(JAR), "tlc2.TLC", "-workers", str(workers),
           "-metadir", os.path.relpath(work / "meta", SPEC.parent), "-config", rel, SPEC.name]
    out = subprocess.run(cmd, cwd=ROOT / "spec", capture_output=True, text=True, check=False,
                         env=dict(os.environ)).stdout
    (work / "tlc.out").write_text(out)
    res = {"states": None, "depth": None, "violated": None, "trace_states": None}
    mm = re.search(r"(\d+) states generated, (\d+) distinct states found, 0 states left on queue", out)
    if mm:
        res["states"] = int(mm.group(2))
    md = re.search(r"The depth of the complete state graph search is (\d+)", out)
    if md:
        res["depth"] = int(md.group(1)) - 1
    mv = re.search(r"Error: Invariant (\w+) is violated|Error: Action property (\w+) of the specification is violated"
                   r"|Error: Temporal properties were violated", out)
    if mv:
        res["violated"] = mv.group(1) or mv.group(2) or "S3a"
        res["trace_states"] = len(re.findall(r"^State \d+:", out, re.M))
    elif "Model checking completed. No error has been found." not in out:
        raise RuntimeError(f"TLC did not finish for {tag}, see {work / 'tlc.out'}")
    return res


def check_one(cfg, prop_reruns=True):
    """Run both checkers on one configuration and compare.

    The full TLC pass checks every property the explorer says holds, so it confirms the whole state
    space (count and depth) and every holding verdict. prop_reruns=True adds one more TLC pass per
    failing property, stopping at the first violation, to confirm that TLC also sees it fail and to
    compare the shortest trace length. That doubles or trebles the TLC work, so for the E3 adversary,
    where one TLC pass already takes minutes, the sweep is run with prop_reruns=False: each failing
    E3 verdict is then witnessed by the explorer's shortest trace and, independently, by the
    conformance check, which runs the upstream C code on every reachable E3 boot input.
    """
    t0 = time.time()
    ex = explore.explore(cfg)
    t1 = time.time()
    props = list(ex["verdicts"])
    holding = [p for p in props if ex["verdicts"][p]["holds"]]
    failing = [p for p in props if not ex["verdicts"][p]["holds"]]
    name = f"{cfg.name}_{cfg.env}_{'-'.join(sorted(cfg.ghosts)) or 'none'}"
    full = tlc(cfg, [p for p in holding if p != "S3a"], "S3a" in holding, workers=1, tag=name + "_full")
    tlc_verdicts = {p: {"holds": True} for p in holding}
    problems = []
    if full["violated"]:
        problems.append(f"TLC finds {full['violated']} violated, the explorer says it holds")
    for p in failing:
        if not prop_reruns:
            tlc_verdicts[p] = {"holds": False, "source": "explorer and conformance (TLC re-run skipped)"}
            continue
        r = tlc(cfg, [p] if p != "S3a" else [], p == "S3a", workers=1, tag=f"{name}_{p}")
        if r["violated"] != p:
            problems.append(f"TLC finds {p} holding, the explorer says it fails")
            tlc_verdicts[p] = {"holds": True}
        else:
            tlc_verdicts[p] = {"holds": False, "trace_states": r["trace_states"]}
            if r["trace_states"] != ex["verdicts"][p]["trace_states"]:
                problems.append(f"{p}: shortest trace has {r['trace_states']} states in TLC, "
                                f"{ex['verdicts'][p]['trace_states']} in the explorer")
    if full["states"] != ex["states"]:
        problems.append(f"states: TLC {full['states']}, explorer {ex['states']}")
    if full["depth"] != ex["depth"]:
        problems.append(f"depth: TLC {full['depth']}, explorer {ex['depth']}")
    return {"row": cfg.name, "env": cfg.env, "ghosts": sorted(cfg.ghosts), "chip_init": cfg.chip_init,
            "explorer": ex, "tlc": {"states": full["states"], "depth": full["depth"], "verdicts": tlc_verdicts},
            "prop_reruns": prop_reruns, "agree": not problems, "problems": problems,
            "seconds": {"explorer": round(t1 - t0, 1), "tlc": round(time.time() - t1, 1)}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--envs", default=",".join(m.ENVIRONMENTS))
    ap.add_argument("--rows", default=",".join(explore.ROWS))
    ap.add_argument("--out", default=str(ROOT / "build" / "results"))
    ap.add_argument("--skip-existing", action="store_true", help="reuse results already in --out")
    ap.add_argument("--no-prop-reruns", action="store_true",
                    help="for a failing property, trust the explorer and the conformance check rather than "
                         "a second TLC pass (used for the slow E3 adversary)")
    ap.add_argument("--explorer-only", action="store_true",
                    help="run only the explorer and record its result (no TLC); fills the configuration "
                         "table where a TLC pass does not fit in the time available")
    args = ap.parse_args()
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    bad = 0
    for env in args.envs.split(","):
        for ghosts in GHOST_SETS[env]:
            for row in args.rows.split(","):
                cfg = explore.parse_row(row, env, ghosts=[g for g in ghosts.split(",") if g])
                name = f"{cfg.name}_{env}_{'-'.join(sorted(cfg.ghosts)) or 'none'}"
                path = out_dir / f"{name}.json"
                if args.skip_existing and path.exists():
                    r = json.loads(path.read_text())
                elif args.explorer_only:
                    t0 = time.time()
                    ex = explore.explore(cfg)
                    r = {"row": cfg.name, "env": cfg.env, "ghosts": sorted(cfg.ghosts),
                         "chip_init": cfg.chip_init, "explorer": ex, "tlc": None, "agree": True,
                         "problems": [], "seconds": {"explorer": round(time.time() - t0, 1)}}
                    path.write_text(json.dumps(r, indent=1) + "\n")
                else:
                    r = check_one(cfg, prop_reruns=not args.no_prop_reruns)
                    path.write_text(json.dumps(r, indent=1) + "\n")
                status = "AGREE" if r["agree"] else "DIFFER"
                if r["tlc"] is None:
                    status = "EXPLORER"
                timing = f"explorer {r['seconds']['explorer']} s"
                if "tlc" in r["seconds"]:
                    timing += f", TLC {r['seconds']['tlc']} s"
                print(f"{status} {explore.summary_line(r['explorer'])} [{timing}]", flush=True)
                for p in r["problems"]:
                    print("   ", p)
                bad += not r["agree"]
    print(f"{'FAIL' if bad else 'PASS'} checkers agree on {'all' if not bad else 'not all'} "
          f"configurations with a TLC result")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
