"""Planted faults: each one must be caught by the check predicted for it.

A planted fault is a small, deliberate change of the reference model, the TLA+
specification or the host shim. For every fault this script runs the predicted
check twice, without the fault (it must pass) and with it (it must fail). A fault
that slips through means the check is too weak.

Usage: python3 -I scripts/planted_faults.py [LAYER ...]
(layers: explorer, spec, shim, liveness, proof. Without a layer: explorer, spec and shim)
"""

import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "refmodel"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "proofs"))

import explore  # noqa: E402
import run_checks  # noqa: E402

# id, layer, fault, how it is caught, detail
FAULTS = [
    ("P1", "explorer", "no_abort", "test", "RollbackTraces.test_failed_first_boot_rolls_back"),
    ("P2", "explorer", "new_not_pending", "test", "RollbackTraces.test_normal_update_is_confirmed"),
    ("P3", "explorer", "wrong_parity", "test", "RollbackTraces.test_normal_update_is_confirmed"),
    ("P4", "explorer", "no_first_boot_write", "test", "RollbackTraces.test_normal_update_is_confirmed"),
    ("P5", "explorer", "reject_without_check", "test",
     "RollbackTraces.test_reject_without_a_rollback_target_does_nothing"),
    ("P6", "explorer", "update_ignores_pending", "test", "RollbackTraces.test_update_refused_while_pending"),
    ("P7", "explorer", "no_invalidate", "test",
     "RollbackTraces.test_begin_erases_the_inactive_entry_of_the_target_slot"),
    ("P8", "explorer", "crc_covers_state", "test", "TornWrites.test_torn_program_of_new_can_leave_valid"),
    ("P9", "explorer", "no_anti_check", "property", ("R1A1S1", "E2", "", "S1")),
    ("P10", "explorer", "adversary_lowers_efuse", "property", ("R1A1S1", "E3", "", "S3a")),
    # Spec faults: TLC on the faulty spec must disagree with the clean explorer (a differing state
    # count, or a property whose verdict flips). The real spec carries none of these faults.
    ("P11", "spec", "keep_pending", "disagree", ("R1A0S0", "E1", "S3b,S4,D")),
    ("P12", "spec", "skip_valid_burn", "disagree", ("R1A1S0", "E1", "S3b,S4,D")),
    ("P13", "spec", "seq_plus_two", "disagree", ("R1A0S0", "E1", "S3b,S4,D")),
    ("P14", "spec", "no_invalidate", "disagree", ("R1A0S0", "E1", "S3b,S4,D")),
    # Shim faults: the conformance check must find a difference between the explorer and the C code.
    ("P15", "shim", "lost_burn", "conformance", ("R1A1S1", "E0,E1,E2")),
    ("P16", "shim", "ignore_signature", "conformance", ("R1A1S1", "E0,E1,E2,E3")),
    ("P17", "shim", "skip_body", "conformance", ("R1A1S1", "E0,E1,E2")),
    ("P18", "shim", "stale_read", "conformance", ("R1A1S1", "E0,E1,E2")),
    # Phase 5. L1 must fail in both checkers when the boot keeps PENDING entries, and the z3 proof
    # of S1 must fail (P21) or its cross-check with the reference model must find a difference
    # (P22, P23) when the encoding of the boot is changed.
    ("P19", "liveness", "no_abort", "liveness", ("R1A0S1", "E0")),
    ("P20", "liveness", "keep_pending", "liveness_spec", ("R1A0S1", "E0")),
    ("P21", "proof", "no_anti_check", "proof", "R1A1S1"),
    ("P22", "proof", "tie_to_entry_1", "encoding", "R1A1S1"),
    ("P23", "proof", "skip_abort", "encoding", "R1A1S1"),
    # Extended configurations: the three-slot and factory boot conformance must find a difference
    # when the shim misbehaves. A lost eFuse burn is caught on the anti-rollback three-slot row, and
    # an accepted unsigned image is caught on a factory row under the E3 adversary.
    ("P24", "ext", "lost_burn", "conformance_ext", ("R1A1S1-3slot", "E0,E1,E2")),
    ("P25", "ext", "stale_read", "conformance_ext", ("R1A0S1-fac", "E0,E1,E2")),
]


def run_test(name, fault):
    env = dict(os.environ)
    env.pop("OTA_MUTANT", None)
    if fault:
        env["OTA_MUTANT"] = fault
    test = name.split(".")[-1]
    r = subprocess.run([sys.executable, "-I", "-m", "unittest", "discover", "-s", "refmodel/tests", "-k", test],
                       cwd=ROOT, env=env, capture_output=True, text=True, check=False)
    return r.returncode == 0 and "Ran 1 test" in r.stderr


