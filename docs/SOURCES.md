# Data sources

Where every piece of data in `data/` came from, and how to refresh it. Last full collection: **29 November 2026, game version 1.94.3.64**.

## Quick refresh

```
pip install openpyxl                 # only needed for the sublimation sheet
python scripts/sync.py               # or: python scripts/sync.py --version <version>
git diff --stat data/                # review what changed
```

`sync.py` re-downloads everything that can be fetched automatically (sources 1 and 3 below) and rebuilds `data/game/` and `data/text/`. It never touches `data/manual/`. The wiki data (sources 4–6) is copied by hand: use the checklist at the end.

## Summary

| # | Source | Gives us | Goes to | Refresh |
|---|---|---|---|---|
| 1 | Ankama CDN (official) | Items, stats, slots, flags, states, effect types, runes, crafting, harvesting, sublimation list; text in en/fr/es | `data/game/`, `data/text/` | Automatic: `download_data.py` |
| 2 | Sublimation list pages (no longer used) | Effect text for 40 sublimations, all languages | `data/manual/sublimation-effects.json` | None: kept as hand-written data |
| 3 | Community Google Sheet (game 1.88) | Effect text, per-level effect, max level, drop location for normal sublimations (English) | `data/game/sublimations/`, `data/text/*/sublimations/` | Automatic: `import_sublimation_sheet.py --download` |
| 4 | wakfu.wiki.gg: Characteristic | Base AP/MP/WP, crit damage, characteristic points and caps | `data/manual/characteristics.json` | Manual |
| 5 | wakfu.wiki.gg: Damage, Element | Resistance formula, damage formula, Light/Stasis rules | `data/manual/characteristics.json` | Manual |
| 6 | wakfu.wiki.gg: Class + 19 class pages | Resource, elements, start-of-combat bonuses, stat passives; every spell and passive | `data/manual/classes.json`, `data/manual/spells/` | Manual |
| 7 | In game (repo owner) | Points at level 200, base HP, base crit, base Range/Control/Block | `data/manual/characteristics.json` | Manual |

## 1. Ankama CDN (official game data)

