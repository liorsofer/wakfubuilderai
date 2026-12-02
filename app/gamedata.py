"""Load the repo's data/ folder into clean, builder-friendly tables.

Everything here is read once at startup and kept in memory.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
LANGS = ("en", "fr", "es")
ELEMENTS = ("fire", "water", "earth", "air")

RARITY = {0: "common", 1: "unusual", 2: "rare", 3: "mythical", 4: "legendary", 5: "relic", 6: "souvenir", 7: "epic"}
PROP_RELIC, PROP_EPIC, PROP_SHOP, PROP_QUEST, PROP_HIDDEN = 8, 12, 7, 21, 24

# Equipment slots, in the order the UI draws them.
SLOTS = (
    "HEAD", "NECK", "CHEST", "BACK", "SHOULDERS", "BELT", "LEGS",
    "LEFT_HAND", "RIGHT_HAND", "FIRST_WEAPON", "SECOND_WEAPON", "ACCESSORY", "PET",
)
# Item types the builder uses. Mounts are a flat bonus (data/manual/bonuses.json); costumes, tools and
# torches are left out. Pets (582) scale with pet level; Lucky Charms (849) share the pet slot.
PET_TYPE, CHARM_TYPE = 582, 849
BUILD_TYPES = {101, 103, 108, 110, 111, 112, 113, 114, 115, 117, 119, 120, 132, 133, 134, 136, 138, 189, 223, 253, 254, 646,
               PET_TYPE, CHARM_TYPE}

PET_LEVEL = 50  # pets are counted at max level (data/manual/bonuses.json)

# actionId -> (stat, sign). Stats with an element suffix are per element.
ACTIONS: dict[int, tuple[str, int]] = {
    20: ("hp", 1), 21: ("hp", -1),
    31: ("ap", 1), 56: ("ap", -1),
    41: ("mp", 1), 57: ("mp", -1),
    191: ("wp", 1), 193: ("wp", 1), 192: ("wp", -1),
    160: ("range", 1), 161: ("range", -1),
    150: ("crit", 1), 168: ("crit", -1),
    875: ("block", 1), 876: ("block", -1),
    120: ("mastery_all", 1), 130: ("mastery_all", -1),
    122: ("mastery_fire", 1), 132: ("mastery_fire", -1),
    123: ("mastery_earth", 1), 124: ("mastery_water", 1), 125: ("mastery_air", 1),
    80: ("res_all", 1), 90: ("res_all", -1), 100: ("res_all", -1),
    82: ("res_fire", 1), 97: ("res_fire", -1),
    83: ("res_water", 1), 98: ("res_water", -1),
    84: ("res_earth", 1), 96: ("res_earth", -1),
    85: ("res_air", 1),
    1052: ("melee", 1), 1059: ("melee", -1),
    1053: ("distance", 1), 1060: ("distance", -1),
    180: ("rear", 1), 181: ("rear", -1),
    1055: ("berserk", 1), 1061: ("berserk", -1),
    149: ("crit_mastery", 1), 1056: ("crit_mastery", -1),
    26: ("heal_mastery", 1),
    173: ("lock", 1), 174: ("lock", -1),
    175: ("dodge", 1), 176: ("dodge", -1),
    171: ("initiative", 1), 172: ("initiative", -1),
    177: ("fow", 1),
    988: ("crit_res", 1), 1062: ("crit_res", -1),
    71: ("rear_res", 1), 1063: ("rear_res", -1),
    183: ("armor_given", 1), 185: ("armor_received", 1),
    166: ("wisdom", 1), 162: ("prospecting", 1),
}
RANDOM_MASTERY, RANDOM_RES = 1068, 1069  # "X mastery / resistance in N elements"

CLASS_IDS = (
    "bellaphone", "cra", "ecaflip", "eliotrope", "eniripsa", "enutrof", "feca", "foggernaut", "huppermage",
    "iop", "masqueraider", "osamodas", "ouginak", "pandawa", "rogue", "sacrier", "sadida", "sram", "xelor",
)
# Permanent class bonuses that change gear math. Checked against Wakfuli's builder code (Dec 2026), which has
# the full list: Eniripsa +2 HP/level, Sacrier +4 HP/level, Xelor +6 WP, Cra +1 range, Iop +1 MP,
# Eliotrope +1 MP when range >= 2 (handled in the solver), Sram and Ecaflip +20% crit.
CLASS_BONUSES: dict[str, dict] = {
    "eniripsa": {"hp_per_level": 2},
    "sram": {"crit": 20},
    "ecaflip": {"crit": 20},
    "iop": {"mp": 1},
    "cra": {"range": 1},
    "sacrier": {"hp_per_level": 4},
    "xelor": {"wp": 6},  # Xelors start with 12 WP instead of 6
}


def load(path: Path):
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


@dataclass
class Item:
    id: int
    level: int
    rarity: int
    type_id: int
    slots: list[str]
    disables: list[str]
    gfx: int
    properties: list[int]
    stats: dict[str, int] = field(default_factory=dict)
    random_mastery: list[tuple[int, int]] = field(default_factory=list)  # (value, number of elements)
    random_res: list[tuple[int, int]] = field(default_factory=list)
    names: dict[str, str] = field(default_factory=dict)
    sockets: int = 0  # rune sockets the item can have (0 for off-hands and emblems)

    @property
    def is_relic(self) -> bool:
        return self.rarity == 5 or PROP_RELIC in self.properties

    @property
    def is_epic(self) -> bool:
        return self.rarity == 7 or PROP_EPIC in self.properties

    def public(self, lang: str = "en") -> dict:
        return {
            "id": self.id,
            "name": self.names.get(lang) or self.names.get("en") or f"#{self.id}",
            "level": self.level,
            "rarity": RARITY.get(self.rarity, str(self.rarity)),
            "type": self.type_id,
            "slots": self.slots,
            "twoHanded": "SECOND_WEAPON" in self.disables,
            "gfx": self.gfx,
            "stats": self.stats,
            "randomMastery": [{"value": v, "elements": n} for v, n in self.random_mastery],
            "randomRes": [{"value": v, "elements": n} for v, n in self.random_res],
            "relic": self.is_relic,
            "epic": self.is_epic,
            "shop": PROP_SHOP in self.properties,
            "sockets": self.sockets,
        }


@dataclass
class Rune:
    """One rune type. value(level, doubled) follows Ankama's per-level formula (data/manual/runes.json)."""
    id: int
    stat: str
    color: str
    double_slots: list[str]
    formulas: list[tuple[float, float]]  # (p0, p1) per rune-level range: 1-5, 6-9, 10-11 (one formula = all levels)
    level_requirement: list[int]  # minimum item level for rune level 1, 2, ...
    names: dict[str, str] = field(default_factory=dict)

    def base(self, lv: int) -> int:
        """Normal value at rune level lv. Checked in game for Melee: 1,3,4,6,7,10,15,19,24,30,33 (doubled 2,6,...,66)."""
        if len(self.formulas) == 1:
            p0, p1 = self.formulas[0]
        else:
            p0, p1 = self.formulas[0 if lv <= 5 else 1 if lv <= 9 else 2]
        return int(p0 + p1 * lv)

    def level_for(self, item_level: int) -> int:
        return sum(1 for need in self.level_requirement if item_level >= need)

    def value(self, item_level: int, slot: str) -> int:
        lv = self.level_for(item_level)
        if not lv:
            return 0
        base = self.base(lv)
        return 2 * base if slot in self.double_slots else base  # a double slot gives twice the normal value

    def doubled(self, slot: str) -> bool:
        return slot in self.double_slots


