"""Reference model of the ESP-IDF v6.1.1 OTA data logic (see docs/model.md).

Written from the ESP-IDF documentation and source, independently of the TLA+
specification in spec/. Each step returns the list of flash and eFuse operations
it performs, so that power loss can cut that list (E1) or tear one of its
operations (E1t), and so that the conformance check can compare the list with
what the upstream C code does.

Section numbers in comments refer to docs/model.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import NamedTuple

# OTA data entry states (model.md section 3). UNDEF stands for every value that is not 0 to 4.
NEW, PENDING, VALID, INVALID, ABORTED, UNDEF = range(6)
STATE_NAMES = ("NEW", "PENDING", "VALID", "INVALID", "ABORTED", "UNDEF")

# Kinds of OTA data entry: E has ota_seq 0xFFFFFFFF, B has a CRC mismatch, V has a matching CRC.
E, B, V = range(3)
KIND_NAMES = ("E", "B", "V")

# Bit-superset classes: what a torn erase or program can leave in the state field (model.md section 6).
SUPERSETS = {
    NEW: (NEW, PENDING, VALID, INVALID, ABORTED, UNDEF),
    PENDING: (PENDING, INVALID, UNDEF),
    VALID: (VALID, INVALID, UNDEF),
    INVALID: (INVALID, UNDEF),
    ABORTED: (ABORTED, UNDEF),
    UNDEF: (UNDEF,),
}

OFF, RUN, NOAPP = range(3)
START, IDLE = range(2)
VERSIONS = (0, 1, 2)
FIRST_IMAGE_VERSION = 1
ADVERSARY_SEQS = (1, 2, 3, 4)
ENVIRONMENTS = ("E0", "E1", "E1t", "E2", "E3")


class Entry(NamedTuple):
    kind: int
    seq: int  # meaningful only for kind V, 0 otherwise
    st: int


class Image(NamedTuple):
    v: int  # secure version in the app description
    s: bool  # carries a valid signature
    ok: bool  # loadable


EMPTY = None  # a slot without a readable app description
ERASED = Entry(E, 0, UNDEF)


class State(NamedTuple):
    phase: int
    run: int  # running slot, 0 unless phase is RUN
    app: int  # START or IDLE, START unless phase is RUN
    img: tuple  # two slots, each EMPTY or an Image
    od: tuple  # two Entry values
    chip: int  # secure version in eFuse
    started: bool  # ghost: the running app was selected as NEW in this boot
    aborted: tuple  # ghost: per slot, started as new and reset before confirming or rejecting
    allowed: int  # ghost: bit mask of versions the chip may hold (S3b)
    acc: int  # ghost: highest accepted version, -1 if none (D)
    dg: bool  # ghost: a downgrade has happened (D)
    corr: int  # ghost: image corruptions so far (E2)
    wr: bool  # ghost: the OTA data partition has been written at least once


@dataclass(frozen=True)
class Config:
    R: bool
    A: bool
    S: bool
    env: str = "E0"
    chip_init: int = 0
    mutants: frozenset = field(default_factory=frozenset)
    ghosts: frozenset = frozenset({"S3b", "S4", "D"})  # properties whose ghost variables are tracked

    def __post_init__(self):
        if self.A and not self.R:
            raise ValueError("anti-rollback needs rollback")
        if self.env not in ENVIRONMENTS:
            raise ValueError(f"unknown environment {self.env}")

    @property
    def name(self):
        return f"R{int(self.R)}A{int(self.A)}S{int(self.S)}"


# Operations (model.md section 4). Each is a tuple whose first element is its name.
# pre and post hold ghost updates: pre is applied when the operation starts (also when torn),
# post only when it completes.


class Op(NamedTuple):
    kind: str  # EraseOd, ProgOd, EraseSlot, ProgHead, ProgRest, Burn
    arg: tuple
    pre: tuple = ()
    post: tuple = ()


def initial_state(cfg: Config) -> State:
    return State(
        phase=OFF, run=0, app=START,
        img=(Image(FIRST_IMAGE_VERSION, True, True), EMPTY),
        od=(ERASED, ERASED),
        chip=cfg.chip_init, started=False, aborted=(False, False),
        allowed=1 << cfg.chip_init, acc=-1, dg=False, corr=0, wr=False,
    )


# Small helpers that mirror single upstream functions -----------------------------------


def slot_of(e: Entry) -> int:
    """The OTA slot an entry selects, (ota_seq - 1) % 2 with two slots."""
    return (e.seq - 1) % 2


def is_invalid(e: Entry) -> bool:
    """bootloader_common_ota_select_invalid: erased sequence number, or state INVALID or ABORTED."""
    return e.kind == E or e.st in (INVALID, ABORTED)


def is_valid(e: Entry) -> bool:
    """bootloader_common_ota_select_valid: not invalid and the CRC matches."""
    return e.kind == V and e.st not in (INVALID, ABORTED)


def select(od: tuple, ok: tuple, cfg: Config):
    """bootloader_common_select_otadata with max: the larger sequence number, a tie goes to entry 0."""
    if ok[0] and ok[1]:
        if "tie_to_1" in cfg.mutants:
            return 0 if od[0].seq > od[1].seq else 1
        return 0 if od[0].seq >= od[1].seq else 1
    for i in (0, 1):
        if ok[i]:
            return i
    return None


def active(od: tuple, cfg: Config):
    """bootloader_common_get_active_otadata."""
    return select(od, (is_valid(od[0]), is_valid(od[1])), cfg)


def readable(img) -> bool:
    """bootloader_common_get_partition_description / esp_ota_get_partition_description succeed."""
    return img is not EMPTY


def check_anti(s: State, k: int, chip: int, cfg: Config) -> bool:
    """check_anti_rollback: always true without anti-rollback."""
    if not cfg.A or "no_anti_check" in cfg.mutants:
        return True
    return readable(s.img[k]) and s.img[k].v >= chip


def loads(s: State, k: int, chip: int, cfg: Config) -> bool:
    """try_load_partition: loadable, signed if S, and with A the re-check of the version after loading."""
    im = s.img[k]
    if im is EMPTY or not im.ok:
        return False
    if cfg.S and not im.s:
        return False
    if cfg.A and "no_anti_check" not in cfg.mutants and im.v < chip:
        return False
    return True


def verifies(s: State, k: int, cfg: Config) -> bool:
    """esp_image_verify on a slot (image_validate): loadable, and signed if signature checks are on."""
    im = s.img[k]
    return im is not EMPTY and im.ok and (im.s or not cfg.S)


def state_of_partition(s: State, k: int):
    """esp_ota_get_state_partition: first entry, 0 then 1, whose slot is k and whose CRC matches."""
    for i in (0, 1):
        e = s.od[i]
        if e.kind == V and slot_of(e) == k:
            return e.st
    return None


def burn_op(v: int, chip: int, pre=(), cfg: Config = None):
    """esp_efuse_update_secure_version: burns only if the version is higher (a lower one fails)."""
    if v > chip:
        return [Op("Burn", (v,), pre)]
    return []


# The boot step (model.md section 5.1) ---------------------------------------------------


def boot(s: State, cfg: Config):
    """Return (ops, outcome, info). outcome is ("run", slot, started_new) or ("noapp",)."""
    od = list(s.od)  # the bootloader works on the copy it read at the start
    chip = s.chip
    ops = []
    initial = False
    start = None  # start index of the loading loop, -1 is the factory index
    pending_slot = None

    # 2. PENDING entries become ABORTED before the selection.
    if cfg.R and "no_abort" not in cfg.mutants:
        for i in (0, 1):
            if od[i].st == PENDING:
                od[i] = od[i]._replace(st=ABORTED)
                ops += [Op("EraseOd", (i,)), Op("ProgOd", (i, od[i]))]

    # 3. Selection.
    a = None
    if not cfg.A:
        if is_invalid(od[0]) and is_invalid(od[1]):
            start = 0  # no factory partition
            initial = od[0].kind in (E, B) and od[1].kind in (E, B)
        else:
            a = active(tuple(od), cfg)
            start = -1 if a is None else None
    else:
        if od[0].kind in (E, B) and od[1].kind in (E, B):
            initial = True
            start = -1
        else:
            ok = tuple(is_valid(od[i]) and check_anti(s, slot_of(od[i]), chip, cfg) for i in (0, 1))
            a = select(tuple(od), ok, cfg)
            start = -1 if a is None else None

    # 4. The active entry.
    if a is not None:
        start = slot_of(od[a]) if "wrong_parity" not in cfg.mutants else od[a].seq % 2
        if cfg.R and od[a].st == NEW and "new_not_pending" not in cfg.mutants:
            od[a] = od[a]._replace(st=PENDING)
            ops += [Op("EraseOd", (a,)), Op("ProgOd", (a, od[a]))]
            pending_slot = start
        if cfg.A and od[a].st == VALID and readable(s.img[start]):
            b = burn_op(s.img[start].v, chip, cfg=cfg)
            if b:
                chip = s.img[start].v
            ops += b

    # 5. Loading loop: start index down to the factory index, then upwards.
    order = [k for k in range(start, -1, -1)] + [k for k in range(start + 1, 2)]
    for k in order:
        if k < 0:
            continue  # the factory index has no partition here
        if check_anti(s, k, chip, cfg) and loads(s, k, chip, cfg):
            if initial and "no_first_boot_write" not in cfg.mutants:
                e0 = Entry(V, k + 1, VALID)
                pre = ()
                if cfg.A and not s.wr:
                    pre = (("allow", s.img[k].v),)  # documented first boot (S3b)
                ops += [Op("EraseOd", (0,), pre), Op("ProgOd", (0, e0))]
                if cfg.A:
                    b = burn_op(s.img[k].v, chip, cfg=cfg)
                    if b:
                        chip = s.img[k].v
                    ops += b
            return ops, ("run", k, pending_slot == k), {"start": start, "initial": initial}
    return ops, ("noapp",), {"start": start, "initial": initial}


# Application steps (model.md sections 5.2 and 5.3) -----------------------------------------


def rollback_possible(s: State, cfg: Config) -> bool:
    """esp_ota_check_rollback_is_possible."""
    ok = (is_valid(s.od[0]), is_valid(s.od[1]))
    a = select(s.od, ok, cfg)
    if a is None:
        return False
    last = 1 - a
    if ok[last]:
        k = slot_of(s.od[last])
        if verifies(s, k, cfg):
            if cfg.A:
                return readable(s.img[k]) and s.img[k].v >= s.chip
            return True
    return False


def confirm(s: State, cfg: Config):
    """esp_ota_mark_app_valid_cancel_rollback. Returns (ops, restart)."""
    a = active(s.od, cfg)
    if a is None or s.od[a].st == VALID:
        return [], False
    v_run = s.img[s.run].v
    e = Entry(V, s.od[a].seq, VALID)
    ops = [
        Op("EraseOd", (a,), pre=(("allow", v_run),)),
        Op("ProgOd", (a, e), post=(("confirmed", v_run),)),
    ]
    if cfg.A:
        ops += burn_op(v_run, s.chip, cfg=cfg)
    return ops, False


def reject(s: State, cfg: Config):
    """esp_ota_mark_app_invalid_rollback_and_reboot. Returns (ops, restart)."""
    a = active(s.od, cfg)
    if a is None:
        return [], False
    if not rollback_possible(s, cfg) and "reject_without_check" not in cfg.mutants:
        return [], False
    e = Entry(V, s.od[a].seq, INVALID)
    return [Op("EraseOd", (a,)), Op("ProgOd", (a, e), post=(("rejected",),))], True


def next_seq(current: int, slot: int) -> int:
    """compute_ota_seq_for_target_slot with two slots."""
    base = (slot + 1) % 2
    i = 0
    while current > base + 2 * i:
        i += 1
    return base + 2 * i


def rewrite_ota_data(s: State, slot: int, cfg: Config):
    """esp_rewrite_ota_data: operations that make the bootloader select slot next."""
    a = active(s.od, cfg)
    if a is not None:
        if slot_of(s.od[a]) == slot:
            n, seq = a, s.od[a].seq
        else:
            n, seq = 1 - a, next_seq(s.od[a].seq, slot)
    else:
        n, seq = 0, slot + 1
    e = Entry(V, seq, NEW if cfg.R else UNDEF)
    return [Op("EraseOd", (n,)), Op("ProgOd", (n, e), post=(("named", slot),))]


def set_boot(s: State, k: int, cfg: Config):
    """esp_ota_set_boot_partition on slot k. Returns (ops, success)."""
    if not verifies(s, k, cfg):
        return [], False
    if cfg.A and s.img[k].v < s.chip:
        return [Op("EraseSlot", (k,))], False
    return rewrite_ota_data(s, k, cfg), True


def apply(s: State, op: Op, cfg: Config) -> State:
    """Apply one completed operation, with its pre and post ghost updates."""
    s = ghost(s, op.pre, cfg)
    if op.kind == "EraseOd":
        od = list(s.od)
        od[op.arg[0]] = ERASED
        s = s._replace(od=tuple(od), wr=s.wr or "S3b" in cfg.ghosts)
    elif op.kind == "ProgOd":
        i, e = op.arg
        od = list(s.od)
        od[i] = e
        s = s._replace(od=tuple(od), wr=s.wr or "S3b" in cfg.ghosts)
    elif op.kind == "EraseSlot":
        k = op.arg[0]
        img = list(s.img)
        img[k] = EMPTY
        s = s._replace(img=tuple(img))
        if "S4" in cfg.ghosts:
            ab = list(s.aborted)
            ab[k] = False
            s = s._replace(aborted=tuple(ab))
    elif op.kind == "ProgHead":
        k, v = op.arg
        img = list(s.img)
        img[k] = Image(v, True, False)
        s = s._replace(img=tuple(img))
    elif op.kind == "ProgRest":
        k = op.arg[0]
        img = list(s.img)
        img[k] = img[k]._replace(ok=True)
        s = s._replace(img=tuple(img))
    elif op.kind == "Burn":
        s = s._replace(chip=op.arg[0])
    else:
        raise ValueError(op.kind)
    return ghost(s, op.post, cfg)


def ghost(s: State, updates, cfg: Config) -> State:
    for u in updates:
        if u[0] == "allow" and "S3b" in cfg.ghosts:
            s = s._replace(allowed=s.allowed | (1 << u[1]))
        elif u[0] == "confirmed":
            if "S4" in cfg.ghosts:
                s = s._replace(started=False)
            if "D" in cfg.ghosts:
                s = s._replace(acc=max(s.acc, u[1]))
        elif u[0] == "rejected" and "S4" in cfg.ghosts:
            s = s._replace(started=False)
        elif u[0] == "named" and "S4" in cfg.ghosts:
            ab = list(s.aborted)
            ab[u[1]] = False
            s = s._replace(aborted=tuple(ab))
    return s


def torn(s: State, op: Op, cfg: Config):
    """All states an interrupted operation can leave (model.md section 6, E1t)."""
    s = ghost(s, op.pre, cfg)
    out = []
    if op.kind == "EraseOd":
        i = op.arg[0]
        old = s.od[i]
        for st in SUPERSETS[old.st]:
            kinds = {V: (V, B, E), B: (B, E), E: (E,)}[old.kind]
            for k in kinds:
                out.append(set_entry(s, i, Entry(k, old.seq if k == V else 0, st), cfg))
    elif op.kind == "ProgOd":
        i, target = op.arg
        for st in SUPERSETS[target.st]:
            kinds = {V: (V, B, E), B: (B, E), E: (E,)}[target.kind]
            for k in kinds:
                if "crc_covers_state" in cfg.mutants and k == V and st != target.st:
                    k = B  # planted fault: as if the CRC also covered the state field
                out.append(set_entry(s, i, Entry(k, target.seq if k == V else 0, st), cfg))
    elif op.kind == "EraseSlot":
        out.append(s)  # nothing erased yet
        out.append(apply(s, op._replace(pre=(), post=()), cfg))
    elif op.kind == "ProgHead":
        k, v = op.arg
        img = list(s.img)
        img[k] = EMPTY
        out.append(s._replace(img=tuple(img)))
        img[k] = Image(v, True, False)
        out.append(s._replace(img=tuple(img)))
    elif op.kind == "ProgRest":
        out.append(s)  # still not loadable
    elif op.kind == "Burn":
        for c in range(min(s.chip, op.arg[0]), max(s.chip, op.arg[0]) + 1):
            out.append(s._replace(chip=c))
    return out


def set_entry(s: State, i: int, e: Entry, cfg: Config) -> State:
    od = list(s.od)
    od[i] = e
    return s._replace(od=tuple(od), wr=s.wr or "S3b" in cfg.ghosts)


# Normal form and transitions ----------------------------------------------------------------


def small(x: int) -> int:
    """Class of a lone sequence number: 1 and 2 stay, a larger value keeps only its parity (3 or 4)."""
    return x if x <= 2 else (3 if x % 2 else 4)


def normalise_od(od) -> tuple:
    """Normal form of the sequence numbers (model.md 3).

    It keeps what the modelled code can observe: the parity of each value, the order of the two values,
    and whether each value is 1, 2 or larger (the code writes the values 1 and 2 when no entry is active).
    """
    od = list(od)
    vs = [i for i in (0, 1) if od[i].kind == V]
    if len(vs) == 2:
        lo, hi = sorted((od[0].seq, od[1].seq))
        lo2 = small(lo)
        if hi == lo:
            hi2 = lo2
        elif hi <= 2:
            hi2 = hi
        elif lo <= 2:
            hi2 = small(hi)
        else:
            hi2 = lo2 + (2 if (hi - lo) % 2 == 0 else 1)
        new = {lo: lo2, hi: hi2}
        od = [e._replace(seq=new[e.seq]) for e in od]
    elif len(vs) == 1:
        i = vs[0]
        od[i] = od[i]._replace(seq=small(od[i].seq))
    return tuple(e if e.kind == V else e._replace(seq=0) for e in od)


def normalise(s: State, cfg: Config) -> State:
    """Normal form: sequence numbers shifted, and fields that carry no meaning cleared."""
    s = s._replace(od=normalise_od(s.od))
    if s.phase != RUN:
        s = s._replace(run=0, app=START, started=False)
    if cfg.env == "E3" and s.phase == OFF:
        s = s._replace(img=(EMPTY, EMPTY), od=(ERASED, ERASED))  # the adversary writes the flash anyway
    return s


def power_off(s: State) -> State:
    """The device stops (reset, restart or power loss). A started-new app that did not confirm is aborted."""
    if s.phase == RUN and s.started:  # started is only ever true when S4 is tracked
        ab = list(s.aborted)
        ab[s.run] = True
        s = s._replace(aborted=tuple(ab))
    return s._replace(phase=OFF, run=0, app=START, started=False)


def run_ops(s: State, ops, cfg: Config, label: str, finish):
    """Successors of a step: the completed step, and with E1 or E1t every cut or torn variant."""
    out = []
    cur = s
    for j, op in enumerate(ops):
        if cfg.env == "E1":
            out.append((f"{label} [power lost before operation {j + 1} of {len(ops)}]", power_off(cur)))
        if cfg.env == "E1t":
            for t in torn(cur, op, cfg):
                out.append((f"{label} [power lost during operation {j + 1} of {len(ops)}]", power_off(t)))
        cur = apply(cur, op, cfg)
    if cfg.env == "E1" and ops:
        out.append((f"{label} [power lost after the last operation]", power_off(cur)))
    out.append((label, finish(cur)))
    return out


def successors(s: State, cfg: Config):
    """All (label, next state) pairs from s."""
    out = []
    if s.phase == OFF:
        if cfg.env == "E3":
            for f_img, f_od in adversary_flash():
                f = s._replace(img=f_img, od=f_od, wr=s.wr or ("S3b" in cfg.ghosts and f_od != (ERASED, ERASED)))
                out += boot_successors(f, cfg, "AdversaryWritesFlash, Boot")
            if "adversary_lowers_efuse" in cfg.mutants and s.chip > 0:
                out.append(("AdversaryLowersEfuse", s._replace(chip=s.chip - 1)))  # planted fault
        else:
            out += boot_successors(s, cfg, "Boot")
            out += environment(s, cfg)
    elif s.phase == NOAPP:
        out.append(("Reset", power_off(s)))
    else:
        out.append(("Reset", power_off(s)))
        if s.app == START:
            st = state_of_partition(s, s.run)
            if st == PENDING:
                ops, _ = confirm(s, cfg)
                out += run_ops(s, ops, cfg, "Confirm", lambda t: t._replace(app=IDLE))
                ops, restart = reject(s, cfg)
                out += run_ops(s, ops, cfg, "RejectAndReboot",
                               lambda t, r=restart: power_off(t) if r else t._replace(app=IDLE))
            else:
                out.append(("StateCheck", s._replace(app=IDLE)))
        else:
            o = 1 - s.run
            for v in VERSIONS:
                ops, ok = update(s, o, v, cfg)
                out += run_ops(s, ops, cfg, f"Update(v{v})",
                               lambda t, ok=ok: power_off(t) if ok else t)
            ops, ok = set_boot(s, o, cfg)
            out += run_ops(s, ops, cfg, "SwitchToOther", lambda t, ok=ok: power_off(t) if ok else t)
    return [(label, normalise(t, cfg)) for label, t in out]


def boot_successors(s: State, cfg: Config, label: str):
    ops, outcome, _ = boot(s, cfg)

    def finish(t):
        if outcome[0] == "noapp":
            return t._replace(phase=NOAPP)
        k, started = outcome[1], outcome[2]
        t = t._replace(phase=RUN, run=k, app=START)
        if "S4" in cfg.ghosts:
            t = t._replace(started=started)
        if "D" in cfg.ghosts:
            v = t.img[k].v
            t = t._replace(dg=t.dg or v < t.acc, acc=t.acc if cfg.R else max(t.acc, v))
        return t

    return run_ops(s, ops, cfg, label, finish)


def update(s: State, o: int, v: int, cfg: Config):
    """esp_ota_begin, esp_ota_write, esp_ota_end and esp_ota_set_boot_partition on slot o."""
    if cfg.R and state_of_partition(s, s.run) == PENDING and "update_ignores_pending" not in cfg.mutants:
        return [], False
    ops = [Op("EraseSlot", (o,))]
    t = apply(s, ops[0], cfg)
    if cfg.R and "no_invalidate" not in cfg.mutants:
        a = active(t.od, cfg)
        if a is not None:
            i = 1 - a
            if t.od[i].kind == V and slot_of(t.od[i]) != s.run:
                ops.append(Op("EraseOd", (i,)))
                t = apply(t, ops[-1], cfg)
    ops += [Op("ProgHead", (o, v)), Op("ProgRest", (o,))]
    t = apply(apply(t, ops[-2], cfg), ops[-1], cfg)
    more, ok = set_boot(t, o, cfg)
    return ops + more, ok


def environment(s: State, cfg: Config):
    """Image corruption while the device is off (E2)."""
    out = []
    if cfg.env == "E2" and s.corr == 0:
        for k in (0, 1):
            im, other = s.img[k], s.img[1 - k]
            if im is not EMPTY and im.ok and other is not EMPTY and other.ok:
                for new in (im._replace(ok=False), EMPTY):
                    img = list(s.img)
                    img[k] = new
                    out.append((f"Corrupt(slot {k})", s._replace(img=tuple(img), corr=1)))
    return out


# The adversary of E3 (model.md section 6). It writes the whole flash before a boot. One entry
# per class of values that the modelled code treats alike (docs/model.md, section on E3):
# an erased entry is PENDING or not, a bad-CRC entry is PENDING, INVALID or ABORTED, or neither,
# and a valid entry's ABORTED behaves as INVALID.
ADVERSARY_IMAGES = (EMPTY,) + tuple(Image(v, sig, ok) for v in VERSIONS for sig in (True, False)
                                    for ok in (True, False))
ADVERSARY_ENTRIES = ((Entry(E, 0, PENDING), Entry(E, 0, UNDEF), Entry(B, 0, PENDING), Entry(B, 0, INVALID),
                      Entry(B, 0, UNDEF))
                     + tuple(Entry(V, q, st) for q in ADVERSARY_SEQS for st in (NEW, PENDING, VALID, INVALID, UNDEF)))


def adversary_flash():
    """Every flash content the adversary can write, with sequence numbers in normal form, once each."""
    seen = set()
    for i0 in ADVERSARY_IMAGES:
        for i1 in ADVERSARY_IMAGES:
            for e0 in ADVERSARY_ENTRIES:
                for e1 in ADVERSARY_ENTRIES:
                    od = normalise_od((e0, e1))
                    key = (i0, i1, od)
                    if key not in seen:
                        seen.add(key)
                        yield (i0, i1), od


# Properties (model.md section 7) -------------------------------------------------------------

PROPERTIES = ("S1", "S2", "S3a", "S3b", "S4", "S5", "D")


def holds(prop: str, s: State) -> bool:
    """State properties. S3a is checked on transitions by the explorer."""
    if prop == "S1":
        return s.phase != RUN or s.img[s.run].v >= s.chip
    if prop == "S2":
        return s.phase != RUN or s.img[s.run].s
    if prop == "S3b":
        return bool(s.allowed >> s.chip & 1)
    if prop == "S4":
        return s.phase != RUN or not s.aborted[s.run]
    if prop == "S5":
        return s.phase != NOAPP
    if prop == "D":
        return not s.dg
    raise ValueError(prop)


def describe(s: State) -> str:
    """A one-line human-readable form of a state, used in traces."""
    def im(x):
        return "empty" if x is EMPTY else f"v{x.v}{'' if x.s else ' unsigned'}{'' if x.ok else ' broken'}"

    def en(e):
        return f"{KIND_NAMES[e.kind]}{'(' + str(e.seq) + ')' if e.kind == V else ''} {STATE_NAMES[e.st]}"

    ph = {OFF: "off", NOAPP: "no bootable app"}.get(s.phase, f"running slot {s.run}")
    return (f"{ph} | slot0 {im(s.img[0])}, slot1 {im(s.img[1])} | "
            f"otadata0 {en(s.od[0])}, otadata1 {en(s.od[1])} | chip {s.chip}")
