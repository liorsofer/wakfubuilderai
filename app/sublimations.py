"""Normal sublimations the builder places on items (data/manual/sublimation-model.json).

Each family (e.g. Influence) has scrolls of level I/II/III. Levels of the same family add up across items, up to the
family's max level, and the family's stats depend on that total level.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

from .gamedata import DATA

MODEL_FILE = DATA / "manual" / "sublimation-model.json"
SECONDARY_STATS = ("melee", "distance", "rear", "berserk", "crit_mastery", "heal_mastery")
COLOR_NAMES = {1: "red", 2: "green", 3: "blue"}


@dataclass
class Scroll:
    id: int
    name: str
    level: int
    colors: dict[str, int]  # color -> how many sockets of it the pattern needs
    pattern: list[str]


@dataclass
class Family:
    family: str
    max_level: int
    scrolls: list[Scroll]
    stats: dict  # stat -> [base, perLevel] or ["pctLevel", base, perLevel]
    condition: str | None = None
    group: str | None = None
    note: str = ""
    required: bool = False  # only used when the player asks for it, then always at max level
    auto: bool = True  # False: the builder never picks it by itself (no stat effects modelled, or a bad trade)
    names: dict[str, str] = field(default_factory=dict)

    def value(self, stat: str, total_level: int, char_level: int) -> int:
        if total_level <= 0:
            return 0
        spec = self.stats[stat]
        if spec[0] == "pctLevel":
            pct = spec[1] + spec[2] * (total_level - 1)
            return int(char_level * pct / 100)
        return int(spec[0] + spec[1] * (total_level - 1))

    @property
    def di(self) -> bool:
        return "di" in self.stats and self.stats["di"][0] < 0


def _family_name(name: str) -> str:
    return re.sub(r"\s+(I|II|III|IV|V|VI)$", "", name.strip())


@lru_cache(maxsize=1)
def families() -> list[Family]:
    model = json.loads(MODEL_FILE.read_text(encoding="utf-8"))
    normal = json.loads((DATA / "game" / "sublimations" / "normal.json").read_text(encoding="utf-8"))
    by_family: dict[str, list[dict]] = {}
    for s in normal:
        by_family.setdefault(_family_name(s["name"]), []).append(s)
    # the in-game scroll text ("can stack up to level N") wins over the game data when they disagree
    # (e.g. Wakfu Influence: data says 6, the scroll says 2)
    raw = json.loads((DATA / "text" / "en" / "sublimations" / "sublimations.json").read_text(encoding="utf-8"))
    texts = raw.values() if isinstance(raw, dict) else raw
    text_cap = {}
    for t in texts:
        if isinstance(t, dict) and (m := re.search(r"up to level (\d+)", t.get("description", ""))):
            text_cap[t.get("name")] = int(m.group(1))
    out = []
    known = {f["family"]: f for f in model["families"]}
    # every normal sublimation in the game: the modelled ones with their stat effects, the rest only when a player
    # asks for them by name ("I need Profit II x3") - then the builder fits their colors but counts no stats
    for name in sorted(set(known) | set(by_family)):
        f = known.get(name, {"family": name, "stats": {}, "auto": False})
        rows = [s for s in by_family.get(name, []) if s.get("slotColorPattern")]
        if not rows:
            continue
        scrolls = []
        for s in rows:
            colors: dict[str, int] = {}
            for c in s["slotColorPattern"]:
                colors[COLOR_NAMES[c]] = colors.get(COLOR_NAMES[c], 0) + 1
            scrolls.append(Scroll(id=s["id"], name=s["name"], level=s["state"]["level"] or 1, colors=colors,
                                  pattern=[COLOR_NAMES[c] for c in s["slotColorPattern"]]))
        max_level = max((s["state"].get("maxLevel") or s["state"]["level"] or 1) for s in rows)
        caps = [text_cap[s["name"]] for s in rows if s["name"] in text_cap]
        if caps:
            max_level = min(max_level, max(caps))
        max_level = f.get("maxLevel", max_level)  # manual override in sublimation-model.json
        scrolls = [sc for sc in scrolls if sc.level <= max_level]
        out.append(Family(family=name, max_level=max_level, scrolls=scrolls, stats=f["stats"],
                          condition=f.get("condition"), group=f.get("group"), note=f.get("note", ""),
                          required=bool(f.get("onRequest")), auto=f.get("auto", True) is not False))
    return out


def all_names() -> list[str]:
    """Every normal sublimation family and scroll name (for reading prompts)."""
    return sorted({f.family for f in families()} | {sc.name for f in families() for sc in f.scrolls}, key=len, reverse=True)


def asked_for(req) -> dict[str, int]:
    """Scrolls the player asked for by name, e.g. {"Profit II": 3}."""
    return {k: int(v) for k, v in (getattr(req, "required_subs", None) or {}).items() if int(v) > 0}


UNRAVELING_ID = 24132  # epic sublimation: critical mastery becomes elemental mastery


def usable(req, focus: list[str]) -> list[Family]:
    """Families the builder may use for this request."""
    banned = {b.lower() for b in (getattr(req, "banned_subs", None) or [])}
    asked = {n.lower() for n in asked_for(req)}
    out = []
    for f in families():
        if any(sc.name.lower() in asked for sc in f.scrolls):
            out.append(f)  # the player asked for it: always available, whatever its condition
            continue
        if not f.auto:
            continue
        if f.family.lower() in banned:
            continue  # the whole family ("no Influence")
        if any(sc.name.lower() in banned for sc in f.scrolls):
            f = replace(f, scrolls=[sc for sc in f.scrolls if sc.name.lower() not in banned])  # one scroll ("no Influence III")
            if not f.scrolls:
                continue
        if f.required and not (getattr(req, "blood_carapace", None) and "berserk" in focus):
            continue  # Blood Carapace: only when a berserk player said they need it
        if f.condition == "hp_above_90" and "berserk" in focus:
            continue  # berserk mastery wants HP below 50%: "HP above 90%" sublimations work against it
        if f.condition == "no_secondary":
            # "if secondary masteries are <= 0": not for a player who asked for melee / distance / rear / berserk,
            # and critical mastery only goes to 0 with Unraveling (it turns it into elemental mastery)
            if any(x in focus for x in ("melee", "distance", "rear", "berserk")):
                continue
            if "crit" in focus and getattr(req, "epic_sublimation", None) != UNRAVELING_ID:
                continue
        if f.condition == "hp_below_50" and "berserk" not in focus:
            continue  # "when HP < 50%" only makes sense for a berserk build
        if f.condition == "hp_above_90" and getattr(req, "full_hp", True) is False:
            continue
        if f.condition == "full_wp" and getattr(req, "full_wp", True) is False:
            continue
        # costs AP / MP (Carapace): only when the player set an AP / MP goal, so that goal keeps the AP safe
        if any(stat in f.stats and f.stats[stat][0] < 0 and not getattr(req, "min_" + stat, 0) for stat in ("ap", "mp")):
            continue
        if f.di and getattr(req, "care_di", None) is not False:
            continue  # lowers damage inflicted: only when the player said DI doesn't matter
        if getattr(req, "use_sublimations", True) is False:
            continue
        out.append(f)
    return out
