"""Wakfu AI builder: FastAPI backend + the web page in web/.

Run from the repo root:
    uvicorn app.main:app --reload
then open http://127.0.0.1:8000
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .gamedata import CLASS_BONUSES, CLASS_IDS, ELEMENTS, LANGS, PROP_HIDDEN, SLOTS, get_data, points_at_level
from .prompt import LAST_AI_ERROR, ai_provider, parse
from .rules import condition_text, public_rules
from .solver import bonus_list
from .solver import Request, solve

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


def _load_env_file() -> None:
    """Read KEY=value lines from .env in the repo root (e.g. GEMINI_API_KEY). Never commit that file."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file()
app = FastAPI(title="Wakfu AI Builder")

CLASS_NAMES = {
    "fr": {"cra": "Crâ", "ecaflip": "Ecaflip", "eniripsa": "Eniripsa", "enutrof": "Enutrof", "feca": "Féca", "foggernaut": "Steamer",
           "iop": "Iop", "masqueraider": "Zobal", "osamodas": "Osamodas", "pandawa": "Pandawa", "rogue": "Roublard",
           "sacrier": "Sacrieur", "sadida": "Sadida", "sram": "Sram", "xelor": "Xélor", "eliotrope": "Eliotrope",
           "huppermage": "Huppermage", "ouginak": "Ouginak", "bellaphone": "Bellaphone"},
    "es": {"cra": "Zurcarák", "ecaflip": "Ecaflip", "eniripsa": "Aniripsa", "enutrof": "Anutrof", "feca": "Feca", "foggernaut": "Steamer",
           "iop": "Yopuka", "masqueraider": "Zobal", "osamodas": "Osamodas", "pandawa": "Pandawa", "rogue": "Tymador",
           "sacrier": "Sacrógrito", "sadida": "Sadida", "sram": "Sram", "xelor": "Xelor", "eliotrope": "Selatrop",
           "huppermage": "Hipermago", "ouginak": "Uginak", "bellaphone": "Bellaphone"},
}


def lang_of(lang: str) -> str:
    return lang if lang in LANGS else "en"


@app.on_event("startup")
def _warm() -> None:
    get_data()  # load the data once, before the first request


@app.get("/api/meta")
def meta(lang: str = "en"):
    lang = lang_of(lang)
    data = get_data()
    classes = []
    for cid in CLASS_IDS:
        c = data.classes["classes"].get(cid, {})
        classes.append({
            "id": cid,
            "name": CLASS_NAMES.get(lang, {}).get(cid) or c.get("name", cid.title()),
            "elements": [e for e in (c.get("elements") or []) if e in ELEMENTS],
            "resource": c.get("resource"),
            "startOfCombat": c.get("startOfCombat") or [],
            "bonuses": CLASS_BONUSES.get(cid, {}),
            "stub": bool(c.get("wikiStatus")),
        })
    return {
        "gameVersion": data.version,
        "maxLevel": 245,
        "slots": SLOTS,
        "classes": classes,
        "itemTypes": {tid: names[lang] or names["en"] for tid, names in data.item_types.items()},
        "bonuses": [{"id": b["id"], "default": b.get("default", False), "stats": b["stats"],
                     "name": b["text"].get(lang_of(lang), b["text"]["en"])} for b in bonus_list()],
                "ai": bool(ai_provider()),
        "aiProvider": (ai_provider() or {}).get("name"),
        "aiError": LAST_AI_ERROR.get((ai_provider() or {}).get("name", ""), ""),
        "characteristics": data.characteristics["categories"],
        "rotateIcons": rotated_icons(),
    }


def rotated_icons() -> list[int]:
    """Picture ids to show turned 180 degrees (data/manual/image-fixes.json lists item names)."""
    import json
    path = ROOT / "data" / "manual" / "image-fixes.json"
    names = {n.lower() for n in json.loads(path.read_text(encoding="utf-8")).get("rotate180", [])} if path.exists() else set()
    return sorted({it.gfx for it in get_data().items.values() if it.public()["name"].lower() in names})


@app.get("/api/points")
def points(level: int = Query(200, ge=1, le=245)):
    return points_at_level(level)


@app.get("/api/items")
def items(
    lang: str = "en",
    slot: str | None = None,
    q: str = "",
    min_level: int = 0,
    max_level: int = 245,
    rarity: str | None = None,
    sort: str = "level",
    limit: int = Query(60, le=200),
    offset: int = 0,
):
    lang = lang_of(lang)
    data = get_data()
    ql = q.lower().strip()
    rows = []
    for it in data.items.values():
        if PROP_HIDDEN in it.properties or not (min_level <= it.level <= max_level):
            continue
        if slot and slot not in it.slots:
            continue
        pub = it.public(lang)
        if rarity and pub["rarity"] != rarity:
            continue
        if ql and ql not in pub["name"].lower():
            continue
        pub["conditions"] = condition_text(it.id)
        rows.append(pub)

    def key(r):
        if sort == "level":
            return (-r["level"], r["name"])
        if sort == "name":
            return (r["name"],)
        if sort == "mastery":
            return (-(r["stats"].get("mastery_all", 0) + max([m["value"] for m in r["randomMastery"]] or [0])),)
        return (-r["stats"].get(sort, 0), -r["level"])

    rows.sort(key=key)
    return {"total": len(rows), "items": rows[offset:offset + limit]}


POPULAR_MIN_BUILDS = 10  # below this many builds for a class, show what every class uses at that level
POPULAR_MIN_PCT = 15.0   # only suggest what at least this share of builds uses


