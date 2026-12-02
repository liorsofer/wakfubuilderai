"""Find the best gear + characteristic points for a request, with OR-Tools CP-SAT.

What is modelled:
  - one item per slot, two different rings, two-handed weapons block the off-hand
  - at most one relic and one epic item; a requested epic / relic sublimation forces one
    (all rules: data/manual/game-rules.json; every result is re-checked by app/rules.py)
  - characteristic points (Intelligence, Strength, Fortune, Major) chosen by the solver
  - class start-of-combat bonuses (e.g. Sram +20% crit)
  - "mastery / resistance in N elements" stats, assigned to the best elements
  - minimum crit, resistance % on every element, AP, MP, range, WP
Objective: highest mastery in the weakest chosen element + the secondary masteries the build focuses on
(+ critical mastery weighted by crit chance, + 10% damage Major counted as 100 mastery).

Runes: up to 4 per item (data/manual/runes.json), picked by the solver.
Not modelled yet: epic / relic sublimation effects (their texts are missing), Haven World bonuses.
"""

from __future__ import annotations

import json

import time
from dataclasses import dataclass, field

from ortools.sat.python import cp_model

from .sublimations import asked_for, SECONDARY_STATS, usable
from .rules import check_build, check_conditions, condition_text, item_conditions, param
from .gamedata import CLASS_BONUSES, ELEMENTS, PROP_HIDDEN, Item, flat_for_percent, get_data, points_at_level, resistance_percent

SECONDARY = ("melee", "distance", "rear", "berserk", "crit")  # masteries a build can focus on; "crit" = critical mastery
SEC_STAT = {"melee": "melee", "distance": "distance", "rear": "rear", "berserk": "berserk", "crit": "crit_mastery"}


def focus_of(req) -> list[str]:
    """Secondary masteries the build counts. Anything not listed is ignored (negative values don't matter)."""
    sec = req.secondary
    if isinstance(sec, str):
        sec = [] if sec in ("none", "") else [sec]
    return [x for x in sec if x in SECONDARY]
UNRAVELING_ID = 24132  # epic: converts 100% of critical mastery to elemental mastery at 40% crit or more
UNRAVELING_MIN_CRIT = 40


def di_worth(level: int) -> int:
    """What 1% damage inflicted is worth, in objective units (100 = one point of mastery).
    Damage grows with (1 + mastery/100) x (1 + DI/100), so 1% DI is worth about (100 + mastery)/100 points of
    mastery; the mastery a build of this level usually reaches is estimated as 25 x level (5375 at 215)."""
    return 100 + 25 * level
PER_SLOT = 30  # candidates kept per slot after pre-filtering
SINGLE_SLOTS = ("HEAD", "NECK", "CHEST", "BACK", "SHOULDERS", "BELT", "LEGS", "ACCESSORY", "PET")


@dataclass
class Request:
    char_class: str = "sram"
    level: int = 200
    elements: list[str] = field(default_factory=lambda: ["fire", "water", "air"])
    element_count: int | None = None  # "2 elements": the solver picks which N elements; 0 = only plain Elemental Mastery
    secondary: list[str] | str = field(default_factory=lambda: ["melee"])
    min_crit: int = 0
    max_crit: int | None = None  # crit ceiling (None or 100 = no ceiling)
    min_res: int = 0  # percent, on every element
    min_res_el: dict = field(default_factory=dict)  # percent for one element, e.g. {"fire": 85}
    min_ap: int = 0
    min_mp: int = 0
    min_range: int | None = None  # None = no goal; 0 = no negative range
    min_wp: int = 0
    min_lock: int = 0
    min_dodge: int = 0
    min_block: int = 0  # percent
    min_initiative: int = 0
    min_mastery: int = 0  # elemental mastery (weakest chosen element) + chosen secondary mastery
    epic_sublimation: int | None = None
    relic_sublimation: int | None = None
    exclude_shop: bool = True
    use_pet: bool = True  # a pet (level 50) or Lucky Charm in the pet slot
    use_sublimations: bool = True  # normal sublimations on items (data/manual/sublimation-model.json)
    full_hp: bool = True  # count sublimations that need HP above 90% (Vital Influence, Vital Agility...)
    full_wp: bool = True  # count sublimations that need full WP at the start of the turn (Wakfu Influence)
    white_sockets: int | None = None  # white sockets per item with a sublimation (None = runes.json default)
    banned_subs: list[str] = field(default_factory=list)
    required_subs: dict[str, int] = field(default_factory=dict)  # scrolls the player wants, e.g. {"Profit II": 3}  # sublimation scrolls / families the player won't use
    blood_carapace: bool | None = None  # True = berserk build needs Blood Carapace at its max level (2 x Blood Carapace III)
    care_di: bool | None = None  # False = sublimations that lower damage inflicted (Swiftness...) are allowed
    only_items: list[int] | None = None  # internal: limit the candidates (2nd step: place sublimations on fixed gear)
    bonuses: list[str] | None = None  # ids from data/manual/bonuses.json; None = their defaults (mount on)
    locked: list[int] = field(default_factory=list)
    banned: list[int] = field(default_factory=list)
    time_limit: float = 8.0
    workers: int = 8


def _random_avg(entries: list[tuple[int, int]], k: int) -> float:
    """Average value an 'in N elements' stat adds to each of k chosen elements."""
    return sum(v * min(n, k) / k for v, n in entries) if k else 0


def _crit_weight(req) -> int:
    """How much one point of critical mastery is worth (100 = like elemental mastery): it only works on a crit."""
    w = min(max(req.min_crit, 0), 100)
    return max(w, 50) if "crit" in focus_of(req) else w


def _score(item: Item, req: Request, k: int) -> dict[str, float]:
    s = item.stats
    mastery = s.get("mastery_all", 0) + sum(s.get(f"mastery_{e}", 0) for e in req.elements) / max(k, 1)
    mastery += _random_avg(item.random_mastery, k)
    mastery += sum(s.get(SEC_STAT[x], 0) for x in focus_of(req) if x != "crit")
    res = s.get("res_all", 0) * 4 + sum(s.get(f"res_{e}", 0) for e in ELEMENTS) + sum(v * n for v, n in item.random_res)
    return {
        "mastery": mastery + s.get("crit_mastery", 0) * _crit_weight(req) / 100,
        "crit": s.get("crit", 0) * 40 + mastery * 0.3,
        "res": res + mastery * 0.3,
        "ap": s.get("ap", 0) * 300 + s.get("mp", 0) * 200 + s.get("range", 0) * 120 + mastery * 0.3,
        "all": mastery + res / 4 + s.get("crit", 0) * 30 + s.get("ap", 0) * 200 + s.get("mp", 0) * 150,
        # one list per goal stat, so items that are strong in just that stat are never cut from the shortlist
        "g_ap": s.get("ap", 0) * 1000 + mastery * 0.1,
        "g_mp": s.get("mp", 0) * 1000 + mastery * 0.1,
        "g_range": s.get("range", 0) * 1000 + mastery * 0.1,
        "g_wp": s.get("wp", 0) * 1000 + mastery * 0.1,
        "g_initiative": s.get("initiative", 0) * 10 + mastery * 0.1,
        "g_lock": s.get("lock", 0) * 10 + mastery * 0.1,
        "g_dodge": s.get("dodge", 0) * 10 + mastery * 0.1,
        "g_block": s.get("block", 0) * 100 + mastery * 0.1,
    }


