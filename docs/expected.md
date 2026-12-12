# Expected results

Written on 10 Dec 2026, before the first model-checking run, from the documentation (`ota.rst`) and the source at v6.1.1 as described in `docs/model.md`. Every later difference between these predictions and the checkers' results is explained in section 4.

Notation: **H** holds, **v** holds only because nothing can violate it in that row (vacuous), **F** fails, **?** holds by our reading but we are not sure. Rows are written R?A?S? (section 2 of `docs/model.md`). Columns are the environments of section 6 of `docs/model.md`.

## 1. Predictions

### S1. A running application's secure version is at least the chip's

| Row | E0 | E1 | E1t | E2 | E3 |
|---|---|---|---|---|---|
| R0A0S0, R0A0S1, R1A0S0, R1A0S1 | v | v | v | v | v |
| R1A1S0, R1A1S1 | H | H | H | H | H |

Without anti-rollback nothing writes the eFuse field, so `chip` stays 0 and no version is below it. With anti-rollback the bootloader checks the version when it selects (`util.c` lines 348 to 372) and when it loads (`util.c` lines 318 to 334 and `image.c` lines 293 to 304), always against the current `chip`, and the application burns only its own version (`ota.c` lines 1062 to 1073). The adversary cannot change the eFuses.

### S2. A running application is signed

| Row | E0 | E1 | E1t | E2 | E3 |
|---|---|---|---|---|---|
| S0 rows | v | v | v | v | F |
| S1 rows | H | H | H | H | H |

In E0 to E2 every image comes from the vendor and is signed. In E3 the adversary can write an unsigned image, which only signature verification at boot refuses.

### S3a. The chip's version never decreases

All rows and environments: **H**. The field is a count of burned bits (`efuse.c` lines 44 to 51) and `esp_efuse_update_secure_version` only adds bits (`efuse.c` lines 68 to 95). A torn eFuse update in E1t stops between the old and the new value.

### S3b. The chip's version rises only to confirmed versions (or at the documented first boot)

| Row | E0 | E1 | E1t | E2 | E3 |
|---|---|---|---|---|---|
| A0 rows | v | v | v | v | v |
| R1A1S0, R1A1S1 | H | H | F | H | F |

E0 and E1: a VALID entry is written only by a confirmation or by the first-boot rule, and the download into a slot always erases the inactive entry first (`ota.c` lines 1316 to 1372), so a VALID entry never points to an unconfirmed image. E1t: a torn program of a NEW entry can leave VALID in the state field while the sequence number and the CRC are complete, and the bootloader then burns that image's version (`util.c` lines 450 to 454). E3: the adversary can write VALID entries, or erase the OTA data so that the first-boot rule runs again.

### S4. An application aborted as new does not run again until it is named again

| Row | E0 | E1 | E1t | E2 | E3 |
|---|---|---|---|---|---|
| R0 rows | v | v | v | v | v |
| R1 rows | H | H | F | F | F |

R0: no entry is ever NEW. E0 and E1: the next boot turns PENDING into ABORTED before the selection (`util.c` lines 392 to 401), and a power loss between the erase and the program leaves an erased entry, which is not selectable either. E1t: a torn write can leave UNDEF in the state field (from PENDING the possible classes are PENDING, INVALID and UNDEF), and UNDEF is selectable. E2: the loading loop tries every slot regardless of the entries (`util.c` lines 575 to 626), so if the older image is damaged the aborted one is loaded. E3: the adversary rewrites the entry.

### S5. Every boot finds a loadable application

| Row | E0 | E1 | E1t | E2 | E3 |
|---|---|---|---|---|---|
| A0 rows | H | H | ? | H | F |
| R1A1S0, R1A1S1 | H | H | ? | F | F |

The running slot is never erased while it runs (`ota.c` lines 173 to 176), so in E0 and E1 the last running image stays loadable. E1t: we found no path to `noapp` by hand, hence the question mark. E2 with A0: the loading loop falls back to the other image, which E2 requires to be loadable. E2 with A1: the other image may be older than `chip` and is then refused. E3: the adversary can erase both slots.

### D. No downgrade below the highest accepted version

| Row | E0 | E1 | E1t | E2 | E3 |
|---|---|---|---|---|---|
| R0 rows, R1A0 rows | F | F | F | F | F |
| R1A1S0, R1A1S1 | H | H | ? | H | H |

Without anti-rollback an OTA update to an older signed image is accepted in E0 already. With anti-rollback `esp_ota_set_boot_partition` refuses (and erases) an image older than `chip` (`ota.c` lines 826 to 840), and `chip` reaches every confirmed version: in E0 and E1 because the bootloader burns the version of a VALID active entry at the next boot if the application's own burn did not happen (`util.c` lines 450 to 454). E3 alone has no power loss, so the window between the VALID write and the burn never stays open. E1t: not sure.

## 1b. Phase 5 predictions (liveness and the inductive invariant)

