# Sources

Every source this repository relies on, with what was taken from it. Marks: **read in full**, **read in part**, **not read**. A source that was not read carries no claim. Dates are the dates the source was opened.

## Primary: ESP-IDF at the pinned tag

ESP-IDF, `espressif/esp-idf`, tag `v6.1.1`, commit `051e4c4eb20346e043cdd47bc388fde75ff8af63`, Apache-2.0, https://github.com/espressif/esp-idf. Opened 10 Dec 2026 through a sparse clone (`scripts/fetch_upstream.sh`, hashes in `third_party/upstream-files.sha256`).

| File | Mark | Taken from it |
|---|---|---|
| `components/bootloader_support/src/bootloader_utility.c` | read in full | boot selection, OTA data writes, loading loop, first-boot rule, anti-rollback calls (`docs/model.md` section 5.1) |
| `components/bootloader_support/src/bootloader_common_loader.c` | read in full | CRC of the entry, valid and invalid entries, choice of the active entry |
| `components/bootloader_support/include/esp_flash_partitions.h` | read in full | state values, entry layout, CRC covers `ota_seq` only |
| `components/app_update/esp_ota_ops.c` | read in full | OTA API steps (`docs/model.md` sections 5.2 and 5.3) |
| `components/app_update/CMakeLists.txt` | read in full | no build for the linux target |
| `components/bootloader_support/CMakeLists.txt` | read in part (lines 1 to 20) | no build for the linux target |
| `components/bootloader/Kconfig.app_rollback` | read in full | rollback and anti-rollback options and their dependency |
| `components/bootloader/Kconfig.projbuild` | read in part (lines 445 to 700) | signature options |
| `components/bootloader/subproject/main/bootloader_start.c` | read in part (lines 1 to 125) | order of the boot calls |
| `components/bootloader_support/src/esp_image_format.c` | read in part (lines 280 to 310, 715 to 745) | secure version re-check after loading |
| `components/efuse/src/esp_efuse_fields.c` | read in part (lines 30 to 110) | reading, checking and updating the secure version |
| `components/efuse/src/esp_efuse_startup.c` | read in part (lines 80 to 105) | application start-up re-check of the secure version |
| `components/bootloader_support/private_include/bootloader_config.h` | read in part | index constants (factory -1, test -2) and sector size |
| `components/esp_rom/linux/esp_rom_crc.c` | read in part (lines 1 to 16, 160 to 180) | host implementation of `esp_rom_crc32_le` |
| `docs/en/api-reference/system/ota.rst` | read in full | documented behaviour of OTA data, rollback, states and anti-rollback |

The rendered page of the same documentation, "Over The Air Updates (OTA)", https://docs.espressif.com/projects/esp-idf/en/v6.1.1/api-reference/system/ota.html, was seen only as search results on 10 Dec 2026 (read in part). The reStructuredText source at the tag is the authority used here.

## Related work

| Source | Mark | Taken from it |
|---|---|---|
| A. Tacchella, E. Beozzo, B. Crispo and M. Roveri, "Firmware Secure Updates Meet Formal Verification", ACM Transactions on Cyber-Physical Systems 10(1), Article 6, January 2026, 26 pages, doi 10.1145/3754455. Open access copy at https://iris.unitn.it/retrieve/3bb48692-9589-4c88-99cc-1764cf2db363/3754455_compressed.pdf | read in part (10 Dec 2026) | extends the IETF SUIT update framework with behavioural certificates checked by an SMT solver. It models the update process, not the bootloader's choice of image |
| C. Ponsard and D. Darquennes, "Towards Formal Security Verification of Over-the-Air Update Protocol: Requirements, Survey and UpKit Case Study", Proceedings of ICISSP 2021, pages 800 to 808, doi 10.5220/0010431408000808, https://www.scitepress.org/Papers/2021/104314/pdf/index.html | read in part (10 Dec 2026) | survey of update protocols and a partial Tamarin model of UpKit's message exchange. No model of slots, power loss or the bootloader |
| M. Talupur, "Using formal methods to validate OTA protocol", FreeRTOS blog, 14 Dec 2020, https://www.freertos.org/Community/Blogs/2020/using-formal-methods-to-validate-ota-protocol | read in full (live page, 10 Dec 2026) | the AWS IoT OTA protocol between job server, OTA library and device modelled in P. Three bugs found in the model. No bootloader image selection |
| MCUboot design document, https://docs.mcuboot.com/design.html | read in part (10 Dec 2026, through a stored copy of the same day) | upgrade strategies, test and permanent swaps (a test swap is reverted at the next reset unless the image confirms itself), the image trailer with its image-ok and copy-done flags, resumption of an interrupted swap from the swap status, and rollback protection by a security counter (`MCUBOOT_HW_ROLLBACK_PROT`) |
| MCUboot simulator, `sim/README.rst` and `sim/mcuboot-sys/build.rs` in https://github.com/mcu-tools/mcuboot at commit `68bde4361558a8fb24b99b976efc80ae62499768` | read in part (10 Dec 2026, the README through a stored copy dated 17 Oct 2026) | a Rust test harness that compiles MCUboot's own C sources (`loader.c`, `swap_misc.c` and others) for the simulator and checks untimely resets |
| B. Cook, K. Khazem, D. Kroening, S. Tasiran, M. Tautschnig and M. R. Tuttle, "Model checking boot code from AWS data centers", CAV 2018, and Formal Methods in System Design 57, 2021, pages 34 to 52, doi 10.1007/s10703-020-00344-2 | read in part (abstract and introduction in search results, 10 Dec 2026) | code-level bounded model checking of boot code with CBMC (memory safety), not image selection |