@app.get("/api/popular")
def popular(cls: str, level: int = Query(200, ge=1, le=245)):
    """What Wakfuli players commonly use at this class and level (data/community/sublimation-popularity.json).
    Suggestions only: the page offers them, the player picks."""
    import json
    path = ROOT / "data" / "community" / "sublimation-popularity.json"
    if not path.exists():
        return {"available": False}
    pop = json.loads(path.read_text(encoding="utf-8"))
    levels = sorted(int(x) for x in pop.get("allClasses", {}))
    if not levels:
        return {"available": False}
    bracket = max([x for x in levels if x <= level] or [levels[0]])
    mine = pop.get("classes", {}).get(cls, {}).get(str(bracket))
    scope, data = ("class", mine) if mine and mine["builds"] >= POPULAR_MIN_BUILDS else ("all", pop["allClasses"][str(bracket)])
    from .sublimations import families
    caps = {sc.name: (f.max_level, sc.level) for f in families() for sc in f.scrolls}
    ids = {}
    for kind in ("epic", "relic"):
        rows = json.loads((ROOT / "data" / "game" / "sublimations" / f"{kind}.json").read_text(encoding="utf-8"))
        ids[kind] = {r["name"]: r["id"] for r in rows}
    normal = []
    for r in data["normal"]:
        if r["pct"] < POPULAR_MIN_PCT or r["name"] not in caps:
            continue
        max_level, lv = caps[r["name"]]
        copies = max(1, min(round(r.get("avgCopies", 1)), max_level // lv))  # never above the stacking cap
        normal.append({"name": r["name"], "pct": r["pct"], "copies": copies})
    pick = lambda kind: [{"id": ids[kind][r["name"]], "name": r["name"], "pct": r["pct"]}  # noqa: E731
                         for r in data[kind] if r["name"] in ids[kind] and r["pct"] >= 5][:3]
    return {"available": True, "class": cls, "level": level, "bracket": bracket, "scope": scope, "builds": data["builds"],
            "fetchedAt": pop.get("levelsFetchedAt", {}).get(str(bracket)), "normal": normal[:8],
            "epic": pick("epic"), "relic": pick("relic")}


@app.get("/api/sublimations")
def sublimations(lang: str = "en", type: str | None = None, q: str = "", max_level: int = 245):
    lang = lang_of(lang)
    data = get_data()
    text = data.sublimation_text[lang]
    out = []
    for sub in data.sublimations:
        if type and sub["type"] != type:
            continue
        t = text.get(str(sub["id"]), {})
        name = t.get("name") or sub["name"]
        if q and q.lower() not in name.lower():
            continue
        out.append({**sub, "displayName": name, "effects": t.get("effects", []), "perLevel": t.get("perLevel"),
                    "translation": t.get("translation"), "fallback": t.get("effectsFallbackFrom")})
    out.sort(key=lambda s: s["displayName"].lower())
    return out


@app.get("/api/classes/{cid}")
def class_detail(cid: str, lang: str = "en"):
    data = get_data()
    if cid not in data.classes["classes"]:
        raise HTTPException(404, "Unknown class")
    return {"class": data.classes["classes"][cid], "spells": data.spells.get(cid, {"spells": [], "passives": []})}


@app.get("/api/rules")
def rules(lang: str = "en"):
    return public_rules(lang_of(lang))


class ParseBody(BaseModel):
    prompt: str = Field(..., max_length=2000)


@app.post("/api/parse")
def parse_prompt(body: ParseBody):
    return parse(body.prompt)


class SolveBody(BaseModel):
    char_class: str = "sram"
    level: int = Field(200, ge=1, le=245)
    elements: list[str] = ["fire", "water", "air"]
    element_count: int | None = Field(None, ge=0, le=4)
    secondary: list[str] | str = ["melee"]
    min_crit: int = Field(0, ge=0, le=100)
    max_crit: int | None = Field(None, ge=0, le=100)
    min_res: int = Field(0, ge=0, le=90)
    min_ap: int = Field(0, ge=0, le=20)
    min_mp: int = Field(0, ge=0, le=12)
    min_range: int | None = Field(None, ge=0, le=10)  # None = no goal; 0 = never negative
    min_wp: int = Field(0, ge=0, le=20)
    min_lock: int = Field(0, ge=0, le=5000)
    min_dodge: int = Field(0, ge=0, le=5000)
    min_block: int = Field(0, ge=0, le=100)
    min_initiative: int = Field(0, ge=0, le=5000)
    min_mastery: int = Field(0, ge=0, le=30000)
    min_res_el: dict[str, int] = {}
    use_pet: bool = True
    use_sublimations: bool = True
    full_hp: bool = True
    full_wp: bool = True
    care_di: bool | None = None
    blood_carapace: bool | None = None
    banned_subs: list[str] = []
    required_subs: dict[str, int] = {}
    white_sockets: int | None = None
    bonuses: list[str] | None = None
    epic_sublimation: int | None = None
    relic_sublimation: int | None = None
    exclude_shop: bool = True
    locked: list[int] = []
    banned: list[int] = []
    lang: str = "en"


@app.post("/api/solve")
def solve_build(body: SolveBody):
    params = body.model_dump()
    lang = lang_of(params.pop("lang"))
    result = solve(Request(**params, time_limit=8.0))
    if result.get("ok"):
        data = get_data()
        for it in result["items"]:
            it["name"] = data.items[it["id"]].public(lang)["name"]
        subs = {}
        for kind in ("epic", "relic"):
            sid = params.get(f"{kind}_sublimation")
            if sid:
                t = data.sublimation_text[lang].get(str(sid), {})
                subs[kind] = {"id": sid, "name": t.get("name"), "effects": t.get("effects", [])}
        result["sublimations"] = subs
    return result


# --- the web page
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")