def run_property(detail, fault):
    row, env, ghosts, prop = detail
    cfg = explore.parse_row(row, env, mutants=[fault] if fault else [], ghosts=[g for g in ghosts.split(",") if g])
    return explore.explore(cfg)["verdicts"][prop]["holds"]


def _fingerprint(ex):
    """What a spec fault must leave unchanged: the state count and every verdict."""
    return (ex["states"], tuple((p, ex["verdicts"][p]["holds"]) for p in ex["verdicts"]))


def run_spec(detail, fault):
    """True when TLC on the (possibly faulty) spec matches the clean explorer. A fault is caught
    when this returns False: the faulty spec disagrees with the model it is meant to implement."""
    row, env, ghosts = detail
    gh = [g for g in ghosts.split(",") if g]
    clean = explore.explore(explore.parse_row(row, env, ghosts=gh))
    cfg = explore.parse_row(row, env, mutants=[fault] if fault else [], ghosts=gh)
    holding = [p for p in clean["verdicts"] if clean["verdicts"][p]["holds"]]
    tag = f"planted_{fault or 'clean'}_{row}_{env}"
    res = run_checks.tlc(cfg, [p for p in holding if p != "S3a"], "S3a" in holding, workers=1, tag=tag)
    if res["states"] != clean["states"] or res["depth"] != clean["depth"]:
        return False
    if res["violated"] is not None:  # a property the clean model holds now fails
        return False
    return True


def run_conformance(detail, fault):
    """True when the conformance check passes (no difference between the explorer and the C code).
    A shim fault is caught when this returns False."""
    row, envs = detail
    cmd = [sys.executable, "-I", str(ROOT / "scripts" / "conformance.py"), "--rows", row, "--envs", envs,
           "--fast", "--variants", "0", "--show", "0"]
    if fault:
        cmd += ["--shim-fault", fault]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
    if r.returncode not in (0, 1):
        raise RuntimeError(f"conformance run failed: {r.stderr[-1500:]}")
    return r.returncode == 0


def run_liveness(detail, fault):
    """True when the explorer finds that L1 holds under fair booting."""
    import liveness
    row, env = detail
    return liveness.check_l1(explore.parse_row(row, env, mutants=[fault] if fault else [], ghosts=()))["holds"]


def run_liveness_spec(detail, fault):
    """True when TLC finds that L1Fair holds."""
    import run_liveness
    row, env = detail
    tag = f"planted_L1_{fault or 'clean'}_{row}_{env}"
    return run_liveness.tlc(row, env, fault or "", "L1Fair", tag)["holds"]


def run_proof(detail, fault):
    """True when z3 proves obligation O2 of the S1 invariant."""
    import s1_invariant
    row = detail
    return s1_invariant.prove_row(row[1] == "1", row[3] == "1", row[5] == "1",
                                  (fault,) if fault else ())["O2"][0]


def run_encoding(detail, fault):
    """True when the boot encoding of the proof equals the reference model."""
    import s1_invariant
    return s1_invariant.crosscheck_boot(detail, (fault,) if fault else ())[1] is None


def run_conformance_ext(detail, fault):
    """True when the extended boot conformance passes. A shim fault is caught when it returns False."""
    config, envs = detail
    cmd = [sys.executable, "-I", str(ROOT / "scripts" / "conformance_ext.py"), "--configs", config,
           "--envs", envs, "--fast", "--variants", "0", "--show", "0"]
    if fault:
        cmd += ["--shim-fault", fault]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
    if r.returncode not in (0, 1):
        raise RuntimeError(f"extended conformance run failed: {r.stderr[-1500:]}")
    return r.returncode == 0


CHECKS = {"test": run_test, "property": run_property, "disagree": run_spec, "conformance": run_conformance,
          "liveness": run_liveness, "liveness_spec": run_liveness_spec, "proof": run_proof,
          "encoding": run_encoding, "conformance_ext": run_conformance_ext}


def main():
    layers = set(sys.argv[1:]) or {"explorer", "spec", "shim"}
    failed = 0
    count = 0
    for fid, layer, fault, how, detail in FAULTS:
        if layer not in layers:
            continue
        count += 1
        check = CHECKS[how]
        clean, faulty = check(detail, None), check(detail, fault)
        ok = clean and not faulty
        failed += not ok
        if how == "test":
            what = detail
        elif how == "property":
            what = f"{detail[3]} in {detail[0]} {detail[1]}"
        elif how in ("proof", "encoding"):
            what = detail
        else:
            what = f"{detail[0]} {detail[1]}"
        print(f"{'PASS' if ok else 'FAIL'} {fid} {layer} {fault}: caught by {how} {what} "
              f"(without fault {'passes' if clean else 'FAILS'}, with fault {'FAILS' if not faulty else 'passes'})")
    if failed:
        print(f"FAIL planted faults: {failed} of {count} not caught as predicted")
        return 1
    print(f"PASS planted faults: {count} of {count} caught as predicted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