## Advisory

| Source | Mark | Taken from it |
|---|---|---|
| Espressif, "Bootloader TOCTOU Vulnerability in Anti-rollback Scheme", GHSA-22x6-3756-pfp8, CVE-2024-28183, published 25 Mar 2024, https://github.com/espressif/esp-idf/security/advisories/GHSA-22x6-3756-pfp8 | read in full (live page, 10 Dec 2026) | affected v4.4.6, v5.0.6, v5.1.3 and v5.2. Patched v4.4.7, v5.1.4, v5.2.1, and v5.0.7 listed as yet to be released. Master fixed by commits 3305cb4 and c33b9e1. The fix re-reads the secure version during hashing and checks it after loading, and adds a check at application start |
| CVE record CVE-2024-28183, https://cveawg.mitre.org/api/cve/CVE-2024-28183 | read in part (search result, 10 Dec 2026) | title, CWE-367, fixed in 4.4.7 and 5.2.1 |

## Census

C. Yazıcıoğlu, `firmware-hardening-census-showcase`, tag `v1.0.1`, commit `48b72977c5350a66162e98b53ee0fb158732a6e3`, Apache-2.0, https://github.com/can-yazicioglu/firmware-hardening-census-showcase. Opened 10 Dec 2026.

| File | Mark | Taken from it |
|---|---|---|
| `results/items_tier1.md` | read in full | item B1 (hardware secure boot), item B2 (signed application images without hardware secure boot), item B4 (anti-rollback of the application) |
| `results/numbers.json` | read in part (items B1, B2, B4) | the same items with their intervals |
| `catalogue/esp-idf.json` | read in part (items B1, B2, B4) | which Kconfig symbols each item reads |
| `docs/method-analysis.md` | read in part | an item that cannot be set in a configuration is not applicable |
| `scripts/check_prose.sh` | read in full | reused, with its licence header, as `scripts/check_prose.sh` |

## Tools

| Source | Mark | Taken from it |
|---|---|---|
| TLA+ tools release v1.7.4 "The Xenophanes release", https://github.com/tlaplus/tlaplus/releases/tag/v1.7.4 | read in full (live page, 10 Dec 2026) | SHA-1 of `tla2tools.jar` and the change log (a fix for liveness checking with several workers) |

## Search for earlier formal models

On 10 Dec 2026 we searched the web for formal models of the ESP-IDF boot selection and of MCUboot's image selection, with the queries "ESP32 OTA rollback bootloader formal verification model checking ota_data", "ESP-IDF bootloader formal model TLA+ Promela otadata rollback", "MCUboot formal verification CBMC Frama-C model checking bootutil", "formal model MCUboot swap rollback TLA+ Promela model checking bootloader image selection" and "TLA+ specification A/B firmware update rollback power loss bootloader model". None of the results was a formal model of the ESP-IDF OTA data logic or of MCUboot's slot selection. This does not show that none exists.
