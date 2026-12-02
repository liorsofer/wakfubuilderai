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

- [ ] Runes: let the user set real socket counts and colors per item (the builder assumes 4 sockets of any color), and add Lock, Dodge, Initiative and Healing runes to goals
- [ ] Sublimation stat effects (e.g. Elementalism) are shown but not added to the stats
- [ ] **(you)** Haven World bonuses: send the stats they give (which buildings, how much), and they go in `data/manual/bonuses.json`
- [ ] **(you)** Item conditions come from a 2019-2020 forum list (`data/manual/item-conditions.json`, 67 entries). Send any newer items with conditions you know, and anything that changed since
- [ ] Item conditions, longer term: find a source with all of them (the wakfu.com encyclopedia shows them per item; a sync script on your PC could read it)
- [ ] Game rules marked `planned` in `data/manual/game-rules.json` (sublimation max level, socket colors): code them once runes and normal sublimations are in builds
- [ ] **(you)** Tell me any other game rule the builder should follow; it goes in `data/manual/game-rules.json`
- [ ] Class passives that convert stats (e.g. Sram Quantum Location: rear mastery becomes melee) are not applied
- [ ] Conditional effects ("below 50% HP…", "start of turn…") are not counted
- [ ] Items hidden from the encyclopedia (flag 24) and shop items are left out by default; check whether any of them should be allowed
- [ ] **(you)** Send 2–3 builds you trust (Zenith or WakForge links) to use as tests
- [ ] Tests: the solver should match or beat those builds

## App

- [ ] **(you)** Try it: `uvicorn app.main:app --reload`, open http://127.0.0.1:8000, and send feedback
- [ ] **(you)** Optional: put an Anthropic API key in `.env` (copy `.env.example`) to turn on AI reading of prompts
- [ ] The builder only asks one question (which secondary masteries count). Add more when a prompt is unclear (e.g. which elements), and let the AI ask its own questions once an AI key is set
- [ ] AI explanation of the result in plain words (why these items, what to change)
- [ ] Images: item icons work (Ankama blocks images requested from other sites unless no Referer is sent; GitHub copy as backup). Still to add: sublimation, rune, class and spell images
- [ ] Class start-of-combat text is English only in `data/manual/classes.json`
- [ ] Save and share builds (link or export to Zenith/WakForge)
- [ ] **(you)** Hosting (Vercel, Render...)

## Repo housekeeping

- [ ] **(you)** Commit and push the current state
- [ ] **(you)** Free about 17 GB of disk space, so Claude can move and delete files in the repo directly