def _allowed(it: Item, req: Request) -> bool:
    """Item conditions the solver can't plan: class-only items and account/alignment conditions."""
    c = item_conditions().per_item.get(it.id)
    if not c or it.id in req.locked:
        return True
    if c["classes"] and req.char_class not in c["classes"]:
        return False
    return not c["player"]


def _candidates(req: Request) -> list[Item]:
    data = get_data()
    if req.only_items is not None:
        return [data.items[i] for i in req.only_items if i in data.items]
    k = len(req.elements) if req.element_count is None else req.element_count
    pool = [
        it
        for it in data.items.values()
        if it.level <= req.level
        and it.id not in req.banned
        and PROP_HIDDEN not in it.properties
        and not it.public()["shop"]  # Ogrine-shop items (18 level-1 cosmetics) are never used
        and _allowed(it, req)
        and (req.use_pet or "PET" not in it.slots or it.id in req.locked)
    ]
    keep: dict[int, Item] = {}
    for it in pool:
        if it.id in req.locked:
            keep[it.id] = it
    groups: dict[str, list[Item]] = {}
    for it in pool:
        key = "RING" if "LEFT_HAND" in it.slots else ("2H" if "SECOND_WEAPON" in it.disables else it.slots[0])
        groups.setdefault(key, []).append(it)
    scored = {it.id: _score(it, req, k) for it in pool}
    for key, items in groups.items():
        n = PER_SLOT * (2 if key == "RING" else 1)
        wanted = [g for g in ("ap", "mp", "range", "wp", "initiative", "lock", "dodge", "block") if getattr(req, f"min_{g}", 0)]
        for crit in ("mastery", "crit", "res", "ap", "all", *(f"g_{g}" for g in wanted)):
            for it in sorted(items, key=lambda i: -scored[i.id][crit])[:n]:
                keep[it.id] = it
        # epic and relic items are rare and powerful: keep the best of them too
        for it in sorted((i for i in items if i.is_epic or i.is_relic), key=lambda i: -scored[i.id]["all"])[:15]:
            keep[it.id] = it
    # an item that needs a partner item (Bonta Sword -> Bonta Ring) brings the partner along
    conds = item_conditions()
    by_id = {it.id: it for it in pool}
    for iid in list(keep):
        for family in conds.per_item.get(iid, {}).get("requires", []):
            for j in family:
                if j in by_id:
                    keep[j] = by_id[j]
    return list(keep.values())


# how bad one unit of shortfall is, when no build meets every goal and the closest one is searched
# AP and MP are the hardest to give up: missing 1 AP weighs like missing 1,000 lock/dodge/initiative or 20% res
SHORTFALL_WEIGHT = {"min_crit": 100, "min_ap": 3000, "min_mp": 3000, "min_range": 1000, "min_wp": 300, "min_res": 10, "min_mastery": 1,
                    "min_lock": 2, "min_dodge": 2, "min_block": 100, "min_initiative": 3}


