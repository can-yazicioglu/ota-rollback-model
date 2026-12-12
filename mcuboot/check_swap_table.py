"""M1: the model's swap-type decision matches the MCUboot design document, exhaustively.

The design document (design.md, "Image trailers", States II to V, the move and scratch modes) gives
the swap type as a set of conditions on the two trailers, evaluated in order with the secondary slot
taking priority. This script transcribes those conditions independently of mcuboot/model.py and
checks that model.boot_swap_type returns the same swap type for every one of the 64 trailer
combinations (each slot's magic, copy_done and image_ok). A difference means the model's table has
drifted from the document.

State I (a revert row present only in the offset mode) is not modelled, as mcuboot/model.py covers
the move and scratch modes.

Usage: python3 -I mcuboot/check_swap_table.py
"""

from __future__ import annotations

import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import model as mb  # noqa: E402

GOOD, UNSET, SET = mb.GOOD, mb.UNSET, mb.SET


def doc_swap_type(pri: mb.Trailer, sec: mb.Trailer) -> int:
    """The swap type from the design document's tables, transcribed by hand and evaluated in order.
    'Good' means magic GOOD, 'Unset'/'0xff' means the flag UNSET, '0x01'/'Set' means SET, 'Any' is
    not tested."""
    # State II: secondary magic Good, secondary image-ok Unset -> TEST
    if sec.magic == GOOD and sec.image_ok == UNSET:
        return mb.TEST
    # State III: secondary magic Good, secondary image-ok 0x01 -> PERM
    if sec.magic == GOOD and sec.image_ok == SET:
        return mb.PERM
    # State IV: primary magic Good, primary image-ok 0xff, primary copy-done 0x01 -> REVERT
    if pri.magic == GOOD and pri.image_ok == UNSET and pri.copy_done == SET:
        return mb.REVERT
    # State V: none of the above -> NONE (FAIL and PANIC are outcomes of the boot, not of the table)
    return mb.NONE


def main():
    cfg = mb.Config()
    flags = (UNSET, SET)
    magics = (UNSET, GOOD)
    trailers = [mb.Trailer(m, d, o) for m, d, o in itertools.product(magics, flags, flags)]
    bad = 0
    n = 0
    for pri in trailers:
        for sec in trailers:
            n += 1
            want = doc_swap_type(pri, sec)
            got = mb.boot_swap_type(pri, sec, cfg)
            if want != got:
                bad += 1
                print(f"FAIL primary {pri} secondary {sec}: document {mb.SWAP_NAMES[want]}, "
                      f"model {mb.SWAP_NAMES[got]}")
    if bad:
        print(f"FAIL M1: {bad} of {n} trailer combinations differ from the design document")
        return 1
    print(f"PASS M1: the swap type matches the design document for all {n} trailer combinations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