- Current version: `https://wakfu.cdn.ankama.com/gamedata/config.json` (returns `{"version": "..."}`)
- Files: `https://wakfu.cdn.ankama.com/gamedata/<version>/<type>.json`
- Announcement: [Wakfu forum, "JSON DATA"](https://www.wakfu.com/en/forum/332-development/236779-json-data)
- Types (16): `items`, `actions`, `states`, `equipmentItemTypes`, `itemTypes`, `itemProperties`, `jobsItems`, `recipes`, `recipeCategories`, `recipeIngredients`, `recipeResults`, `blueprints`, `resources`, `resourceTypes`, `collectibleResources`, `harvestLoots`. Which output file each becomes is listed in `docs/DATA.md`.
- Languages in the files: fr, en, es, pt. Portuguese is dropped by the build.
- Downloaded with `python scripts/download_data.py` into `wakfu-data/` (that folder is not kept in the repo).

Things to know:

- `config.json` can be stale or blocked. If it fails, pass the version: `--version 1.94.3.64`. Ankama itself has said config.json can have cache issues.
- If every file returns **403 Forbidden**, your network is blocking Ankama. Try without a VPN or from another network.
- After a game update, check the forum post or `config.json` for the new version number.
- Item properties (`itemProperties`) only come in English. The French and Spanish lines are written by hand in `scripts/build_data.py` (`ITEM_PROPERTIES_I18N`). Property 12 is named "Relic2" by Ankama but is the epic flag.
- Item images are not downloaded. Items only carry a graphic id (`gfxId`); the pictures are on Ankama's static server.

## 2. Sublimation list pages

- Files: `sublime1.json`, `sublime2.json` (2 pages of a sublimation list, 40 sublimations). Not a source to refresh: they are no longer used.
- Their effect text (en/fr/es) was copied into `data/manual/sublimation-effects.json` and is kept there.

## 3. Community Google Sheet

- Sheet: **"Sublimations by level - 1.88"**: <https://docs.google.com/spreadsheets/d/1ycftob374COKJ1tcyfnddH4txin1ra8oMppVoSHZgAY>
- Tab used: **"Sublis list"** only (145 normal sublimations). The tab "wakfu.how data" is deliberately **not used**, and neither is wakfu.how itself.
- Game version **1.88**, English only. Gives: rune colors (letters R/G/B), effect at level 1, effect per extra level, max level, where it drops.
- Refresh: `python scripts/import_sublimation_sheet.py --download` (or export the sheet as .xlsx yourself and pass the file).
- Rules applied by the build:
  - The official game data always wins. If a row's rune colors differ from the game data, the whole row is ignored (6 scrolls in 1.94: Flee I–III, Interposition I–III).
  - The sheet's spelling "Embellishement" is matched to the official "Embellishment".
  - The sheet's "Slow Evasion" is the official "Slow Escape" (confirmed in game).
  - Its effect text is English only; French and Spanish are unofficial translations in `data/manual/sublimation-translations.json`.
- The sheet confirmed the socket color numbers in the game data: **1 = red, 2 = green, 3 = blue**.

## 4–6. Wakfu wiki (wakfu.wiki.gg)

Copied by hand into `data/manual/`. Use **wakfu.wiki.gg**, not wakfu.fandom.com: the Fandom pages are older (for example, Prospecting/Wisdom caps of 150 and a Control Major point that no longer exist).

| Page | Last edited (when read) | What was taken | Where |
|---|---|---|---|
| [Characteristic](https://wakfu.wiki.gg/wiki/Characteristic) | 3 Oct 2026 (mentions 1.91) | Base AP 6 / MP 3 / WP 6, crit damage 125%, every characteristic option per point and cap, Major options, extra Major point at 225 | `characteristics.json` |
| [Damage](https://wakfu.wiki.gg/wiki/Damage#Elemental_Resistances) | 11 Jun 2026 | Resistance % = 1 − 0.8^(flat/100), cap 90% at 1032 flat; full damage formula and order of operations | `characteristics.json` → `formulas` |
| [Element](https://wakfu.wiki.gg/wiki/Element#Masteries_and_Resistances) | 8 May 2026 | Light and Stasis rules, tie order Fire > Water > Earth > Air | `characteristics.json` → `formulas.elements` |
| [Class](https://wakfu.wiki.gg/wiki/Class) | 27 Nov 2026 | The 19 classes; Bellaphone added in 1.94 (26 Nov 2026) | `classes.json` |
| Class pages: [Bellaphone](https://wakfu.wiki.gg/wiki/Bellaphone), [Cra](https://wakfu.wiki.gg/wiki/Cra), [Ecaflip](https://wakfu.wiki.gg/wiki/Ecaflip), [Eliotrope](https://wakfu.wiki.gg/wiki/Eliotrope), [Eniripsa](https://wakfu.wiki.gg/wiki/Eniripsa), [Enutrof](https://wakfu.wiki.gg/wiki/Enutrof), [Feca](https://wakfu.wiki.gg/wiki/Feca), [Foggernaut](https://wakfu.wiki.gg/wiki/Foggernaut), [Huppermage](https://wakfu.wiki.gg/wiki/Huppermage), [Iop](https://wakfu.wiki.gg/wiki/Iop), [Masqueraider](https://wakfu.wiki.gg/wiki/Masqueraider), [Osamodas](https://wakfu.wiki.gg/wiki/Osamodas), [Ouginak](https://wakfu.wiki.gg/wiki/Ouginak), [Pandawa](https://wakfu.wiki.gg/wiki/Pandawa), [Rogue](https://wakfu.wiki.gg/wiki/Rogue), [Sacrier](https://wakfu.wiki.gg/wiki/Sacrier), [Sadida](https://wakfu.wiki.gg/wiki/Sadida), [Sram](https://wakfu.wiki.gg/wiki/Sram), [Xelor](https://wakfu.wiki.gg/wiki/Xelor) | Mostly 3 Oct 2026 (version history up to 1.89–1.93) | Resource, elements, start-of-combat bonuses, permanent stat changes, stat passives → `classes.json`. Every spell (name, element, unlock level, cost, effect with damage ranges) and every passive → `spells/<class>.json` (465 spells, 338 passives) | `classes.json`, `spells/` |

Notes:

- Bellaphone's page was an empty stub ("an upcoming class") when read; its entries in `classes.json` and `spells/bellaphone.json` are blank.
- Spell text was copied as the wiki shows it, shortened in places but with every number kept. Damage ranges like `3-91` are the value at spell level 1 and at max level.
- The wiki gave no base HP, base crit, or base Range/Control/Block; those came from the game (source 7).

## 7. Checked in game

Recorded in `data/manual/characteristics.json` with `"source": "player"`:

- Characteristic points at level 200: 50 Intelligence, 50 Strength, 50 Agility, 49 Fortune, 4 Major
- Major points at levels 25, 75, 125, 175 and 225 (in addition to the regular point of that level)
- Base HP = 50 + 10 × level; base crit 3%; base Range, Control and Block 0
- Orientation damage multipliers: front ×1, side ×1.15, back ×1.25
- Item sets no longer work in the game (set ids are ignored)
- Alternation II: the "Damage inflicted" wording is current (the "Elemental Mastery" wording was removed)
- Abandon I, Abandon III and Tolerance III don't exist in the game (listed in `excluded-items.json`)

## Hand-written files (never overwritten)

| File | Contents |
|---|---|
| `data/manual/characteristics.json` | Base stats, characteristic points, formulas (sources 4, 5, 7) |
| `data/manual/classes.json` | Class rules (source 6) |
| `data/manual/spells/<class>.json` | Every spell and passive per class (source 6) |
| `data/manual/sublimation-effects.json` | Sublimation effect text: 40 from source 2, plus empty slots for the 104 still missing |
| `data/manual/sublimation-translations.json` | French and Spanish for the sheet's English effect text (unofficial, by Claude) |
| `data/manual/excluded-items.json` | Items in Ankama's data that are not in the game; the builds skip them |

## Refresh checklist (after a game update)

1. `python scripts/sync.py` and review `git diff --stat data/`.
2. Check `data/game/sublimations/missing-effects.json` for new sublimations and add their text to `data/manual/sublimation-effects.json`.
3. Open [Class](https://wakfu.wiki.gg/wiki/Class) and check for new classes, then check the class pages whose "last edited" date is newer than the one in each `spells/<class>.json` (`pageLastEdited`). Update `classes.json` and that class's spell file.
4. Check [Characteristic](https://wakfu.wiki.gg/wiki/Characteristic) and [Damage](https://wakfu.wiki.gg/wiki/Damage) for rule changes (new Major points, caps, formula). Update `characteristics.json`.
5. Update the dates and version at the top of this file.
