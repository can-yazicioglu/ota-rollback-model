# The model

This file defines the state, the steps, the environments and the properties of the model, and ties every step to the lines of ESP-IDF that it abstracts. All line numbers refer to `espressif/esp-idf` at tag `v6.1.1`, commit `051e4c4eb20346e043cdd47bc388fde75ff8af63` (Apache-2.0). `scripts/fetch_upstream.sh` fetches exactly these files and checks their SHA-256.

Short names used below:

| Short name | File at v6.1.1 |
|---|---|
| `util.c` | `components/bootloader_support/src/bootloader_utility.c` |
| `loader.c` | `components/bootloader_support/src/bootloader_common_loader.c` |
| `parts.h` | `components/bootloader_support/include/esp_flash_partitions.h` |
| `ota.c` | `components/app_update/esp_ota_ops.c` |
| `efuse.c` | `components/efuse/src/esp_efuse_fields.c` |
| `image.c` | `components/bootloader_support/src/esp_image_format.c` |
| `start.c` | `components/bootloader/subproject/main/bootloader_start.c` |
| `ota.rst` | `docs/en/api-reference/system/ota.rst` (the documentation source of the OTA page) |

## 1. Scope

The model covers the second stage bootloader's choice of an application, its writes to the OTA data partition and to the secure version eFuse field, and the OTA API calls an application makes to download, select, confirm and reject images. It covers two OTA application slots (`ota_0`, `ota_1`), one OTA data partition of two sectors, and no factory or test partition. It does not cover the ROM loader, image parsing and hashing, signature checking, flash encryption, the TEE, the recovery bootloader, deep sleep fast boot (`CONFIG_BOOTLOADER_SKIP_VALIDATE_IN_DEEP_SLEEP`), the factory reset and test GPIOs (`CONFIG_BOOTLOADER_FACTORY_RESET`, `CONFIG_BOOTLOADER_APP_TEST`) or more than one OTA operation at a time. The application rejects itself with `esp_ota_mark_app_invalid_rollback_and_reboot`. The variant `esp_ota_mark_app_invalid_rollback`, after which the application keeps running, is not part of this version of the model. `docs/assumptions.md` lists what the model takes for granted.

## 2. Configuration switches

| Switch | Values | Kconfig options it stands for |
|---|---|---|
| R | 0 or 1 | `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE` (`components/bootloader/Kconfig.app_rollback`) |
| A | 0 or 1 | `CONFIG_BOOTLOADER_APP_ANTI_ROLLBACK`, which depends on R (`components/bootloader/Kconfig.app_rollback`). A = 1 also means the eFuse field holds more bits than the highest version in the model (`CONFIG_BOOTLOADER_APP_SEC_VER_SIZE_EFUSE_FIELD`, default 16 on most chips). |
| S | 0 or 1 | `CONFIG_SECURE_BOOT`. Both `CONFIG_SECURE_SIGNED_ON_BOOT` and `CONFIG_SECURE_SIGNED_ON_UPDATE` default on and depend on it (`components/bootloader/Kconfig.projbuild` lines 449 to 457 and 643), so turning on secure boot turns on both signature checks. The variants `CONFIG_SECURE_SIGNED_APPS_NO_SECURE_BOOT` and `CONFIG_SECURE_SIGNED_ON_BOOT_NO_SECURE_BOOT` are not modelled. |

The meaningful rows are R0A0, R1A0 and R1A1, each with S0 and S1: six rows. A factory partition is a parameter of the model that is off in all rows of the minimum set (the anti-rollback documentation says factory and test partitions are not supported with it, `ota.rst` line 211).

How common these options are in public ESP-IDF projects, from the census showcase at tag v1.0.1 (`results/items_tier1.md`), which measures the share of applicable projects in the safe state with a 95 per cent interval. Hardware secure boot (the S switch, item B1) is enabled by 0.1 per cent [0.1, 0.1] of 83,895 applicable projects. Signed application images without hardware secure boot (item B2) by 0.2 per cent [0.2, 0.3] of 83,030. Anti-rollback of the application (the A switch, item B4) by 1.1 per cent [0.5, 1.8] of 2,239 applicable projects. The census has no separate item for application rollback alone (the R switch), which anti-rollback depends on.

## 3. State