def solve(req: Request, with_tradeoffs: bool = True, maximize: str | None = None, soft: bool = False,
          retry: bool = True) -> dict:
    """maximize: instead of the normal objective, push one goal as high as possible (used for trade-offs)."""
    t0 = time.time()
    data = get_data()
    if req.max_crit is not None and req.max_crit < req.min_crit:
        return {"ok": False, "status": "BAD_REQUEST", "tradeoffs": [], "seconds": 0.0,
                "message": f"Crit max ({req.max_crit}%) is below crit min ({req.min_crit}%)."}
    pre = check_build([], req.level, req.epic_sublimation, req.relic_sublimation)
    pre = [b for b in pre if b["rule"] == "sublimation-kind"]
    if pre:
        return {"ok": False, "status": "RULE_BROKEN", "message": "Wrong sublimation type picked.", "broken": pre,
                "tradeoffs": [], "seconds": 0.0}
    if req.element_count is not None and 0 < req.element_count < 4 and not maximize:
        return _best_element_set(req, with_tradeoffs, soft)
    if req.element_count == 4:
        req = Request(**dict(req.__dict__, elements=list(ELEMENTS), element_count=None))
    n_free = req.element_count
    if n_free is not None:
        n_free = max(0, min(4, n_free))
        elements = list(ELEMENTS) if n_free else []  # candidates; the solver chooses n_free of them
        req.elements = elements
    else:
        elements = [e for e in req.elements if e in ELEMENTS] or ["fire", "water", "earth", "air"]
        req.elements = elements
    k = len(elements) if n_free is None else n_free
    items = _candidates(req)
    pts = points_at_level(req.level)
    bonus = CLASS_BONUSES.get(req.char_class, {})

    m = cp_model.CpModel()
    shortfall = []  # soft mode: (goal, slack variable)

    def goal(expr, target, name, zero_counts=False):
        """expr >= target; in soft mode it may fall short, and the shortfall is minimised first.
        A goal of 0 (or less) means "no goal", except with zero_counts (Range: 0 means "never below 0";
        no goal at all is None, so items with e.g. -1 Range stay allowed)."""
        if target is None or (target <= 0 and not zero_counts):
            return
        if not soft:
            m.Add(expr >= target)
            return
        slack = m.NewIntVar(0, 100000, f"short_{name}_{len(shortfall)}")
        m.Add(expr + slack >= target)
        shortfall.append((name, slack))
    x = {it.id: m.NewBoolVar(f"x{it.id}") for it in items}
    by_id = {it.id: it for it in items}
    for iid in req.locked:
        if iid in x:
            m.Add(x[iid] == 1)

    # --- slots
    def in_slot(slot):
        return [x[i.id] for i in items if slot in i.slots]

    for slot in SINGLE_SLOTS:
        m.Add(sum(in_slot(slot)) <= 1)
    rings = [i for i in items if "LEFT_HAND" in i.slots]
    m.Add(sum(x[i.id] for i in rings) <= 2)
    names: dict[str, list] = {}
    for i in rings:
        if i.id not in item_conditions().ring_not_unique:
            names.setdefault(i.names.get("en", str(i.id)), []).append(x[i.id])
    for group in names.values():
        if len(group) > 1:
            m.Add(sum(group) <= 1)
    first = [i for i in items if "FIRST_WEAPON" in i.slots]
    two_handed = [x[i.id] for i in first if "SECOND_WEAPON" in i.disables]
    m.Add(sum(x[i.id] for i in first) <= 1)
    m.Add(sum(in_slot("SECOND_WEAPON")) + sum(two_handed) <= 1)

    # --- epic / relic
    epics = [x[i.id] for i in items if i.is_epic]
    relics = [x[i.id] for i in items if i.is_relic]
    m.Add(sum(epics) <= param("max-epic-items", "max", 1))
    m.Add(sum(relics) <= param("max-relic-items", "max", 1))
    if req.epic_sublimation:
        m.Add(sum(epics) == 1)
    if req.relic_sublimation:
        m.Add(sum(relics) == 1)

    # --- characteristic points
    # caps come from data/manual/characteristics.json (maxPoints); no cap = the whole branch
    cats = data.characteristics["categories"]
    caps = {o["id"]: o["maxPoints"] for opts in cats.values() if isinstance(opts, list) for o in opts if "perPoint" in o}

    def point_var(name):
        branch, option = POINT_OPTIONS[name]
        cap = caps.get(option)
        return m.NewIntVar(0, min(cap, pts[branch]) if cap else pts[branch], name)

    P = {name: point_var(name) for name in POINT_OPTIONS}
    M = {name: m.NewBoolVar(name) for name in ("major_ap", "major_mp", "major_range", "major_wp", "major_damage", "major_res",
                                                 "major_indirect")}
    m.Add(P["int_res"] + P["int_hp"] <= pts["intelligence"])
    m.Add(P["str_em"] + P["str_melee"] + P["str_distance"] + P["str_hp"] <= pts["strength"])
    m.Add(P["agi_lock"] + P["agi_dodge"] + P["agi_initiative"] + P["agi_lock_dodge"] + P["agi_fow"] <= pts["agility"])
    m.Add(P["fort_crit"] + P["fort_block"] + P["fort_crit_mastery"] + P["fort_rear"] + P["fort_berserk"] <= pts["fortune"])
    m.Add(sum(M.values()) <= pts["major"])

    # --- runes: every item that takes runes gets up to 4; the solver picks which ones
    rune_stats = {"mastery_all", "crit_mastery", "hp", *(f"res_{e}" for e in ELEMENTS)}
    if req.min_lock:
        rune_stats.add("lock")
    if req.min_dodge:
        rune_stats.add("dodge")
    if req.min_initiative:
        rune_stats.add("initiative")
    rune_stats.update(SEC_STAT[f] for f in focus_of(req))
    sub_fams = usable(req, focus_of(req))
    unravel = req.epic_sublimation == UNRAVELING_ID
    asked = asked_for(req)
    if asked and not maximize:
        # scrolls asked for by name: they must exist and fit under their family's level cap
        by_name = {sc.name.lower(): (f, sc) for f in sub_fams for sc in f.scrolls}
        unknown = [n for n in asked if n.lower() not in by_name]
        over = {}
        for n, k in asked.items():
            if n.lower() in by_name:
                f, sc = by_name[n.lower()]
                over[f.family] = over.get(f.family, 0) + sc.level * k
        too_high = [f"{fam} (level {lv}, max {next(f.max_level for f in sub_fams if f.family == fam)})"
                    for fam, lv in over.items() if lv > next(f.max_level for f in sub_fams if f.family == fam)]
        if unknown or too_high:
            msg = []
            if unknown:
                msg.append("Unknown sublimation: " + ", ".join(unknown) + ".")
            if too_high:
                msg.append("Above the stacking cap: " + ", ".join(too_high) + ".")
            return {"ok": False, "status": "BAD_REQUEST", "message": " ".join(msg), "tradeoffs": [],
                    "seconds": round(time.time() - t0, 1)}
    # the usual runes already cover all three colors (e.g. Earth res red, Fire res green, Water res blue),
    # so a sublimation's pattern can always be completed with them
    runes = [r for r in data.runes.values() if r.stat in rune_stats]
    per_item = rune_sockets()
    # Runes are modelled per (slot, rune level), not per item: every item of a slot with the same rune level
    # takes the same runes, so this is exact and far smaller. Rings share one group (2 rings = 8 sockets).
    groups: dict[tuple[str, int], list[Item]] = {}
    for it in items:
        if min(it.sockets, per_item) > 0:
            slot = "LEFT_HAND" if "LEFT_HAND" in it.slots else it.slots[0]
            groups.setdefault((slot, runes[0].level_for(it.level) if runes else 0), []).append(it)
    R: dict[tuple[str, int, int], cp_model.IntVar] = {}
    for (slot, lv), members in groups.items():
        rep = members[0]
        vs = []
        for r in runes:
            if r.value(rep.level, slot) > 0:
                R[slot, lv, r.id] = m.NewIntVar(0, 2 * per_item if slot == "LEFT_HAND" else per_item, f"rune_{slot}_{lv}_{r.id}")
                vs.append(R[slot, lv, r.id])
        if vs:
            m.Add(sum(vs) <= per_item * sum(x[i.id] for i in members))
    rune_value = {(slot, lv, r.id): r.value(members[0].level, slot) for (slot, lv), members in groups.items() for r in runes}

    def rune(stat):
        return sum(rune_value[key] * var for key, var in R.items() if data.runes[key[2]].stat == stat)

    # --- normal sublimations: one per item, its 3 colors must be among that item's runes; levels stack per family
    S: dict[tuple[str, int, int], cp_model.IntVar] = {}  # (slot, rune level, scroll id) -> how many placed
    scroll_of = {sc.id: (f, sc) for f in sub_fams for sc in {x.level: x for x in f.scrolls}.values()}
    # white sockets take any rune and count as any color in a sublimation's pattern: an item with a sublimation can keep
    # its best runes and let a white socket fill the missing color (white_sockets per item, data/manual/runes.json)
    white_per_item = max(0, req.white_sockets if req.white_sockets is not None else white_sockets_default())
    exact = req.only_items is not None  # step 2: gear is fixed, place each sublimation on an item
    if sub_fams and not exact:
        # step 1 (choosing gear): count sublimations for the whole build; colors must be covered by all runes together
        for sid in scroll_of:
            S["ALL", 0, sid] = m.NewIntVar(0, 12, f"sub_all_{sid}")
        socketed = [x[i.id] for members in groups.values() for i in members]
        m.Add(sum(S.values()) <= sum(socketed))
        whites = []
        for color in ("red", "green", "blue"):
            need = sum(scroll_of[sid][1].colors.get(color, 0) * S["ALL", 0, sid] for sid in scroll_of)
            w = m.NewIntVar(0, 12 * white_per_item, f"white_all_{color}")  # white sockets standing in for this color
            whites.append(w)
            m.Add(need <= sum(var for (gs, glv, rid), var in R.items() if data.runes[rid].color == color) + w)
        m.Add(sum(whites) <= white_per_item * sum(S.values()))  # only items with a sublimation need a white socket
    for (slot, lv), members in (groups.items() if exact else []):
        cap = 2 if slot == "LEFT_HAND" else 1
        vs = []
        for sid, (f, sc) in scroll_of.items():
            S[slot, lv, sid] = m.NewIntVar(0, cap, f"sub_{slot}_{lv}_{sid}")
            vs.append(S[slot, lv, sid])
        if vs:
            m.Add(sum(vs) <= sum(x[i.id] for i in members))
            whites = []
            for color in ("red", "green", "blue"):
                need = sum(sc.colors.get(color, 0) * S[slot, lv, sid] for sid, (f, sc) in scroll_of.items())
                have = sum(var for (gs, glv, rid), var in R.items() if gs == slot and glv == lv and data.runes[rid].color == color)
                w = m.NewIntVar(0, 2 * white_per_item, f"white_{slot}_{lv}_{color}")
                whites.append(w)
                m.Add(need <= have + w)
            m.Add(sum(whites) <= white_per_item * sum(vs))
            if cap > 1:
                # two rings share this group: each ring's own pattern may miss at most white_per_item colors
                for sid, (f, sc) in scroll_of.items():
                    used = m.NewBoolVar(f"used_{slot}_{lv}_{sid}")
                    m.Add(S[slot, lv, sid] >= 1).OnlyEnforceIf(used)
                    m.Add(S[slot, lv, sid] == 0).OnlyEnforceIf(used.Not())
                    gaps = []
                    for color, n in sc.colors.items():
                        have = sum(var for (gs, glv, rid), var in R.items() if gs == slot and glv == lv and data.runes[rid].color == color)
                        gap = m.NewIntVar(0, 3, f"gap_{slot}_{lv}_{sid}_{color}")
                        m.Add(gap >= n - have)
                        gaps.append(gap)
                    m.Add(sum(gaps) <= white_per_item).OnlyEnforceIf(used)
    fam_level, fam_used, fam_onehot = {}, {}, {}
    sub_stat: dict[str, list] = {}
    for n, k in asked.items():  # scrolls the player asked for by name: at least that many copies
        ids = [sid for sid, (f, sc) in scroll_of.items() if sc.name.lower() == n.lower()]
        m.Add(sum(var for (slot, lv, sid), var in S.items() if sid in ids) >= k)
    for f in sub_fams:
        total = sum(sc.level * var for (slot, lv, sid), var in S.items() if scroll_of[sid][0] is f
                    for sc in [scroll_of[sid][1]])
        lvl = m.NewIntVar(0, f.max_level, f"lvl_{f.family}")
        m.Add(lvl == total)
        onehot = [m.NewBoolVar(f"lvl_{f.family}_{k}") for k in range(f.max_level + 1)]
        m.AddExactlyOne(onehot)
        m.Add(sum(k * b for k, b in enumerate(onehot)) == lvl)
        fam_level[f.family], fam_used[f.family], fam_onehot[f.family] = lvl, onehot[0].Not(), onehot
        for stat in f.stats:
            sub_stat.setdefault(stat, []).append(sum(f.value(stat, k, req.level) * b for k, b in enumerate(onehot) if k))
        if f.required:  # the player asked for it (Blood Carapace): always at its max level
            m.Add(lvl == f.max_level)
        if f.condition == "light_weapons":  # no off-hand and no two-handed weapon
            heavy = [x[i] for i in x if "SECOND_WEAPON" in by_id[i].slots or "SECOND_WEAPON" in by_id[i].disables]
            if heavy:
                m.Add(sum(heavy) == 0).OnlyEnforceIf(fam_used[f.family])

    # "HP above 90%" and "HP below 50%" can never be true at the same time: use one kind or the other
    high = [fam_used[f.family] for f in sub_fams if f.condition == "hp_above_90"]
    # Blood Carapace turns HP into armor every turn: it is a low-HP build too
    low = [fam_used[f.family] for f in sub_fams if f.condition == "hp_below_50" or f.required]
    if high and low:
        any_low = m.NewBoolVar("sub_low_hp")
        m.AddMaxEquality(any_low, low)
        for b in high:
            m.AddImplication(any_low, b.Not())

    def sub(stat):
        out = sum(sub_stat.get(stat, []))
        if stat in SECONDARY_STATS:
            out += sum(sub_stat.get("mastery_secondary_all", []))
        return out

    extra = active_bonuses(req)

    def gear(stat):  # item stats + runes + sublimations + mount / guild / Haven World bonuses
        return (sum(by_id[i].stats.get(stat, 0) * x[i] for i in x if by_id[i].stats.get(stat)) + rune(stat)
                + extra.get(stat, 0) + sub(stat))

    totals = {
        "ap": 6 + M["major_ap"] + gear("ap"),
        "mp": 3 + bonus.get("mp", 0) + M["major_mp"] + gear("mp"),
        "range": bonus.get("range", 0) + M["major_range"] + gear("range"),
        "wp": 6 + bonus.get("wp", 0) + 2 * M["major_wp"] + gear("wp"),
        "crit": 3 + bonus.get("crit", 0) + P["fort_crit"] + gear("crit"),
        "block": P["fort_block"] + gear("block"),
        "crit_mastery": 4 * P["fort_crit_mastery"] + gear("crit_mastery"),
        "melee": 8 * P["str_melee"] + gear("melee"),
        "distance": 8 * P["str_distance"] + gear("distance"),
        "rear": 6 * P["fort_rear"] + gear("rear"),
        "berserk": 8 * P["fort_berserk"] + gear("berserk"),
    }
    if req.char_class == "eliotrope":  # Eliotrope: +1 MP when range is 2 or more
        eli_mp = m.NewBoolVar("eliotrope_mp")
        m.Add(totals["range"] >= 2).OnlyEnforceIf(eli_mp)
        totals["mp"] = totals["mp"] + eli_mp
    if maximize != "min_crit":
        goal(totals["crit"], req.min_crit, "min_crit")
    if maximize != "min_ap":
        goal(totals["ap"], req.min_ap, "min_ap")
    if maximize != "min_mp":
        goal(totals["mp"], req.min_mp, "min_mp")
    goal(totals["range"], req.min_range, "min_range", zero_counts=True)
    goal(totals["wp"], req.min_wp, "min_wp")
    if req.max_crit is not None and req.max_crit < 100:
        m.Add(totals["crit"] <= req.max_crit)
    # sublimations "if secondary masteries are <= 0" (Ambition, Abandon, Pretension): every secondary mastery <= 0
    for f in sub_fams:
        if f.condition == "no_secondary":
            for stat in ("melee", "distance", "rear", "berserk", *(() if unravel else ("crit_mastery",))):
                m.Add(totals[stat] <= 0).OnlyEnforceIf(fam_used[f.family])
            m.Add(gear("heal_mastery") <= 0).OnlyEnforceIf(fam_used[f.family])

    # --- item conditions (data/manual/item-conditions.json), on the sheet before the fight
    sheet = {
        "crit": totals["crit"] - bonus.get("crit", 0),
        "ap": totals["ap"],
        "mp": totals["mp"] - bonus.get("mp", 0),
        "range": totals["range"] - bonus.get("range", 0),
        "wp": totals["wp"],
        "block": totals["block"],
        "distance": totals["distance"],
        "lock": gear("lock") + 6 * P["agi_lock"] + 4 * P["agi_lock_dodge"],
        "dodge": gear("dodge") + 6 * P["agi_dodge"] + 4 * P["agi_lock_dodge"],
        "fow": gear("fow") + P["agi_fow"],
    }
    goal(sheet["lock"], req.min_lock, "min_lock")
    goal(sheet["dodge"], req.min_dodge, "min_dodge")
    goal(totals["block"], req.min_block, "min_block")
    goal(gear("initiative") + 4 * P["agi_initiative"], req.min_initiative, "min_initiative")
    conds = item_conditions()
    for group in conds.one_of_groups:
        in_x = [x[i] for i in group if i in x]
        if len(in_x) > 1:
            m.Add(sum(in_x) <= 1)
    for iid, c in conds.per_item.items():
        if iid not in x:
            continue
        for family in c["requires"]:
            m.Add(sum(x[j] for j in family if j in x) >= x[iid])
        for stat, v in c["max"].items():
            m.Add(sheet[stat] <= v).OnlyEnforceIf(x[iid])
        for stat, v in c["min"].items():
            m.Add(sheet[stat] >= v).OnlyEnforceIf(x[iid])

    # --- random-element stats: assign each to the best elements
    choice_vars: dict[int, list] = {}  # item -> [(kind, value, n, {element: var or True})]: which elements to set in game

    def spread(entries_of, targets, prefix):
        contrib = {e: [] for e in targets}
        kind = "res" if prefix == "r" else "mastery"
        for iid in x:
            for idx, (value, n) in enumerate(entries_of(by_id[iid])):
                if n >= len(targets):
                    for e in targets:
                        contrib[e].append(value * x[iid])
                    choice_vars.setdefault(iid, []).append((kind, value, n, {e: True for e in targets}))
                else:
                    picks = {e: m.NewBoolVar(f"{prefix}{iid}_{idx}_{e}") for e in targets}
                    choice_vars.setdefault(iid, []).append((kind, value, n, picks))
                    m.Add(sum(picks.values()) == n * x[iid])
                    for e in targets:
                        m.Add(picks[e] <= x[iid])
                        contrib[e].append(value * picks[e])
        return contrib

    res_rand = spread(lambda it: it.random_res, list(ELEMENTS), "r")
    mas_rand = spread(lambda it: it.random_mastery, elements, "m")

    need_flat = flat_for_percent(req.min_res)
    res = {}
    for e in ELEMENTS:
        res[e] = gear("res_all") + gear(f"res_{e}") + 10 * P["int_res"] + 50 * M["major_res"] + sum(res_rand[e])
        if maximize != "min_res":
            want = max(req.min_res, int((req.min_res_el or {}).get(e, 0)))
            goal(res[e], flat_for_percent(want) if want else -10000, "min_res")
    lowest_res = m.NewIntVar(-10000, 100000, "lowest_res")
    for e in ELEMENTS:
        m.Add(lowest_res <= res[e])

    mastery = {}
    em_points = 5 * P["str_em"] + 20 * M["major_mp"] + 40 * M["major_range"] + 40 * M["major_indirect"]
    if unravel:  # Unraveling: critical mastery becomes elemental mastery (needs 40% crit)
        m.Add(totals["crit"] >= UNRAVELING_MIN_CRIT)
        em_points = em_points + totals["crit_mastery"]
    for e in elements:
        mastery[e] = gear("mastery_all") + gear(f"mastery_{e}") + em_points + sum(mas_rand[e])
    weakest = m.NewIntVar(-10000, 100000, "weakest")
    picked = {}
    if n_free == 0:
        # no element: only Elemental Mastery that works in every element counts
        mastery["any"] = gear("mastery_all") + em_points
        m.Add(weakest <= mastery["any"])
    else:
        for e in elements:
            m.Add(weakest <= mastery[e])

    focus = focus_of(req)
    crit_weight = _crit_weight(req)
    hp = 50 + 10 * req.level + bonus.get("hp_per_level", 0) * req.level + 20 * P["str_hp"] + gear("hp")
    # damage inflicted (Major point, Neutrality, Swiftness...) is worth real mastery: see di_worth
    damage_inflicted = 10 * M["major_damage"] + sub("di")
    objective = (100 * weakest + (0 if unravel else crit_weight) * totals["crit_mastery"]
                 + di_worth(req.level) * damage_inflicted)
    for f in focus:
        if f != "crit":
            objective += 100 * totals[SEC_STAT[f]]
    damage_mastery = weakest + sum(totals[SEC_STAT[f]] for f in focus if not (unravel and f == "crit"))
    if maximize != "min_mastery" and req.min_mastery:
        goal(damage_mastery, req.min_mastery, "min_mastery")
    if maximize == "min_mastery":
        m.Maximize(damage_mastery)
    elif maximize == "min_crit":
        m.Maximize(totals["crit"])
    elif maximize == "min_res":
        m.Maximize(lowest_res)
    elif maximize in ("min_ap", "min_mp"):
        m.Maximize(totals[maximize[4:]])
    else:
        # tie-breakers, far below 100 per point of mastery: leftover Intelligence goes to % HP, leftover
        # Fortune to critical mastery; Agility is only spent when a condition needs it (the rest is shown as free)
        # Ground rule: every point is spent. Goals come first, then mastery (the objective); whatever still can't
        # become mastery goes to the most useful stat of its category. These weights are tiny next to 100 per
        # point of mastery, so they never cost mastery:
        #   Intelligence -> % HP, Fortune -> critical mastery, Agility -> initiative (up to its 20 cap), then lock + dodge,
        #   Major -> AP, then resistance, then WP
        spare_agility = 3 * P["agi_initiative"] + 2 * P["agi_lock_dodge"] + P["agi_dodge"] + P["agi_lock"]
        spare_major = 300 * M["major_ap"] + 100 * M["major_res"] + 50 * M["major_wp"]
        main_objective = objective + hp + 50 * P["int_hp"] + 10 * P["fort_crit_mastery"] + spare_major + spare_agility
        # sublimations are optional: each scroll costs a little, so one is only placed when it actually helps
        # (a goal, or mastery). Without this, scrolls that add nothing useful (e.g. crit above the goal) could be placed.
        # an empty sublimation spot is worth something too: the player can add a damage-inflicted sublimation by hand
        # later. So a scroll is only placed when it is worth at least scroll_min_worth mastery (or reaches a goal).
        main_objective -= (100 * scroll_min_worth(req.level) + 20) * sum(S.values())
        if soft and shortfall:
            # closest build, in two steps: first get as close to the goals as possible, then the best build at that distance
            penalty = sum(SHORTFALL_WEIGHT[n] * var for n, var in shortfall)
            m.Minimize(penalty)
            first = cp_model.CpSolver()
            first.parameters.max_time_in_seconds = req.time_limit
            first.parameters.num_workers = req.workers
            if first.Solve(m) in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                m.Add(penalty <= int(first.ObjectiveValue()))
                for var in [*x.values(), *P.values(), *M.values()]:
                    m.AddHint(var, first.Value(var))
        m.Maximize(main_objective)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = req.time_limit
    solver.parameters.num_workers = req.workers
    if sub_fams and not exact:
        # keep the last good gear sets found on the way to the best one (for the exact sublimation step)
        try:
            solver.parameters.solution_pool_size = 32  # many share the same gear; distinct sets are kept below
            solver.parameters.fill_additional_solutions_in_response = True
        except (AttributeError, ValueError):  # older OR-Tools: no pool, only the best set is checked
            pass
    status = solver.Solve(m)
    seen_sets: list[set[int]] = []
    if sub_fams and not exact and status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        try:
            for sol in solver.ResponseProto().additional_solutions:
                ids = {i for i, var in x.items() if sol.values[var.Index()]}
                if ids not in seen_sets:
                    seen_sets.append(ids)
        except (AttributeError, IndexError):
            pass
    status_name = solver.StatusName(status)

    if status == cp_model.UNKNOWN and retry and not maximize and req.time_limit < MAX_TIME:
        # ran out of time before finding any set: that is not "impossible" - search again with more time
        again = solve(Request(**dict(req.__dict__, time_limit=min(MAX_TIME, req.time_limit * 3))), with_tradeoffs, soft)
        again["seconds"] = round(time.time() - t0, 1)
        return again
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        if with_tradeoffs and not soft and not maximize and status == cp_model.INFEASIBLE:
            closest = solve(req, with_tradeoffs=False, soft=True)
            if closest.get("ok"):
                closest["closest"] = True
                closest["missed"] = _missed_goals(req, closest["stats"])
                closest["seconds"] = round(time.time() - t0, 1)
                return closest
        return {
            "ok": False,
            "status": status_name,
            "message": ("No gear set meets all these goals at this level." if status == cp_model.INFEASIBLE
                        else "The search ran out of time before finding a set. Try again, or loosen a goal."),
            "tradeoffs": [],
            "seconds": round(time.time() - t0, 1),
        }

    v = solver.Value
    if maximize:
        if maximize == "min_mastery":
            return {"ok": True, "best": v(damage_mastery)}
        best = v(lowest_res) if maximize == "min_res" else v(totals[maximize[4:]] if maximize != "min_crit" else totals["crit"])
        return {"ok": True, "best": int(resistance_percent(best)) if maximize == "min_res" else best}
    chosen = [by_id[i] for i in x if v(x[i])]
    sheet_val = {k: v(e) if not isinstance(e, int) else e for k, e in sheet.items()}
    broken = check_build(chosen, req.level, req.epic_sublimation, req.relic_sublimation) + check_conditions(chosen, sheet_val, req.char_class)
    if broken:
        return {"ok": False, "status": "RULE_BROKEN", "message": "The found build breaks a game rule; not shown.",
                "broken": broken, "tradeoffs": [], "seconds": round(time.time() - t0, 1)}
    slot_of = _assign_slots(chosen)
    if sub_fams and not exact:
        # Step 2: place each sublimation exactly (each item's runes must carry its scroll's colors). Step 1 is
        # optimistic about colors, so its favourite gear set is not always the best once scrolls are placed for real.
        # So: collect the next few gear sets step 1 likes (a couple of seconds each), pool all their items, and
        # place the scrolls exactly over that pool, which can also mix items from different sets.
        pool = {it.id for it in chosen}
        for ids in seen_sets[:GEAR_TRIES]:  # other good gear sets step 1 found on its way to the best one
            pool |= ids
        best = solve(Request(**dict(req.__dict__, only_items=sorted(pool))), with_tradeoffs=False, soft=soft, retry=False)
        if not best.get("ok"):  # pool too hard in the time: fall back to the first gear set alone
            ids = [it.id for it in chosen]
            best = solve(Request(**dict(req.__dict__, only_items=ids, locked=ids)), with_tradeoffs=False, soft=soft)
        if best.get("ok"):
            best["seconds"] = round(time.time() - t0, 1)
            best["candidates"] = len(items)
            best["gearPool"] = len(pool)
            if best.get("status") == "OPTIMAL":
                best["status"] = "FEASIBLE"  # best among the gear sets compared: not proven over every item
            best["request"] = dict(best["request"], only_items=None, locked=req.locked)
            return best
    sub_plan = _sub_plan(chosen, {k: v(var) for k, var in S.items()}, scroll_of, data, per_item)
    rune_plan = _rune_plan(chosen, slot_of, {k: v(var) for k, var in R.items()}, data, per_item,
                           {iid: p["pattern"] for iid, p in sub_plan.items()})
    sub_levels = {fam: v(var) for fam, var in fam_level.items() if v(var)}
    def sub_value(stat):  # what normal sublimations add to one stat in this build
        has = sub_stat.get(stat) or (stat in SECONDARY_STATS and sub_stat.get("mastery_secondary_all"))
        return v(sub(stat)) if has else 0
    hp_val = v(hp)
    hp_val = int(hp_val * (1 + 0.04 * v(P["int_hp"]) + sub_value("hp_percent") / 100))  # % HP, applied after
    stats = {s: v(e) if not isinstance(e, int) else e for s, e in totals.items()}
    res_flat = {e: v(res[e]) for e in ELEMENTS}
    return {
        "ok": True,
        "status": status_name,
        "seconds": round(time.time() - t0, 1),
        "candidates": len(items),
        "request": req.__dict__,
        "items": [{"slot": slot_of[it.id], **it.public(), "conditions": condition_text(it.id), "runes": rune_plan.get(it.id, []), "sublimation": sub_plan.get(it.id),
                   "choices": [{"kind": kind, "value": value, "n": n,
                                "elements": [e for e, var in picks.items() if var is True or v(var)]}
                               for kind, value, n, picks in choice_vars.get(it.id, [])]} for it in chosen],
        "points": {name: v(var) for name, var in P.items()},
        "majors": [name for name, var in M.items() if v(var)],
        "pointsAvailable": pts,
        "characteristics": _sheet_guide({name: v(var) for name, var in P.items()}, [n for n, var in M.items() if v(var)], pts),
        "stats": {
            **stats,
            **({"crit_mastery": 0, "critMasteryConverted": stats["crit_mastery"]} if unravel else {}),
            "hp": hp_val,
            "mastery": ({"any": v(mastery["any"])} if n_free == 0 else
                        {e: v(mastery[e]) for e in elements}),
            "damageMastery": v(damage_mastery),
            "resFlat": res_flat,
            # the game rounds resistance % down (wakfucalc formulas page)
            "resPercent": {e: int(resistance_percent(res_flat[e]) + 1e-9) for e in ELEMENTS},
            **_extra_stats(chosen, rune_plan, {name: v(var) for name, var in P.items()},
                           [n for n, var in M.items() if v(var)], extra, sub_value),
            "masteryAll": {e: v(mastery[e]) if e in mastery else
                           _tot(chosen, rune_plan, "mastery_all", extra) + _tot(chosen, rune_plan, f"mastery_{e}") + v(em_points)
                           + sub_value("mastery_all")
                           for e in ELEMENTS},
            "elementsPlayed": [] if n_free == 0 else list(elements),
        },
        # items that could still take a sublimation the player adds by hand (e.g. a damage-inflicted one)
        "freeSubSpots": [slot_of[it.id] for it in chosen
                         if it.sockets > 0 and it.id not in sub_plan and slot_of[it.id] != "PET"] if sub_fams else [],
        "normalSublimations": [
            {"family": f.family, "level": sub_levels[f.family], "maxLevel": f.max_level, "condition": f.condition,
             "effects": {stat: f.value(stat, sub_levels[f.family], req.level) for stat in f.stats}}
            for f in sub_fams if f.family in sub_levels],
        "bonusesOn": req.bonuses if req.bonuses is not None else [b["id"] for b in bonus_list() if b.get("default")],
        "rulesChecked": True,
        "objective": solver.ObjectiveValue(),
        "notCounted": ["epic / relic sublimation effects"],
    }


