"""Explicit-state breadth-first explorer for refmodel/ota_model.py.

For one configuration and environment it visits every reachable state, counts the
distinct states, and for every property reports whether it holds and, if not, a
shortest trace to a violation. Breadth-first order makes every reported trace a
shortest one.

Usage:
  python3 -I refmodel/explore.py --row R1A1S1 --env E1t
  python3 -I refmodel/explore.py --all --out results/explorer.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
from collections import deque

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import ota_model as m  # noqa: E402

ROWS = ("R0A0S0", "R0A0S1", "R1A0S0", "R1A0S1", "R1A1S0", "R1A1S1")


ALL_GHOSTS = frozenset({"S3b", "S4", "D"})


def parse_row(row: str, env: str, chip_init: int = 0, mutants=(), ghosts=ALL_GHOSTS, slots=2,
              factory=False) -> m.Config:
    return m.Config(R=row[1] == "1", A=row[3] == "1", S=row[5] == "1", env=env,
                    chip_init=chip_init, mutants=frozenset(mutants), ghosts=frozenset(ghosts),
                    slots=slots, factory=factory)


def checked(cfg: m.Config):
    """Properties that a run with these ghost variables can decide."""
    return [p for p in m.PROPERTIES if p in ("S1", "S2", "S3a", "S5") or p in cfg.ghosts]


def explore(cfg: m.Config, limit: int = 50_000_000, stop_first: bool = False, visit=None, target=None):
    """Visit every reachable state. visit, if given, is called once with each distinct state.

    With target set to a property name the search stops as soon as that property is violated and
    the result is marked incomplete. This is for a non-vacuity witness, where only the existence of
    one violating state matters, not the whole state space.
    """
    s0 = m.normalise(m.initial_state(cfg), cfg)
    if visit:
        visit(s0)
    index = {s0: 0}
    states = [s0]
    parent = [-1]
    label = [""]
    depth = [0]
    first = {}  # property -> index of the first violating state found
    s3a = None  # (parent index, label, state) of the first transition that lowers the chip
    queue = deque([0])
    transitions = 0
    props = checked(cfg)
    hit_target = False
    for p in props:
        if p != "S3a" and not m.holds(p, s0):
            first.setdefault(p, 0)
    if target and target in first:
        hit_target = True
    while queue and not hit_target:
        i = queue.popleft()
        s = states[i]
        for lab, t in m.successors(s, cfg):
            transitions += 1
            if t.chip < s.chip and s3a is None:
                s3a = (i, lab, t)
                if target == "S3a":
                    hit_target = True
            j = index.get(t)
            if j is None:
                j = len(states)
                index[t] = j
                states.append(t)
                parent.append(i)
                label.append(lab)
                depth.append(depth[i] + 1)
                queue.append(j)
                if visit:
                    visit(t)
                for p in props:
                    if p != "S3a" and p not in first and not m.holds(p, t):
                        first[p] = j
                        if p == target:
                            hit_target = True
                if len(states) > limit:
                    raise RuntimeError(f"more than {limit} states")
            if hit_target:
                break
        if stop_first and all(p in first or (p == "S3a" and s3a) for p in props):
            break

    def trace(j, extra=None):
        steps = []
        while j != -1:
            steps.append((label[j], states[j]))
            j = parent[j]
        steps.reverse()
        if extra:
            steps.append(extra)
        return [{"step": lab or "Init", "state": m.describe(st)} for lab, st in steps]

    verdicts = {}
    for p in props:
        if p == "S3a":
            if s3a is None:
                verdicts[p] = {"holds": True}
            else:
                tr = trace(s3a[0], (s3a[1], s3a[2]))
                verdicts[p] = {"holds": False, "trace_states": len(tr), "trace": tr}
        elif p in first:
            tr = trace(first[p])
            verdicts[p] = {"holds": False, "trace_states": len(tr), "trace": tr}
        else:
            verdicts[p] = {"holds": True}
    complete = not queue
    return {"row": cfg.name, "env": cfg.env, "chip_init": cfg.chip_init, "mutants": sorted(cfg.mutants),
            "ghosts": sorted(cfg.ghosts), "complete": complete,
            "states": len(states) if complete else None, "transitions": transitions if complete else None,
            "depth": max(depth) if complete else None, "verdicts": verdicts}


def summary_line(r):
    v = " ".join(f"{p}:{'H' if r['verdicts'][p]['holds'] else 'F' + str(r['verdicts'][p]['trace_states'])}"
                 for p in r["verdicts"])
    size = f"states={r['states']:>9} depth={r['depth']:>3}" if r["complete"] else "stopped at first violations"
    return f"{r['row']} {r['env']:4} ghosts={','.join(r['ghosts']) or '-':9} {size}  {v}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--row", choices=ROWS)
    ap.add_argument("--env", choices=m.ENVIRONMENTS, default="E0")
    ap.add_argument("--chip-init", type=int, default=0)
    ap.add_argument("--mutant", action="append", default=[])
    ap.add_argument("--ghosts", default="S3b,S4,D", help="ghost groups to track, empty for none")
    ap.add_argument("--stop-first", action="store_true", help="stop once every checked property failed")
    ap.add_argument("--all", action="store_true", help="every row in every environment")
    ap.add_argument("--envs", default=",".join(m.ENVIRONMENTS), help="environments for --all")
    ap.add_argument("--slots", type=int, default=2, help="number of OTA slots (2 or 3)")
    ap.add_argument("--factory", action="store_true", help="add a factory partition (no anti-rollback)")
    ap.add_argument("--out", help="write the results as JSON")
    ap.add_argument("--trace", help="print the trace of this property")
    args = ap.parse_args(argv)
    ghosts = [g for g in args.ghosts.split(",") if g]
    if args.all:
        cfgs = [parse_row(r, e, ghosts=ghosts, slots=args.slots, factory=args.factory)
                for e in args.envs.split(",") for r in ROWS]
    else:
        cfgs = [parse_row(args.row, args.env, args.chip_init, args.mutant, ghosts, args.slots, args.factory)]
    results = []
    for cfg in cfgs:
        t0 = time.time()
        r = explore(cfg, stop_first=args.stop_first)
        r["seconds"] = round(time.time() - t0, 1)
        results.append(r)
        print(summary_line(r), f"({r['seconds']} s)", flush=True)
        if args.trace and not r["verdicts"][args.trace]["holds"]:
            for k, st in enumerate(r["verdicts"][args.trace]["trace"]):
                print(f"  {k:2} {st['step']}\n     {st['state']}")
    if args.out:
        for r in results:
            r.pop("seconds", None)
        pathlib.Path(args.out).write_text(json.dumps(results, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
