"""Conformance check: the explorer's steps against upstream ESP-IDF C code.

For each row this script builds conformance/harness.c with that row's configuration, with
AddressSanitizer and UndefinedBehaviorSanitizer unless --fast is given. It explores the model
in every environment and collects every reachable boot input and every reachable app state.
For each of them it runs the step the model takes there twice: once in the explorer's step
functions (refmodel/ota_model.py) and once in the upstream C code through the harness. The
two must perform the same flash and eFuse operations in the same order and reach the same
outcome. Every case runs once for each representative variant of the shim (values that the
model treats alike, conformance/shim/shim.c).

Usage:
  python3 -I scripts/conformance.py [--rows R1A1S1] [--envs E0,E1] [--fast] [--shim-fault NAME]
"""

import argparse
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "refmodel"))

import explore  # noqa: E402
import ota_model as m  # noqa: E402

SANITIZE = ["-fsanitize=address,undefined", "-fno-sanitize-recover=undefined", "-fno-omit-frame-pointer"]
VARIANTS = (0, 1, 2)
SEQ_OFFSET = {0: 0, 1: 2, 2: 0x10000}  # must match shim_variants in conformance/shim/shim.c


def enc_img(im):
    return "-" if im is m.EMPTY else f"{im.v}.{int(im.s)}.{int(im.ok)}"


def enc_entry(e):
    if e.kind == m.V:
        return f"V.{e.seq}.{e.st}"
    return f"{m.KIND_NAMES[e.kind]}.{e.st}"


def op_text(op):
    k = op.kind
    if k == "ProgOd":
        i, e = op.arg
        st = m.STATE_NAMES[e.st]
        if e.kind == m.V:
            return f"ProgOd {i} V {e.seq} {st}"
        return f"ProgOd {i} {m.KIND_NAMES[e.kind]} - {st}"
    if k == "ProgHead":
        return f"ProgHead {op.arg[0]} {op.arg[1]}"
    return f"{k} {op.arg[0]}"


def shifted(s, offset):
    """The same state with every valid-CRC sequence number raised by offset, as the shim encodes it."""
    return s._replace(od=tuple(e._replace(seq=e.seq + offset) if e.kind == m.V else e for e in s.od))


def chip_after(chip, ops):
    for op in ops:
        if op.kind == "Burn":
            chip = op.arg[0]
    return chip


def expected(s, action, cfg):
    """(operations, outcome) of the model's step from state s."""
    if action == "boot":
        ops, outcome, _ = m.boot(s, cfg)
        if outcome[0] == "noapp":
            return ops, "noapp", False
        return ops, f"run:{outcome[1]}", outcome[2]
    if action == "state":
        st = m.state_of_partition(s, s.run, cfg)
        return [], "state:none" if st is None else f"state:{m.STATE_NAMES[st]}", False
    if action == "confirm":
        ops, _ = m.confirm(s, cfg)
        return ops, "stay", False
    if action == "reject":
        ops, restart = m.reject(s, cfg)
        return ops, "restart" if restart else "stay", False
    if action.startswith("update"):
        ops, ok = m.update(s, 1 - s.run, int(action[6:]), cfg)
        return ops, "restart" if ok else "stay", False
    if action == "switch":
        ops, ok = m.set_boot(s, 1 - s.run, cfg)
        return ops, "restart" if ok else "stay", False
    raise ValueError(action)


def started_new(ops_text, slot):
    """Whether the boot marked the entry of the started slot PENDING (the model's started flag)."""
    for t in ops_text:
        w = t.split()
        if w[0] == "ProgOd" and w[2] == "V" and w[4] == "PENDING" and (int(w[3]) - 1) % 2 == slot:
            return True
    return False


def collect(row, envs):
    """Reachable boot inputs and app states of one row, over the given environments."""
    boots, apps, chips_off_e3 = set(), set(), set()
    for env in envs:
        cfg = explore.parse_row(row, env, ghosts=())

        def visit(s, env=env):
            if s.phase == m.OFF:
                if env == "E3":
                    chips_off_e3.add(s.chip)
                else:
                    boots.add((s.img, s.od, s.chip))
            elif s.phase == m.RUN:
                apps.add((s.img, s.od, s.chip, s.run, s.app))

        r = explore.explore(cfg, visit=visit)
        if not r["complete"]:
            raise RuntimeError(f"exploration of {row} {env} did not finish")
    if "E3" in envs:
        for img, od in m.adversary_flash():
            for chip in chips_off_e3:
                boots.add((img, od, chip))
    return boots, apps


def build(row, out, fast):
    flags = [] if fast else SANITIZE
    cmd = ["sh", str(ROOT / "conformance" / "build.sh"), row[1], row[3], row[5], str(out)] + flags
    subprocess.run(cmd, check=True)


def model_state(img, od, chip, run=0, app=m.START):
    return m.State(phase=m.RUN if run is not None else m.OFF, run=run or 0, app=app, img=img, od=od, chip=chip,
                   started=False, aborted=(False, False), allowed=0, acc=-1, dg=False, corr=0, wr=False)


def run_harness(binary, lines, running, fault):
    env = dict(os.environ)
    env["ASAN_OPTIONS"] = "detect_leaks=1:abort_on_error=0"
    env["UBSAN_OPTIONS"] = "print_stacktrace=1:halt_on_error=1"
    if fault:
        env["SHIM_FAULT"] = fault
    else:
        env.pop("SHIM_FAULT", None)
    with tempfile.TemporaryFile("w+") as fin:
        fin.write("\n".join(lines) + "\n")
        fin.seek(0)
        p = subprocess.run([str(binary), "--running", str(running)], stdin=fin, capture_output=True, text=True,
                           env=env, check=False)
    if p.returncode != 0:
        raise RuntimeError(f"harness failed ({p.returncode}): {p.stderr[-2000:]}")
    if p.stderr.strip():
        raise RuntimeError(f"harness reported: {p.stderr[-2000:]}")
    return p.stdout.splitlines()