# solver point variables -> option ids in data/manual/characteristics.json
POINT_OPTIONS = {
    "int_res": ("intelligence", "elemental_resistance"), "int_hp": ("intelligence", "hp_percent"),
    "str_em": ("strength", "elemental_mastery"), "str_melee": ("strength", "melee_mastery"),
    "str_distance": ("strength", "distance_mastery"), "str_hp": ("strength", "hp"),
    "agi_lock": ("agility", "lock"), "agi_dodge": ("agility", "dodge"), "agi_initiative": ("agility", "initiative"),
    "agi_lock_dodge": ("agility", "lock_and_dodge"), "agi_fow": ("agility", "force_of_will"),
    "fort_crit": ("fortune", "critical_hit_percent"), "fort_block": ("fortune", "block_percent"),
    "fort_crit_mastery": ("fortune", "critical_mastery"), "fort_rear": ("fortune", "rear_mastery"),
    "fort_berserk": ("fortune", "berserk_mastery"),
}
MAJOR_OPTIONS = {"major_ap": "ap", "major_mp": "mp_and_damage", "major_range": "range_and_damage", "major_wp": "wp",
                 "major_damage": "damage_inflicted_percent", "major_res": "elemental_resistance",
                 "major_indirect": "indirect_damage"}


def _sheet_guide(points: dict[str, int], majors: list[str], pts: dict[str, int]) -> dict:
    """Every characteristic option, as in the game's sheet, with the points this build puts in it."""
    cats = get_data().characteristics["categories"]
    chosen = {POINT_OPTIONS[k]: n for k, n in points.items() if k in POINT_OPTIONS}
    out = {}
    for cat in ("intelligence", "strength", "agility", "fortune"):
        options = [{"id": o["id"], "points": chosen.get((cat, o["id"]), 0), "max": o["maxPoints"], "perPoint": o["perPoint"],
                    "total": chosen.get((cat, o["id"]), 0) * o["perPoint"]} for o in cats[cat]]
        used = sum(o["points"] for o in options)
        out[cat] = {"available": pts[cat], "used": used, "options": options}
    on = {MAJOR_OPTIONS[m] for m in majors}
    out["major"] = {"available": pts["major"], "used": len(on),
                    "options": [{"id": o["id"], "on": o["id"] in on, "gives": o["gives"]} for o in cats["major"]]}
    return out


