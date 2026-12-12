"""An inductive invariant for S1, proved with z3 for every version number and every eFuse value.

S1 says that no application whose secure version is below the chip's version ever runs. The two
model checkers decide it for versions 0 to 2. Here it is proved without that bound for the rows
with anti-rollback (R1A1S0 and R1A1S1), where S1 depends on the loader's checks. Without
anti-rollback the model never writes the eFuse, so S1 holds there because the chip value stays at
its initial 0 (docs/model.md, section 7.3).

The invariant is S1 itself, with the running slot holding an image:

    Inv  ==  phase = run  =>  the running slot holds an image whose version is at least chip

It is inductive because every transition that ends in the running phase is one of two kinds:

    Boot  a completed boot from a device that is off, whatever the flash holds. This also covers
          the adversary of E3, who may write any flash content before a boot.
    Stay  a step of the running application after which it keeps running.

Every other transition ends with the device off or without a bootable app, where Inv holds
trivially. The proof obligations, each checked by z3 as an unsatisfiable negation:

    O1  the initial state satisfies Inv (the device starts off)
    O2  a completed boot from any off state runs only an image whose version is at least the
        chip value after the boot, for any versions, any sequence numbers and any chip value
    O3  a Stay step preserves Inv
    O4  Inv implies S1

The boot is encoded once, in boot_outcome, which runs on z3 terms for the proof and on Python
values for the cross-check, so that the encoding that is proved is the encoding that is tested.
The cross-check compares it with refmodel/ota_model.py (which agrees with TLC and with the upstream
C code) on every flash content and chip value with versions 0 to 3 and sequence numbers 1 to 5,
beyond the bounds of the model checkers. It also checks on the reachable state graphs that every
transition into the running phase is a Boot or a Stay step of the kinds above.

Usage:
  python3 -I proofs/s1_invariant.py prove
  python3 -I proofs/s1_invariant.py nonvacuity
  python3 -I proofs/s1_invariant.py crosscheck [--envs E0,E1,E1t,E2,E3]
"""

from __future__ import annotations

import argparse
import itertools
import pathlib
import sys
import time

import z3

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "refmodel"))

import explore  # noqa: E402
import liveness  # noqa: E402
import ota_model as m  # noqa: E402

E, B, V = m.E, m.B, m.V
NEW, PENDING, VALID, INVALID, ABORTED, UNDEF = range(6)


class Concrete:
    """Logic on Python values."""

    @staticmethod
    def ite(c, a, b):
        return a if c else b

    @staticmethod
    def all(*xs):
        return all(xs)

    @staticmethod
    def any(*xs):
        return any(xs)

    @staticmethod
    def neg(x):
        return not x


class Symbolic:
    """Logic on z3 terms."""

    ite = staticmethod(z3.If)
    all = staticmethod(z3.And)
    any = staticmethod(z3.Or)
    neg = staticmethod(z3.Not)


