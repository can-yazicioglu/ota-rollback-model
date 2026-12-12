------------------------------ MODULE OtaRollback ------------------------------
(***************************************************************************)
(* A model of the ESP-IDF v6.1.1 second stage bootloader and OTA library: *)
(* how they choose, confirm, roll back and refuse application images.     *)
(* Written from docs/model.md and the ESP-IDF sources, independently of    *)
(* the Python explorer in refmodel/. Every step computes the sequence of  *)
(* flash and eFuse operations it performs, so that power loss can cut the  *)
(* sequence (E1) or tear one operation (E1t).                              *)
(***************************************************************************)
EXTENDS Integers, Sequences, FiniteSets

CONSTANTS
    R,          \* CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE
    A,          \* CONFIG_BOOTLOADER_APP_ANTI_ROLLBACK (needs R)
    S,          \* CONFIG_SECURE_BOOT (signatures checked on boot and on update)
    Env,        \* "E0", "E1", "E1t", "E2" or "E3"
    ChipInit,   \* initial secure version in eFuse
    Ghosts,     \* subset of {"S3b", "S4", "D"}: whose ghost variables are tracked
    Faults      \* planted faults of the specification, empty for the real model

VARIABLES
    phase,      \* "off", "run" or "noapp"
    run,        \* running slot (0 unless phase = "run")
    app,        \* "start" before the state check, "idle" after it
    img,        \* <<slot 0, slot 1>>
    od,         \* <<OTA data entry 0, entry 1>>
    chip,       \* secure version in eFuse
    started,    \* ghost: the running app was selected as NEW in this boot
    aborted,    \* ghost: per slot, started as new and reset before confirming or rejecting
    allowed,    \* ghost: versions the chip may hold (S3b)
    acc,        \* ghost: highest accepted version, -1 if none (D)
    dg,         \* ghost: a downgrade happened (D)
    corr,       \* number of image corruptions so far (E2)
    wr          \* ghost: the OTA data has been written at least once

vars == <<phase, run, app, img, od, chip, started, aborted, allowed, acc, dg, corr, wr>>

ASSUME A => R
ASSUME Env \in {"E0", "E1", "E1t", "E2", "E3"}

Versions == 0..2
FirstVersion == 1
AdvSeqs == 1..4
AllStates == {"NEW", "PENDING", "VALID", "INVALID", "ABORTED", "UNDEF"}

Max(x, y) == IF x >= y THEN x ELSE y
Min(x, y) == IF x <= y THEN x ELSE y

(* Slot contents. An empty slot has no readable app description. *)
Empty == [k |-> "empty", v |-> 0, s |-> FALSE, ok |-> FALSE]
Img(v, s, ok) == [k |-> "img", v |-> v, s |-> s, ok |-> ok]

(* OTA data entries. kind "E": ota_seq is 0xFFFFFFFF. "B": the CRC does   *)
(* not match. "V": the CRC matches. seq is 0 unless kind is "V".          *)
Ent(kind, seq, st) == [kind |-> kind, seq |-> seq, st |-> st]
Erased == Ent("E", 0, "UNDEF")

(* Values a torn erase or program can leave in the state field: every    *)
(* value whose bits are a superset of the old or of the target value.     *)
Sup == [NEW |-> AllStates,
        PENDING |-> {"PENDING", "INVALID", "UNDEF"},
        VALID |-> {"VALID", "INVALID", "UNDEF"},
        INVALID |-> {"INVALID", "UNDEF"},
        ABORTED |-> {"ABORTED", "UNDEF"},
        UNDEF |-> {"UNDEF"}]

KindsAfterTear(k) == CASE k = "V" -> {"V", "B", "E"}
                       [] k = "B" -> {"B", "E"}
                       [] k = "E" -> {"E"}

