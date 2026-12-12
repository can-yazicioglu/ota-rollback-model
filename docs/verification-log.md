# Verification log

One entry per run of `scripts/gate.sh`, and one per run of `scripts/full_sweep.sh`. Written by the scripts, never edited by hand. Paths are relative to the repository root.

## Gate 4, 2026-12-11 02:54 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 94 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |
| 2.checkers agree (E0,E1,E2) | PASS | PASS checkers agree on all configurations with a TLC result |
| 2.non-vacuity | PASS | PASS non-vacuity: all 7 properties fail where predicted |
| 2.spec planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 3.conformance (E0,E1,E2) | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.sanitizers clean | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.shim planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 4.traces replay | PASS |   properties violated in the final state: D |
| 4.configuration table | PASS | 48 configuration runs, 48 agree, 0 differ. |

Gate 4: PASS

## Full sweep, 2026-12-11 02:58 UTC

Run by scripts/full_sweep.sh outside the per-push gates.

- conformance, all five environments: PASS conformance: no differences between the explorer and the upstream C code
- configuration table: 48 configuration runs, 48 agree, 0 differ.
- explorer vs TLC: full on E0, E1, E1t, E2 (all rows). On E3 one TLC pass per configuration where it fits in the time available, the rest left to the explorer and the conformance check.

## Gate 4, 2026-12-11 03:19 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 95 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |
| 2.checkers agree (E0,E1,E2) | PASS | PASS checkers agree on all configurations with a TLC result |
| 2.non-vacuity | PASS | PASS non-vacuity: all 7 properties fail where predicted |
| 2.spec planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 3.conformance (E0,E1,E2) | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.sanitizers clean | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.shim planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 4.traces replay | PASS |   properties violated in the final state: D |
| 4.configuration table | PASS | 48 configuration runs, 48 agree, 0 differ. |

Gate 4: PASS

## Gate 5, 2026-12-12 17:41 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 104 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |
| 2.checkers agree (E0,E1,E2) | PASS | PASS checkers agree on all configurations with a TLC result |
| 2.non-vacuity | PASS | PASS non-vacuity: all 7 properties fail where predicted |
| 2.spec planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 3.conformance (E0,E1,E2) | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.sanitizers clean | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.shim planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 4.traces replay | PASS |   properties violated in the final state: D |
| 4.configuration table | PASS | 48 configuration runs, 48 agree, 0 differ. |
| 5.liveness L1 (E0,E1,E2) | PASS | PASS L1: both checkers agree on all configurations with a TLC result |
| 5.liveness non-vacuity | PASS | PASS L1 non-vacuity: 5 of 5 cases fail where predicted |
| 5.S1 invariant (z3) | PASS | PASS S1 inductive invariant proved with z3 5.5.0 for the anti-rollback rows |
| 5.S1 invariant non-vacuity | PASS | PASS S1 proof non-vacuity: 2 of 2 cases fail where predicted |
| 5.S1 invariant cross-check (E0,E1,E2) | PASS | PASS S1 proof cross-check: the encoding agrees with the reference model |
| 5.phase-5 planted faults | PASS | PASS planted faults: 5 of 5 caught as predicted |

Gate 5: PASS

## Gate 5, 2026-12-12 18:25 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 104 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |
| 2.checkers agree (E0,E1,E2) | PASS | PASS checkers agree on all configurations with a TLC result |
| 2.non-vacuity | PASS | PASS non-vacuity: all 7 properties fail where predicted |
| 2.spec planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 3.conformance (E0,E1,E2) | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.sanitizers clean | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.shim planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 4.traces replay | PASS |   properties violated in the final state: D |
| 4.configuration table | PASS | 48 configuration runs, 48 agree, 0 differ. |
| 5.liveness L1 (E0,E1,E2) | PASS | PASS L1: both checkers agree on all configurations with a TLC result |
| 5.liveness non-vacuity | PASS | PASS L1 non-vacuity: 5 of 5 cases fail where predicted |
| 5.S1 invariant (z3) | PASS | PASS S1 inductive invariant proved with z3 5.5.0 for the anti-rollback rows |
| 5.S1 invariant non-vacuity | PASS | PASS S1 proof non-vacuity: 2 of 2 cases fail where predicted |
| 5.S1 invariant cross-check (E0,E1,E2) | PASS | PASS S1 proof cross-check: the encoding agrees with the reference model |
| 5.extended boot conformance (E0) | PASS | PASS extended conformance: no differences between the explorer and the upstream C code on the three-slot and factory boot steps |
| 5.phase-5 planted faults | PASS | PASS planted faults: 5 of 5 caught as predicted |

