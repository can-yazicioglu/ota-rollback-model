"""Render a few readable traces and replay them through the model.

Each scenario is a list of action labels. Starting from the initial state, the script follows the
one successor whose label matches the next action, prints the state after each step, and so checks
that the whole trace is a path the model actually allows (the replay that gate 4 asks for). The
scenarios are deterministic, so they use the nominal environment E0.

Usage: python3 -I scripts/trace.py [name ...]   (no name: all scenarios)
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "refmodel"))

import explore  # noqa: E402
import ota_model as m  # noqa: E402

# name -> (row, environment, note, [action labels])
SCENARIOS = {
    "normal-update": ("R1A1S1", "E0",
                      "A signed update is downloaded, booted, confirmed, and the chip's version rises.",
                      ["Boot", "StateCheck", "Update(v2)", "Boot", "Confirm"]),
    "rollback": ("R1A1S1", "E0",
                "A new app is rejected on its first boot, and the device rolls back to the old app.",
                ["Boot", "StateCheck", "Update(v2)", "Boot", "RejectAndReboot", "Boot"]),
    "downgrade": ("R0A0S1", "E0",
                 "Without anti-rollback, an older signed image is accepted and booted (property D fails).",
                 ["Boot", "StateCheck", "Update(v0)", "Boot"]),
}


def run(name):
    row, env, note, actions = SCENARIOS[name]
    cfg = explore.parse_row(row, env)
    s = m.normalise(m.initial_state(cfg), cfg)
    print(f"## {name} ({row}, {env})")
    print(note)
    print(f"  {'start':<18} {m.describe(s)}")
    for a in actions:
        nexts = [t for lab, t in m.successors(s, cfg) if lab == a]
        if not nexts:
            avail = sorted({lab for lab, _ in m.successors(s, cfg)})
            raise SystemExit(f"{name}: action {a} is not available, the model offers {avail}")
        if len(set(nexts)) != 1:
            raise SystemExit(f"{name}: action {a} is ambiguous in {env}")
        s = nexts[0]
        print(f"  {a:<18} {m.describe(s)}")
    # State properties, in the final state. S3a is a transition property, checked by the explorer.
    state_props = ("S1", "S2", "S3b", "S4", "S5", "D")
    bad = [p for p in state_props if not m.holds(p, s)]
    if bad:
        print(f"  properties violated in the final state: {', '.join(bad)}")
    print()


def main():
    names = sys.argv[1:] or list(SCENARIOS)
    for name in names:
        if name not in SCENARIOS:
            raise SystemExit(f"unknown scenario {name}, choose from {', '.join(SCENARIOS)}")
        run(name)


if __name__ == "__main__":
    main()