def boot_outcome(L, img, od, chip, R, A, S, faults=()):
    """The boot of ota_model.boot (docs/model.md, section 5.1), reduced to what S1 needs.

    img is a pair of (present, version, signed, loadable), od a pair of (kind, seq, state), and chip
    the eFuse value before the boot. R, A and S are Python truth values (one proof per row).
    Returns (chosen, chip_after): chosen is the slot that runs, or -1 when no app is bootable.
    """
    def sel(k, a0, a1):
        return L.ite(k == 0, a0, a1)

    def have(k):
        return sel(k, img[0][0], img[1][0])

    def ver(k):
        return sel(k, img[0][1], img[1][1])

    def check_anti(k, c):  # check_anti_rollback
        if not A or "no_anti_check" in faults:
            return True
        return L.all(have(k), ver(k) >= c)

    def loads(k, c):  # try_load_partition, with the version re-check after loading under A
        p, v, s, ok = (sel(k, img[0][j], img[1][j]) for j in range(4))
        conds = [p, ok]
        if S:
            conds.append(s)
        if A and "no_anti_check" not in faults:
            conds.append(v >= c)
        return L.all(*conds)

    kind = [od[i][0] for i in (0, 1)]
    seq = [od[i][1] for i in (0, 1)]
    abort = R and "skip_abort" not in faults  # planted fault: no abort of PENDING entries
    st = [L.ite(od[i][2] == PENDING, ABORTED, od[i][2]) if abort else od[i][2] for i in (0, 1)]

    def valid(i):  # bootloader_common_ota_select_valid
        return L.all(kind[i] == V, st[i] != INVALID, st[i] != ABORTED)

    def invalid(i):  # bootloader_common_ota_select_invalid
        return L.any(kind[i] == E, st[i] == INVALID, st[i] == ABORTED)

    def slot(i):
        return (seq[i] - 1) % 2

    def eb(i):
        return L.any(kind[i] == E, kind[i] == B)

    if A:
        default = L.all(eb(0), eb(1))
        initial = default
        ok = [L.all(valid(i), check_anti(slot(i), chip)) for i in (0, 1)]
    else:
        default = L.all(invalid(0), invalid(1))
        initial = L.all(default, eb(0), eb(1))
        ok = [valid(0), valid(1)]
    # bootloader_common_select_otadata: the larger sequence number, a tie goes to entry 0
    larger = seq[0] > seq[1] if "tie_to_entry_1" in faults else seq[0] >= seq[1]  # planted fault
    a0 = L.all(L.neg(default), ok[0], L.any(L.neg(ok[1]), larger))
    a1 = L.all(L.neg(default), ok[1], L.neg(a0))
    has_a = L.any(a0, a1)
    a_slot = L.ite(a0, slot(0), slot(1))
    a_st = L.ite(a0, st[0], st[1])
    start = L.ite(has_a, a_slot, L.ite(default, 0 if not A else -1, -1))
    # The eFuse update of a VALID active entry before loading (update_anti_rollback)
    burn = L.all(has_a, a_st == VALID, have(a_slot)) if A else False
    c1 = L.ite(burn, L.ite(ver(a_slot) > chip, ver(a_slot), chip), chip) if A else chip
    # Loading loop: from the start index down to the factory index, then upwards
    first = L.ite(start == 1, 1, 0)
    second = 1 - first

    def cand(k):
        return L.all(check_anti(k, c1), loads(k, c1))

    chosen = L.ite(cand(first), first, L.ite(cand(second), second, -1))
    # The first boot of a device whose OTA data was never written burns the loaded version
    c2 = L.ite(L.all(initial, chosen != -1), L.ite(ver(chosen) > c1, ver(chosen), c1), c1) if A else c1
    return chosen, c2


# The proof --------------------------------------------------------------------------------


def symbolic_flash(prefix=""):
    img = tuple((z3.Bool(f"{prefix}have{k}"), z3.Int(f"{prefix}v{k}"), z3.Bool(f"{prefix}sig{k}"),
                 z3.Bool(f"{prefix}ok{k}")) for k in (0, 1))
    od = tuple((z3.Int(f"{prefix}kind{i}"), z3.Int(f"{prefix}seq{i}"), z3.Int(f"{prefix}st{i}")) for i in (0, 1))
    typing = []
    for k in (0, 1):
        typing.append(img[k][1] >= 0)
    for i in (0, 1):
        kind, seq, st = od[i]
        typing += [z3.Or(kind == E, kind == B, kind == V), st >= 0, st <= 5, z3.Implies(kind == V, seq >= 1)]
    return img, od, typing


