"""Build the complete sublimation list, split into epic / relic / normal.

The list itself comes from the official item data: every sublimation scroll is an item of
type 812 in data/game/items/items.json (run build_data.py first). That gives the id, names in every
language, type, rarity, socket colors and the state it applies.

The official data has no readable effect text, so it is added from these sources, best first:
  1. data/manual/sublimation-effects.json         written by hand, never overwritten (keyed by English name)
  2. wakfu-data/sublime*.json                     sublimation list pages (all languages), if you still have them
  3. wakfu-data/sublimations-sheet-1.88.json      community Google Sheet, game version 1.88,
                                                  English only, normal sublimations only; French and Spanish
                                                  come from data/manual/sublimation-translations.json
Items listed in data/manual/excluded-items.json are skipped.
The official game data always wins over the sheet: a sheet row whose socket colors differ from
the game data is ignored entirely.

Output: data/game/sublimations/epic.json | relic.json | normal.json
        data/game/sublimations/missing-effects.json   sublimations that still have no effect text
        data/text/<lang>/sublimations/sublimations.json  {"<id>": {"name", "description", "effects", "perLevel"}}

Usage (from the repo root):
    python scripts/build_sublimations.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from build_data import LANGS, dump, game_path, pick, text_path

RAW = Path("wakfu-data")
OUT = Path("data")
MANUAL = OUT / "manual" / "sublimation-effects.json"
TRANSLATIONS = OUT / "manual" / "sublimation-translations.json"  # fr/es for the English-only sheet text
EXCLUDED = OUT / "manual" / "excluded-items.json"  # items in Ankama's data that are not in the game

SUBLIMATION_ITEM_TYPE = 812
# Checked against the 1.88 sheet's letters (R/G/B): over 1,000 sockets agree.
SOCKET_COLORS = {1: "red", 2: "green", 3: "blue"}
SHEET_LETTERS = {"R": "red", "G": "green", "B": "blue"}
RARITY = {0: "COMMON", 1: "UNUSUAL", 2: "RARE", 3: "MYTHICAL", 4: "LEGENDARY", 5: "RELIC", 6: "SOUVENIR", 7: "EPIC"}

CHARAC_RE = re.compile(r"\[#charac ([A-Z_]+)\]\s*")  # icon marker in effect lines
NUMERAL_RE = re.compile(r"\s+(I|II|III|IV|V)$")  # "Ambition II" -> "Ambition"
SHEET_LEVEL_RE = re.compile(r"^\[(\d+)\]\s*")  # "[1] 3% Critical Hit" -> level 1


# Spelling differences between the sheet and the official names.
SHEET_ALIASES = {"embellishement": "embellishment", "slow evasion": "slow escape"}


def base_name(name: str) -> str:
    base = NUMERAL_RE.sub("", name.strip()).lower()
    return SHEET_ALIASES.get(base, base)


def load_json(path: Path):
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def load_pages() -> dict[int, dict]:
    pages: dict[int, dict] = {}
    for page in sorted(RAW.glob("sublime*.json")):
        for entry in load_json(page).get("data", []):
            pages[entry["id"]] = entry
    return pages


def load_sheet() -> tuple[dict[str, dict], str | None]:
    path = RAW / "sublimations-sheet-1.88.json"
    if not path.exists():
        return {}, None
    doc = load_json(path)
    return {base_name(r["name"]): r for r in doc["rows"]}, doc.get("gameVersion")


def load_manual() -> dict[str, dict]:
    """Hand-written effects. An entry counts only if at least one language has effect lines."""
    if not MANUAL.exists():
        return {}
    entries = load_json(MANUAL).get("sublimations", {})
    return {k: v for k, v in entries.items() if any((v.get("effects") or {}).values())}


def load_translations() -> dict[str, dict]:
    if not TRANSLATIONS.exists():
        return {}
    return {base_name(k): v for k, v in load_json(TRANSLATIONS).get("sublimations", {}).items()}


def load_excluded() -> set[int]:
    if not EXCLUDED.exists():
        return set()
    return {entry["id"] for entry in load_json(EXCLUDED).get("items", [])}


def main() -> None:
    items = load_json(game_path(OUT, "items"))
    manual = load_manual()
    translations = load_translations()
    excluded = load_excluded()
    skipped: list[str] = []
    names = {lang: load_json(text_path(OUT, lang, "items")) for lang in LANGS}
    pages = load_pages()
    sheet, sheet_version = load_sheet()

    groups: dict[str, list] = {"epic": [], "relic": [], "normal": []}
    texts: dict[str, dict] = {lang: {} for lang in LANGS}
    missing: dict[str, list] = {"epic": [], "relic": [], "normal": []}
    sheet_used: set[str] = set()
    sheet_conflicts: list[str] = []

    for entry in items:
        item = entry["item"]
        if item["baseParameters"]["itemTypeId"] != SUBLIMATION_ITEM_TYPE:
            continue
        sid = item["id"]
        if sid in excluded:
            skipped.append(str(sid))
            continue
        params = item.get("sublimationParameters") or {}
        kind = "epic" if params.get("isEpic") else "relic" if params.get("isRelic") else "normal"
        pattern = params.get("slotColorPattern") or []
        en_name = names["en"].get(str(sid), {}).get("name") or str(sid)

        state_id = state_level = None
        for eff in entry.get("equipEffects") or []:
            definition = eff["effect"]["definition"]
            if definition["actionId"] == 304 and definition["params"]:  # 304 = apply a state
                state_id = int(definition["params"][0])
                state_level = int(definition["params"][2]) if len(definition["params"]) > 2 else None
                break

        hand = manual.get(en_name) or manual.get(str(sid))
        page = pages.get(sid)
        colors = [SOCKET_COLORS.get(c, str(c)) for c in pattern]
        row = sheet.get(base_name(en_name)) if kind == "normal" else None
        if row:
            sheet_colors = [SHEET_LETTERS.get(ch, ch) for ch in row.get("colors", "")]
            if sheet_colors and sheet_colors != colors:
                # The sublimation changed since the sheet's version: trust the game data, ignore the row.
                sheet_conflicts.append(en_name)
                row = None
        max_level = (hand or {}).get("maxLevel")
        if max_level is None and page:
            for eff in page.get("equip_effects") or []:
                max_level = ((eff.get("linkedState") or {}).get("definition") or {}).get("m_maxLevel") or max_level
        if max_level is None and row:
            max_level = row.get("maxLevel")

        stats: list[str] = list((hand or {}).get("stats") or [])
        if not stats and page:
            for line in (page.get("display_effects") or {}).get("en", []):
                for code in CHARAC_RE.findall(line):
                    if code not in stats:
                        stats.append(code)

        record = {
            "id": sid,
            "name": en_name,  # English name, for reading the file; other languages are in data/text
            "type": kind,
            "rarity": RARITY.get(item["baseParameters"]["rarity"], item["baseParameters"]["rarity"]),
            "state": {"id": state_id, "level": state_level, "maxLevel": max_level},
            "slotColorPattern": pattern,
            "slotColors": colors,
            "stats": stats,
            "obtainedFrom": row.get("obtainedFrom") if row else None,
            "effectSource": "manual" if hand else "pages" if page else (f"sheet-{sheet_version}" if row else None),
        }
        if row:
            sheet_used.add(base_name(en_name))
        groups[kind].append(record)
        if not record["effectSource"]:
            missing[kind].append({"id": sid, "name": en_name})

        for lang in LANGS:
            known = names[lang].get(str(sid), {})
            text: dict = {"name": known.get("name") or en_name}
            if known.get("description"):
                text["description"] = known["description"]
            if hand:
                joined = {k: "\n".join(v) for k, v in (hand.get("effects") or {}).items() if v}
                lines, used = pick(joined, lang)
                text["effects"] = [ln for ln in (lines or "").split("\n") if ln.strip()]
                if used and used != lang:
                    text["effectsFallbackFrom"] = used
                per_level, _ = pick(hand.get("perLevel") or {}, lang)
                if per_level:
                    text["perLevel"] = per_level
            elif page:
                joined = {k: "\n".join(v) for k, v in (page.get("display_effects") or {}).items()}
                lines, used = pick(joined, lang)
                text["effects"] = [CHARAC_RE.sub("", ln).strip() for ln in (lines or "").split("\n") if ln.strip()]
                if used and used != lang:
                    text["effectsFallbackFrom"] = used
            elif row:
                desc = row.get("description", "")
                level = SHEET_LEVEL_RE.match(desc)
                text["effects"] = [SHEET_LEVEL_RE.sub("", desc)]
                if level:
                    text["effectsAtLevel"] = int(level.group(1))
                if row.get("perLevel") and row["perLevel"] != "N/A":
                    text["perLevel"] = row["perLevel"]
                translated = (translations.get(base_name(en_name)) or {}).get(lang) if lang != "en" else None
                if translated:
                    text["effects"] = list(translated["effects"])
                    if translated.get("perLevel"):
                        text["perLevel"] = translated["perLevel"]
                    text["translation"] = "unofficial"
                elif lang != "en":
                    text["effectsFallbackFrom"] = "en"
            texts[lang][str(sid)] = text

    for kind, rows in groups.items():
        rows.sort(key=lambda r: (r["name"].lower(), r["id"]))
        dump(OUT / "game" / "sublimations" / f"{kind}.json", rows)
    for lang in LANGS:
        dump(OUT / "text" / lang / "sublimations" / "sublimations.json", texts[lang])
    dump(
        OUT / "game" / "sublimations" / "missing-effects.json",
        {k: sorted(v, key=lambda r: r["name"].lower()) for k, v in missing.items()},
    )

    total = sum(len(v) for v in groups.values())
    print(f"{total} sublimations from items.json (type {SUBLIMATION_ITEM_TYPE})")
    for kind, rows in groups.items():
        have = sum(1 for r in rows if r["effectSource"])
        print(f"  {kind:<6} {len(rows):>3}   with effect text: {have}")
    if skipped:
        print(f"skipped {len(skipped)} excluded item(s) from {EXCLUDED}")
    if sheet_conflicts:
        print(f"ignored sheet rows that differ from the game data: {sorted(set(sheet_conflicts))}")
    unused = sorted(set(sheet) - sheet_used)
    if unused:
        print(f"sheet rows with no matching scroll: {unused}")


if __name__ == "__main__":
    main()
