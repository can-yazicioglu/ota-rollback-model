# Sources for the MCUboot trailer model

The model in this directory is written from the MCUboot documentation and source at tag **v2.5.0**, commit `725d63c9d5bc1bb572d802e7a768daf504186daf` (`third_party/PINS.tsv`). The files below are read as references only. No MCUboot file is compiled or committed, so this model has no conformance check against the MCUboot C code (`README.md`, limitations). The SHA-256 of each file read, as fetched on 12 Dec 2026:

| File | SHA-256 | Read |
|---|---|---|
| `docs/design.md` | `09be5d47a35da5cdc8acea9296c5e08a0e95f6e3a6fab53ee68d05c82a38dea0` | read in full |
| `boot/bootutil/src/bootutil_public.c` | `cad149f507f716ccbd0dd2b9fc8702154d7113a6f125f330d94b184b5940f338` | read in part (`boot_swap_type_multi` and the swap-type table) |
| `boot/bootutil/src/swap_move.c` | `8b74dc4c91512e27e287764fb3b7fc589cccfdd544f99128133eaa736711b3d3` | not read (the move-mode copy, abstracted) |
| `boot/bootutil/src/swap_scratch.c` | `7838cbbcd5f5b0c70009e0d520bf8ba39dd61e3c112ca25b5b3c7566f7fabbbf` | not read (the scratch-mode copy, abstracted) |

What was taken from each source:

- `docs/design.md`: the image trailer fields (magic, copy-done, image-ok, swap-info), the swap types (none, test, perm, revert, fail, panic), the State I to V tables that map the trailers to a swap type, the revert mechanism, and the high-level boot operation (resume, swap, boot).
- `bootutil_public.c`: `boot_swap_type_multi` and `boot_swap_tables`, which give the exact order and conditions of the swap-type table (`mcuboot/model.py`, `boot_swap_type`, and `mcuboot/check_swap_table.py`).

To re-read the sources, fetch them with `scripts/fetch_mcuboot.sh`, which clones the pinned commit sparsely and checks the hashes above.