@dataclass
class GameData:
    version: str
    items: dict[int, Item]
    item_types: dict[int, dict]
    sublimations: list[dict]
    sublimation_text: dict[str, dict]
    classes: dict
    characteristics: dict
    spells: dict[str, dict]
    excluded: set[int]
    runes: dict[int, Rune] = field(default_factory=dict)


def _item_names() -> dict[str, dict]:
    return {lang: load(DATA / "text" / lang / "items" / "items.json") for lang in LANGS}


@lru_cache(maxsize=1)
def get_data() -> GameData:
    names = _item_names()
    eq_types = {t["id"]: t for t in load(DATA / "game" / "items" / "equipment-types.json")}
    type_names = {lang: load(DATA / "text" / lang / "items" / "equipment-types.json") for lang in LANGS}
    excluded = {e["id"] for e in load(DATA / "manual" / "excluded-items.json").get("items", [])}

    items: dict[int, Item] = {}
    for entry in load(DATA / "game" / "items" / "items.json"):
        it = entry["item"]
        base = it["baseParameters"]
        type_id = base["itemTypeId"]
        if type_id not in BUILD_TYPES or it["id"] in excluded:
            continue
        en = names["en"].get(str(it["id"]))
        if not en or not en.get("name"):
            continue  # items without any text are unfinished / unused
        etype = eq_types.get(type_id, {})
        item = Item(
            id=it["id"],
            level=it["level"],
            rarity=base["rarity"],
            type_id=type_id,
            slots=etype.get("equipmentPositions", []),
            disables=etype.get("equipmentDisabledPositions", []),
            gfx=it.get("graphicParameters", {}).get("gfxId", 0),
            properties=it.get("properties", []),
            names={lang: (names[lang].get(str(it["id"])) or {}).get("name", "") for lang in LANGS},
            sockets=base.get("maximumShardSlotNumber", 0),
        )
        for eff in entry.get("equipEffects") or []:
            d = eff["effect"]["definition"]
            p = d.get("params") or []
            if not p:
                continue
            scale = PET_LEVEL if type_id == PET_TYPE else item.level  # pets grow with their own level
            value = int(round(p[0] + (p[1] if len(p) > 1 else 0) * scale))
            if d["actionId"] == RANDOM_MASTERY:
                item.random_mastery.append((value, int(p[2])))
            elif d["actionId"] == RANDOM_RES:
                item.random_res.append((value, int(p[2])))
            elif d["actionId"] in ACTIONS:
                stat, sign = ACTIONS[d["actionId"]]
                item.stats[stat] = item.stats.get(stat, 0) + sign * value
        items[item.id] = item

    subs = []
    for kind in ("epic", "relic", "normal"):
        subs.extend(load(DATA / "game" / "sublimations" / f"{kind}.json"))
    sub_text = {lang: load(DATA / "text" / lang / "sublimations" / "sublimations.json") for lang in LANGS}

    spells = {}
    for cid in CLASS_IDS:
        path = DATA / "manual" / "spells" / f"{cid}.json"
        if path.exists():
            spells[cid] = load(path)

    runes = _load_runes(names)

    item_types = {
        tid: {lang: (type_names[lang].get(str(tid)) or {}).get("name", "") for lang in LANGS} for tid in BUILD_TYPES
    }
    return GameData(
        version=load(DATA / "version.json").get("gameVersion", "?"),
        items=items,
        item_types=item_types,
        sublimations=subs,
        sublimation_text=sub_text,
        classes=load(DATA / "manual" / "classes.json"),
        characteristics=load(DATA / "manual" / "characteristics.json"),
        spells=spells,
        excluded=excluded,
        runes=runes,
    )