| Variable | Values | Meaning |
|---|---|---|
| `img[k]`, k in {0, 1} | `empty`, or `img(v, s, ok)` with secure version v in {0, 1, 2}, signature flag s and loadability flag ok | Content of slot `ota_k`. `empty` has no readable app description. `img(v, s, false)` has a readable app description but cannot be loaded (a partly written or damaged image). |
| `od[i]`, i in {0, 1} | `E(st)`, `B(st)` or `V(seq, st)` | OTA data entry in sector i. `E`: `ota_seq` is `0xFFFFFFFF`. `B`: `ota_seq` is not `0xFFFFFFFF` and the CRC does not match. `V`: the CRC matches. st is one of NEW, PENDING, VALID, INVALID, ABORTED, UNDEF. |
| `chip` | {0, 1, 2} | The chip's secure version, the number of burned bits of the eFuse field (`efuse.c` lines 44 to 51). |
| `phase` | `off`, `run`, `noapp` | Device before a boot, application running, or bootloader found no bootable application. |
| `run`, `app` | slot, `start` or `idle` | The running slot, and whether the application has done its start-up state check. |

The state value UNDEF stands for every 32-bit value that is not one of 0 to 4 (`ESP_OTA_IMG_UNDEFINED` is `0xFFFFFFFF`, `parts.h` lines 67 to 74). This is exact: in every modelled function the state is only compared with the constants 0, 1, 2, 3 and 4 (`loader.c` line 80, `util.c` lines 395, 443 and 451, `ota.c` lines 181, 1189 and 1241 and the documented application check at `ota.rst` line 56), so all other values behave alike. The conformance harness runs the upstream code with three different values of this class (`0xFFFFFFFF`, 5 and `0x80000000`) to check it.

Ghost variables, used only by the properties (a run may track only the ghost variables of some properties, which then leaves the others undecided): `startedNew` (the running application was selected in state NEW in this boot), `aborted[k]` (the application in slot k was started as new and reset before it confirmed or rejected itself), `allowed` (versions that the chip may hold, see S3b), `acc` (highest accepted version, see D), `dg` (a downgrade has happened), `corr` (number of image corruptions so far, E2) and `wr` (the OTA data partition has been written at least once).

### Sequence numbers

Only three things about `ota_seq` matter to the code: whether it is `0xFFFFFFFF` (`loader.c` line 80), its slot `(seq - 1) % 2` (`util.c` lines 360 to 361 and 439 to 440, `ota.c` lines 794, 1112, 1301 and 1335) and the order of the two values (`loader.c` lines 157 to 163, with a tie going to entry 0). New values come from `compute_ota_seq_for_target_slot` (`ota.c` lines 696 to 742), which with two slots gives the active value plus one, or from `set_actual_ota_seq`, which writes `index + 1` (`util.c` line 492). The model therefore stores small concrete values and, after every step, shifts the `V` entries down by a multiple of the slot count to small representatives, keeping each entry's slot `(seq - 1) % slots`, the order of the two values and ties, so it changes no decision of the modelled code. With two slots the slot is the parity, so the shift is by an even number, the smaller value lands on 1 or 2 and a larger one on 3 or 4. With three slots (section 7.3) the shift is by a multiple of three and keeps each entry's slot `(seq - 1) % 3`, not its parity. The harness checks this on every reachable state by running the upstream code on values shifted by 2 and by `0x10000` as well. The model leaves out the wrap of `ota_seq` near 2^32.

An `E` entry has no slot in the model. The upstream function `esp_ota_get_state_partition` (`ota.c` lines 1282 to 1314) does not test for an erased sequence number, so it would report an `E` entry as belonging to slot 0 if its CRC field held the CRC of `0xFFFFFFFF`. The model assumes that this never happens (`docs/assumptions.md`). An erased CRC field (`0xFFFFFFFF`) is not that value.

## 4. Flash and eFuse operations

Every step returns the list of operations it performs. The same list is recorded by the shim when the upstream C code runs, so the conformance check compares lists, not only end states.