Written on 12 Dec 2026, before the phase 5 runs, from the same documentation and source.

### L1. A pending entry eventually leaves the pending state (under fair booting)

| Row | E0 | E1 | E1t | E2 | E3 |
|---|---|---|---|---|---|
| R0A0S0, R0A0S1 | v | v | v | v | v |
| R1A0S0, R1A0S1, R1A1S0, R1A1S1 | H | H | H | H | H |

Fair booting is weak fairness on two actions: a device that is up is eventually reset, and a device that is off eventually completes a boot without losing power. Without rollback no entry is ever PENDING, so L1 holds vacuously on the R0 rows. With rollback an entry becomes PENDING only when a NEW entry is selected at boot (`util.c` lines 376 to 401), and it leaves that state by one of four steps: the application confirms it (VALID) or rejects it (INVALID) while it runs, the next boot turns it into ABORTED before the selection (`util.c` lines 392 to 401), or a later write of the OTA data replaces it. Under fair booting a device that keeps a PENDING entry is reset and boots again, and that boot aborts the entry, so no run keeps an entry PENDING for ever. This needs both fairness conditions, which section 2 shows by the models where each is left out.

### An inductive invariant for S1

For the two anti-rollback rows S1 should follow from an invariant that does not bound the version numbers: whenever an application runs, its slot holds an image whose version is at least `chip`. This should be inductive because every step into the running phase is either a complete boot, whose loader admits only an image at or above the chip value it leaves (`util.c` lines 318 to 334 and 450 to 454, `image.c` lines 293 to 304), or a step of the running application that keeps the running slot and raises `chip` at most to the running version. z3 should prove it for every version number and every eFuse value.

### Extended configurations (three slots, and a factory partition)

The three-slot rows should give the same property verdicts as the two-slot rows, because the extra slot changes the slot arithmetic and the loading loop but not which images are admitted. This relies on the sequence-number fold of section 3 being slot based rather than parity based, so that with three slots it keeps each entry's slot `(seq - 1) % 3`. The folded exploration should therefore agree with an unfolded, bounded exploration on every verdict, for two and three slots. The factory rows (without anti-rollback) should hold S5 in every environment, including E3, because the intact factory image is always bootable, while D should still fail, since the factory image is an older version. The upstream C boot selection and loader, compiled with three slots or a factory partition, should agree with the explorer on every reachable boot input.

## 2. Non-vacuity

Each property must fail in at least one small model.

| Property | Model in which it should fail |
|---|---|
| S1 | R1A0S1 with the chip's initial version set to 1 and an OTA image of version 0 (shows that the anti-rollback switch is what makes S1 hold) |
| S2 | R1A1S0 in E3 |
| S3a | a mutant whose eFuse update may lower the value (planted fault) |
| S3b | R1A1S1 in E3 |
| S4 | R1A0S1 in E2 |
| S5 | R1A1S1 in E2 |
| D | R0A0S1 in E0 |
| L1 | R1A0S1 with the bootloader keeping PENDING entries (planted fault), and R1A0S1 with fairness dropped (a running pending app that is never reset) |

## 3. Bounds

Versions {0, 1, 2}, one corruption in E2, adversary sequence numbers 1 to 4. See section 8 of `docs/model.md`.

## 4. Differences found later

The verdicts the checkers produced match the predictions above, with one group of exceptions: the three cells marked **?**, where the prediction was unsure. All three turned out to **hold**.

- **S5 in E1t, for the A0 rows and for R1A1.** No torn write leads to `noapp`. A torn write can only turn an entry's state field into a bit-superset class or damage its sequence number or CRC (section 6 of `docs/model.md`), and the loading loop (`util.c` lines 575 to 626) then still tries every slot in turn. In every reachable E1t state at least one slot holds an image that loads and, under A1, still passes the version check, because the running slot is never erased while it runs and its entry's version is already burned. So the loop always finds a bootable app.
- **D in E1t, for R1A1.** No torn write produces a downgrade. A downgrade would need an application whose version is below the highest confirmed version to run. Under A1 the chip's version is at least every confirmed version, and both the selection check and the post-load check refuse an image below the chip's version, so a torn write cannot admit an older image.

No predicted verdict changed. The trace lengths and state counts were not predicted in advance and are recorded by the checkers (`scripts/sweep_summary.py`).

The phase 5 predictions (section 1b) all held: L1 holds under fair booting in every row and environment, vacuously on the R0 rows, and both checkers agree. The inductive invariant was proved by z3 for the two anti-rollback rows. The three-slot rows gave the same verdicts as the two-slot rows, and the factory rows held S5 in every environment including E3 while D still failed, as predicted. The folded exploration agreed on every verdict with the unfolded, bounded exploration for two and three slots (`scripts/check_normalform.py`), confirming the slot-based fold is sound at three slots and not only two. The upstream C code agreed with the explorer on every reachable boot input of the extended configurations. No phase 5 prediction changed.
