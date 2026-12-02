# Game data

All game data comes from Ankama's official CDN:

```
https://wakfu.cdn.ankama.com/gamedata/<version>/<type>.json
```

The current version is listed at `https://wakfu.cdn.ankama.com/gamedata/config.json`. If that file is blocked or out of date, use a version number directly (the data in this repo is **1.94.3.64**).

## Folders

| Folder | What it holds |
|---|---|
| `wakfu-data/` | Raw files exactly as downloaded. They keep Ankama's file names so they match the download URLs. Never edit these by hand. |
| `data/game/` | The game data with all text removed: ids, levels, stats, links between files. Grouped into `items/`, `sublimations/`, `crafting/`, `harvesting/`. |
| `data/text/en/`, `fr/`, `es/` | The text for each file, per language, with the same folder and file names as `data/game/`: `{"<id>": {"name", "namePlural", "description"}}` |
| `data/text/missing-translations.json` | Ids that have no text in a language yet and fell back to another one |
| `data/version.json` | Game version, supported languages, entry counts |

`data/README.md` has a short map of every file and what it is for.

Where every source lives and how to refresh it is in [`SOURCES.md`](SOURCES.md). The short version: `python scripts/sync.py` downloads and rebuilds everything that can be fetched automatically. To rebuild by hand after putting raw files in `wakfu-data/`:

```
python scripts/pretty_raw.py                      # optional: make the raw files readable (whitespace only)
python scripts/build_data.py --version <version>
python scripts/build_sublimations.py
```

All JSON is written with 2-space indentation, and lists of plain values stay on one line (`"params": [1.0, 0.0, 1.0]`).

## Languages

Supported: **English (default), French, Spanish**. The CDN also ships Portuguese; it is dropped.

When a text is empty in the requested language (usually brand-new items that Ankama has only written in French so far), the build uses the first non-empty one from English → French → Spanish and marks the entry with `"fallbackFrom"`.

Ankama's inline text codes are resolved during the build:

- `{[~1]?s:}` is a plural switch. `name` gets the singular, `namePlural` the plural (`Axe` / `Axes`).
- `{[1*]?a:o}` is a grammatical-gender switch. The default (masculine) form is kept.
- Windows line endings (`\r`) are normalized.

## Files

The build renames Ankama's files to say what they are for:

| Raw file (`wakfu-data/`) | Output (`data/game/` and `data/text/<lang>/`) | Contents |
|---|---|---|
| `items` | `items/items.json` | Every item: gear, weapons, pets, sublimation scrolls, runes. Level, rarity, type, set, flags and stats |
| `actions` | `items/effect-types.json` | The meaning of each effect number (`actionId`): HP loss, AP gain, mastery, resistance... Text is a template with value placeholders, e.g. `[#1] Elemental Mastery` |
| `states` | `items/states.json` | Named states items can give, including sublimation effects (e.g. Elementalism, Alternation II) |
| `equipmentItemTypes` | `items/equipment-types.json` | Gear types and which slot they use or block (a two-handed axe uses the first weapon slot and blocks the second) |
| `itemTypes` | `items/item-categories.json` | All item categories, including resources and consumables |
| `itemProperties` | `items/item-flags.json` | Special item flags (see below) |
| `recipes` | `crafting/recipes.json` | Crafting recipes |
| `recipeIngredients` | `crafting/recipe-ingredients.json` | Ingredients of each recipe |
| `recipeResults` | `crafting/recipe-results.json` | Items produced by each recipe |
| `recipeCategories` | `crafting/professions.json` | Crafting professions (Baker, Armorer...) |
| `blueprints` | `crafting/blueprints.json` | Blueprints and the recipes they unlock |
| `jobsItems` | `crafting/crafting-materials.json` | Items that are harvested, crafted or used as ingredients |
| `resources` | `harvesting/resources.json` | Harvestable resources (trees, plants, ores...) |
| `resourceTypes` | `harvesting/resource-types.json` | Resource categories |
| `collectibleResources` | `harvesting/harvest-actions.json` | Harvesting actions: skill level needed, item collected |
| `harvestLoots` | `harvesting/harvest-drops.json` | Items obtained by harvesting, with drop rates |

