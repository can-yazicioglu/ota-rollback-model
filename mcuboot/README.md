# MCUboot image-trailer swap model

A second, smaller model in the same framework as the ESP-IDF model one directory up. It models the MCUboot image-trailer swap state machine at design level, from the MCUboot documentation and source at v2.5.0 (`mcuboot/SOURCES.md`). It is verification work about a design, and like the ESP-IDF model it contains no attack and touches no device.

## What it models

MCUboot runs an image from a primary slot and stages an update in a secondary slot. Each slot has a trailer with a magic value, a copy-done flag and an image-ok flag. At boot the bootloader reads both trailers and decides a swap type: **none**, **test**, **perm** or **revert**. A test swap boots the update on trial. If the application confirms it (sets image-ok) the update stays, otherwise the next boot reverts to the previous image. The model covers:

- the swap-type table that maps the two trailers to a swap type (the move and scratch modes, not the offset mode),
- the test, permanent, revert and none lifecycle, including an invalid update, which is erased so the previous image keeps running.

## Scope and limitations

- **The swap is one atomic exchange.** Power loss during the sector-by-sector copy, and the swap-status progress region that lets MCUboot resume an interrupted swap, are out of this model. So it models the trailer state machine and the test or revert lifecycle, not the flash-level copy. This is the main thing the ESP-IDF model does cover for its own bootloader (power loss and torn writes), and it is the natural next step for this one.
- **No conformance with the MCUboot C code.** The ESP-IDF model is tied to its upstream code by compiling and running it (`../conformance`). This model is not: MCUboot is cited, not compiled. Its tie to the source is the swap-type table, which is checked exhaustively against the design document (M1).
- The images, signatures and sector layout are abstracted to an identity, a validity flag and the trailer flags, as in the ESP-IDF model.

## Properties

| Name | Statement |
|---|---|
| M1 | The swap type the model reads from the trailers matches the design document, for every trailer combination (`mcuboot/check_swap_table.py`). |
| M2 | Whenever the device runs an unconfirmed tested image, the other slot still holds a valid image, so the test can be reverted. |
| M3 | A boot never reverts a confirmed image (a boot whose type is revert starts from a primary slot whose image-ok is unset). |
| M4 | No unconfirmed image runs as permanent: a running image that is not on test has its primary image-ok set. This is what the revert mechanism guarantees. |
| M5 | Whenever an image runs, the primary slot holds a valid image. |

Each of M2 to M5 fails under one planted fault (`mcuboot/run.py`, non-vacuity), so none is vacuously true.

## Two checkers

As in the ESP-IDF model, the model is written twice and the two must agree: a Python reference model and explorer (`model.py`, `explore.py`), and a TLA+ specification (`MCUbootTrailer.tla`) checked by TLC. They agree on the number of reachable states and on every property verdict.

## Reproducing

From the repository root, with the model checker fetched (`make tools`):

```
make mcuboot
```

which runs `python3 -I mcuboot/run.py`: the swap-type table check, the explorer against TLC on both configurations, and the four non-vacuity faults.