(* The whole state as one record, so that steps can be written as functions. *)
Cur == [phase |-> phase, run |-> run, app |-> app, img |-> img, od |-> od, chip |-> chip,
        started |-> started, aborted |-> aborted, allowed |-> allowed, acc |-> acc,
        dg |-> dg, corr |-> corr, wr |-> wr]

Im(t, k) == t.img[k + 1]
Od(t, i) == t.od[i + 1]
SlotOf(e) == (e.seq - 1) % 2

(* bootloader_common_ota_select_invalid and _valid *)
IsInvalid(e) == e.kind = "E" \/ e.st \in {"INVALID", "ABORTED"}
IsValid(e) == e.kind = "V" /\ e.st \notin {"INVALID", "ABORTED"}

(* bootloader_common_select_otadata with max: larger seq, a tie goes to entry 0, -1 if none *)
Select(o, ok) == IF ok[1] /\ ok[2] THEN (IF o[1].seq >= o[2].seq THEN 0 ELSE 1)
                 ELSE IF ok[1] THEN 0 ELSE IF ok[2] THEN 1 ELSE -1
Active(o) == Select(o, <<IsValid(o[1]), IsValid(o[2])>>)

Readable(im) == im.k = "img"
CheckAnti(t, k, c) == ~A \/ (Readable(Im(t, k)) /\ Im(t, k).v >= c)
Loads(t, k, c) == Im(t, k).k = "img" /\ Im(t, k).ok /\ (Im(t, k).s \/ ~S) /\ (~A \/ Im(t, k).v >= c)
Verifies(t, k) == Im(t, k).k = "img" /\ Im(t, k).ok /\ (Im(t, k).s \/ ~S)

(* esp_ota_get_state_partition: first entry, 0 then 1, with kind V and slot k *)
StateOf(t, k) == IF Od(t, 0).kind = "V" /\ SlotOf(Od(t, 0)) = k THEN Od(t, 0).st
                 ELSE IF Od(t, 1).kind = "V" /\ SlotOf(Od(t, 1)) = k THEN Od(t, 1).st
                 ELSE "NONE"

(* Operations, with ghost updates applied when an operation starts (pre) or completes (post). *)
Op(name, a, b, pre, post) == [name |-> name, a |-> a, b |-> b, pre |-> pre, post |-> post]
EraseOd(i, pre) == Op("EraseOd", i, Erased, pre, <<>>)
ProgOd(i, e, post) == Op("ProgOd", i, e, <<>>, post)
EraseSlot(k) == Op("EraseSlot", k, 0, <<>>, <<>>)
ProgHead(k, v) == Op("ProgHead", k, v, <<>>, <<>>)
ProgRest(k) == Op("ProgRest", k, 0, <<>>, <<>>)
Burn(v) == Op("Burn", v, 0, <<>>, <<>>)
BurnIfHigher(v, c) == IF v > c THEN <<Burn(v)>> ELSE <<>>

G(name, x) == [g |-> name, x |-> x]

Ghost1(t, u) ==
    CASE u.g = "allow" -> IF "S3b" \in Ghosts THEN [t EXCEPT !.allowed = @ \cup {u.x}] ELSE t
      [] u.g = "confirmed" -> [t EXCEPT !.started = IF "S4" \in Ghosts THEN FALSE ELSE @,
                                        !.acc = IF "D" \in Ghosts THEN Max(@, u.x) ELSE @]
      [] u.g = "rejected" -> IF "S4" \in Ghosts THEN [t EXCEPT !.started = FALSE] ELSE t
      [] u.g = "named" -> IF "S4" \in Ghosts THEN [t EXCEPT !.aborted[u.x + 1] = FALSE] ELSE t

RECURSIVE GhostAll(_, _)
GhostAll(t, us) == IF us = <<>> THEN t ELSE GhostAll(Ghost1(t, Head(us)), Tail(us))