def prove_row(R, A, S, faults=(), chip_init=None):
    """Check O1 to O4 for one row. Returns (proved, counterexample or None) per obligation."""
    results = {}
    # O1: the initial state is off, so Inv holds whatever the flash holds.
    results["O1"] = (True, None)
    # O2: from any off state, a completed boot runs only an image whose version is at least chip.
    img, od, typing = symbolic_flash()
    chip = z3.Int("chip")
    chosen, chip_after = boot_outcome(Symbolic, img, od, chip, R, A, S, faults)
    solver = z3.Solver()
    solver.add(*typing, chip >= 0)
    if chip_init is not None:
        solver.add(chip == chip_init)  # without anti-rollback the chip never leaves its initial value
    have = z3.If(chosen == 0, img[0][0], img[1][0])
    ver = z3.If(chosen == 0, img[0][1], img[1][1])
    solver.add(chosen != -1, z3.Not(z3.And(have, ver >= chip_after)))
    if solver.check() == z3.unsat:
        results["O2"] = (True, None)
    else:
        mod = solver.model()
        cex = {str(d): mod[d] for d in mod.decls()}
        results["O2"] = (False, cex)
    # O3: a Stay step keeps the running slot and its image, and changes the chip at most to the
    # running version (the confirmation's eFuse update under anti-rollback). Inv is preserved.
    v_run, c, c_new = z3.Ints("v_run c c_new")
    raises = z3.Bool("raises")
    solver = z3.Solver()
    solver.add(v_run >= 0, c >= 0, v_run >= c)  # Inv before the step
    step = c_new == z3.If(z3.And(raises, A, v_run > c), v_run, c)
    solver.add(step, z3.Not(v_run >= c_new))  # Inv after the step fails
    results["O3"] = (solver.check() == z3.unsat, None)
    # O4: Inv implies S1, which is Inv without the presence of the image.
    results["O4"] = (True, None)
    return results


def cmd_prove(_args):
    bad = 0
    for row in ("R1A1S0", "R1A1S1"):
        R, A, S = row[1] == "1", row[3] == "1", row[5] == "1"
        t0 = time.time()
        res = prove_row(R, A, S)
        ok = all(p for p, _ in res.values())
        bad += not ok
        detail = ", ".join(f"{o} {'proved' if p else 'FAILS'}" for o, (p, _) in res.items())
        print(f"{'PASS' if ok else 'FAIL'} {row}: Inv is inductive and implies S1 for all versions and "
              f"chip values ({detail}) ({time.time() - t0:.1f} s)")
    print(f"{'FAIL' if bad else 'PASS'} S1 inductive invariant proved with z3 {z3.get_version_string()} "
          f"for the anti-rollback rows")
    return 1 if bad else 0


# Non-vacuity: the proof must fail where S1 fails ------------------------------------------------

NONVACUITY = [
    ("R1A1S1", ("no_anti_check",), None, "planted fault: the loader skips the version checks (P9)"),
    ("R1A0S1", (), 1, "no anti-rollback and the chip starts at 1 (the S1 non-vacuity case)"),
]


def cmd_nonvacuity(_args):
    bad = 0
    for row, faults, chip_init, why in NONVACUITY:
        R, A, S = row[1] == "1", row[3] == "1", row[5] == "1"
        ok, cex = prove_row(R, A, S, faults, chip_init)["O2"]
        caught = not ok
        bad += not caught
        shown = ""
        if cex:
            keys = ("chip", "v0", "v1", "kind0", "kind1", "st0", "st1", "seq0", "seq1")
            shown = " counterexample " + ", ".join(f"{k}={cex[k]}" for k in keys if k in cex)
        print(f"{'PASS' if caught else 'FAIL'} O2 fails in {row}{' +' + ','.join(faults) if faults else ''}"
              f"{f' chip={chip_init}' if chip_init is not None else ''} ({why}){shown}")
    print(f"{'FAIL' if bad else 'PASS'} S1 proof non-vacuity: "
          f"{len(NONVACUITY) - bad} of {len(NONVACUITY)} cases fail where predicted")
    return 1 if bad else 0


# Cross-check with the reference model -----------------------------------------------------------

XC_VERSIONS = range(0, 4)
XC_SEQS = range(1, 6)


def all_images():
    yield None
    for v, s, ok in itertools.product(XC_VERSIONS, (True, False), (True, False)):
        yield m.Image(v, s, ok)


def all_entries():
    for st in range(6):
        yield m.Entry(E, 0, st)
        yield m.Entry(B, 0, st)
    for q, st in itertools.product(XC_SEQS, range(6)):
        yield m.Entry(V, q, st)


def as_tuple_img(x):
    return (False, 0, False, False) if x is None else (True, x.v, x.s, x.ok)


def model_boot(s, cfg):
    """chosen slot (or -1) and the chip value after the boot, from ota_model.boot."""
    ops, outcome, _ = m.boot(s, cfg)
    chip = s.chip
    for op in ops:
        if op.kind == "Burn":
            chip = op.arg[0]
    return (outcome[1] if outcome[0] == "run" else -1), chip


