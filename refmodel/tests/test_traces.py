"""Hand-worked traces from the ESP-IDF documentation, replayed in the reference model.

Each test follows a scenario described in docs/en/api-reference/system/ota.rst at
v6.1.1 and checks the state after every step against values worked out by hand.
The environment variable OTA_MUTANT adds a planted fault to every configuration,
which scripts/planted_faults.py uses to show that these tests can fail.
"""

import os
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import ota_model as m  # noqa: E402
from ota_model import ABORTED, INVALID, NEW, PENDING, UNDEF, VALID, B, E, Entry, Image, V  # noqa: E402

MUTANT = os.environ.get("OTA_MUTANT")


def cfg(R, A, S=True, env="E0"):
    return m.Config(R=R, A=A, S=S, env=env, mutants=frozenset([MUTANT] if MUTANT else []))


def step(s, c, label):
    """The successor of s with this exact label. Fails unless there is exactly one."""
    found = [t for lab, t in m.successors(s, c) if lab == label]
    if len(found) != 1:
        raise AssertionError(f"{len(found)} successors labelled {label!r} from {m.describe(s)}")
    return found[0]


class RollbackTraces(unittest.TestCase):
    """The rollback process (ota.rst, sections "App Rollback" and "Rollback Process")."""

    def first_boot(self, c):
        s = step(m.initial_state(c), c, "Boot")
        # Erased OTA data and no factory app: the first OTA slot boots and entry 0 is written VALID.
        self.assertEqual(s.phase, m.RUN)
        self.assertEqual(s.run, 0)
        self.assertEqual(s.od, (Entry(V, 1, VALID), Entry(E, 0, UNDEF)))
        return step(s, c, "StateCheck")

    def new_app_running(self, c):
        s = self.first_boot(c)
        s = step(s, c, "Update(v2)")
        # esp_ota_set_boot_partition makes slot 1 bootable with state NEW.
        self.assertEqual(s.phase, m.OFF)
        self.assertEqual(s.img[1], Image(2, True, True))
        self.assertEqual(s.od[1], Entry(V, 2, NEW))
        s = step(s, c, "Boot")
        # The bootloader selects the NEW app and writes PENDING_VERIFY.
        self.assertEqual((s.phase, s.run), (m.RUN, 1))
        self.assertEqual(s.od[1], Entry(V, 2, PENDING))
        self.assertTrue(s.started)
        return s

    def test_normal_update_is_confirmed(self):
        c = cfg(R=True, A=False)
        s = self.new_app_running(c)
        s = step(s, c, "Confirm")
        self.assertEqual(s.od[1], Entry(V, 2, VALID))
        self.assertFalse(s.started)
        s = step(step(s, c, "Reset"), c, "Boot")
        self.assertEqual((s.phase, s.run), (m.RUN, 1))
        self.assertEqual(s.od[1], Entry(V, 2, VALID))

    def test_failed_first_boot_rolls_back(self):
        c = cfg(R=True, A=False)
        s = self.new_app_running(c)
        s = step(s, c, "Reset")
        self.assertEqual(s.aborted, (False, True))
        s = step(s, c, "Boot")
        # PENDING_VERIFY becomes ABORTED and the previous app boots.
        self.assertEqual(s.od[1], Entry(V, 2, ABORTED))
        self.assertEqual((s.phase, s.run), (m.RUN, 0))

    def test_rejected_app_rolls_back(self):
        c = cfg(R=True, A=False)
        s = self.new_app_running(c)
        s = step(s, c, "RejectAndReboot")
        self.assertEqual(s.phase, m.OFF)
        self.assertEqual(s.od[1], Entry(V, 2, INVALID))
        s = step(s, c, "Boot")
        self.assertEqual((s.phase, s.run), (m.RUN, 0))

    def test_reject_without_a_rollback_target_does_nothing(self):
        # ota.rst, "A Typical Anti-rollback Scheme Is": with no bootable app to roll back to,
        # the call returns ESP_ERR_OTA_ROLLBACK_FAILED and the state stays PENDING_VERIFY.
        c = cfg(R=True, A=False)
        s = self.new_app_running(c)
        s = s._replace(img=(m.EMPTY, s.img[1]))
        for label in ("RejectAndReboot", "RejectAndStay"):
            t = step(s, c, label)
            self.assertEqual(t.od, s.od)
            self.assertEqual((t.phase, t.run), (m.RUN, 1))

    def test_update_refused_while_pending(self):
        # esp_ota_begin refuses while the running app is PENDING_VERIFY.
        c = cfg(R=True, A=False)
        s = self.new_app_running(c)._replace(app=m.IDLE)
        self.assertEqual(step(s, c, "Update(v1)"), s)

    def test_begin_erases_the_inactive_entry_of_the_target_slot(self):
        c = cfg(R=True, A=False)
        s = step(self.new_app_running(c), c, "Confirm")
        ops, ok = m.update(s, 0, 2, c)
        self.assertTrue(ok)
        kinds = [(op.kind, op.arg[0]) for op in ops]
        self.assertEqual(kinds[:2], [("EraseSlot", 0), ("EraseOd", 0)])
        self.assertEqual(ops[-1].arg[1], Entry(V, 3, NEW))

    def test_without_rollback_state_is_undefined(self):
        c = cfg(R=False, A=False)
        s = self.first_boot(c)
        s = step(s, c, "Update(v2)")
        self.assertEqual(s.od[1], Entry(V, 2, UNDEF))
        s = step(s, c, "Boot")
        self.assertEqual((s.run, s.od[1]), (1, Entry(V, 2, UNDEF)))