MarkWritten(t) == IF "S3b" \in Ghosts THEN [t EXCEPT !.wr = TRUE] ELSE t
SetOd(t, i, e) == MarkWritten([t EXCEPT !.od[i + 1] = e])
SetImg(t, k, x) == [t EXCEPT !.img[k + 1] = x]
ClearAborted(t, k) == IF "S4" \in Ghosts THEN [t EXCEPT !.aborted[k + 1] = FALSE] ELSE t

Effect(t, op) ==
    CASE op.name = "EraseOd" -> SetOd(t, op.a, Erased)
      [] op.name = "ProgOd" -> SetOd(t, op.a, op.b)
      [] op.name = "EraseSlot" -> ClearAborted(SetImg(t, op.a, Empty), op.a)
      [] op.name = "ProgHead" -> SetImg(t, op.a, Img(op.b, TRUE, FALSE))
      [] op.name = "ProgRest" -> SetImg(t, op.a, [Im(t, op.a) EXCEPT !.ok = TRUE])
      [] op.name = "Burn" -> [t EXCEPT !.chip = op.a]

Apply(t, op) == GhostAll(Effect(GhostAll(t, op.pre), op), op.post)

RECURSIVE ApplyAll(_, _)
ApplyAll(t, ops) == IF ops = <<>> THEN t ELSE ApplyAll(Apply(t, Head(ops)), Tail(ops))

(* All states an interrupted operation can leave (E1t). *)
Torn(t0, op) ==
    LET t == GhostAll(t0, op.pre) IN
    CASE op.name = "EraseOd" ->
            LET old == Od(t, op.a) IN
            {SetOd(t, op.a, Ent(k, IF k = "V" THEN old.seq ELSE 0, st)) :
                k \in KindsAfterTear(old.kind), st \in Sup[old.st]}
      [] op.name = "ProgOd" ->
            {SetOd(t, op.a, Ent(k, IF k = "V" THEN op.b.seq ELSE 0, st)) :
                k \in KindsAfterTear(op.b.kind), st \in Sup[op.b.st]}
      [] op.name = "EraseSlot" -> {t, ClearAborted(SetImg(t, op.a, Empty), op.a)}
      [] op.name = "ProgHead" -> {SetImg(t, op.a, Empty), SetImg(t, op.a, Img(op.b, TRUE, FALSE))}
      [] op.name = "ProgRest" -> {t}
      [] op.name = "Burn" -> {[t EXCEPT !.chip = c] : c \in Min(t.chip, op.a)..Max(t.chip, op.a)}

(* The device stops. A started-new app that did not confirm or reject is aborted. *)
PowerOff(t) == [t EXCEPT !.aborted = IF t.phase = "run" /\ t.started
                                     THEN [@ EXCEPT ![t.run + 1] = TRUE] ELSE @,
                         !.phase = "off", !.run = 0, !.app = "start", !.started = FALSE]

(* Sequence numbers in normal form: shift both by an even number. *)
(* Normal form of the sequence numbers (docs/model.md, section 3). It keeps   *)
(* the parity of each value, the order of the two, and whether each is 1, 2  *)
(* or larger, which is all the modelled code can observe.                    *)
Small(x) == IF x <= 2 THEN x ELSE IF x % 2 = 1 THEN 3 ELSE 4

CanonPair(a, b) ==
    LET lo == Min(a, b)
        hi == Max(a, b)
        lo2 == Small(lo)
        hi2 == IF hi = lo THEN lo2
               ELSE IF hi <= 2 THEN hi
               ELSE IF lo <= 2 THEN Small(hi)
               ELSE lo2 + (IF (hi - lo) % 2 = 0 THEN 2 ELSE 1)
    IN IF a <= b THEN <<lo2, hi2>> ELSE <<hi2, lo2>>

NormOd(o) ==
    IF o[1].kind = "V" /\ o[2].kind = "V" THEN
        LET p == CanonPair(o[1].seq, o[2].seq) IN
        <<[o[1] EXCEPT !.seq = p[1]], [o[2] EXCEPT !.seq = p[2]]>>
    ELSE IF o[1].kind = "V" THEN <<[o[1] EXCEPT !.seq = Small(@)], o[2]>>
    ELSE IF o[2].kind = "V" THEN <<o[1], [o[2] EXCEPT !.seq = Small(@)]>>
    ELSE o