Files under `crafting/` and `harvesting/` have no text in the game data except professions, crafting materials, resources and resource types, so only those appear under `data/text/`.

### Item properties

The CDN only ships these in English; French and Spanish are written by hand in `scripts/build_data.py`.

| Id | Meaning |
|---|---|
| 1 | Treasure item (special interface) |
| 7 | Shop item (only available in the shop) |
| 8 | **Relic**: only one relic can be equipped at a time |
| 12 | **Epic**: only one epic can be equipped at a time (the CDN calls it "Relic2") |
| 13 | Cannot be recycled |
| 19 | Has an epic sublimation slot |
| 20 | Has a relic sublimation slot |
| 21 | Account-bound quest item |
| 23 | Hidden from item lists (auto-completion, buy offers) |
| 24 | Hidden from the in-game encyclopedia |

## Sublimations

**The list** comes from the official data: every sublimation scroll is an item of type 812 in `items/items.json` (477 in 1.94.3.64, of which 3 are not in the game and are skipped: see `data/manual/excluded-items.json`, leaving 474). That gives each one's names in all languages, type (epic / relic / normal), rarity, socket colors and the state it applies.

**The effect text** is not in the official data. It comes from, best first: `data/manual/sublimation-effects.json` (written by hand, never overwritten; holds the 40 effects from the deleted pages), then these extra sources in `wakfu-data/` if present:

| Source | File | Covers |
|---|---|---|
| Sublimation list pages | `sublime1.json`, `sublime2.json`, ... | Text in every language. Deleted from the repo; their 40 effects now live in `data/manual/sublimation-effects.json`. |
| Community Google Sheet "Sublimations by level - 1.88" (tab "Sublis list") | `sublimations-sheet-1.88.json` | Normal sublimations only, English only, game version **1.88** (may be outdated). Also gives the effect per extra level and where to get it. |

French and Spanish for the sheet's English text come from `data/manual/sublimation-translations.json` (unofficial translations; entries are marked `"translation": "unofficial"`). When both have a sublimation, the pages win. The official game data always wins over the sheet: if a sheet row's socket colors differ from the game data, that sublimation changed since 1.88 and the row is ignored. Rebuild with:

```
python scripts/build_sublimations.py
```

| Output | Contents |
|---|---|
| `data/game/sublimations/epic.json` | 32 epic sublimations (go in an item's epic slot) |
| `data/game/sublimations/relic.json` | 47 relic sublimations (go in an item's relic slot) |
| `data/game/sublimations/normal.json` | 395 normal sublimations (applied to a matching socket color pattern) |
| `data/game/sublimations/missing-effects.json` | Sublimations that still have no effect text |
| `data/text/<lang>/sublimations/sublimations.json` | Name, description, effect lines and per-level text per language |

Each entry has:

- `id`: same as the scroll's item id; `name`: English name, for reading the file
- `type`, `rarity`
- `state`: `id` links to `items/states.json`, `level` is the level this scroll gives, `maxLevel` is how far it stacks
- `slotColorPattern` (raw numbers) and `slotColors`: **1 = red, 2 = green, 3 = blue** (confirmed against the sheet)
- `stats`: stat codes mentioned in the effect (`AP`, `ARMOR`, ...), when known
- `obtainedFrom`: where it drops, from the sheet
- `effectSource`: `manual`, `pages`, `sheet-1.88` or `null` (no text yet)

Sublimations I, II and III are the same effect at different starting levels (usually Rare, Mythical, Legendary).

## Item sets

Items still carry an `itemSetId`, but sets no longer work in the game. Ignore set ids; there are no set bonuses.

## Known gaps

- Effect templates (`data/text/<lang>/items/effect-types.json`) are kept raw: they still contain Ankama's placeholders (`[#1]`, `[el0]`, `{[+3]?...}`), which the app will fill in when it displays an effect.
- 14 items (ids 33582–33595) and 2 item types (751, 840) have no text in any language.
- 53 items and 48 crafting materials only have French text so far.
- The CDN has no class, spell or passive data.
- Effect text is still missing for 30 epic, 41 relic and 28 normal sublimations (see `data/game/sublimations/missing-effects.json`).
