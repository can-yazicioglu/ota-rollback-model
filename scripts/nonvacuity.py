"""Non-vacuity: every property fails in at least one small model.

A property that never fails might be trivially true (for example because of a typo in its
statement). For each property this script names one configuration in which it must fail, from
docs/expected.md, section "Non-vacuity", and checks with the explorer that it does. The one
exception is S3a, which only a planted eFuse fault can break, so it uses that fault (P10 in
scripts/planted_faults.py).

Usage: python3 -I scripts/nonvacuity.py
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "refmodel"))

import explore  # noqa: E402

# property, row, env, chip_init, mutants, why
CASES = [
    ("S1", "R1A0S1", "E0", 1, [], "no anti-rollback, chip starts at 1, an update to version 0 then boots"),
    ("S2", "R1A1S0", "E3", 0, [], "no signature check, the adversary writes an unsigned image"),
    ("S3a", "R1A1S1", "E3", 0, ["adversary_lowers_efuse"], "a planted eFuse fault that lowers the version"),
    ("S3b", "R1A1S1", "E3", 0, [], "the adversary writes a VALID entry for an unconfirmed image"),
    ("S4", "R1A0S1", "E2", 0, [], "a damaged other image makes the loader fall back to an aborted app"),
    ("S5", "R1A1S1", "E2", 0, [], "a damaged image and an older other image leave no bootable app"),
    ("D", "R0A0S1", "E0", 0, [], "no anti-rollback, an older image is accepted and booted"),
]


def main():
    bad = 0
    for prop, row, env, chip_init, mutants, why in CASES:
        cfg = explore.parse_row(row, env, chip_init=chip_init, mutants=mutants)
        v = explore.explore(cfg, target=prop)["verdicts"][prop]
        fails = not v["holds"]
        bad += not fails
        where = f"{row} {env}"
        if chip_init:
            where += f" chip={chip_init}"
        if mutants:
            where += f" +{','.join(mutants)}"
        extra = f", shortest trace {v['trace_states']} states" if fails else ""
        print(f"{'PASS' if fails else 'FAIL'} {prop} fails in {where}{extra} ({why})")
    if bad:
        print(f"FAIL non-vacuity: {bad} properties did not fail where predicted")
        return 1
    print(f"PASS non-vacuity: all {len(CASES)} properties fail where predicted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