GEAR_TRIES = 4  # good gear sets (found on the way to the best) pooled for the exact sublimation placement
MAX_TIME = 72.0  # seconds: a search that finds nothing in time is retried with 3x the time, up to this


def scroll_min_worth(level: int = 200) -> int:
    """Mastery a scroll must add to be worth a sublimation spot. scrollMinWorth is for level 200 and scales with
    the level (20 at level 50, 98 at 245), since every sublimation gives less at low level."""
    from .sublimations import MODEL_FILE
    at_200 = int(json.loads(MODEL_FILE.read_text(encoding="utf-8")).get("scrollMinWorth", 0))
    return round(at_200 * level / 200)


def white_sockets_default() -> int:
    from .gamedata import DATA, load
    return int(load(DATA / "manual" / "runes.json")["planning"].get("whiteSocketsPerItem", 1))


def rune_sockets() -> int:
    from .gamedata import DATA, load
    return load(DATA / "manual" / "runes.json")["planning"]["socketsPerItem"]


def _group_of(it: Item, data) -> tuple[str, int]:
    return ("LEFT_HAND" if "LEFT_HAND" in it.slots else it.slots[0]), data.runes[next(iter(data.runes))].level_for(it.level)


def _sub_plan(chosen: list[Item], placed: dict, scroll_of: dict, data, per_item: int) -> dict[int, dict]:
    """Give each (slot, rune level) group's sublimations to its chosen items, one per item."""
    left = {k: n for k, n in placed.items() if n}
    plan: dict[int, dict] = {}
    for it in chosen:
        if min(it.sockets, per_item) <= 0:
            continue
        g = _group_of(it, data)
        for (slot, lv, sid), n in sorted(left.items()):
            if (slot, lv) == g and n > 0:
                left[slot, lv, sid] -= 1
                f, sc = scroll_of[sid]
                plan[it.id] = {"id": sid, "name": sc.name, "family": f.family, "level": sc.level, "pattern": sc.pattern}
                break
    return plan