def check_row(row, envs, binary, fault, variants, show):
    cfg = explore.parse_row(row, "E0", ghosts=())
    t0 = time.time()
    boots, apps = collect(row, envs)
    t1 = time.time()
    cases = {0: [], 1: []}  # by running slot, boot cases go with slot 0
    exp = {}
    n = 0
    for img, od, chip in sorted(boots, key=repr):
        s = model_state(img, od, chip, run=None)
        for v in variants:
            exp[n] = (s, "boot", v)
            cases[0].append(f"{n} boot {chip} {enc_img(img[0])} {enc_img(img[1])} {enc_entry(od[0])} "
                            f"{enc_entry(od[1])} {v}")
            n += 1
    n_boot = n
    for img, od, chip, run, app in sorted(apps, key=repr):
        s = model_state(img, od, chip, run=run, app=app)
        if app == m.START:
            actions = ["state"]
            if m.state_of_partition(s, run, cfg) == m.PENDING:
                actions += ["confirm", "reject"]
        else:
            actions = [f"update{v}" for v in m.VERSIONS] + ["switch"]
        for a in actions:
            for v in variants:
                exp[n] = (s, a, v)
                cases[run].append(f"{n} {a} {chip} {enc_img(img[0])} {enc_img(img[1])} {enc_entry(od[0])} "
                                  f"{enc_entry(od[1])} {v}")
                n += 1
    out = run_harness(binary, cases[0], 0, fault) + run_harness(binary, cases[1], 1, fault)
    t2 = time.time()
    diffs = []
    seen = 0
    for line in out:
        w = line.split()
        cid = int(w[0])
        seen += 1
        s, action, v = exp[cid]
        got_ops = [] if w[1] == "-" else w[1].replace("_", " ").split(";")
        ops_e, outcome_e, started_e = expected(shifted(s, SEQ_OFFSET[v]), action, cfg)
        want_ops = [op_text(op) for op in ops_e]
        got_outcome = w[-2] if w[-1] != "anomaly" else w[-3]
        got_chip = int(w[-1]) if w[-1] != "anomaly" else int(w[-2])
        if got_outcome.startswith("stay:"):
            got_outcome = "stay"
        problems = []
        if got_ops != want_ops:
            problems.append("operations")
        if got_outcome != outcome_e:
            problems.append("outcome")
        if got_chip != chip_after(s.chip, ops_e):
            problems.append("eFuse")
        if action == "boot" and outcome_e.startswith("run:") and started_new(got_ops, int(outcome_e[4:])) != started_e:
            problems.append("started as new")
        if w[-1] == "anomaly":
            problems.append("eFuse bit programmed twice")
        if problems:
            diffs.append({"case": cid, "action": action, "variant": v, "state": m.describe(s), "run": s.run,
                          "problems": problems, "want": [want_ops, outcome_e], "got": [got_ops, got_outcome]})
    if seen != n:
        raise RuntimeError(f"{row}: harness answered {seen} of {n} cases")
    for d in diffs[:show]:
        print(f"  DIFF {d['action']} (variant {d['variant']}, running slot {d['run']}): {', '.join(d['problems'])}")
        print(f"       {d['state']}")
        print(f"       model: {';'.join(d['want'][0]) or '-'} -> {d['want'][1]}")
        print(f"       C:     {';'.join(d['got'][0]) or '-'} -> {d['got'][1]}")
    return {"row": row, "envs": envs, "boot_inputs": len(boots), "app_states": len(apps), "cases": n,
            "boot_cases": n_boot, "differences": len(diffs), "variants": list(variants),
            "seconds": {"explore": round(t1 - t0, 1), "harness": round(t2 - t1, 1)}}, diffs


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rows", default=",".join(explore.ROWS))
    ap.add_argument("--envs", default=",".join(m.ENVIRONMENTS))
    ap.add_argument("--fast", action="store_true", help="build without sanitizers")
    ap.add_argument("--shim-fault", default="", help="run with a planted fault in the shim")
    ap.add_argument("--variants", default=",".join(str(v) for v in VARIANTS))
    ap.add_argument("--show", type=int, default=5, help="differences to print per row")
    ap.add_argument("--out", help="write the summary as JSON")
    args = ap.parse_args()
    envs = args.envs.split(",")
    variants = tuple(int(v) for v in args.variants.split(","))
    results = []
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for row in args.rows.split(","):
            binary = pathlib.Path(tmp) / f"harness_{row}"
            build(row, binary, args.fast)
            r, diffs = check_row(row, envs, binary, args.shim_fault, variants, args.show)
            results.append(r)
            status = "SAME" if not diffs else "DIFFER"
            print(f"{status} {row}: {r['cases']} cases ({r['boot_inputs']} boot inputs, {r['app_states']} app states, "
                  f"{len(variants)} variants), {r['differences']} differences "
                  f"[explore {r['seconds']['explore']} s, C {r['seconds']['harness']} s]", flush=True)
            bad += bool(diffs)
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(results, indent=1) + "\n")
    print(f"{'FAIL' if bad else 'PASS'} conformance: {'no' if not bad else 'some'} differences between the "
          f"explorer and the upstream C code")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
