"""Conformance of the extended configurations (three OTA slots, and a factory partition) against
the upstream C code, for the boot step.

The two-slot conformance (scripts/conformance.py) compares the explorer with the upstream C code on
every reachable boot input and application state. The upstream boot selection and loader are written
for any number of OTA app partitions and for a factory partition, so this script checks the same
upstream code, compiled unchanged, for the layouts the two-slot run does not cover:

  - three OTA slots (SHIM_SLOTS = 3), for the rows the options allow, and
  - a factory partition (SHIM_FACTORY = 1), without anti-rollback (ESP-IDF does not support a
    factory partition with anti-rollback).

It compares the boot step only, which is where the slot count and the factory change the behaviour.
For every reachable boot input of the extended configuration (every flash content a boot starts
from, including those the E3 adversary writes), the explorer's boot step and the upstream C boot
must perform the same flash and eFuse operations and select the same partition. The harness is built
with SHIM_SLOTS and SHIM_FACTORY set for the layout, so the case line carries one image field per
OTA slot.

Usage:
  python3 -I scripts/conformance_ext.py [--envs E0,E1,E2] [--fast]
  python3 -I scripts/conformance_ext.py --configs R1A1S1-3slot --envs E0
"""

import argparse
import json
import pathlib
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "refmodel"))
sys.path.insert(0, str(ROOT / "scripts"))

import explore  # noqa: E402
import ota_model as m  # noqa: E402

import conformance as cf  # noqa: E402

# The extended configurations. Three slots: the rows that exercise the OTA logic. Factory: the
# rows without anti-rollback, where ESP-IDF allows a factory partition.
EXT_CONFIGS = {
    "R0A0S0-3slot": dict(R=False, A=False, S=False, slots=3),
    "R1A0S1-3slot": dict(R=True, A=False, S=True, slots=3),
    "R1A1S1-3slot": dict(R=True, A=True, S=True, slots=3),
    "R0A0S0-fac": dict(R=False, A=False, S=False, factory=True),
    "R1A0S1-fac": dict(R=True, A=False, S=True, factory=True),
}
# The E3 adversary over three slots or with a factory is large, so E3 is run only for the smaller
# factory rows in the sweep. The default environments here are the ones that fit a per-push gate.
DEFAULT_ENVS = "E0,E1,E2"


def cfg_for(name, env):
    return m.Config(env=env, ghosts=frozenset(), **EXT_CONFIGS[name])


def collect_boot_inputs(name, envs):
    """Every reachable boot input (img, od, chip) of the configuration over the environments."""
    boots, chips_off_e3 = set(), set()
    slots = EXT_CONFIGS[name].get("slots", 2)
    for env in envs:
        cfg = cfg_for(name, env)

        def visit(s, env=env):
            if s.phase == m.OFF:
                if env == "E3":
                    chips_off_e3.add(s.chip)
                else:
                    boots.add((s.img, s.od, s.chip))

        r = explore.explore(cfg, visit=visit)
        if not r["complete"]:
            raise RuntimeError(f"exploration of {name} {env} did not finish")
    if "E3" in envs:
        for img, od in m.adversary_flash(slots):
            for chip in chips_off_e3:
                boots.add((img, od, chip))
    return boots


def build_ext(name, out, fast):
    cfg = cfg_for(name, "E0")
    slots = EXT_CONFIGS[name].get("slots", 2)
    factory = 1 if EXT_CONFIGS[name].get("factory") else 0
    flags = ([] if fast else cf.SANITIZE) + [f"-DSHIM_SLOTS={slots}", f"-DSHIM_FACTORY={factory}"]
    r, a, s = str(int(cfg.R)), str(int(cfg.A)), str(int(cfg.S))
    subprocess.run(["sh", str(ROOT / "conformance" / "build.sh"), r, a, s, str(out)] + flags, check=True)


def started_new(ops_text, slot, slots):
    for t in ops_text:
        w = t.split()
        if w[0] == "ProgOd" and w[2] == "V" and w[4] == "PENDING" and (int(w[3]) - 1) % slots == slot:
            return True
    return False


