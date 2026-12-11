# A short primer: transition systems, temporal logic and TLA+

This primer is for a reader who has taken a first course in logic (propositional logic, a little linear temporal logic, the idea of model checking) but has not met TLA+. It explains just enough to read `spec/OtaRollback.tla` and to understand what the checks establish. It is not a TLA+ tutorial. For that, read Leslie Lamport's *Specifying Systems*, which is free online.

## Transition systems

A transition system is a set of **states** and a **step relation** that says which states can follow which. A **behaviour** is a sequence of states, each following the one before by a step. The system here has one initial state (a freshly flashed device, powered off) and a step relation that covers booting, running, updating, confirming, rejecting, resetting and, in some environments, power loss, corruption and an adversary.

A state of this model is a record: the two application slots, the two OTA data entries, the chip's secure version, and whether the device is off, running an application, or stuck with no bootable application. The step relation is `Next` in the specification, read as "the primed state is one of the successors of the current state".

## Safety and the two kinds of property

A **safety property** says that nothing bad ever happens: every reachable state is good, or every step is allowed. "The running application's version is never below the chip's" (property S1) is a safety property about states. "The chip's version never decreases" (property S3a) is a safety property about steps, so it is written over a pair of states. Model checking a safety property is a search of all reachable states (and steps). If the property holds in every one it holds, and if not the search returns a **trace**, a shortest behaviour that reaches a bad state.

A **liveness property** says that something good eventually happens. "A pending application is eventually confirmed, rejected or replaced" (property L1) is liveness. Liveness needs a fairness assumption (that the device keeps booting) and is left to the stretch phase.

All the properties shipped here are safety properties, so every result is either "holds in all reachable states" or "here is a shortest trace to a state where it fails".

## TLA+ in one page

TLA+ describes a transition system with ordinary mathematics: sets, functions, records and logic. A few pieces of notation you will meet in the specification:

- `x'` (x primed) is the value of variable `x` in the next state. `chip' = chip` says the chip's version does not change across a step, and `chip' > chip` says it increases.
- `/\` is "and", `\/` is "or", `~` is "not", `=>` is "implies". `\A x \in S : P(x)` is "for all", `\E x \in S : P(x)` is "there exists".
- A record is written `[field1 |-> value1, field2 |-> value2]`, and `r.field1` reads a field. `[r EXCEPT !.field1 = v]` is the record `r` with `field1` changed to `v`.
- `Init` is a predicate on the first state. `Next` is a predicate on a pair of states (current and primed). The specification is `Init /\ [][Next]_vars`, which means: start in `Init`, and every step either satisfies `Next` or leaves the variables unchanged.
- An **invariant** is a state predicate that TLC checks in every reachable state. The safety properties S1, S2, S3b, S4, S5 and D are invariants. S3a is an action property, checked over steps.

TLC, the TLA+ model checker, takes the specification and a configuration file that fixes the constants (here: the switches R, A and S, the environment, and which ghost variables to track) and explores every reachable state. It reports the number of distinct states, the depth of the search, and for each property either success or a shortest counterexample trace.

## One trace, worked by hand

Take the simplest configuration: rollback and anti-rollback on, signature checks on (row R1A1S1), nominal environment (E0). The device is flashed with a version 1 application in slot 0.

1. **Power on.** The OTA data is erased, so the bootloader takes the first-boot path: it writes a valid entry for slot 0 and, because anti-rollback is on, burns the chip's version to 1. Slot 0 runs. State: slot 0 version 1 runs, entry 0 is `V(1) VALID`, chip is 1.
2. **The application downloads a version 2 image** into slot 1 and calls `esp_ota_set_boot_partition`. A new entry for slot 1 is written in state NEW. The device restarts.
3. **Power on.** The active entry is slot 1's, in state NEW, so the bootloader marks it PENDING and runs slot 1. State: slot 1 version 2 runs, entry 1 is `V(2) PENDING`, chip is still 1.
4. **The application confirms** with `esp_ota_mark_app_valid_cancel_rollback`. Entry 1 becomes VALID and the chip's version is burned to 2.

At no point did an application with a version below the chip's version run (S1), the chip's version never decreased (S3a), and it only rose to a version an application confirmed or the first-boot rule set (S3b). `scripts/trace.py` prints this exact trace under the name `normal-update` and replays it through the model to show it is a real path.

Now change step 4: the application is reset before it confirms. On the next boot the bootloader sees slot 1's entry still PENDING, marks it ABORTED, and rolls back to slot 0 (version 1). This abort is one way the rollback happens. A related one, where the application instead rejects itself on its first boot (marking its entry INVALID) and reboots to the old app, is what `scripts/trace.py` prints under the name `rollback`.
