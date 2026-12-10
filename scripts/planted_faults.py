"""Planted faults: each one must be caught by the check predicted for it.

A planted fault is a small, deliberate change of the reference model, the TLA+
specification or the host shim. For every fault this script runs the predicted
check twice, without the fault (it must pass) and with it (it must fail). A fault
that slips through means the check is too weak.

Usage: python3 -I scripts/planted_faults.py [LAYER ...]   (layers: explorer, spec, shim)
"""

import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "refmodel"))

import explore  # noqa: E402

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


def main():
    layers = set(sys.argv[1:]) or {"explorer"}
    failed = 0
    count = 0
    for fid, layer, fault, how, detail in FAULTS:
        if layer not in layers:
            continue
        count += 1
        check = run_test if how == "test" else run_property
        clean, faulty = check(detail, None), check(detail, fault)
        ok = clean and not faulty
        failed += not ok
        what = detail if how == "test" else f"{detail[3]} in {detail[0]} {detail[1]}"
        print(f"{'PASS' if ok else 'FAIL'} {fid} {layer} {fault}: caught by {how} {what} "
              f"(without fault {'passes' if clean else 'FAILS'}, with fault {'FAILS' if not faulty else 'passes'})")
    if failed:
        print(f"FAIL planted faults: {failed} of {count} not caught as predicted")
        return 1
    print(f"PASS planted faults: {count} of {count} caught as predicted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