Gate 5: PASS

## Gate 5, 2026-12-12 18:44 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 104 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |
| 2.checkers agree (E0,E1,E2) | PASS | PASS checkers agree on all configurations with a TLC result |
| 2.non-vacuity | PASS | PASS non-vacuity: all 7 properties fail where predicted |
| 2.spec planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 3.conformance (E0,E1,E2) | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.sanitizers clean | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.shim planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 4.traces replay | PASS |   properties violated in the final state: D |
| 4.configuration table | PASS | 48 configuration runs, 48 agree, 0 differ. |
| 5.liveness L1 (E0,E1,E2) | PASS | PASS L1: both checkers agree on all configurations with a TLC result |
| 5.liveness non-vacuity | PASS | PASS L1 non-vacuity: 5 of 5 cases fail where predicted |
| 5.S1 invariant (z3) | PASS | PASS S1 inductive invariant proved with z3 5.5.0 for the anti-rollback rows |
| 5.S1 invariant non-vacuity | PASS | PASS S1 proof non-vacuity: 2 of 2 cases fail where predicted |
| 5.S1 invariant cross-check (E0,E1,E2) | PASS | PASS S1 proof cross-check: the encoding agrees with the reference model |
| 5.extended boot conformance (E0) | PASS | PASS extended conformance: no differences between the explorer and the upstream C code on the three-slot and factory boot steps |
| 5.MCUboot trailer model | PASS | PASS MCUboot trailer model: explorer and TLC agree, the swap table matches the design document, and every property is non-vacuous |
| 5.phase-5 planted faults | PASS | PASS planted faults: 5 of 5 caught as predicted |

Gate 5: PASS

## Gate 5, 2026-12-12 18:51 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 104 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |
| 2.checkers agree (E0,E1,E2) | PASS | PASS checkers agree on all configurations with a TLC result |
| 2.non-vacuity | PASS | PASS non-vacuity: all 7 properties fail where predicted |
| 2.spec planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 3.conformance (E0,E1,E2) | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.sanitizers clean | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.shim planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 4.traces replay | PASS |   properties violated in the final state: D |
| 4.configuration table | PASS | 48 configuration runs, 48 agree, 0 differ. |
| 5.liveness L1 (E0,E1,E2) | PASS | PASS L1: both checkers agree on all configurations with a TLC result |
| 5.liveness non-vacuity | PASS | PASS L1 non-vacuity: 5 of 5 cases fail where predicted |
| 5.S1 invariant (z3) | PASS | PASS S1 inductive invariant proved with z3 5.5.0 for the anti-rollback rows |
| 5.S1 invariant non-vacuity | PASS | PASS S1 proof non-vacuity: 2 of 2 cases fail where predicted |
| 5.S1 invariant cross-check (E0,E1,E2) | PASS | PASS S1 proof cross-check: the encoding agrees with the reference model |
| 5.extended boot conformance (E0) | PASS | PASS extended conformance: no differences between the explorer and the upstream C code on the three-slot and factory boot steps |
| 5.MCUboot trailer model | PASS | PASS MCUboot trailer model: explorer and TLC agree, the swap table matches the design document, and every property is non-vacuous |
| 5.phase-5 planted faults | PASS | PASS planted faults: 5 of 5 caught as predicted |

Gate 5: PASS

