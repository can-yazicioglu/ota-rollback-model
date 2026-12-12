# Review log

Fresh-eyes reviews of the repository, each carried out against a clean checkout that held only the committed files plus the fetched upstream source. A round reads the model, the specification, the explorer, the conformance harness, the scripts and the documentation, checks the citations against the source at the pinned tag, and looks for modelling errors, vacuous or misstated properties, untested paths, inconsistencies, conduct and hygiene breaches, and overclaiming. Findings are fixed and recorded here, and the rounds repeat until one finds nothing material. At least two rounds are run.

## Round 1

Scope: modelling errors against the cited source, vacuous or misstated properties, untested or unreachable paths, inconsistencies between the three artefacts and within the docs, conduct and hygiene, overclaiming. The reviewer read every document and every artefact, checked a wide sample of the `docs/model.md` line citations against `third_party/esp-idf` at v6.1.1, and ran the Python checks.

Outcome: no material defect. No modelling error, no vacuous or misstated property, no overclaim. Seven minor or trivial findings, all addressed:

1. Dangling citation. `docs/claims.md` and the census section of `docs/sources.md` backed a statement about how common the options are in public projects that appeared nowhere in the repository. Fixed: added the prevalence figures (secure boot, signed images, anti-rollback), quoted with their 95 per cent intervals from the census showcase v1.0.1, to `docs/model.md` section 2, and pointed the claim at that sentence.
2. Unsubstantiated E3 conformance claim. `docs/claims.md` and the README said the conformance check covers every E3 case, but no E3 conformance run was wired into a gate or recorded. Fixed: `scripts/full_sweep.sh` (`make sweep`) now runs the conformance check over all five environments, including E3, and records the result in `docs/verification-log.md`. The claim and the README limitation were reworded to match what is run and recorded.
3. Coverage of the reproducible pipeline. `make check` and CI run only E0, E1 and E2, while the torn-write and adversary columns are headline results, and `scripts/sweep_summary.py` passed even with results missing. Fixed: added `make sweep` as the full pipeline over all five environments, and `scripts/sweep_summary.py --require-full`, which fails unless every row and environment cell is present. `make check` stays the fast per-push pipeline, as the README now states.
4. Dead fault hook in the explorer. A `tie_to_1` mutant in `refmodel/ota_model.py` was exercised by no planted-fault test. Fixed: removed it. The tie-break behaviour it would have broken is still checked against the C code by the conformance comparison, which reaches ties under the adversary.
5. Dead fault branch in the specification. The `adversary_lowers_efuse` hook in `spec/OtaRollback.tla` was not driven by any TLC check. Fixed: kept it, because the specification is a faithful twin of the explorer that carries the same fault, and added a comment explaining that the fault is exercised against the explorer (planted fault P10) and not through TLC, which would need the separately run E3 pass.
6. Personal reference. A Makefile comment named an individual. Fixed: reworded to name no one. The author attribution in `CITATION.cff` and `NOTICE`, and the citation of the author's own census work in `docs/sources.md`, are ordinary and were kept.
7. One word, two meanings. "Configuration" meant both the 30 row-and-environment cells and the 48 result files. Fixed: `scripts/sweep_summary.py` now says "configuration runs" for the 48.

## Round 2

Scope: a close, sentence-by-sentence fact-check of `README.md`, `docs/primer.md` and `docs/model.md` against the ESP-IDF source at v6.1.1 and `ota.rst`, plus a repeat pass for conduct, hygiene and overclaiming. Every line-number citation that was opened by hand was correct, the "normal-update" trace and the primer's hand trace reproduce exactly, the configuration table is internally consistent, and the hygiene and scope language holds.

Outcome: two material prose or diagram inaccuracies and four minor items, all fixed:

1. (material) The README state diagram showed `NEW -> VALID` for a first boot with rollback off, and omitted UNDEF. With rollback off an update writes the entry UNDEF, not NEW (`set_new_state_otadata`, `ota.c` line 133), and nothing turns it VALID at boot, since the NEW to PENDING and VALID burn steps are all under the rollback or anti-rollback guards. Fixed: redrew the diagram so a serial first boot goes straight to VALID, an update writes NEW when rollback is on and UNDEF when it is off, and only the rollback-on path carries the confirm, reject and abort transitions. UNDEF is now shown.
2. (material) `docs/primer.md` described the reset-before-confirm case (entry becomes ABORTED) and then said `scripts/trace.py` prints it as `rollback`, but the `rollback` scenario is the reject-and-reboot case (entry becomes INVALID). Fixed: the primer now says the abort is one way the rollback happens, and that the `rollback` scenario is the related reject-and-reboot case.
3. (minor) The verification log carried an absolute local path in an auto-generated failure line. Fixed: `scripts/gate.sh` now strips the repository path from the output it records, and the log was regenerated from fresh passing runs, so it holds no local path.
4. (minor) `docs/sources.md` attributed the signed-images figure to items "B2 and B2a", while B2a is a different sub-item. Fixed: the figure is attributed to item B2, matching `docs/model.md` and `docs/claims.md`.
5. (minor) `docs/model.md` said secure boot "sets both" signature options. Fixed: reworded to say they default on and depend on it, so turning on secure boot turns on both.
6. (minor) The README gloss of S3b named only the confirmed-version case. Fixed: it now also names the initial value and the documented first boot.

