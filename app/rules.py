"""Game rules: loaded from data/manual/game-rules.json and checked against every build.

The solver is built to obey these rules already. check_build() is a second, independent
check: if a build ever breaks a rule (a solver bug, a locked item, a hand-made build later),
it is caught here instead of being shown as valid.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .gamedata import Item, get_data

RULES_FILE = Path(__file__).resolve().parent.parent / "data" / "manual" / "game-rules.json"


@lru_cache(maxsize=1)
def load_rules() -> dict[str, dict]:
    data = json.loads(RULES_FILE.read_text(encoding="utf-8"))
    return {r["id"]: r for r in data["rules"]}


def param(rule_id: str, name: str, default=None):
    return load_rules().get(rule_id, {}).get("params", {}).get(name, default)


def public_rules(lang: str = "en") -> list[dict]:
    return [
        {"id": r["id"], "status": r["status"], "text": r["text"].get(lang) or r["text"]["en"]}
        for r in load_rules().values()
    ]


def check_build(items: list[Item], level: int, epic_sublimation: int | None = None,
                relic_sublimation: int | None = None) -> list[dict]:
    """Return one entry per broken rule: {"rule": id, "detail": text}. Empty list = valid build."""
    broken: list[dict] = []

    def fail(rule_id: str, detail: str) -> None:
        if load_rules().get(rule_id, {}).get("status") == "enforced":
            broken.append({"rule": rule_id, "detail": detail})

    def name(it: Item) -> str:
        return it.names.get("en") or str(it.id)

    for it in items:
        if it.level > level:
            fail("item-level", f"{name(it)} is level {it.level}, character is {level}")

    rings = [it for it in items if "LEFT_HAND" in it.slots]
    others = [it for it in items if "LEFT_HAND" not in it.slots]
    if len(rings) > 2:
        fail("one-item-per-slot", f"{len(rings)} rings")
    taken: dict[str, str] = {}
    for it in others:
        slot = it.slots[0]
        if slot in taken:
            fail("one-item-per-slot", f"{name(it)} and {taken[slot]} both in {slot}")
        taken[slot] = name(it)
    ring_names = [name(it) for it in rings if it.id not in item_conditions().ring_not_unique]
    if len(set(ring_names)) < len(ring_names):
        fail("rings-different", f"two copies of {ring_names[0]}")

    if any("SECOND_WEAPON" in it.disables for it in items) and "SECOND_WEAPON" in taken:
        fail("two-handed", f"two-handed weapon with off-hand {taken['SECOND_WEAPON']}")

    epics = [it for it in items if it.is_epic]
    relics = [it for it in items if it.is_relic]
    if len(epics) > param("max-epic-items", "max", 1):
        fail("max-epic-items", ", ".join(map(name, epics)))
    if len(relics) > param("max-relic-items", "max", 1):
        fail("max-relic-items", ", ".join(map(name, relics)))

    kinds = {s["id"]: s["type"] for s in get_data().sublimations}
    for kind, sid, holders in (("epic", epic_sublimation, epics), ("relic", relic_sublimation, relics)):
        if not sid:
            continue
        if kinds.get(sid) != kind:
            fail("sublimation-kind", f"sublimation {sid} is not {'an' if kind == 'epic' else 'a'} {kind} sublimation")
        if not holders:
            fail(f"{kind}-sublimation-on-{kind}-item", f"{kind} sublimation chosen but no {kind} item")

    return broken


# --- conditions of single items (data/manual/item-conditions.json)
CONDITIONS_FILE = RULES_FILE.parent / "item-conditions.json"
SHEET_STATS = ("crit", "ap", "mp", "range", "wp", "block", "lock", "dodge", "fow", "distance")


@dataclass
class Conditions:
    per_item: dict[int, dict]          # id -> {"requires": [[ids]], "max": {}, "min": {}, "classes": [], "player": str, "text": [str]}
    one_of_groups: list[list[int]]     # at most one item of each group
    ring_not_unique: set[int]


@lru_cache(maxsize=1)
def item_conditions() -> Conditions:
    data = get_data()
    raw = json.loads(CONDITIONS_FILE.read_text(encoding="utf-8"))
    by_name: dict[str, list[int]] = {}
    for it in data.items.values():
        by_name.setdefault(it.names.get("en", ""), []).append(it.id)
    per: dict[int, dict] = {}
    groups: list[list[int]] = []
    not_unique: set[int] = set()

    def entry(iid: int) -> dict:
        return per.setdefault(iid, {"requires": [], "max": {}, "min": {}, "classes": [], "player": "", "text": []})

    for cond in raw["conditions"]:
        ids = [i for n in cond["items"] for i in by_name.get(n, []) if data.items[i].level >= cond.get("fromLevel", 0)]
        if cond.get("onlyOneOf"):
            groups.append(ids)
            continue
        for iid in ids:
            if cond.get("ringNotUnique"):
                not_unique.add(iid)
                continue
            e = entry(iid)
            if cond.get("requiresItem"):
                e["requires"].append([j for n in cond["requiresItem"] for j in by_name.get(n, [])])
                e["text"].append("needs " + " or ".join(cond["requiresItem"]))
            for stat, v in (cond.get("statMax") or {}).items():
                e["max"][stat] = min(v, e["max"].get(stat, v))
            for stat, v in (cond.get("statMin") or {}).items():
                e["min"][stat] = max(v, e["min"].get(stat, v))
            if cond.get("classOnly"):
                e["classes"] += cond["classOnly"]
                e["text"].append("only " + ", ".join(cond["classOnly"]))
            if cond.get("playerCondition"):
                e["player"] = cond["playerCondition"]
                e["text"].append(cond["playerCondition"])
    floor = next((g for g in raw.get("general", []) if g["id"] == "negative-crit-floor"), None)
    if floor:
        v = floor["statMin"]["crit"]
        for it in data.items.values():
            if it.stats.get("crit", 0) < 0:
                e = entry(it.id)
                e["min"]["crit"] = max(v, e["min"].get("crit", v))
    for e in per.values():
        for stat in sorted(set(e["min"]) | set(e["max"])):
            lo, hi = e["min"].get(stat), e["max"].get(stat)
            e["text"].append(f"{stat} {lo}" if lo == hi else f"{stat} {lo} to {hi}" if lo is not None and hi is not None
                             else f"{stat} {lo} or more" if lo is not None else f"{stat} {hi} or less")
    return Conditions(per, groups, not_unique)


def condition_text(item_id: int) -> list[str]:
    return item_conditions().per_item.get(item_id, {}).get("text", [])


def check_conditions(items: list[Item], sheet: dict[str, int] | None = None, char_class: str | None = None) -> list[dict]:
    """Broken item conditions. sheet = character-sheet stats before the fight (optional)."""
    broken = []
    conds = item_conditions()
    ids = {it.id for it in items}
    for group in conds.one_of_groups:
        if len(ids & set(group)) > 1:
            broken.append({"rule": "item-conditions", "detail": "only one of " + ", ".join(
                get_data().items[i].names.get("en", str(i)) for i in ids & set(group))})
    for it in items:
        c = conds.per_item.get(it.id)
        if not c:
            continue
        name = it.names.get("en") or str(it.id)
        for family in c["requires"]:
            if not ids & set(family):
                need = get_data().items[family[0]].names.get("en") if family else "?"
                broken.append({"rule": "item-conditions", "detail": f"{name} needs {need}"})
        if char_class and c["classes"] and char_class not in c["classes"]:
            broken.append({"rule": "item-conditions", "detail": f"{name} is only for {', '.join(c['classes'])}"})
        if sheet:
            for stat, v in c["max"].items():
                if sheet.get(stat, 0) > v:
                    broken.append({"rule": "item-conditions", "detail": f"{name} needs {stat} at most {v} (has {sheet[stat]})"})
            for stat, v in c["min"].items():
                if sheet.get(stat, 0) < v:
                    broken.append({"rule": "item-conditions", "detail": f"{name} needs {stat} at least {v} (has {sheet[stat]})"})
    return broken
