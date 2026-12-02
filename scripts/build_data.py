"""Split the raw Wakfu CDN data into language-neutral game data and per-language text.

Input:  wakfu-data/*.json        (raw files exactly as downloaded from the Ankama CDN)
Output: data/game/<group>/<name>.json        game data with every text field removed
        data/text/<lang>/<group>/<name>.json  {"<id>": {"name": ..., "description": ...}}
        data/text/missing-translations.json   ids whose text fell back to another language
        data/version.json                     game version, languages, build info

The raw files keep Ankama's names (so they match the download URLs). The output files get
clearer names, grouped by what they are used for: see OUTPUT_NAMES below and docs/DATA.md.

Usage (from the repo root):
    python scripts/build_data.py --version 1.94.3.64

Only the standard library is used. Re-run it whenever you download a new game version.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

LANGS = ("en", "fr", "es")
# If a text is empty in the requested language, use the first non-empty one from this list.
FALLBACK_ORDER = ("en", "fr", "es")

# Raw CDN file name -> (folder, clearer file name) used for everything this script writes.
OUTPUT_NAMES = {
    # Gear and everything needed to understand an item
    "items": ("items", "items"),                              # every item: gear, sublimation scrolls, runes
    "actions": ("items", "effect-types"),                     # what each effect actionId means (mastery, AP, ...)
    "states": ("items", "states"),                            # named states, incl. sublimation effects
    "equipmentItemTypes": ("items", "equipment-types"),       # gear types and the slots they use / block
    "itemTypes": ("items", "item-categories"),                # all item categories, incl. resources
    "itemProperties": ("items", "item-flags"),                # relic / epic / shop-only ... flags
    # Crafting
    "recipes": ("crafting", "recipes"),
    "recipeCategories": ("crafting", "professions"),          # Armorer, Baker, ...
    "recipeIngredients": ("crafting", "recipe-ingredients"),
    "recipeResults": ("crafting", "recipe-results"),
    "blueprints": ("crafting", "blueprints"),                 # blueprints and the recipes they unlock
    "jobsItems": ("crafting", "crafting-materials"),          # resources and ingredients used in crafting
    # Harvesting
    "resources": ("harvesting", "resources"),                 # trees, plants, ores ...
    "resourceTypes": ("harvesting", "resource-types"),
    "collectibleResources": ("harvesting", "harvest-actions"),  # skill level needed, item collected
    "harvestLoots": ("harvesting", "harvest-drops"),          # items obtained by harvesting, drop rates
}


def game_path(out: Path, raw_name: str) -> Path:
    folder, name = OUTPUT_NAMES[raw_name]
    return out / "game" / folder / f"{name}.json"


def text_path(out: Path, lang: str, raw_name: str) -> Path:
    folder, name = OUTPUT_NAMES[raw_name]
    return out / "text" / lang / folder / f"{name}.json"


# Files whose entries look like {"definition": {...}, "title": {...}, "description": {...}}.
# The value says how to find each entry's id.
TEXT_FILES = {
    "items": lambda e: e["definition"]["item"]["id"],
    "jobsItems": lambda e: e["definition"]["id"],
    "itemTypes": lambda e: e["definition"]["id"],
    "equipmentItemTypes": lambda e: e["definition"]["id"],
    "states": lambda e: e["definition"]["id"],
    "recipeCategories": lambda e: e["definition"]["id"],
    "resources": lambda e: e["definition"]["id"],
    "resourceTypes": lambda e: e["definition"]["id"],
}

# Files with no translatable text: copied to data/game unchanged.
PLAIN_FILES = (
    "blueprints",
    "collectibleResources",
    "harvestLoots",
    "recipeIngredients",
    "recipeResults",
    "recipes",
)

# itemProperties.json only ships an English description, so these are maintained by hand.
# Note: the CDN calls property 12 "Relic2", but in game it is the epic restriction.
ITEM_PROPERTIES_I18N = {
    1: {
        "en": "Treasure item (special interface)",
        "fr": "Objet trésor (interface spéciale)",
        "es": "Objeto tesoro (interfaz especial)",
    },
    7: {
        "en": "Shop item (only available in the shop)",
        "fr": "Objet de boutique (disponible uniquement en boutique)",
        "es": "Objeto de tienda (solo disponible en la tienda)",
    },
    8: {
        "en": "Relic: only one relic item can be equipped at a time",
        "fr": "Relique : un seul objet relique peut être équipé à la fois",
        "es": "Reliquia: solo se puede equipar un objeto reliquia a la vez",
    },
    12: {
        "en": "Epic: only one epic item can be equipped at a time",
        "fr": "Épique : un seul objet épique peut être équipé à la fois",
        "es": "Épico: solo se puede equipar un objeto épico a la vez",
    },
    13: {
        "en": "Cannot be recycled (cannot be put in a crusher)",
        "fr": "Non recyclable (ne peut pas être broyé)",
        "es": "No reciclable (no se puede triturar)",
    },
    19: {
        "en": "Has an epic sublimation slot",
        "fr": "Possède un emplacement de sublimation épique",
        "es": "Tiene una ranura de sublimación épica",
    },
    20: {
        "en": "Has a relic sublimation slot",
        "fr": "Possède un emplacement de sublimation relique",
        "es": "Tiene una ranura de sublimación reliquia",
    },
    21: {
        "en": "Account-bound quest item",
        "fr": "Objet de quête lié au compte",
        "es": "Objeto de misión vinculado a la cuenta",
    },
    23: {
        "en": "Hidden from item lists (auto-completion, buy offers)",
        "fr": "Exclu des listes d'objets (auto-complétion, offres d'achat)",
        "es": "Excluido de las listas de objetos (autocompletado, ofertas de compra)",
    },
    24: {
        "en": "Hidden from the in-game encyclopedia",
        "fr": "Exclu de l'encyclopédie du jeu",
        "es": "Excluido de la enciclopedia del juego",
    },
}

# {[~1]?PLURAL:SINGULAR}  -> plural/singular switch
PLURAL_RE = re.compile(r"\{\[~1\]\?([^:{}]*):([^{}]*)\}")
# {[1*]?FEMININE:MASCULINE} (and similar) -> grammatical gender switch; we keep the default (else) branch
CONDITION_RE = re.compile(r"\{\[[^\]]*\]\?([^:{}]*):([^{}]*)\}")


def clean(text: str, plural: bool = False) -> str:
    """Resolve Ankama's inline text codes and tidy whitespace."""
    text = PLURAL_RE.sub(lambda m: m.group(1) if plural else m.group(2), text)
    text = CONDITION_RE.sub(lambda m: m.group(2), text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def has_plural(text: str) -> bool:
    return bool(PLURAL_RE.search(text))


def pick(texts: dict | None, lang: str) -> tuple[str | None, str | None]:
    """Return (text, language actually used). Falls back when the text is empty."""
    if not texts:
        return None, None
    value = (texts.get(lang) or "").strip()
    if value:
        return value, lang
    for other in FALLBACK_ORDER:
        value = (texts.get(other) or "").strip()
        if value:
            return value, other
    return None, None


def load(path: Path):
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def pretty(data, indent: int = 2, _level: int = 0) -> str:
    """Indented JSON, but lists of plain values (numbers, strings, booleans) stay on one line,
    e.g. "params": [1.0, 0.0, 1.0], so the files are easy to scan."""
    pad, inner = " " * (indent * _level), " " * (indent * (_level + 1))
    if isinstance(data, dict):
        if not data:
            return "{}"
        rows = [f"{inner}{json.dumps(str(k), ensure_ascii=False)}: {pretty(v, indent, _level + 1)}" for k, v in data.items()]
        return "{\n" + ",\n".join(rows) + "\n" + pad + "}"
    if isinstance(data, list):
        if all(not isinstance(v, (dict, list)) for v in data):
            return "[" + ", ".join(json.dumps(v, ensure_ascii=False) for v in data) + "]"
        rows = [inner + pretty(v, indent, _level + 1) for v in data]
        return "[\n" + ",\n".join(rows) + "\n" + pad + "]"
    return json.dumps(data, ensure_ascii=False)


def dump(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(pretty(data))
        fh.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", default="wakfu-data", help="folder with the raw CDN files")
    parser.add_argument("--out", default="data", help="output folder")
    parser.add_argument("--version", default="1.94.3.64", help="game data version the raw files came from")
    args = parser.parse_args()

    raw, out = Path(args.raw), Path(args.out)
    missing: dict[str, dict[str, list[int]]] = {lang: {} for lang in LANGS}
    untitled: dict[str, list[int]] = {}
    counts: dict[str, int] = {}

    for name, get_id in TEXT_FILES.items():
        src = raw / f"{name}.json"
        if not src.exists():
            print(f"skip  {name}: {src} not found")
            continue
        entries = load(src)
        counts[name] = len(entries)
        core = []
        texts = {lang: {} for lang in LANGS}

        for entry in entries:
            entry_id = get_id(entry)
            core.append(entry["definition"])
            title, desc = entry.get("title"), entry.get("description")
            if not title:
                untitled.setdefault(name, []).append(entry_id)

            for lang in LANGS:
                record = {}
                t, t_lang = pick(title, lang)
                d, d_lang = pick(desc, lang)
                if t is not None:
                    record["name"] = clean(t)
                    if has_plural(t):
                        record["namePlural"] = clean(t, plural=True)
                if d is not None and clean(d):
                    record["description"] = clean(d)
                if (t_lang and t_lang != lang) or (d_lang and d_lang != lang):
                    record["fallbackFrom"] = t_lang if t_lang != lang else d_lang
                    missing[lang].setdefault(name, []).append(entry_id)
                if record:
                    texts[lang][str(entry_id)] = record

        dump(game_path(out, name), core)
        for lang in LANGS:
            dump(text_path(out, lang, name), texts[lang])
        print(f"ok    {name}: {len(entries)} entries")

    # itemProperties: core keeps id + code name, text comes from the hand-written table above.
    src = raw / "itemProperties.json"
    if src.exists():
        props = load(src)
        counts["itemProperties"] = len(props)
        dump(game_path(out, "itemProperties"), [{"id": p["id"], "name": p["name"]} for p in props])
        for lang in LANGS:
            table = {}
            for p in props:
                manual = ITEM_PROPERTIES_I18N.get(p["id"], {})
                table[str(p["id"])] = {"description": manual.get(lang) or p.get("description", "")}
            dump(text_path(out, lang, "itemProperties"), table)
        print(f"ok    itemProperties: {len(props)} entries")

    for name in PLAIN_FILES:
        src = raw / f"{name}.json"
        if not src.exists():
            print(f"skip  {name}: {src} not found")
            continue
        data = load(src)
        counts[name] = len(data)
        dump(game_path(out, name), data)
        print(f"ok    {name}: {len(data)} entries (no text)")

    if not (raw / "actions.json").exists():
        print("WARN  actions.json is missing: download it, it maps effect actionIds to stats")
    else:
        # actions.json carries {"definition": {"id", "effect"}, "description": {lang: template}}
        actions = load(raw / "actions.json")
        counts["actions"] = len(actions)
        dump(game_path(out, "actions"), [a["definition"] for a in actions])
        for lang in LANGS:
            table = {}
            for a in actions:
                d, _ = pick(a.get("description"), lang)
                # Keep action templates raw: they contain value placeholders the app fills in later.
                table[str(a["definition"]["id"])] = {"template": d or ""}
            dump(text_path(out, lang, "actions"), table)
        print(f"ok    actions: {len(actions)} entries")

    dump(out / "text" / "missing-translations.json", {"fallbackOrder": FALLBACK_ORDER, "missing": missing, "noText": untitled})
    dump(
        out / "version.json",
        {
            "gameVersion": args.version,
            "languages": list(LANGS),
            "defaultLanguage": "en",
            "builtAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "counts": {"/".join(OUTPUT_NAMES[k]): v for k, v in counts.items()},
        },
    )
    print("done")


if __name__ == "__main__":
    main()