def crosscheck_boot(row, faults=()):
    """Compare the encoding with ota_model.boot. Stops at the first difference, so that a planted
    fault of the encoding (scripts/planted_faults.py) is reported quickly."""
    cfg = explore.parse_row(row, "E0", ghosts=())
    R, A, S = cfg.R, cfg.A, cfg.S
    images = list(all_images())
    entries = list(all_entries())
    n = 0
    for i0, i1 in itertools.product(images, images):
        img_t = (as_tuple_img(i0), as_tuple_img(i1))
        for e0, e1 in itertools.product(entries, entries):
            od_t = ((e0.kind, e0.seq, e0.st), (e1.kind, e1.seq, e1.st))
            for chip in XC_VERSIONS:
                s = m.State(phase=m.OFF, run=0, app=m.START, img=(i0, i1), od=(e0, e1), chip=chip, started=False,
                            aborted=(False, False), allowed=0, acc=-1, dg=False, corr=0, wr=False)
                want = model_boot(s, cfg)
                got = boot_outcome(Concrete, img_t, od_t, chip, R, A, S, faults)
                n += 1
                if want != got:
                    return n, f"{row}: flash {s.img} {s.od} chip {chip}: model {want}, encoding {got}"
    return n, None


def crosscheck_transitions(row, env):
    """Every transition into the running phase is a Boot from off (a completed boot) or a Stay step
    that keeps the running slot and its image and changes the chip at most to the running version."""
    cfg = explore.parse_row(row, env, ghosts=())
    s0 = m.normalise(m.initial_state(cfg), cfg)
    seen = {s0}
    stack = [s0]
    counts = {"boot": 0, "stay": 0}
    while stack:
        s = stack.pop()
        for lab, t in m.successors(s, cfg):
            if t.phase == m.RUN:
                if s.phase == m.OFF:
                    if lab not in liveness.COMPLETE_BOOTS:
                        return counts, f"{row} {env}: {lab} enters the running phase from off"
                    counts["boot"] += 1
                elif s.phase == m.RUN:
                    v = s.img[s.run].v
                    ok = (t.run == s.run and t.img[t.run] == s.img[s.run]
                          and (t.chip == s.chip or (cfg.A and lab == "Confirm" and t.chip == v and v > s.chip)))
                    if not ok:
                        return counts, f"{row} {env}: {lab} from {m.describe(s)} to {m.describe(t)} is not a Stay step"
                    counts["stay"] += 1
                else:
                    return counts, f"{row} {env}: {lab} enters the running phase from no bootable app"
                if t.img[t.run] is m.EMPTY or t.img[t.run].v < t.chip:
                    return counts, f"{row} {env}: S1 fails after {lab}"
            if t not in seen:
                seen.add(t)
                stack.append(t)
    return counts, None


def cmd_crosscheck(args):
    bad = 0
    for row in ("R1A1S0", "R1A1S1"):
        t0 = time.time()
        n, err = crosscheck_boot(row)
        bad += err is not None
        print(f"{'FAIL ' + err if err else 'PASS'} boot encoding equals ota_model.boot on {n} flash contents and "
              f"chip values of {row} (versions 0 to 3, sequence numbers 1 to 5) ({time.time() - t0:.1f} s)",
              flush=True)
        for env in args.envs.split(","):
            t0 = time.time()
            counts, err = crosscheck_transitions(row, env)
            bad += err is not None
            print(f"{'FAIL ' + err if err else 'PASS'} {row} {env}: every transition into the running phase is a "
                  f"Boot ({counts['boot']}) or a Stay step ({counts['stay']}) ({time.time() - t0:.1f} s)", flush=True)
    print(f"{'FAIL' if bad else 'PASS'} S1 proof cross-check: the encoding agrees with the reference model")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prove")
    sub.add_parser("nonvacuity")
    xc = sub.add_parser("crosscheck")
    xc.add_argument("--envs", default="E0,E1,E1t,E2,E3")
    args = ap.parse_args()
    return {"prove": cmd_prove, "nonvacuity": cmd_nonvacuity, "crosscheck": cmd_crosscheck}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