def _rune_plan(chosen: list[Item], slot_of: dict, counts: dict, data, per_item: int,
               needs: dict[int, list[str]] | None = None) -> dict[int, list[dict]]:
    """Try both orders of the two rings (they share runes) and keep the plan with the fewest white sockets per item."""
    rings = [i for i, it in enumerate(chosen) if "LEFT_HAND" in it.slots]
    orders = [chosen]
    if len(rings) == 2:
        swapped = list(chosen)
        swapped[rings[0]], swapped[rings[1]] = swapped[rings[1]], swapped[rings[0]]
        orders.append(swapped)
    plans = [_rune_plan_once(order, slot_of, counts, data, per_item, needs) for order in orders]
    return min(plans, key=lambda pl: max([sum(r["count"] for r in runes if r.get("white")) for runes in pl.values()] or [0]))


def _rune_plan_once(chosen: list[Item], slot_of: dict, counts: dict, data, per_item: int,
                    needs: dict[int, list[str]] | None = None) -> dict[int, list[dict]]:
    """Hand the (slot, rune level) rune counts out to the chosen items (two rings share their group).
    Every item with a sublimation first gets runes of the colors its pattern needs (all items before any filler,
    so the two rings share fairly); what a pattern still misses goes in white sockets."""
    left = dict(counts)
    items = [it for it in chosen if min(it.sockets, per_item) > 0]
    want = {it.id: {} for it in items}
    for it in items:
        for c in (needs or {}).get(it.id, []):
            want[it.id][c] = want[it.id].get(c, 0) + 1
    free = {it.id: per_item for it in items}
    taken: dict[int, dict[int, int]] = {it.id: {} for it in items}
    for first_pass in (True, False):
        for it in items:
            g = _group_of(it, data)
            for (slot, glv, rid), n in sorted(left.items()):
                if (slot, glv) != g or n <= 0 or free[it.id] <= 0:
                    continue
                color = data.runes[rid].color
                take = min(n, free[it.id], want[it.id].get(color, 0)) if first_pass else min(n, free[it.id])
                if take <= 0:
                    continue
                if first_pass:
                    want[it.id][color] -= take
                left[slot, glv, rid] -= take
                free[it.id] -= take
                taken[it.id][rid] = taken[it.id].get(rid, 0) + take
    plan: dict[int, list[dict]] = {}
    for it in items:
        own = slot_of[it.id]
        pattern = (needs or {}).get(it.id, [])
        # pattern colors this item's runes don't cover go in white sockets, holding runes not needed for the pattern
        missing = sum(max(0, n) for n in want[it.id].values())
        spare = {}
        for c in ("red", "green", "blue"):
            got = sum(t for rid, t in taken[it.id].items() if data.runes[rid].color == c)
            spare[c] = max(0, got - pattern.count(c))
        for rid, take in taken[it.id].items():
            r = data.runes[rid]
            white = min(missing, take, spare[r.color])
            missing -= white
            spare[r.color] -= white
            base = {"id": rid, "names": r.names, "stat": r.stat, "value": r.value(it.level, own),
                    "level": r.level_for(it.level), "doubled": r.doubled(own)}
            if take - white:
                plan.setdefault(it.id, []).append({**base, "color": r.color, "count": take - white})
            if white:
                plan.setdefault(it.id, []).append({**base, "color": "white", "count": white, "white": True})
    return plan


