"""Liveness check of L1 on the explicit state graph of refmodel/ota_model.py.

L1: under fair booting, every OTA data entry whose state is PENDING_VERIFY eventually leaves that
state. The app confirms it (VALID), the app rejects it (INVALID), the next boot aborts it (ABORTED)
or a new write of the OTA data replaces it.

Fair booting is weak fairness on two actions of the model (docs/model.md, section on L1):
  Reset   a device that runs, or that found no bootable app, is eventually reset.
  BootOK  a device that is off eventually completes a boot without losing power.

A behaviour violates L1 when it reaches a state in which entry i is PENDING and then stays in
such states for ever while meeting both fairness conditions. On a finite graph this happens
exactly when some strongly connected component of the subgraph of states in which entry i is
PENDING is fair: for each fairness action, the action is disabled in some state of the component
or some edge of that action lies inside it. With weak fairness alone the maximal components
decide this, because a smaller cycle has a subset of their states and edges. A TLA+ behaviour may
also stutter, so a single state is a cycle on its own. It is fair only when every fairness action
is disabled in it, which never holds here, since Reset is enabled whenever the device is up and
BootOK whenever it is off.

The search runs without ghost variables, which do not affect any transition, so its state graph
is the one TLC explores for the same configuration with Ghosts = {}.

Usage:
  python3 -I refmodel/liveness.py --row R1A1S1 --env E1t
  python3 -I refmodel/liveness.py --row R1A0S1 --env E0 --mutant no_abort
  python3 -I refmodel/liveness.py --row R1A0S1 --env E0 --fairness none
  python3 -I refmodel/liveness.py --all --out build/liveness.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
from collections import deque

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import explore  # noqa: E402
import ota_model as m  # noqa: E402

RESET, BOOT, OTHER = range(3)
CLASS_NAMES = ("Reset", "BootOK", "other")
FAIRNESS = {"both": (RESET, BOOT), "reset": (RESET,), "boot": (BOOT,), "none": ()}
COMPLETE_BOOTS = ("Boot", "AdversaryWritesFlash, Boot")


def edge_class(label: str) -> int:
    """Which fairness action a step belongs to. A boot cut by power loss is not BootOK."""
    if label == "Reset":
        return RESET
    if label in COMPLETE_BOOTS:
        return BOOT
    return OTHER


def enabled(cls: int, s: m.State) -> bool:
    """ENABLED of a fairness action. Every running or no-app state can be reset, and every state
    that is off has a complete boot among its successors (model.md, sections 5 and 6)."""
    if cls == RESET:
        return s.phase in (m.RUN, m.NOAPP)
    if cls == BOOT:
        return s.phase == m.OFF
    return True


def pending(s: m.State) -> tuple:
    return tuple(s.od[i].st == m.PENDING for i in (0, 1))


def build_graph(cfg: m.Config):
    """Breadth-first search that keeps, for each entry i, the edges between states in which entry i
    is PENDING. Returns the states, the search tree, the depth and these edges."""
    s0 = m.normalise(m.initial_state(cfg), cfg)
    index = {s0: 0}
    states = [s0]
    parent = [-1]
    label = [""]
    depth = [0]
    adj = ({}, {})
    queue = deque([0])
    while queue:
        i = queue.popleft()
        s = states[i]
        ps = pending(s)
        for lab, t in m.successors(s, cfg):
            j = index.get(t)
            if j is None:
                j = len(states)
                index[t] = j
                states.append(t)
                parent.append(i)
                label.append(lab)
                depth.append(depth[i] + 1)
                queue.append(j)
            if ps[0] or ps[1]:
                pt = pending(t)
                for e in (0, 1):
                    if ps[e] and pt[e]:
                        adj[e].setdefault(i, []).append((j, edge_class(lab)))
    return states, parent, label, max(depth), adj


def sccs(nodes, adj):
    """Strongly connected components of the subgraph on nodes, by an iterative Tarjan search."""
    number = {}
    low = {}
    on_stack = set()
    stack = []
    comps = []
    counter = 0
    for root in nodes:
        if root in number:
            continue
        number[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on_stack.add(root)
        work = [(root, iter(adj.get(root, ())))]
        while work:
            v, it = work[-1]
            pushed = False
            for w, _cls in it:
                if w not in number:
                    number[w] = low[w] = counter
                    counter += 1
                    stack.append(w)
                    on_stack.add(w)
                    work.append((w, iter(adj.get(w, ()))))
                    pushed = True
                    break
                if w in on_stack:
                    low[v] = min(low[v], number[w])
            if pushed:
                continue
            work.pop()
            if work:
                u = work[-1][0]
                low[u] = min(low[u], low[v])
            if low[v] == number[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                comps.append(comp)
    return comps


def fair_witnesses(comp, adj, states, fair_classes):
    """For a fair component, one witness per fairness action: a state where the action is disabled
    or an edge of the action inside the component. None if the component is not fair."""
    members = set(comp)
    out = {}
    for cls in fair_classes:
        w = next((("disabled", v) for v in comp if not enabled(cls, states[v])), None)
        if w is None:
            for v in comp:
                x = next((x for x, c in adj.get(v, ()) if c == cls and x in members), None)
                if x is not None:
                    w = ("edge", v, x)
                    break
        if w is None:
            return None
        out[cls] = w
    return out


def path_within(src, dst, members, adj):
    """Shortest path from src to dst using only edges inside the component, as a list of
    (state index, class of the edge that reached it)."""
    if src == dst:
        return [(src, None)]
    prev = {src: None}
    q = deque([src])
    while q:
        v = q.popleft()
        for x, c in adj.get(v, ()):
            if x in members and x not in prev:
                prev[x] = (v, c)
                if x == dst:
                    q.clear()
                    break
                q.append(x)
    out = []
    v = dst
    while v != src:
        u, c = prev[v]
        out.append((v, c))
        v = u
    out.append((src, None))
    out.reverse()
    return out


def lasso(comp, witnesses, states, parent, label, adj):
    """A readable counterexample: the shortest path to the component, then a cycle in it that
    passes every fairness witness, or stuttering when the component is a single state."""
    members = set(comp)
    entry = min(comp)
    prefix = []
    j = entry
    while j != -1:
        prefix.append({"step": label[j] or "Init", "state": m.describe(states[j])})
        j = parent[j]
    prefix.reverse()
    stops = []
    for w in witnesses.values():
        stops += [w[1]] if w[0] == "disabled" else [w[1], w[2]]
    cycle = []
    cur = entry
    for target in stops + [entry]:
        seg = path_within(cur, target, members, adj)
        for v, c in seg[1:]:
            cycle.append({"step": CLASS_NAMES[c], "state": m.describe(states[v])})
        cur = target
    if not cycle:
        cycle = [{"step": "stuttering", "state": m.describe(states[entry])}]
    return {"prefix": prefix, "cycle": cycle}


def check_l1(cfg: m.Config, fairness: str = "both"):
    """Decide L1 for one configuration. The result names the entry and gives a lasso if it fails."""
    if cfg.ghosts:
        cfg = explore.parse_row(cfg.name, cfg.env, cfg.chip_init, cfg.mutants, ghosts=())
    states, parent, label, depth, adj = build_graph(cfg)
    counts = []
    result = {"row": cfg.name, "env": cfg.env, "chip_init": cfg.chip_init, "mutants": sorted(cfg.mutants),
              "fairness": fairness, "states": len(states), "depth": depth, "holds": True}
    for e in (0, 1):
        nodes = [k for k, s in enumerate(states) if s.od[e].st == m.PENDING]
        counts.append(len(nodes))
        if "holds" in result and not result["holds"]:
            continue
        for comp in sccs(nodes, adj[e]):
            w = fair_witnesses(comp, adj[e], states, FAIRNESS[fairness])
            if w is not None:
                result["holds"] = False
                result["entry"] = e
                result["lasso"] = lasso(comp, w, states, parent, label, adj[e])
                break
    result["pending_states"] = counts
    result["vacuous"] = sum(counts) == 0
    return result


def summary_line(r):
    verdict = "holds" if r["holds"] else f"FAILS for entry {r['entry']}"
    if r["holds"] and r["vacuous"]:
        verdict += " (vacuously: no entry is ever PENDING)"
    extra = f" +{','.join(r['mutants'])}" if r["mutants"] else ""
    return (f"{r['row']} {r['env']:4} fairness={r['fairness']:5}{extra} states={r['states']:>7} "
            f"depth={r['depth']:>3} pending={r['pending_states']} L1 {verdict}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--row", choices=explore.ROWS)
    ap.add_argument("--env", choices=m.ENVIRONMENTS, default="E0")
    ap.add_argument("--chip-init", type=int, default=0)
    ap.add_argument("--mutant", action="append", default=[])
    ap.add_argument("--fairness", choices=sorted(FAIRNESS), default="both")
    ap.add_argument("--all", action="store_true", help="every row in every environment of --envs")
    ap.add_argument("--envs", default=",".join(m.ENVIRONMENTS))
    ap.add_argument("--out", help="write the results as JSON")
    ap.add_argument("--lasso", action="store_true", help="print the counterexample when L1 fails")
    args = ap.parse_args(argv)
    if args.all:
        cfgs = [explore.parse_row(r, e, ghosts=()) for e in args.envs.split(",") for r in explore.ROWS]
    else:
        cfgs = [explore.parse_row(args.row, args.env, args.chip_init, args.mutant, ghosts=())]
    results = []
    for cfg in cfgs:
        t0 = time.time()
        r = check_l1(cfg, args.fairness)
        r["seconds"] = round(time.time() - t0, 1)
        results.append(r)
        print(summary_line(r), f"({r['seconds']} s)", flush=True)
        if args.lasso and not r["holds"]:
            for k, st in enumerate(r["lasso"]["prefix"]):
                print(f"  {k:2} {st['step']}\n     {st['state']}")
            print("  cycle:")
            for st in r["lasso"]["cycle"]:
                print(f"     {st['step']}\n       {st['state']}")
    if args.out:
        for r in results:
            r.pop("seconds", None)
        pathlib.Path(args.out).write_text(json.dumps(results, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