| Operation | Effect | Upstream call |
|---|---|---|
| `EraseOd(i)` | `od[i]` becomes `E(UNDEF)` | `bootloader_flash_erase_sector` (`util.c` line 308), `esp_partition_erase_range` (`ota.c` lines 673 and 1356) |
| `ProgOd(i, e)` | `od[i]` becomes e | `bootloader_flash_write` (`util.c` line 310), `esp_partition_write` (`ota.c` line 677) |
| `EraseSlot(k)` | `img[k]` becomes `empty` | `esp_partition_erase_range` (`ota.c` lines 217 and 835) |
| `ProgHead(k, v)` | `img[k]` becomes `img(v, true, false)` | first `esp_ota_write` (`ota.c` lines 336 to 432) |
| `ProgRest(k)` | the image in slot k becomes loadable | later `esp_ota_write` calls |
| `Burn(v)` | `chip` becomes v if v is higher | `esp_efuse_update_secure_version` (`efuse.c` lines 68 to 95) |

## 5. Steps

### 5.1 Boot (phase `off`)

The boot is one deterministic step from the flash and eFuse state, following `start.c` lines 52 to 64 (partition table, `bootloader_utility_get_selected_boot_partition`, `bootloader_utility_load_boot_image`).

1. Read both entries (`util.c` lines 88 to 113).
2. If R: every entry whose state is PENDING is set to ABORTED and written back with `EraseOd(i)`, `ProgOd(i, ...)`, whatever its kind (`util.c` lines 392 to 401). The written entry keeps its sequence number and CRC field, so its kind does not change.
3. Selection. If not A (`util.c` lines 403 to 423): if both entries are invalid in the sense of `loader.c` line 80 (sequence number erased, or state INVALID or ABORTED), the start index is 0 (no factory partition), and the initial flag is set when both entries are `E` or `B` (`util.c` lines 404 to 421). Otherwise the active entry is the one with the larger sequence number among the valid ones (`loader.c` lines 83 to 97 and 151 to 175). If A (`util.c` lines 425 to 435): if both entries are `E` or `B` the initial flag is set and the start index is the factory index -1. Otherwise the active entry is chosen as above, but only among entries whose slot passes the anti-rollback check (`util.c` lines 348 to 372).
4. If there is an active entry, its slot is the start index (`util.c` lines 437 to 441). If R and its state is NEW, it becomes PENDING and is written back (`util.c` lines 442 to 448). If A and its state is VALID, `Burn` with the version of its slot's image, if the app description is readable (`util.c` lines 450 to 454 and 336 to 346). If there is no active entry, the start index is -1 (`util.c` lines 456 to 462).
5. Loading (`util.c` lines 575 to 626): try the start index and then lower indices down to -1 (the factory index, which has no partition here), then higher slots. A slot is tried only if it passes `check_anti_rollback` (`util.c` lines 318 to 334: always true if not A, otherwise a readable app description with version at least `chip`). It loads if its image is `img(v, s, true)`, s holds or not S, and if A, v is at least `chip` again (the re-check after loading, `image.c` lines 293 to 304). The first slot that loads is run. Before running it, `set_actual_ota_seq` (`util.c` lines 487 to 511) writes `V(index + 1, VALID)` to entry 0 and, if A, burns its version, but only if the initial flag is set. If no slot loads the outcome is `noapp` (`util.c` lines 623 to 625).

### 5.2 Application start (phase `run`, `app = start`)

The application follows the documented pattern (`ota.rst` lines 51 to 67): it calls `esp_ota_get_state_partition` on its own slot (`ota.c` lines 1282 to 1314: the first entry, in the order 0 then 1, whose slot matches and whose CRC matches) and, only if the result is PENDING, runs a diagnostic whose result is not modelled. It then does one of:

* Confirm: `esp_ota_mark_app_valid_cancel_rollback` (`ota.c` lines 1179 to 1222). If there is an active entry and its state is not VALID, it is rewritten as VALID (`ota.c` lines 665 to 679), and if A the version of the running image is burned (`ota.c` lines 1062 to 1073 and 1193 to 1197).
* Reject and reboot: `esp_ota_mark_app_invalid_rollback_and_reboot` (`ota.c` lines 1229 to 1236). If `esp_ota_check_rollback_is_possible` (`ota.c` lines 1077 to 1129) is false nothing is written and the application keeps running. Otherwise the active entry is rewritten as INVALID and the device restarts.

If the state is not PENDING the application goes to `idle` without a call.

### 5.3 Application idle