SOCKET_COLORS = {1: "red", 2: "green", 3: "blue"}


def _load_runes(names: dict[str, dict]) -> dict[int, Rune]:
    """Runes = items with shardsParameters; extra rules in data/manual/runes.json."""
    manual = load(DATA / "manual" / "runes.json")
    positions = {int(k): v for k, v in manual["positions"].items() if not k.startswith("_")}
    removed = {int(k) for k in manual.get("removed", {})}
    out: dict[int, Rune] = {}
    for entry in load(DATA / "game" / "items" / "items.json"):
        it = entry["item"]
        sp = it.get("shardsParameters")
        if not sp or it["id"] in removed:
            continue
        effects = [e["effect"]["definition"] for e in entry.get("equipEffects") or []]
        if len(effects) < 2 or effects[0]["actionId"] not in ACTIONS:
            continue
        pair = lambda d: (d["params"][0], d["params"][1])
        out[it["id"]] = Rune(
            id=it["id"],
            stat=ACTIONS[effects[0]["actionId"]][0],
            color=SOCKET_COLORS.get(sp.get("color"), "white"),
            double_slots=[positions[p] for p in sp.get("doubleBonusPosition", []) if p in positions],
            # effect #1 is the label; then one value formula per rune-level range (1-5, 6-9, 10-11),
            # or a single formula for every level (resistance runes)
            formulas=[pair(e) for e in effects[1:4]],
            level_requirement=sp.get("shardLevelRequirement", []),
            names={lang: (names[lang].get(str(it["id"])) or {}).get("name", "") for lang in LANGS},
        )
    return out


def points_at_level(level: int) -> dict[str, int]:
    """Characteristic points available at a level (rule in data/manual/characteristics.json)."""
    order = ("intelligence", "strength", "agility", "fortune")
    pts = {k: 0 for k in order}
    for lv in range(2, level + 1):
        pts[order[(lv - 2) % 4]] += 1
    pts["major"] = sum(1 for m in (25, 75, 125, 175, 225) if m <= level)
    return pts


def resistance_percent(flat: float) -> float:
    return min(90.0, (1 - 0.8 ** (flat / 100)) * 100)


def flat_for_percent(percent: float) -> int:
    import math

    percent = min(percent, 90.0)
    if percent <= 0:
        return 0
    return int(math.ceil(100 * math.log(1 - percent / 100) / math.log(0.8)))


def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())
