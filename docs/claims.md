# Claims

One row per factual statement or number in the README and the docs, with what backs it. A row marked **automatic** carries a key that `scripts/check_claims.py` recomputes from the model and the scripts, so `make check` fails if the stated value and the computed value ever drift apart. The other rows are backed by a source or a document and are checked by reading.

## Numbers

| Claim | Value | Backed by |
|---|---|---|
| Configuration switches (rows) | 6 | automatic `rows=6` |
| Environments | 5 | automatic `environments=5` |
| Properties | 7 | automatic `properties=7` |
| Secure versions in the model | 3 (0, 1, 2) | automatic `versions=3` |
| Row and environment combinations | 30 | automatic `configurations=30` |
| Planted faults, total | 25 | automatic `planted-faults=25` |
| Planted faults in the explorer | 10 | automatic `planted-explorer=10` |
| Planted faults in the specification | 4 | automatic `planted-spec=4` |
| Planted faults in the shim | 4 | automatic `planted-shim=4` |
| Planted faults in the liveness check | 2 | automatic `planted-liveness=2` |
| Planted faults in the S1 proof | 3 | automatic `planted-proof=3` |
| Planted faults in the extended conformance | 2 | automatic `planted-ext=2` |

## Facts tied to the source

| Claim | Backed by |
|---|---|
| The model is tied to ESP-IDF at tag v6.1.1, commit 051e4c4e | `third_party/PINS.tsv`, verified by `scripts/fetch_upstream.sh` against `third_party/upstream-files.sha256` |
| Every modelled step cites the source lines it abstracts | `docs/model.md`, checked by `scripts/check_citations.py` against `scripts/citations.tsv` |
| The CRC covers the sequence number only | `parts.h` line 82 and `loader.c` lines 73 to 76 (`docs/model.md`, section 3) |
| The secure version is a count of burned bits | `efuse.c` lines 44 to 51 (`docs/model.md`, section 4) |
| How common secure boot, signed images and anti-rollback are in public projects (`docs/model.md` section 2) | quoted with 95 per cent intervals from the census showcase v1.0.1, `results/items_tier1.md`, items B1, B2 and B4 |

## Facts established by the checks

| Claim | Backed by |
|---|---|
| The explorer and TLC agree on E0, E1, E1t and E2 for all six rows | `scripts/run_checks.py`, recorded in `docs/verification-log.md` and `scripts/sweep_summary.py` |
| The upstream C code matches the model on every reachable boot input and application state, in all five environments | `scripts/conformance.py`, the per-push gate over E0, E1 and E2 with three value encodings, and `make sweep` over all five environments with one encoding, recorded in `docs/verification-log.md` |
| Each property fails in at least one small model | `scripts/nonvacuity.py` |
| The three-slot rows give the same property verdicts as the two-slot rows, and the sequence-number fold is sound at two and three slots | `scripts/check_normalform.py`, which for each extended configuration compares the folded exploration against an unfolded, bounded exploration and against the two-slot baseline, in the per-push gate on E0 and in `make sweep` over E0, E1 and E2 |
| Every predicted verdict held, the three open predictions resolved to hold | `docs/expected.md`, section 4 |
| The three example traces are real paths of the model | `scripts/trace.py`, which replays each one |
| The explorer and TLC agree on E3 for the two no-rollback rows, and a longer run extends the E3 TLC pass to the rollback rows | `scripts/run_checks.py` with `--no-prop-reruns`, run by `make sweep`, recorded in `docs/verification-log.md`, with the conformance check covering every E3 case regardless |
| The liveness property L1 holds under fair booting for every row and environment, and both checkers agree on it | `refmodel/liveness.py` (a fair-cycle search) and the property L1Fair of `spec/OtaRollback.tla`, compared by `scripts/run_liveness.py`, with its non-vacuity cases |
| An inductive invariant proves S1 for the anti-rollback rows without a bound on the version numbers | `proofs/s1_invariant.py`, proved with z3, its boot encoding cross-checked against the reference model on every flash content with versions 0 to 3 and sequence numbers 1 to 5 |
| The three-slot and factory boot steps agree with the upstream C code | `scripts/conformance_ext.py` compares the explorer with the upstream boot selection and loader, compiled unchanged with three OTA slots or a factory partition, on every reachable boot input over E0, E1 and E2 (and the factory rows over E3 in the sweep) |
| The MCUboot image-trailer swap state machine is modelled and checked by two methods | `mcuboot/`, a second design-level model: the explorer and TLC agree on every reachable state and verdict, the swap-type table matches the MCUboot design document for all 64 trailer combinations, and four planted faults show the properties are not vacuous (`mcuboot/run.py`). It abstracts the sector copy, so it has no conformance with the MCUboot C code (`mcuboot/README.md`) |