* Update with version v in {0, 1, 2}: `esp_ota_begin` on the other slot (`ota.c` lines 155 to 230). If R and the running slot's state is PENDING it is refused (`ota.c` lines 178 to 186). Otherwise `EraseSlot`, then if R `esp_ota_invalidate_inactive_ota_data_slot` (`ota.c` lines 1316 to 1372: erase the inactive entry if it is `V` and points to a slot other than the running one). Then `ProgHead`, `ProgRest` and `esp_ota_end`. Then `esp_ota_set_boot_partition` (`ota.c` lines 849 to 860): the image is verified, and if A and v is below `chip` the slot is erased and the call fails (`ota.c` lines 826 to 840). Otherwise `esp_rewrite_ota_data` (`ota.c` lines 778 to 812) writes the new entry: in place if the active entry already points to that slot, otherwise into the other sector with the next sequence number, or entry 0 with sequence `slot + 1` if no entry is active. The state written is NEW if R and UNDEF if not (`ota.c` lines 127 to 135). The device then restarts.
* Switch to the other slot without a download: `esp_ota_set_boot_partition` on the other slot, as the documentation describes for invalid or aborted applications (`ota.rst` lines 124 to 131), then restart.

### 5.4 Reset

From `run` the device may reset at any time (a crash, a watchdog or a restart). From `noapp` the device resets and boots again.

## 6. Environments

Each environment is E0 plus one kind of disturbance.

| Name | Disturbance |
|---|---|
| E0 | None. Resets happen only between whole steps. |
| E1 | Power loss between any two operations of any step, after which the device boots again. |
| E1t | Power loss during an operation, which leaves the operation torn (below). |
| E2 | One image becomes unloadable (it becomes `img(v, s, false)` or `empty`) while the other slot holds a loadable image. At most once. |
| E3 | Before every boot, an adversary may write any slot with `empty` or any `img(v, s, ok)` (an image that was validly signed at some time, an unsigned image, or a damaged one) and any OTA data entry with any value. It cannot forge a signature and cannot change the eFuses. |

The adversary of E3 can produce every flash content before every boot, so the flash content of a device that is off cannot influence anything that follows. The model therefore writes the whole flash in one step together with the boot, and keeps no flash content in the states where the device is off. It offers the adversary one value from each class of values that the modelled code treats alike: an `E` entry whose state is PENDING or not, a `B` entry whose state is PENDING, INVALID or ABORTED, or another, and a `V` entry with any sequence number from 1 to 4 and any state, where ABORTED behaves as INVALID for a `V` entry (`loader.c` line 80 and `ota.c` line 1241 treat the two alike, and no other comparison separates them). The conformance harness runs the upstream code on three members of each class to check this. Ghost variables that record a slot's history are kept when the adversary writes that slot, so for S4 the model does not tell an aborted image from another image that the adversary writes into the same slot.

Torn operations (E1t). On NOR flash an erase only sets bits to 1 and a program only clears bits to 0, so an interrupted operation leaves every bit either at its old or at its new value. For an OTA data entry the model takes every field separately. The state field can take any value whose bits are a superset of the target's bits (program) or of the old value's bits (erase): from NEW any class, from PENDING the classes PENDING, INVALID and UNDEF, from VALID the classes VALID, INVALID and UNDEF, from INVALID the classes INVALID and UNDEF, from ABORTED the classes ABORTED and UNDEF. If the sequence number or the CRC field is incomplete the entry is `B` (or `E` if no bit of the sequence number changed). The model assumes that an incomplete sequence number never happens to match an incomplete CRC. The CRC covers only `ota_seq` (`parts.h` line 82, `loader.c` lines 73 to 76), so nothing detects a torn state field when the sequence number and the CRC are complete. A torn eFuse update leaves `chip` anywhere between the old and the new value.

## 7. Properties

| Name | Statement |
|---|---|
| S1 | Whenever an application runs, its secure version is at least `chip`. |
| S2 | Whenever an application runs, its image carries a valid signature (meaningful with S = 1). |
| S3a | `chip` never decreases. |
| S3b | `chip` only ever holds its initial value, the version of an application that called `esp_ota_mark_app_valid_cancel_rollback`, or the version burned at the documented first boot of a device whose OTA data was never written (`ota.rst` line 169). |
| S4 | An application that was started in state NEW and was reset before it confirmed or rejected itself does not run again until `esp_ota_set_boot_partition` names its slot again or its slot is overwritten. |
| S5 | Every boot finds a loadable application (the outcome `noapp` never happens). |
| D | No application runs whose secure version is below the highest accepted version. Accepted means confirmed by `esp_ota_mark_app_valid_cancel_rollback` (the VALID write completed) when R = 1, and booted when R = 0. |
| L1 | (Phase 5) Under fair booting, an entry in state PENDING is eventually confirmed, aborted or replaced. |