class AntiRollbackTraces(unittest.TestCase):
    """ota.rst, section "Anti-rollback"."""

    def test_first_boot_burns_the_version(self):
        c = cfg(R=True, A=True)
        s = step(m.initial_state(c), c, "Boot")
        self.assertEqual(s.chip, 1)
        self.assertEqual(s.od[0], Entry(V, 1, VALID))

    def test_older_image_is_erased_and_refused(self):
        c = cfg(R=True, A=True)
        s = step(step(m.initial_state(c), c, "Boot"), c, "StateCheck")
        t = step(s, c, "Update(v0)")
        self.assertEqual((t.phase, t.run), (m.RUN, 0))
        self.assertIs(t.img[1], m.EMPTY)
        self.assertEqual(t.od, s.od)

    def test_confirm_burns_the_new_version(self):
        c = cfg(R=True, A=True)
        s = step(step(m.initial_state(c), c, "Boot"), c, "StateCheck")
        s = step(step(s, c, "Update(v2)"), c, "Boot")
        self.assertEqual(s.chip, 1)
        s = step(s, c, "Confirm")
        self.assertEqual(s.chip, 2)
        self.assertEqual(s.od[1], Entry(V, 2, VALID))


class TornWrites(unittest.TestCase):
    """The torn-write abstraction of docs/model.md section 6."""

    def test_torn_program_of_new_can_leave_valid(self):
        c = cfg(R=True, A=True, env="E1t")
        s = m.initial_state(c)
        op = m.Op("ProgOd", (1, Entry(V, 2, NEW)))
        outcomes = {t.od[1] for t in m.torn(s, op, c)}
        self.assertIn(Entry(V, 2, VALID), outcomes)
        self.assertIn(Entry(B, 0, NEW), outcomes)
        self.assertIn(Entry(E, 0, UNDEF), outcomes)

    def test_torn_program_of_pending_cannot_leave_valid(self):
        c = cfg(R=True, A=True, env="E1t")
        op = m.Op("ProgOd", (1, Entry(V, 2, PENDING)))
        states = {t.od[1].st for t in m.torn(m.initial_state(c), op, c) if t.od[1].kind == V}
        self.assertEqual(states, {PENDING, INVALID, UNDEF})


if __name__ == "__main__":
    unittest.main()