def _best_element_set(req: Request, with_tradeoffs: bool, soft: bool) -> dict:
    """'2 elements' without naming them: solve every combination of that many elements (in parallel) and keep the best."""
    from concurrent.futures import ThreadPoolExecutor
    from itertools import combinations

    t0 = time.time()
    # only the class's own elements (a Sram has no Earth spells); all four when the class data has none
    own = [e for e in ELEMENTS if e in (get_data().classes["classes"].get(req.char_class, {}).get("elements") or ELEMENTS)]
    if len(own) < req.element_count:
        own = list(ELEMENTS)
    subsets = [list(c) for c in combinations(own, req.element_count)]
    import os

    # step 1: every combination at once, sharing the CPU; step 2: the winner again with the whole CPU
    share = max(1, (os.cpu_count() or 2) // len(subsets))
    trials = [Request(**dict(req.__dict__, elements=sub, element_count=None, workers=share,
                             time_limit=max(2.0, req.time_limit / 2))) for sub in subsets]
    with ThreadPoolExecutor(max_workers=len(trials)) as pool:
        results = list(pool.map(lambda r: solve(r, with_tradeoffs=with_tradeoffs, soft=soft), trials))
    ok = [r for r in results if r.get("ok")]
    if not ok:
        out = results[0]
        out["seconds"] = round(time.time() - t0, 1)
        return out

    def rank(r):  # builds that meet every goal first, then fewest missed goals, then the best score
        return (not r.get("closest"), -len(r.get("missed", [])), r.get("objective", 0))

    best = max(ok, key=rank)
    if best.get("status") != "OPTIMAL":
        again = solve(Request(**dict(req.__dict__, elements=best["request"]["elements"], element_count=None)),
                      with_tradeoffs=with_tradeoffs, soft=soft)
        if again.get("ok") and rank(again) >= rank(best):
            best = again
    best["request"] = dict(best["request"], element_count=req.element_count)
    best["seconds"] = round(time.time() - t0, 1)
    best["elementSetsTried"] = len(subsets)
    return best


def bonus_list() -> list[dict]:
    from .gamedata import DATA, load
    return load(DATA / "manual" / "bonuses.json")["bonuses"]


def active_bonuses(req) -> dict[str, int]:
    """Summed stats of the bonuses switched on (mount, guild, Haven World)."""
    on = req.bonuses if req.bonuses is not None else [b["id"] for b in bonus_list() if b.get("default")]
    out: dict[str, int] = {}
    for b in bonus_list():
        if b["id"] in on:
            for stat, val in b["stats"].items():
                out[stat] = out.get(stat, 0) + val
    return out


def _tot(chosen: list[Item], rune_plan: dict, stat: str, extra: dict | None = None) -> int:
    """Item stats + runes (+ active bonuses) for one stat."""
    return (sum(it.stats.get(stat, 0) for it in chosen) + (extra or {}).get(stat, 0)
            + sum(r["count"] * r["value"] for plan in rune_plan.values() for r in plan if r["stat"] == stat))


def _extra_stats(chosen: list[Item], rune_plan: dict, pts: dict, majors: list[str], extra: dict | None = None,
                 sub_value=lambda stat: 0) -> dict:
    """Sheet stats the solver doesn't optimise but the player wants to see (normal sublimations included)."""
    t = lambda stat: _tot(chosen, rune_plan, stat, extra) + sub_value(stat)  # noqa: E731
    return {
        "lock": t("lock") + 6 * pts["agi_lock"] + 4 * pts["agi_lock_dodge"],
        "dodge": t("dodge") + 6 * pts["agi_dodge"] + 4 * pts["agi_lock_dodge"],
        "initiative": t("initiative") + 4 * pts["agi_initiative"],
        "fow": t("fow") + pts["agi_fow"],
        "heal_mastery": t("heal_mastery"),
        "crit_res": t("crit_res"),
        "rear_res": t("rear_res"),
        "armor_given": t("armor_given"),
        "armor_received": t("armor_received"),
        "damage_inflicted": (10 if "major_damage" in majors else 0) + sub_value("di"),
        "indirect_damage": t("indirect_damage") + (10 if "major_indirect" in majors else 0),
    }


def _missed_goals(req: Request, st: dict) -> list[dict]:
    """Goals the (closest) build does not reach: asked vs reached."""
    got = {"min_crit": st["crit"], "min_ap": st["ap"], "min_mp": st["mp"], "min_range": st["range"], "min_wp": st["wp"],
           "min_lock": st["lock"], "min_dodge": st["dodge"], "min_block": st["block"], "min_initiative": st["initiative"],
           "min_res": int(min(st["resPercent"].values())), "min_mastery": st["damageMastery"]}
    out = [{"goal": g, "asked": getattr(req, g), "got": got[g]} for g in got if getattr(req, g) and got[g] < getattr(req, g)]
    for e, want in (req.min_res_el or {}).items():
        if want > max(req.min_res, 0) and st["resPercent"].get(e, 0) < want:
            out.append({"goal": f"min_res_{e}", "asked": want, "got": int(st["resPercent"][e])})
    return out


def _assign_slots(chosen: list[Item]) -> dict[int, str]:
    out, ring_slots = {}, ["LEFT_HAND", "RIGHT_HAND"]
    for it in chosen:
        if "LEFT_HAND" in it.slots:
            out[it.id] = ring_slots.pop(0)
        else:
            out[it.id] = it.slots[0]
    return out


def _tradeoffs(req: Request) -> list[dict]:
    """When goals can't all be met, show the best you can get for each goal if the others stay."""
    tips = []
    for goal, label in (("min_crit", "critical hit"), ("min_res", "resistance"), ("min_ap", "AP"), ("min_mp", "MP"),
                        ("min_mastery", "mastery")):
        if not getattr(req, goal):
            continue
        trial = Request(**dict(req.__dict__, time_limit=4.0))
        out = solve(trial, with_tradeoffs=False, maximize=goal)
        if out["ok"]:
            tips.append({"goal": goal, "label": label, "asked": getattr(req, goal), "best": out["best"]})
    return tips