def check_config(name, envs, binary, variants, show, fault=""):
    cfg = cfg_for(name, "E0")
    slots = EXT_CONFIGS[name].get("slots", 2)
    t0 = time.time()
    boots = collect_boot_inputs(name, envs)
    t1 = time.time()
    cases, exp, n = [], {}, 0
    for img, od, chip in sorted(boots, key=repr):
        imgs = " ".join(cf.enc_img(img[k]) for k in range(slots))
        for v in variants:
            exp[n] = (img, od, chip, v)
            cases.append(f"{n} boot {chip} {imgs} {cf.enc_entry(od[0])} {cf.enc_entry(od[1])} {v}")
            n += 1
    out = cf.run_harness(binary, cases, 0, fault)
    t2 = time.time()
    diffs = []
    for line in out:
        w = line.split()
        cid = int(w[0])
        img, od, chip, v = exp[cid]
        s = m.State(phase=m.OFF, run=0, app=m.START, img=img, od=od, chip=chip, started=False,
                    aborted=(False,) * slots, allowed=0, acc=-1, dg=False, corr=0, wr=False)
        ss = cf.shifted(s, cf.SEQ_OFFSET[v])
        ops_e, outcome_e, _ = m.boot(ss, cfg)
        outcome_e = "noapp" if outcome_e[0] == "noapp" else f"run:{outcome_e[1]}"
        started_e = False
        ops_m, out_m, st_m = m.boot(ss, cfg)
        if out_m[0] == "run":
            started_e = out_m[2]
        want_ops = [cf.op_text(op) for op in ops_e]
        got_ops = [] if w[1] == "-" else w[1].replace("_", " ").split(";")
        got_outcome = w[-2] if w[-1] != "anomaly" else w[-3]
        got_chip = int(w[-1]) if w[-1] != "anomaly" else int(w[-2])
        problems = []
        if got_ops != want_ops:
            problems.append("operations")
        if got_outcome != outcome_e:
            problems.append("outcome")
        if got_chip != cf.chip_after(s.chip, ops_e):
            problems.append("eFuse")
        if outcome_e.startswith("run:") and started_new(got_ops, int(outcome_e[4:]), slots) != started_e:
            problems.append("started as new")
        if w[-1] == "anomaly":
            problems.append("eFuse bit programmed twice")
        if problems:
            diffs.append({"case": cid, "variant": v, "state": m.describe(s), "problems": problems,
                          "want": [want_ops, outcome_e], "got": [got_ops, got_outcome]})
    for d in diffs[:show]:
        print(f"  DIFF boot (variant {d['variant']}): {', '.join(d['problems'])}")
        print(f"       {d['state']}")
        print(f"       model: {';'.join(d['want'][0]) or '-'} -> {d['want'][1]}")
        print(f"       C:     {';'.join(d['got'][0]) or '-'} -> {d['got'][1]}")
    return {"config": name, "envs": envs, "boot_inputs": len(boots), "cases": n, "differences": len(diffs),
            "variants": list(variants), "seconds": {"explore": round(t1 - t0, 1), "harness": round(t2 - t1, 1)}}, diffs


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--configs", default=",".join(EXT_CONFIGS))
    ap.add_argument("--envs", default=DEFAULT_ENVS)
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--variants", default="0,1,2")
    ap.add_argument("--show", type=int, default=5)
    ap.add_argument("--shim-fault", default="", help="run with a planted fault in the shim")
    ap.add_argument("--out", help="write the summary as JSON")
    args = ap.parse_args()
    envs = args.envs.split(",")
    variants = tuple(int(v) for v in args.variants.split(","))
    results, bad = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for name in args.configs.split(","):
            cfg_envs = [e for e in envs if not (e == "E3" and EXT_CONFIGS[name].get("slots", 2) == 3)]
            binary = pathlib.Path(tmp) / f"harness_{name}"
            build_ext(name, binary, args.fast)
            r, diffs = check_config(name, cfg_envs, binary, variants, args.show, args.shim_fault)
            results.append(r)
            status = "SAME" if not diffs else "DIFFER"
            print(f"{status} {name}: {r['cases']} boot cases ({r['boot_inputs']} inputs, {len(variants)} variants) "
                  f"over {','.join(cfg_envs)}, {r['differences']} differences "
                  f"[explore {r['seconds']['explore']} s, C {r['seconds']['harness']} s]", flush=True)
            bad += bool(diffs)
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(results, indent=1) + "\n")
    print(f"{'FAIL' if bad else 'PASS'} extended conformance: {'no' if not bad else 'some'} differences between "
          f"the explorer and the upstream C code on the three-slot and factory boot steps")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