Norm(t) ==
    LET t1 == [t EXCEPT !.od = NormOd(@)]
        t2 == IF t1.phase # "run" THEN [t1 EXCEPT !.run = 0, !.app = "start", !.started = FALSE] ELSE t1
    IN IF Env = "E3" /\ t2.phase = "off" THEN [t2 EXCEPT !.img = <<Empty, Empty>>, !.od = <<Erased, Erased>>]
       ELSE t2

(* How a step ends once its operations are done: the app goes on ("idle"), *)
(* stays as it is ("stay"), the device restarts ("restart"), or a boot     *)
(* ends ("boot", with the slot chosen and whether it was started as new).  *)
Fin(kind) == [kind |-> kind, chosen |-> -1, startedNew |-> FALSE]

FinishBoot(fin, t) ==
    IF fin.chosen = -1 THEN [t EXCEPT !.phase = "noapp"]
    ELSE LET k == fin.chosen
             v == Im(t, k).v
             t1 == [t EXCEPT !.phase = "run", !.run = k, !.app = "start"]
             t2 == IF "S4" \in Ghosts THEN [t1 EXCEPT !.started = fin.startedNew] ELSE t1
         IN IF "D" \in Ghosts THEN [t2 EXCEPT !.dg = @ \/ v < t2.acc, !.acc = IF R THEN @ ELSE Max(@, v)]
            ELSE t2

Finish(fin, t) ==
    CASE fin.kind = "idle" -> [t EXCEPT !.app = "idle"]
      [] fin.kind = "stay" -> t
      [] fin.kind = "restart" -> PowerOff(t)
      [] fin.kind = "boot" -> FinishBoot(fin, t)

(* Successors of a step: the completed step, and the power-loss variants. *)
Outcomes(t, ops, fin) ==
    LET n == Len(ops)
        prefix(j) == ApplyAll(t, SubSeq(ops, 1, j))
    IN {Finish(fin, ApplyAll(t, ops))}
       \cup (IF Env = "E1" /\ n > 0 THEN {PowerOff(prefix(j)) : j \in 0..n} ELSE {})
       \cup (IF Env = "E1t" THEN UNION {{PowerOff(x) : x \in Torn(prefix(j), ops[j + 1])} : j \in 0..(n - 1)}
             ELSE {})

