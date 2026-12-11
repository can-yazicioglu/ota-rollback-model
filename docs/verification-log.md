# Verification log

One entry per run of `scripts/gate.sh`. Written by the script, never edited by hand.

## Gate 0, 2026-12-10 23:05 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (15 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 85 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | FAIL |   https://www.shellcheck.net/wiki/SC2086 -- Double quote to prevent globbing ... |
| 0.ruff | FAIL |    / |

Gate 0: FAIL

## Gate 0, 2026-12-10 23:06 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (15 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 85 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |

Gate 0: PASS

## Gate 1, 2026-12-10 23:41 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 85 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |

Gate 1: PASS

## Gate 3, 2026-12-11 00:34 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 88 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |
| 2.checkers agree (E0,E1,E2) | PASS | PASS checkers agree on all configurations |
| 2.non-vacuity | PASS | PASS non-vacuity: all 7 properties fail where predicted |
| 2.spec planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 3.conformance (E0,E1,E2) | FAIL | subprocess.CalledProcessError: Command '['sh', '/home/claude/ota-rollback-model/conformance/build.sh', '0', '0', '0', '/tmp/tmpe0xieeyj/harness_R0A0S0']' returned non-zero exit status 1. |
| 3.sanitizers clean | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.shim planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |

Gate 3: FAIL

## Gate 3, 2026-12-11 00:38 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 88 references, 110 anchors |
| 0.expected written | PASS | PASS expected: 7 properties predicted |
| 0.prose style | PASS | PASS prose style: no em dash, en dash or semicolon in prose |
| 0.British spelling | PASS | PASS British spelling |
| 0.codespell | PASS |  |
| 0.shellcheck | PASS | shellcheck clean |
| 0.ruff | PASS | ruff clean |
| 1.hand-worked traces | PASS | OK |
| 1.explorer planted faults | PASS | PASS planted faults: 10 of 10 caught as predicted |
| 2.checkers agree (E0,E1,E2) | PASS | PASS checkers agree on all configurations |
| 2.non-vacuity | PASS | PASS non-vacuity: all 7 properties fail where predicted |
| 2.spec planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |
| 3.conformance (E0,E1,E2) | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.sanitizers clean | PASS | PASS conformance: no differences between the explorer and the upstream C code |
| 3.shim planted faults | PASS | PASS planted faults: 4 of 4 caught as predicted |

Gate 3: PASS

## Gate 4, 2026-12-11 01:59 UTC

| Check | Result | Last line of output |
|---|---|---|
| 0.upstream pinned | PASS | PASS upstream file hashes (18 files) |
| 0.tla2tools pinned | PASS | PASS tla2tools.jar 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 |
| 0.TLC runs | PASS | TLC 1.7.4 runs |
| 0.sources marked | PASS | PASS sources: 29 sources marked |
| 0.model citations | PASS | PASS citations: 89 references, 110 anchors |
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
| 4.configuration table | PASS | 48 configurations, 48 agree, 0 differ. |

Gate 4: PASS

## Gate 4, 2026-12-11 02:08 UTC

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
| 4.configuration table | PASS | 48 configurations, 48 agree, 0 differ. |

Gate 4: PASS

## Gate 4, 2026-12-11 02:16 UTC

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
| 4.configuration table | PASS | 48 configurations, 48 agree, 0 differ. |

Gate 4: PASS

## Full sweep, 2026-12-11 02:32 UTC

Run by scripts/full_sweep.sh outside the per-push gates.

- conformance, all five environments: PASS conformance: no differences between the explorer and the upstream C code
- configuration table: 48 configuration runs, 48 agree, 0 differ.
- explorer vs TLC: full on E0, E1, E1t, E2 (all rows). On E3 one TLC pass per configuration where it fits in the time available, the rest left to the explorer and the conformance check.
