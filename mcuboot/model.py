"""Reference model of the MCUboot image-trailer swap state machine (design-level).

Written from the MCUboot design document and bootutil at tag v2.5.0 (commit 725d63c9), independently
of the TLA+ specification in MCUbootTrailer.tla. It models the trailer flags of the two image slots,
the swap type the bootloader reads from them (bootutil_public.c boot_swap_type_multi, design.md
"Image trailers"), and the test, permanent, revert and none lifecycle of the move or scratch swap
modes (not the offset mode).

Scope. The swap itself is modelled as one atomic exchange of the two slots. Power loss during the
sector-by-sector copy, and the swap-status progress region that lets MCUboot resume an interrupted
swap, are out of this model (mcuboot/README.md, limitations). So this is a model of the trailer
state machine and the test or revert lifecycle, not of the flash-level copy.

Trailer flags of a slot (design.md, "Image trailer"):
  magic      GOOD or UNSET
  copy_done  SET or UNSET
  image_ok   SET or UNSET
Sources: mcuboot/SOURCES.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

# Trailer flag values. A flag is SET (0x01) or UNSET (0xff, erased). Magic is GOOD or UNSET.
UNSET, SET = 0, 1
BAD, GOOD = 0, 1
FLAG_NAMES = ("unset", "set")

# Swap types (design.md "Boot swap types"). FAIL is the outcome when the update does not validate.
NONE, FAIL, TEST, PERM, REVERT = range(5)
SWAP_NAMES = ("none", "fail", "test", "perm", "revert")

# Logical image identities. ORIG is the image first confirmed in the primary slot, UPD the update
# first placed in the secondary slot, NO_IMG an erased slot.
NO_IMG, ORIG, UPD = range(3)
IMG_NAMES = ("none", "orig", "upd")

OFF, RUN = range(2)


class Trailer(NamedTuple):
    magic: int  # GOOD or UNSET
    copy_done: int  # SET or UNSET
    image_ok: int  # SET or UNSET


class Slot(NamedTuple):
    img: int  # NO_IMG, ORIG or UPD
    valid: bool  # the image passes the integrity and signature check
    trailer: Trailer


ERASED_TRAILER = Trailer(UNSET, UNSET, UNSET)


class State(NamedTuple):
    pri: Slot  # primary slot
    sec: Slot  # secondary slot
    phase: int  # OFF or RUN
    run_img: int  # the image the primary slot runs (NO_IMG when off)
    on_test: bool  # the running image was placed by a test swap and is not yet confirmed


@dataclass(frozen=True)
class Config:
    corrupt_update: bool = False  # the update placed in the secondary slot may be invalid
    mutants: frozenset = frozenset()

    @property
    def name(self):
        return "mcuboot-badupd" if self.corrupt_update else "mcuboot"


def magic_match(want, have: int) -> bool:
    """boot_magic_compatible_check, reduced to GOOD and UNSET. ANY is expressed as None."""
    return want is None or want == have


def boot_swap_type(pri: Trailer, sec: Trailer, cfg: Config) -> int:
    """boot_swap_type_multi for the move and scratch modes (bootutil_public.c lines 105 to 150 and
    458 to 491, design.md "Image trailers", States I to V). The table is evaluated in order and the
    secondary slot has priority, so the first matching row wins. None stands for BOOT_FLAG_ANY."""
    revert_ok_pri = None if "revert_any_ok" in cfg.mutants else UNSET  # fault: revert a confirmed image
    table = [
        # magic_pri, magic_sec, ok_pri, ok_sec, done_pri, result
        (None, GOOD, None, UNSET, None, TEST),
        (None, GOOD, None, SET, None, PERM),
        (GOOD, None, revert_ok_pri, None, SET, REVERT),
    ]
    if "drop_revert_row" in cfg.mutants:
        table = table[:2]  # planted fault: forget the revert row, so a revert is read as none
    for magic_pri, magic_sec, ok_pri, ok_sec, done_pri, result in table:
        if (magic_match(magic_pri, pri.magic) and magic_match(magic_sec, sec.magic)
                and (ok_pri is None or ok_pri == pri.image_ok)
                and (ok_sec is None or ok_sec == sec.image_ok)
                and (done_pri is None or done_pri == pri.copy_done)):
            return result
    return NONE


def initial_states(cfg: Config):
    """The devices the model starts from: a confirmed original in the primary slot, and a fresh
    update in the secondary slot requesting a test swap (its trailer is good, image_ok unset). With
    corrupt_update the update may be invalid."""
    pri = Slot(ORIG, True, Trailer(GOOD, SET, SET))
    out = []
    for valid in ((True, False) if cfg.corrupt_update else (True,)):
        sec = Slot(UPD, valid, Trailer(GOOD, UNSET, UNSET))
        out.append(State(pri=pri, sec=sec, phase=OFF, run_img=NO_IMG, on_test=False))
    return out


def swapped(s: State, new_pri_ok: int, cfg: Config) -> State:
    """Exchange the two images between the slots (the move or scratch copy, atomic) and set the
    trailers of the result. The new primary trailer has good magic, copy_done set, and the given
    image_ok. The new secondary trailer has its magic cleared, so it does not request a further swap
    while its image is kept for a possible revert (design.md "Image trailers", State IV)."""
    new_pri = Slot(s.sec.img, s.sec.valid, Trailer(GOOD, SET, new_pri_ok))
    if "erase_secondary" in cfg.mutants:
        new_sec = Slot(NO_IMG, False, ERASED_TRAILER)  # fault: lose the old image, so no revert target
    else:
        new_sec = Slot(s.pri.img, s.pri.valid, Trailer(UNSET, UNSET, UNSET))
    return s._replace(pri=new_pri, sec=new_sec)


def boot(s: State, cfg: Config):
    """One boot (design.md "High-level operation"). Read the swap type, swap if requested, then run
    the primary image. Returns the state after the boot."""
    swap_type = boot_swap_type(s.pri.trailer, s.sec.trailer, cfg)

    if swap_type in (TEST, PERM):
        if not s.sec.valid and "boot_invalid" not in cfg.mutants:
            # An invalid update is erased and the primary is marked OK, so no swap is attempted and
            # the primary image boots (design.md, the note after State V). Outcome FAIL.
            t = s._replace(sec=Slot(NO_IMG, False, ERASED_TRAILER),
                           pri=s.pri._replace(trailer=s.pri.trailer._replace(image_ok=SET)))
            return run(t, FAIL)
        # Swap the update into the primary slot. A test swap leaves image_ok unset (so the next boot
        # reverts unless the application confirms), a permanent swap sets it.
        return run(swapped(s, SET if swap_type == PERM else UNSET, cfg), swap_type)

    if swap_type == REVERT:
        # The tested image was never confirmed. Swap the previous image back into the primary slot
        # and mark it OK so it is not tested again (design.md revert mechanism).
        return run(swapped(s, SET, cfg), REVERT)

    return run(s, NONE)


def run(s: State, swap_type: int) -> State:
    """The device runs the image in the primary slot. A test swap runs it on trial."""
    return s._replace(phase=RUN, run_img=s.pri.img, on_test=swap_type == TEST)


def successors(s: State, cfg: Config):
    """All (label, next state) pairs from s."""
    out = []
    if s.phase == OFF:
        out.append(("Boot", boot(s, cfg)))
    else:
        out.append(("Reset", s._replace(phase=OFF, run_img=NO_IMG, on_test=False)))
        if s.pri.trailer.image_ok == UNSET:
            # The application confirms itself (sets image_ok), making a tested image permanent.
            conf = s.pri._replace(trailer=s.pri.trailer._replace(image_ok=SET))
            out.append(("Confirm", s._replace(pri=conf, phase=OFF, run_img=NO_IMG, on_test=False)))
        if s.sec.img == NO_IMG or s.sec.trailer.magic == UNSET:
            # A settled device accepts a new update into the secondary slot, requesting a test swap.
            for valid in ((True, False) if cfg.corrupt_update else (True,)):
                upd = Slot(UPD, valid, Trailer(GOOD, UNSET, UNSET))
                out.append(("RequestUpdate", s._replace(sec=upd, phase=OFF, run_img=NO_IMG, on_test=False)))
    return out


# M1 is the swap-type table check in check_swap_table.py. M2 to M5 are reachability properties
# decided by explore.py. See README.md for the statements.
PROPERTIES = ("M1", "M2", "M3", "M4", "M5")


def describe(s: State) -> str:
    def tr(t):
        return (f"magic={'good' if t.magic == GOOD else 'unset'} "
                f"done={FLAG_NAMES[t.copy_done]} ok={FLAG_NAMES[t.image_ok]}")

    def sl(x):
        return f"{IMG_NAMES[x.img]}{'' if x.valid else ' invalid'} [{tr(x.trailer)}]"

    ph = "off" if s.phase == OFF else f"running {IMG_NAMES[s.run_img]}{' on test' if s.on_test else ''}"
    return f"{ph} | primary {sl(s.pri)} | secondary {sl(s.sec)}"
