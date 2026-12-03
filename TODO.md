# TODO

What is still missing or not built yet. Tick items off and delete them once done.
Items marked **(you)** need you: game knowledge, files, or a decision.

## Missing data

### Needed before the builder gives trustworthy results

- [ ] **(you)** Spot-check `data/manual/classes.json` and `data/manual/spells/`: they were read from the wiki, not checked in game
- [ ] **(you)** Sublimation effect text, still missing for:
  - [ ] 30 of 32 epics, including **Elementalism**
  - [ ] 41 of 47 relics
  - [ ] 33 of 395 normals, including Flee I–III and Interposition I–III (the 1.88 sheet no longer matched the game data)
  - Fill them in `data/manual/sublimation-effects.json` (empty slots are already there), then run `python scripts/build_sublimations.py`.

### Can wait

- [ ] Bellaphone (new in 1.94): its wiki page is still an empty stub. Fill in once the wiki is updated, or from the game
- [ ] 14 items (ids 33582–33595) and 2 item types (751, 840) have no text in any language.
- [ ] 53 items and 48 crafting materials only have French text.

## Data tooling

- [ ] Effect templates in `items/effect-types.json` still contain Ankama placeholders (`[#1]`, `[el0]`, `{[+3]?...}`). Write the code that fills them in for display ("+120 Elemental Mastery").

## Builder (first version works; see README.md)

- [ ] Epic and relic sublimation stat effects: only Unraveling is counted so far. Next: Elementalism, Measure, Herculean Strength... (send their tooltip text). Effects that depend on play (Ebullience, Raw Power's per-WP damage, Added Value) are shown but not counted
- [ ] **(you)** Haven World bonuses: send the stats they give (which buildings, how much), and they go in `data/manual/bonuses.json`
- [ ] **(you)** Item conditions come from a 2019-2020 forum list (`data/manual/item-conditions.json`, 67 entries). Send any newer items with conditions you know, and anything that changed since
- [ ] Item conditions, longer term: find a source with all of them (the wakfu.com encyclopedia shows them per item; a sync script on your PC could read it)
- [ ] **(you)** Tell me any other game rule the builder should follow; it goes in `data/manual/game-rules.json`
- [ ] Class passives that convert stats (e.g. Sram Quantum Location: rear mastery becomes melee) are not applied
- [ ] Conditional effects ("below 50% HP…", "start of turn…") are not counted
- [ ] Items hidden from the encyclopedia (flag 24) and shop items are left out by default; check whether any of them should be allowed
- [ ] **(you)** Send 2–3 builds you trust (Zenith or WakForge links) to use as tests
- [ ] Tests: the solver should match or beat those builds

## After each game update

- [ ] **(you)** Run `python scripts/patch_notes.py`, then go through `docs/patch-notes.md` (it lists what may affect `data/manual/`)
- [ ] **(you)** Run `python scripts/sync.py` when `patch_notes.py` says the game data is behind
- [ ] From the first scan (1.89–1.94.1), still to apply: Sacrier passives that add Melee Mastery to Dodge / Lock and swap Melee and Distance Mastery (1.93), the Colossal epic (all Block becomes Critical Hit, 1.91), the 1.93 "Berserk" state (it lasts the whole turn once below 50% HP). Class spell pages in `data/manual/spells/` predate the reworks of Sram (1.91), Ecaflip, Masqueraider, Xelor, Huppermage (1.92), Pandawa, Rogue, Sacrier (1.93): they only feed the Library, not the builder

## Community data

- [ ] **(you)** Run `python scripts/wakfuli_sublimations.py` (all levels 20–245) to fill `data/community/sublimation-popularity.json`, and again now and then to follow the meta (`--levels 245` refreshes one level)
- [ ] Popularity is shown as suggestions under the result (pick to use). Maybe later: break ties toward popular sublimations when the player picked nothing

## App

- [ ] Runes: let the user set real socket counts and colors per item (the builder plans 4 sockets and picks their colors)
- [ ] AI explanation of the result in plain words (why these items, what to change)
- [ ] Images: item icons work (Ankama blocks images requested from other sites unless no Referer is sent; GitHub copy as backup). Still to add: sublimation, rune, class and spell images
- [ ] Class start-of-combat text is English only in `data/manual/classes.json`
- [ ] Save and share builds (link or export to Zenith/WakForge)
- [ ] **(you)** Hosting (Vercel, Render...)