Each property has a model in which it fails (`docs/expected.md`, section "Non-vacuity").

S1 to S5 and D are safety properties, decided on the reachable state graph. L1 is a liveness property under fair booting, added in phase 5.

### 7.1 Fair booting (L1)

L1 is checked under weak fairness on two actions. **Reset**: a device that is running or that found no bootable app is eventually reset. **BootOK**: a device that is off eventually completes a boot without losing power. Reset is enabled exactly when the device is up, and the only step from off to up is a complete boot, so the two conditions are written in the specification as `[]<>(phase = "off")` and `[]<>(phase # "off")`. Without rollback no entry is ever PENDING and L1 holds with nothing to check. With rollback a PENDING entry is turned into ABORTED at the next boot before the selection (`util.c` lines 392 to 401), so under fair booting it cannot stay PENDING for ever. Both conditions are needed, which `docs/expected.md` shows by the models where each is dropped.

### 7.2 An inductive invariant for S1

For the two anti-rollback rows S1 is also proved without the bound on version numbers, by an inductive invariant: whenever an application runs, its slot holds an image whose version is at least `chip`. It is inductive because every transition into the running phase is a complete boot, whose loader admits only an image at or above the chip value the boot leaves (`util.c` lines 318 to 334 and 450 to 454, `image.c` lines 293 to 304), or a step of the running application that keeps the running slot and raises `chip` at most to the running version. The proof (`proofs/s1_invariant.py`) is discharged by z3 for every version number and every eFuse value, and its encoding of the boot is cross-checked against the reference model on every flash content with versions 0 to 3 and sequence numbers 1 to 5.

### 7.3 Extended configurations (three slots, and a factory partition)

Phase 5 also adds two layout changes, kept apart from the six-row table so the minimum-set results stay fixed. **Three OTA slots** raises the number of OTA application partitions to three, so the slot of an entry is `(ota_seq - 1) % 3` and the loading loop runs over three slots. The sequence-number fold of section 3 is slot based, so with three slots it subtracts a multiple of three and keeps each entry's slot `(seq - 1) % 3`, the order and ties, rather than the parity that two slots happen to make equal to the slot. **A factory partition** adds the factory image on the rows without anti-rollback, which ESP-IDF requires (a factory or test partition is not supported with anti-rollback). The factory image is fixed, signed and loadable, and is assumed intact in every environment (`docs/assumptions.md`, assumption 6a).

These configurations are verified by three independent paths. The Python explorer and the upstream C boot selection and loader, compiled unchanged with three OTA slots or a factory partition, are compared on every reachable boot input (`scripts/conformance_ext.py`). This comparison covers the boot step, which is where the slot count and the factory change the behaviour. Because that path exercises the boot function but not the fold, the fold itself is checked separately (`scripts/check_normalform.py`): for two and three slots, over the small environments, the folded exploration is compared against an exploration of the raw sequence numbers up to a bound (the fold switched off), and every property verdict must agree, so a fold that merged states of unlike behaviour would be caught. The property verdicts match the two-slot rows, with one addition worth naming: with a factory partition, every boot finds a loadable application even under the E3 adversary (S5 holds in E3), because the intact factory image is always bootable. The downgrade property D still fails, since the factory image is an older version.

## 8. Initial state and bounds

Initial state: slot 0 holds `img(1, true, true)` (an image flashed over the serial port), slot 1 is `empty`, both OTA data entries are `E(UNDEF)` (erased, `ota.rst` line 30), `chip` is 0 and the device is `off`. Versions range over {0, 1, 2}: one below the first image, the first image's version and one above, which is the smallest range that shows a rise of the chip's version, a refused older image and an accepted newer one. The adversary writes sequence numbers 1 to 4, which with the normalisation of section 3 reaches every order and parity of the two entries. One corruption in E2 suffices to separate the fallback logic from the case of a single image.
