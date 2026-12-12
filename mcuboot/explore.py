"""Explicit-state explorer for the MCUboot trailer model (mcuboot/model.py).

It visits every reachable state of a configuration, counts the states, and reports whether each
property holds with a shortest trace to any violation. The properties (mcuboot/README.md):

  M2  revertable: whenever the device runs an unconfirmed tested image, the other slot still holds a
      valid image, so the test can always be reverted.
  M3  permanence: a boot never reverts a confirmed image (a boot whose type is REVERT starts from a
      primary slot whose image_ok is unset).
  M4  no unconfirmed permanence: a running image that is not on test has its primary image_ok set,
      which is what the revert mechanism guarantees.
  M5  valid boot: whenever an image runs, the primary slot holds a valid image.

M1 (the swap-type table matches the design document) is an exhaustive table check in
mcuboot/check_swap_table.py, not a reachability property.

Usage:
  python3 -I mcuboot/explore.py
  python3 -I mcuboot/explore.py --badupd --trace M3
  python3 -I mcuboot/explore.py --mutant drop_revert_row --trace M3
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections import deque

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import model as mb  # noqa: E402


def holds(prop, s):
    if prop == "M2":
        return not (s.phase == mb.RUN and s.on_test) or (s.sec.img != mb.NO_IMG and s.sec.valid)
    if prop == "M4":
        # No unconfirmed image runs as a settled (permanent) image: a running image that is not on
        # test has its primary image_ok set. The revert mechanism is what makes this hold.
        return s.phase != mb.RUN or s.on_test or s.pri.trailer.image_ok == mb.SET
    if prop == "M5":
        return s.phase != mb.RUN or (s.run_img != mb.NO_IMG and s.pri.valid)
    raise ValueError(prop)


def boot_type(s, cfg):
    return mb.boot_swap_type(s.pri.trailer, s.sec.trailer, cfg)


def explore(cfg: mb.Config, target=None):
    starts = mb.initial_states(cfg)
    index, states, parent, label, depth = {}, [], [], [], []
    queue = deque()
    for s0 in starts:
        if s0 not in index:
            index[s0] = len(states)
            states.append(s0)
            parent.append(-1)
            label.append("Init")
            depth.append(0)
            queue.append(index[s0])
    first = {}  # property -> violating state index
    m3 = None  # (parent index, state) of a revert of a confirmed image

    def check_state(j):
        for p in ("M2", "M4", "M5"):
            if p not in first and not holds(p, states[j]):
                first[p] = j

    for j in range(len(states)):
        check_state(j)
    while queue:
        i = queue.popleft()
        s = states[i]
        # M3: a boot from this off state whose type is REVERT must start from an unconfirmed primary.
        if s.phase == mb.OFF and boot_type(s, cfg) == mb.REVERT and s.pri.trailer.image_ok == mb.SET and m3 is None:
            m3 = (i, s)
        for lab, t in mb.successors(s, cfg):
            j = index.get(t)
            if j is None:
                j = len(states)
                index[t] = j
                states.append(t)
                parent.append(i)
                label.append(lab)
                depth.append(depth[i] + 1)
                check_state(j)
                queue.append(j)
                if target and target in first:
                    queue.clear()
                    break

    def trace(j):
        steps = []
        while j != -1:
            steps.append((label[j], states[j]))
            j = parent[j]
        steps.reverse()
        return [{"step": lab, "state": mb.describe(st)} for lab, st in steps]

    verdicts = {}
    for p in ("M2", "M4", "M5"):
        if p in first:
            tr = trace(first[p])
            verdicts[p] = {"holds": False, "trace_states": len(tr), "trace": tr}
        else:
            verdicts[p] = {"holds": True}
    if m3 is None:
        verdicts["M3"] = {"holds": True}
    else:
        tr = trace(m3[0])
        verdicts["M3"] = {"holds": False, "trace_states": len(tr), "trace": tr}
    return {"config": cfg.name, "mutants": sorted(cfg.mutants), "states": len(states),
            "depth": max(depth), "verdicts": verdicts}


def summary_line(r):
    v = " ".join(f"{p}:{'H' if r['verdicts'][p]['holds'] else 'F' + str(r['verdicts'][p]['trace_states'])}"
                 for p in ("M2", "M3", "M4", "M5"))
    extra = f" +{','.join(r['mutants'])}" if r["mutants"] else ""
    return f"{r['config']:14}{extra} states={r['states']:>4} depth={r['depth']:>3}  {v}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--badupd", action="store_true", help="the update may be invalid")
    ap.add_argument("--mutant", action="append", default=[])
    ap.add_argument("--trace", help="print the trace of this property if it fails")
    ap.add_argument("--out", help="write the result as JSON")
    args = ap.parse_args(argv)
    cfg = mb.Config(corrupt_update=args.badupd, mutants=frozenset(args.mutant))
    r = explore(cfg)
    print(summary_line(r))
    if args.trace and not r["verdicts"][args.trace]["holds"]:
        for k, st in enumerate(r["verdicts"][args.trace]["trace"]):
            print(f"  {k:2} {st['step']}\n     {st['state']}")
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(r, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
