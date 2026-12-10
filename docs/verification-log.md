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
