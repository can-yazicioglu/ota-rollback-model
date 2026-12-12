"""Validate the sequence-number normal form (refmodel/ota_model.py `normalise_od`).

The folded exploration in refmodel/explore.py replaces each sequence number by a small
representative so that the state space stays finite. That is only sound if two states that get
the same representative really do behave alike. This script checks that empirically and
independently of the fold: it re-runs each configuration with the fold switched off
(ota_model.NORMALISE_SEQ = False), exploring the raw sequence numbers up to a bound, and compares
the property verdicts with the folded run. If the fold ever merged two states that behave
differently, a verdict would differ and this script fails.

Two things are asserted for every configuration:
  * adequacy  - the raw verdicts do not change when the bound is raised (bound high enough), and
  * soundness - the raw verdicts equal the folded verdicts.

A bound is reported as too low (not a pass) if raising it changes the raw verdicts, so a quiet
pass always means the raw state space was explored far enough. This check runs over two and three
slots, which is exactly the generalisation that the parity-only fold used to get wrong.

Usage:
  python3 -I scripts/check_normalform.py                # the gated set
  python3 -I scripts/check_normalform.py --slots 3 --row R1A0S1 --env E0 --verbose
"""

from __future__ import annotations

import argparse
import pathlib
import sys
from collections import deque

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "refmodel"))

import explore  # noqa: E402
import ota_model as m  # noqa: E402


def max_seq(s: m.State) -> int:
    """Largest live OTA-data sequence number in the state (the only field that grows without bound)."""
    return max((e.seq for e in s.od if e.kind == m.V), default=0)


def raw_verdicts(cfg: m.Config, cap: int, limit: int = 40_000_000):
    """Property verdicts from exploring the raw (unfolded) sequence numbers up to `cap`.

    Only the sequence-number fold is switched off. The rest of `normalise` (clearing fields that
    carry no meaning, the adversary's flash in E3) still runs, so the raw and folded runs differ in
    the sequence numbers alone. States whose largest sequence number exceeds `cap` are not expanded.
    """
    saved = m.NORMALISE_SEQ
    m.NORMALISE_SEQ = False
    try:
        props = explore.checked(cfg)
        s0 = m.normalise(m.initial_state(cfg), cfg)
        holds = {p: True for p in props}
        for p in props:
            if p != "S3a" and not m.holds(p, s0):
                holds[p] = False
        s3a = False
        seen = {s0}
        queue = deque([s0])
        while queue:
            s = queue.popleft()
            for _lab, t in m.successors(s, cfg):
                if t.chip < s.chip:
                    s3a = True
                if max_seq(t) > cap or t in seen:
                    continue
                seen.add(t)
                if len(seen) > limit:
                    raise RuntimeError(f"raw state space over {limit} at cap {cap} for {cfg.name} {cfg.env}")
                for p in props:
                    if p != "S3a" and holds[p] and not m.holds(p, t):
                        holds[p] = False
                queue.append(t)
        if "S3a" in props:
            holds["S3a"] = not s3a
        return holds, len(seen)
    finally:
        m.NORMALISE_SEQ = saved


def folded_verdicts(cfg: m.Config):
    r = explore.explore(cfg)
    return {p: r["verdicts"][p]["holds"] for p in r["verdicts"]}, r["states"]


def check_one(cfg: m.Config, cap: int, expected=None, verbose: bool = False):
    """Return (ok, message) for one configuration.

    Two independent things are asserted. Soundness: the folded verdicts equal the raw (unfolded,
    bounded) verdicts, and the bound is high enough that raising it does not move them. Drift: when
    `expected` is given (the matching two-slot row), the folded verdicts equal it, so the documented
    "same verdicts as the two-slot rows" claim for the extended configurations is checked, and a
    later change that moved an extended verdict would fail here.
    """
    folded, nf = folded_verdicts(cfg)
    low, nlow = raw_verdicts(cfg, cap)
    high, _ = raw_verdicts(cfg, cap + cfg.slots)
    tag = f"{cfg.name} {cfg.env} slots={cfg.slots}{' fac' if cfg.factory else ''}"
    vs = lambda d: " ".join(f"{p}:{'H' if d[p] else 'F'}" for p in folded)  # noqa: E731
    if low != high:
        diff = [p for p in folded if low[p] != high[p]]
        return False, f"{tag}: bound {cap} too low, verdicts move at {cap + cfg.slots} ({','.join(diff)})"
    if low != folded:
        diff = [p for p in folded if low[p] != folded[p]]
        return False, (f"{tag}: UNSOUND fold, raw {vs(low)} vs folded {vs(folded)}, differ at {','.join(diff)}")
    if expected is not None and folded != expected:
        diff = [p for p in folded if folded[p] != expected.get(p)]
        return False, (f"{tag}: verdict drift from two-slot baseline at {','.join(diff)} "
                       f"(this {vs(folded)})")
    extra = f"  folded={nf} raw={nlow}" if verbose else ""
    return True, f"{tag}: ok  {vs(folded)}{extra}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--slots", type=int, help="only this slot count")
    ap.add_argument("--row", help="only this row")
    ap.add_argument("--env", help="only this environment")
    ap.add_argument("--cap", type=int, default=15, help="sequence-number bound for the raw run")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    plan = []
    # two and three plain slots, plus the two-slot factory layout, over the small environments
    for slots, factory in ((2, False), (3, False), (2, True)):
        for env in ("E0", "E1", "E2"):
            for row in explore.ROWS:
                if factory and row[3] == "1":
                    continue  # anti-rollback has no factory partition (Config forbids it)
                plan.append((slots, factory, row, env))
    if args.slots:
        plan = [p for p in plan if p[0] == args.slots]
    if args.row:
        plan = [p for p in plan if p[2] == args.row]
    if args.env:
        plan = [p for p in plan if p[3] == args.env]
    if not plan:
        print("normal-form validation: no configuration matched the filters (the plan covers E0, E1 and E2)")
        return 1

    # Two-slot non-factory verdicts are the baseline the extended configurations are pinned to. On
    # E0, E1 and E2 a factory partition changes no verdict (it only helps S5 under the E3 adversary),
    # so there the factory rows are pinned to the same baseline.
    baseline = {}
    for env in ("E0", "E1", "E2"):
        for row in explore.ROWS:
            baseline[(row, env)] = folded_verdicts(explore.parse_row(row, env, slots=2))[0]

    ok = True
    for slots, factory, row, env in plan:
        cfg = explore.parse_row(row, env, slots=slots, factory=factory)
        expected = None if (slots == 2 and not factory) else baseline.get((row, env))
        good, msg = check_one(cfg, args.cap, expected, args.verbose)
        print(("PASS " if good else "FAIL ") + msg, flush=True)
        ok = ok and good
    print("normal-form validation:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