## Gate 5, 2026-12-12 19:54 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 104 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |
| 2.checkers agree (E0,E1,E2) | PASS | PASS checkers agree on all configurations with a TLC result |
| 2.non-vacuity | PASS | PASS non-vacuity: all 7 properties fail where predicted |
| 2.spec planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 3.conformance (E0,E1,E2) | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.sanitizers clean | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.shim planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 4.traces replay | PASS |   properties violated in the final state: D |
| 4.configuration table | PASS | 48 configuration runs, 48 agree, 0 differ. |
| 5.liveness L1 (E0,E1,E2) | PASS | PASS L1: both checkers agree on all configurations with a TLC result |
| 5.liveness non-vacuity | PASS | PASS L1 non-vacuity: 5 of 5 cases fail where predicted |
| 5.S1 invariant (z3) | PASS | PASS S1 inductive invariant proved with z3 5.5.0 for the anti-rollback rows |
| 5.S1 invariant non-vacuity | PASS | PASS S1 proof non-vacuity: 2 of 2 cases fail where predicted |
| 5.S1 invariant cross-check (E0,E1,E2) | PASS | PASS S1 proof cross-check: the encoding agrees with the reference model |
| 5.extended boot conformance (E0) | PASS | PASS extended conformance: no differences between the explorer and the upstream C code on the three-slot and factory boot steps |
| 5.normal-form soundness (E0) | PASS | normal-form validation: PASS |
| 5.MCUboot trailer model | PASS | PASS MCUboot trailer model: explorer and TLC agree, the swap table matches the design document, and every property is non-vacuous |
| 5.phase-5 planted faults | PASS | PASS planted faults: 5 of 5 caught as predicted |

Gate 5: PASS

## Gate 5, 2026-12-12 20:01 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 104 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |
| 2.checkers agree (E0,E1,E2) | PASS | PASS checkers agree on all configurations with a TLC result |
| 2.non-vacuity | PASS | PASS non-vacuity: all 7 properties fail where predicted |
| 2.spec planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 3.conformance (E0,E1,E2) | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.sanitizers clean | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.shim planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 4.traces replay | PASS |   properties violated in the final state: D |
| 4.configuration table | PASS | 48 configuration runs, 48 agree, 0 differ. |
| 5.liveness L1 (E0,E1,E2) | PASS | PASS L1: both checkers agree on all configurations with a TLC result |
| 5.liveness non-vacuity | PASS | PASS L1 non-vacuity: 5 of 5 cases fail where predicted |
| 5.S1 invariant (z3) | PASS | PASS S1 inductive invariant proved with z3 5.5.0 for the anti-rollback rows |
| 5.S1 invariant non-vacuity | PASS | PASS S1 proof non-vacuity: 2 of 2 cases fail where predicted |
| 5.S1 invariant cross-check (E0,E1,E2) | PASS | PASS S1 proof cross-check: the encoding agrees with the reference model |
| 5.extended boot conformance (E0) | PASS | PASS extended conformance: no differences between the explorer and the upstream C code on the three-slot and factory boot steps |
| 5.normal-form soundness (E0) | PASS | normal-form validation: PASS |
| 5.MCUboot trailer model | PASS | PASS MCUboot trailer model: explorer and TLC agree, the swap table matches the design document, and every property is non-vacuous |
| 5.phase-5 planted faults | PASS | PASS planted faults: 5 of 5 caught as predicted |

Gate 5: PASS

## Gate 5, 2026-12-12 20:28 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 104 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |
| 2.checkers agree (E0,E1,E2) | PASS | PASS checkers agree on all configurations with a TLC result |
| 2.non-vacuity | PASS | PASS non-vacuity: all 7 properties fail where predicted |
| 2.spec planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 3.conformance (E0,E1,E2) | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.sanitizers clean | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.shim planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 4.traces replay | PASS |   properties violated in the final state: D |
| 4.configuration table | PASS | 48 configuration runs, 48 agree, 0 differ. |
| 5.liveness L1 (E0,E1,E2) | PASS | PASS L1: both checkers agree on all configurations with a TLC result |
| 5.liveness non-vacuity | PASS | PASS L1 non-vacuity: 5 of 5 cases fail where predicted |
| 5.S1 invariant (z3) | PASS | PASS S1 inductive invariant proved with z3 5.5.0 for the anti-rollback rows |
| 5.S1 invariant non-vacuity | PASS | PASS S1 proof non-vacuity: 2 of 2 cases fail where predicted |
| 5.S1 invariant cross-check (E0,E1,E2) | PASS | PASS S1 proof cross-check: the encoding agrees with the reference model |
| 5.extended boot conformance (E0) | PASS | PASS extended conformance: no differences between the explorer and the upstream C code on the three-slot and factory boot steps |
| 5.normal-form soundness (E0) | PASS | normal-form validation: PASS |
| 5.MCUboot trailer model | PASS | PASS MCUboot trailer model: explorer and TLC agree, the swap table matches the design document, and every property is non-vacuous |
| 5.phase-5 planted faults | PASS | PASS planted faults: 5 of 5 caught as predicted |

Gate 5: PASS
