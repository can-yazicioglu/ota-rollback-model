-------------------------- MODULE MCUbootTrailer --------------------------
(***************************************************************************)
(* A model of the MCUboot image-trailer swap state machine (design-level), *)
(* from the MCUboot design document and bootutil at v2.5.0 (commit         *)
(* 725d63c9), independently of the Python model in mcuboot/model.py. It     *)
(* models the trailer flags of the two slots, the swap type the bootloader *)
(* reads from them, and the test, permanent, revert and none lifecycle of  *)
(* the move and scratch swap modes. The swap is one atomic exchange, so     *)
(* power loss during the sector copy is out of scope (mcuboot/README.md).   *)
(***************************************************************************)
EXTENDS FiniteSets, Sequences, Naturals

CONSTANTS
    CorruptUpdate,  \* the update placed in the secondary slot may be invalid
    Mutants         \* planted faults, empty for the real model

VARIABLES
    pri,       \* primary slot:  [img, valid, trailer]
    sec,       \* secondary slot: [img, valid, trailer]
    phase,     \* "off" or "run"
    runImg,    \* the image the primary slot runs ("none" when off)
    onTest     \* the running image was placed by a test swap and is not yet confirmed

vars == <<pri, sec, phase, runImg, onTest>>

Trailer(magic, done, ok) == [magic |-> magic, done |-> done, ok |-> ok]
Slot(img, valid, t) == [img |-> img, valid |-> valid, trailer |-> t]
Erased == Trailer("unset", "unset", "unset")

MagicMatch(want, have) == want = "any" \/ want = have
FlagMatch(want, have) == want = "any" \/ want = have

(* boot_swap_type_multi for the move and scratch modes (bootutil_public.c, design.md). The table is *)
(* evaluated in order and the secondary slot has priority, so the first matching row wins.           *)
RevertOkPri == IF "revert_any_ok" \in Mutants THEN "any" ELSE "unset"
FullTable == << <<"any", "good", "any", "unset", "any", "test">>,
                <<"any", "good", "any", "set", "any", "perm">>,
                <<"good", "any", RevertOkPri, "any", "set", "revert">> >>
Table == IF "drop_revert_row" \in Mutants THEN SubSeq(FullTable, 1, 2) ELSE FullTable

RowMatches(row, p, s) ==
    /\ MagicMatch(row[1], p.trailer.magic)
    /\ MagicMatch(row[2], s.trailer.magic)
    /\ FlagMatch(row[3], p.trailer.ok)
    /\ FlagMatch(row[4], s.trailer.ok)
    /\ FlagMatch(row[5], p.trailer.done)

\* The table is evaluated in order and the first matching row wins (bootutil_public.c, and
\* model.py swap_type), so take the least matching index, not an arbitrary one.
SwapType(p, s) ==
    IF \E i \in DOMAIN Table : RowMatches(Table[i], p, s)
    THEN LET i == CHOOSE i \in DOMAIN Table :
                     /\ RowMatches(Table[i], p, s)
                     /\ \A j \in DOMAIN Table : j < i => ~RowMatches(Table[j], p, s)
         IN Table[i][6]
    ELSE "none"

(* The swap: exchange the images, set the new primary trailer, clear the secondary magic (State IV). *)
Swapped(newOk) ==
    LET newPri == Slot(sec.img, sec.valid, Trailer("good", "set", newOk))
        newSec == IF "erase_secondary" \in Mutants
                  THEN Slot("none", FALSE, Erased)
                  ELSE Slot(pri.img, pri.valid, Erased)
    IN <<newPri, newSec>>

Run(p, s, swap) == /\ pri' = p /\ sec' = s
                   /\ phase' = "run" /\ runImg' = p.img /\ onTest' = (swap = "test")

(* One boot: read the swap type, swap if requested, then run the primary image. *)
BootStep ==
    LET swap == SwapType(pri, sec) IN
    \/ /\ swap \in {"test", "perm"}
       /\ \/ /\ ~sec.valid /\ "boot_invalid" \notin Mutants
             /\ Run([pri EXCEPT !.trailer = [@ EXCEPT !.ok = "set"]],
                    Slot("none", FALSE, Erased), "fail")
          \/ /\ ~(~sec.valid /\ "boot_invalid" \notin Mutants)
             /\ LET r == Swapped(IF swap = "perm" THEN "set" ELSE "unset") IN Run(r[1], r[2], swap)
    \/ /\ swap = "revert"
       /\ LET r == Swapped("set") IN Run(r[1], r[2], "revert")
    \/ /\ swap = "none"
       /\ Run(pri, sec, "none")

Reset == /\ phase = "run"
         /\ phase' = "off" /\ runImg' = "none" /\ onTest' = FALSE
         /\ UNCHANGED <<pri, sec>>

Confirm == /\ phase = "run" /\ pri.trailer.ok = "unset"
           /\ pri' = [pri EXCEPT !.trailer = [@ EXCEPT !.ok = "set"]]
           /\ phase' = "off" /\ runImg' = "none" /\ onTest' = FALSE
           /\ UNCHANGED sec

Validities == IF CorruptUpdate THEN {TRUE, FALSE} ELSE {TRUE}

RequestUpdate ==
    /\ phase = "run"
    /\ (sec.img = "none" \/ sec.trailer.magic = "unset")
    /\ \E v \in Validities :
        /\ sec' = Slot("upd", v, Trailer("good", "unset", "unset"))
        /\ phase' = "off" /\ runImg' = "none" /\ onTest' = FALSE
        /\ UNCHANGED pri

Next == \/ (phase = "off" /\ BootStep)
        \/ Reset
        \/ Confirm
        \/ RequestUpdate

Init == /\ pri = Slot("orig", TRUE, Trailer("good", "set", "set"))
        /\ \E v \in Validities : sec = Slot("upd", v, Trailer("good", "unset", "unset"))
        /\ phase = "off" /\ runImg = "none" /\ onTest = FALSE

Spec == Init /\ [][Next]_vars

(***************************************************************************)
(* Properties (mcuboot/README.md).                                         *)
(***************************************************************************)
M2 == (phase = "run" /\ onTest) => (sec.img # "none" /\ sec.valid)
M3 == ~(phase = "off" /\ SwapType(pri, sec) = "revert" /\ pri.trailer.ok = "set")
M4 == (phase = "run" /\ ~onTest) => pri.trailer.ok = "set"
M5 == phase = "run" => (runImg # "none" /\ pri.valid)
===========================================================================