(***************************************************************************)
(* The boot (docs/model.md section 5.1).                                   *)
(***************************************************************************)
BootPlan(t) ==
    LET o0 == t.od
        ab(i) == R /\ o0[i + 1].st = "PENDING" /\ "keep_pending" \notin Faults
        o1 == [j \in 1..2 |-> IF ab(j - 1) THEN [o0[j] EXCEPT !.st = "ABORTED"] ELSE o0[j]]
        ops1 == (IF ab(0) THEN <<EraseOd(0, <<>>), ProgOd(0, o1[1], <<>>)>> ELSE <<>>)
                \o (IF ab(1) THEN <<EraseOd(1, <<>>), ProgOd(1, o1[2], <<>>)>> ELSE <<>>)
        bothEB == o1[1].kind \in {"E", "B"} /\ o1[2].kind \in {"E", "B"}
        defaultBranch == IF A THEN bothEB ELSE IsInvalid(o1[1]) /\ IsInvalid(o1[2])
        initial == defaultBranch /\ bothEB
        a == IF defaultBranch THEN -1
             ELSE IF ~A THEN Active(o1)
             ELSE Select(o1, <<IsValid(o1[1]) /\ CheckAnti(t, SlotOf(o1[1]), t.chip),
                               IsValid(o1[2]) /\ CheckAnti(t, SlotOf(o1[2]), t.chip)>>)
        start == IF defaultBranch THEN (IF A THEN -1 ELSE 0)
                 ELSE IF a = -1 THEN -1 ELSE SlotOf(o1[a + 1])
        pend == a # -1 /\ R /\ o1[a + 1].st = "NEW"
        o2 == IF pend THEN [o1 EXCEPT ![a + 1].st = "PENDING"] ELSE o1
        ops2 == ops1 \o (IF pend THEN <<EraseOd(a, <<>>), ProgOd(a, o2[a + 1], <<>>)>> ELSE <<>>)
        burnValid == a # -1 /\ A /\ o2[a + 1].st = "VALID" /\ Readable(Im(t, start))
                     /\ "skip_valid_burn" \notin Faults
        ops3 == ops2 \o (IF burnValid THEN BurnIfHigher(Im(t, start).v, t.chip) ELSE <<>>)
        c1 == IF burnValid THEN Max(t.chip, Im(t, start).v) ELSE t.chip
        order == IF start = 1 THEN <<1, 0>> ELSE <<0, 1>>
        ok(k) == CheckAnti(t, k, c1) /\ Loads(t, k, c1)
        chosen == IF ok(order[1]) THEN order[1] ELSE IF ok(order[2]) THEN order[2] ELSE -1
        first == initial /\ chosen # -1
        allow == IF A /\ ~t.wr THEN <<G("allow", Im(t, chosen).v)>> ELSE <<>>
        ops4 == ops3 \o (IF first THEN <<EraseOd(0, allow), ProgOd(0, Ent("V", chosen + 1, "VALID"), <<>>)>>
                         ELSE <<>>)
        ops5 == ops4 \o (IF first /\ A THEN BurnIfHigher(Im(t, chosen).v, c1) ELSE <<>>)
    IN [ops |-> ops5, fin |-> [kind |-> "boot", chosen |-> chosen, startedNew |-> pend /\ chosen = start]]

BootSucc(t) == LET plan == BootPlan(t) IN Outcomes(t, plan.ops, plan.fin)

(***************************************************************************)
(* Application steps (docs/model.md sections 5.2 and 5.3).                 *)
(***************************************************************************)
RollbackPossible(t) ==
    LET ok == <<IsValid(Od(t, 0)), IsValid(Od(t, 1))>>
        a == Select(t.od, ok)
        last == 1 - a
        k == SlotOf(Od(t, last))
    IN a # -1 /\ ok[last + 1] /\ Verifies(t, k) /\ (~A \/ Im(t, k).v >= t.chip)

ConfirmOps(t) ==
    LET a == Active(t.od)
        v == Im(t, t.run).v
    IN IF a = -1 \/ Od(t, a).st = "VALID" THEN <<>>
       ELSE <<EraseOd(a, <<G("allow", v)>>), ProgOd(a, Ent("V", Od(t, a).seq, "VALID"), <<G("confirmed", v)>>)>>
            \o (IF A THEN BurnIfHigher(v, t.chip) ELSE <<>>)

RejectOps(t) ==
    LET a == Active(t.od) IN
    IF a = -1 \/ ~RollbackPossible(t) THEN <<>>
    ELSE <<EraseOd(a, <<>>), ProgOd(a, Ent("V", Od(t, a).seq, "INVALID"), <<G("rejected", 0)>>)>>

NextSeq(cur, k) == LET base == (k + 1) % 2
                       next == IF cur <= base THEN base ELSE base + 2 * ((cur - base + 1) \div 2)
                   IN IF "seq_plus_two" \in Faults THEN next + 2 ELSE next

RewriteOps(t, k) ==
    LET a == Active(t.od)
        same == a # -1 /\ SlotOf(Od(t, a)) = k
        n == IF a = -1 THEN 0 ELSE IF same THEN a ELSE 1 - a
        seq == IF a = -1 THEN k + 1 ELSE IF same THEN Od(t, a).seq ELSE NextSeq(Od(t, a).seq, k)
    IN <<EraseOd(n, <<>>), ProgOd(n, Ent("V", seq, IF R THEN "NEW" ELSE "UNDEF"), <<G("named", k)>>)>>