No conduct, hygiene, overclaim or scope issue was found in either round.

## Round 3

Scope: a confirmation round. It rechecked the two material round 2 fixes (the state diagram and the primer's trace reference) against the source, spot-checked a fresh sample of citations, cross-checked that each fix `docs/review.md` claims is present in the files, confirmed the three artefacts stay consistent and that the no-reboot reject is genuinely absent from the modelled behaviour, and repeated the conduct, hygiene and overclaim scan.

Outcome: nothing material. The round confirmed the diagram is now faithful (rollback off writes UNDEF and nothing makes it VALID at boot), the primer matches `scripts/trace.py`, the citations and the secure-boot and census wording are accurate and hedged, and the hygiene and scope language holds. Three observations were raised that need no change. Two `docs/model.md` citations bracket an internal function together with its thin public wrapper and are correct under the public name. The census figures come from a separate repository and so cannot be reproduced from this repository alone, but they are attributed and carry their intervals. And with rollback off a confirm call could in principle move an UNDEF entry to VALID in the real code, which the model scopes out by following only the documented application pattern, as stated in `docs/model.md` section 5.2 and `docs/assumptions.md`.

Three rounds were run on the minimum set. Round 2 found material items, which were fixed, and round 3 found nothing material, so the minimum-set reviews stopped here.

## Phase 5, round 1

Scope: the phase 5 additions on the `phase5` branch (the liveness property L1, the inductive invariant for S1, the three-slot and factory configurations, and the MCUboot trailer model), read against the source, the other artefacts and the docs, with the same checklist of modelling errors, vacuous or misstated properties, untested paths, inconsistencies, conduct and hygiene, and overclaiming.

Outcome: one material defect and four minor items, all fixed.

1. (material) The sequence-number normal form (`small` and `normalise_od` in `refmodel/ota_model.py`) kept only the parity of each value. Parity is the slot `(seq - 1) % 2` with two slots, but with three slots the slot is `(seq - 1) % 3`, so the fold merged states that boot different slots. The three-slot verdicts were therefore untrustworthy, and a nominal three-slot row showed a spurious S4 violation that the two-slot rows did not. Fixed: the fold is now slot based. It shifts the `V` entries down by a multiple of the slot count, keeping each entry's slot, the order and ties for any slot count. With two slots it reduces exactly to the old parity fold, so the two-slot state spaces are byte-identical, and with the fix the three-slot verdicts match the two-slot verdicts in every row and environment.
2. (minor, addresses the material item's root cause) The conformance check exercises the boot function but not the fold, so a drifted or unsound fold could pass unnoticed. Fixed: added `scripts/check_normalform.py`, which for two and three slots and the factory layout, over E0, E1 and E2, compares the folded exploration against an exploration of the raw sequence numbers up to a bound with the fold switched off, checks the bound is adequate, and checks the folded verdicts equal the two-slot baseline. It fails on the old parity fold. It runs in the per-push gate on E0 and in `make sweep` over E0, E1 and E2.
3. (minor) `mcuboot/model.py` `PROPERTIES` listed M1, M2, M3 and M5 but not M4, although M4 is defined and checked. Fixed: `PROPERTIES` now lists M1 to M5, and the `mcuboot/explore.py` docstring describes M4.
4. (minor) The TLA+ `SwapType` (`mcuboot/MCUbootTrailer.tla`) chose an arbitrary matching table row. The table rows overlap through wildcards, and the real code, the Python model and the hand-transcribed table check all take the first match. Fixed: `SwapType` now takes the least matching index. TLC still agrees with the explorer.
5. (minor) The docs claimed the three-slot verdicts match the two-slot ones without a check that would catch a later drift. Fixed by item 2, and `docs/claims.md`, `docs/model.md` sections 3 and 7.3 and `docs/expected.md` were updated to describe the slot-based fold and the validation.

## Phase 5, round 2

Scope: a confirmation round on the fix. It re-derived the complete set of observations the code makes of a sequence number and checked the slot-based fold preserves exactly that, confirmed the fold reduces to the old one for two slots, confirmed `scripts/check_normalform.py` genuinely switches the fold off and fails on the old parity fold, reran the authorised checks, and rechecked the minor fixes and the docs.

Outcome: nothing material. The fold is sound (the observation set is the per-entry slot, the order and ties, and the fold keeps all three), the validator is non-vacuous (the raw state space is larger than the folded one and the check fails on the parity fold), the minor fixes are correct and TLC still agrees with the explorer, and the three-slot E3 adversary is a documented scope limit, not a silent claim. Two minor observations were raised and fixed: `docs/model.md` section 3 understated the fold (it now describes the slot-based shift and the 3-or-4 representatives), and `scripts/check_normalform.py` printed a pass when a filter left no configuration to check (it now reports and fails instead).

Two phase 5 rounds were run. Round 1 found a material item, which was fixed, and round 2 found nothing material, so the phase 5 reviews stop here.