(* esp_ota_set_boot_partition: [ops, ok] *)
SetBoot(t, k) ==
    IF ~Verifies(t, k) THEN [ops |-> <<>>, ok |-> FALSE]
    ELSE IF A /\ Im(t, k).v < t.chip THEN [ops |-> <<EraseSlot(k)>>, ok |-> FALSE]
    ELSE [ops |-> RewriteOps(t, k), ok |-> TRUE]

UpdatePlan(t, o, v) ==
    IF R /\ StateOf(t, t.run) = "PENDING" THEN [ops |-> <<>>, ok |-> FALSE]
    ELSE LET t1 == Apply(t, EraseSlot(o))
             a == Active(t1.od)
             inv == IF R /\ "no_invalidate" \notin Faults /\ a # -1 /\ Od(t1, 1 - a).kind = "V"
                       /\ SlotOf(Od(t1, 1 - a)) # t.run
                    THEN <<EraseOd(1 - a, <<>>)>> ELSE <<>>
             t2 == ApplyAll(t1, inv \o <<ProgHead(o, v), ProgRest(o)>>)
             sb == SetBoot(t2, o)
         IN [ops |-> <<EraseSlot(o)>> \o inv \o <<ProgHead(o, v), ProgRest(o)>> \o sb.ops, ok |-> sb.ok]

RestartIf(b) == IF b THEN Fin("restart") ELSE Fin("stay")

AppSucc(t) ==
    IF t.app = "start" THEN
        IF StateOf(t, t.run) = "PENDING" THEN
            LET rej == RejectOps(t) IN
            Outcomes(t, ConfirmOps(t), Fin("idle"))
            \cup Outcomes(t, rej, IF rej = <<>> THEN Fin("idle") ELSE Fin("restart"))
        ELSE {[t EXCEPT !.app = "idle"]}
    ELSE UNION {LET p == UpdatePlan(t, 1 - t.run, v) IN Outcomes(t, p.ops, RestartIf(p.ok)) : v \in Versions}
         \cup (LET p == SetBoot(t, 1 - t.run) IN Outcomes(t, p.ops, RestartIf(p.ok)))

(***************************************************************************)
(* Environments while the device is off.                                   *)
(***************************************************************************)
CorruptSucc(t) ==
    IF Env = "E2" /\ t.corr = 0 THEN
        UNION {{[SetImg(t, k, x) EXCEPT !.corr = 1] : x \in {[Im(t, k) EXCEPT !.ok = FALSE], Empty}} :
               k \in {k \in 0..1 : Im(t, k).k = "img" /\ Im(t, k).ok /\ Im(t, 1 - k).k = "img" /\ Im(t, 1 - k).ok}}
    ELSE {}

AdvImages == {Empty} \cup {Img(v, s, ok) : v \in Versions, s \in BOOLEAN, ok \in BOOLEAN}
AdvEntries == {Ent("E", 0, "PENDING"), Ent("E", 0, "UNDEF"),
               Ent("B", 0, "PENDING"), Ent("B", 0, "INVALID"), Ent("B", 0, "UNDEF")}
              \cup {Ent("V", q, st) : q \in AdvSeqs, st \in {"NEW", "PENDING", "VALID", "INVALID", "UNDEF"}}

AdversaryBootSucc(t) ==
    UNION {LET f == [t EXCEPT !.img = <<i0, i1>>, !.od = NormOd(<<e0, e1>>),
                              !.wr = @ \/ ("S3b" \in Ghosts /\ NormOd(<<e0, e1>>) # <<Erased, Erased>>)]
           IN BootSucc(f) : i0 \in AdvImages, i1 \in AdvImages, e0 \in AdvEntries, e1 \in AdvEntries}

(* Planted fault used to show that S3a can fail: an adversary that lowers the eFuse. S3a holds in  *)
(* every real configuration, so only a planted fault can make it fail. This hook keeps the spec a  *)
(* faithful twin of the explorer, which carries the same fault. The fault is exercised against the *)
(* explorer (scripts/planted_faults.py, P10, in R1A1S1 E3), not through TLC, because driving it    *)
(* needs the E3 adversary, whose TLC pass is run separately (docs/verification-log.md).             *)
LowerEfuseSucc(t) == IF "adversary_lowers_efuse" \in Faults /\ t.chip > 0 THEN {[t EXCEPT !.chip = @ - 1]} ELSE {}

Succ(t) ==
    CASE t.phase = "off" -> IF Env = "E3" THEN AdversaryBootSucc(t) \cup LowerEfuseSucc(t)
                            ELSE BootSucc(t) \cup CorruptSucc(t)
      [] t.phase = "noapp" -> {PowerOff(t)}
      [] t.phase = "run" -> {PowerOff(t)} \cup AppSucc(t)

SetAll(t) == /\ phase' = t.phase /\ run' = t.run /\ app' = t.app /\ img' = t.img /\ od' = t.od
             /\ chip' = t.chip /\ started' = t.started /\ aborted' = t.aborted /\ allowed' = t.allowed
             /\ acc' = t.acc /\ dg' = t.dg /\ corr' = t.corr /\ wr' = t.wr

Init0 == [phase |-> "off", run |-> 0, app |-> "start", img |-> <<Img(FirstVersion, TRUE, TRUE), Empty>>,
          od |-> <<Erased, Erased>>, chip |-> ChipInit, started |-> FALSE, aborted |-> <<FALSE, FALSE>>,
          allowed |-> {ChipInit}, acc |-> -1, dg |-> FALSE, corr |-> 0, wr |-> FALSE]

Init == LET t == Norm(Init0) IN
        /\ phase = t.phase /\ run = t.run /\ app = t.app /\ img = t.img /\ od = t.od
        /\ chip = t.chip /\ started = t.started /\ aborted = t.aborted /\ allowed = t.allowed
        /\ acc = t.acc /\ dg = t.dg /\ corr = t.corr /\ wr = t.wr
Next == \E t \in Succ(Cur) : SetAll(Norm(t))
Spec == Init /\ [][Next]_vars

(***************************************************************************)
(* Properties (docs/model.md section 7).                                   *)
(***************************************************************************)
S1 == phase = "run" => img[run + 1].v >= chip
S2 == phase = "run" => img[run + 1].s
S3a == [][chip' >= chip]_vars
S3b == chip \in allowed
S4 == phase = "run" => ~aborted[run + 1]
S5 == phase # "noapp"
D == ~dg

(***************************************************************************)
(* Liveness (docs/model.md, section 7.2). L1: every OTA data entry whose   *)
(* state is PENDING eventually leaves that state.                          *)
(***************************************************************************)
L1 == \A i \in 1..2 : (od[i].st = "PENDING") ~> (od[i].st # "PENDING")

(* Fair booting. Weak fairness on Reset (a device that is up is eventually *)
(* reset) and on BootOK (a device that is off eventually completes a boot) *)
(* is written here in its state-based form. Reset is enabled exactly when  *)
(* the device is up and every step from up to off ends that, so WF(Reset)  *)
(* is []<>(phase = "off"). BootOK is enabled exactly when the device is    *)
(* off and a completed boot is the only step from off to up, so WF(BootOK) *)
(* is []<>(phase # "off"). The explorer (refmodel/liveness.py) checks the  *)
(* action form instead, so the two checkers use different formulations.    *)
FairReset == []<>(phase = "off")
FairBoot == []<>(phase # "off")
L1Fair == (FairReset /\ FairBoot) => L1
(* Weaker assumptions, used to show that each part of fair booting is needed. *)
L1ResetOnly == FairReset => L1
L1BootOnly == FairBoot => L1
================================================================================
