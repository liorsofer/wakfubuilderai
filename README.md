# Wakfu AI Builder

Describe the Wakfu build you want in plain words ("level 200 Sram, 100 crit, 75% resistance, epic Elementalism") and get the best gear set, characteristic points and Major points for it. Works in English, French and Spanish.

## Run it

From the repo root, in PyCharm's terminal (Windows):

```
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open <http://127.0.0.1:8000>.

The first start takes a few seconds while the item data loads.

### Optional: AI reading of prompts

Without a key, prompts are read by built-in rules (class, level, crit, resistance, AP/MP/range/WP, mastery, elements or "2 elements", secondary masteries to focus on or ignore, epic/relic sublimations). With a key, an AI model reads the prompt too and fills in anything the rules missed. The AI only reads the request; the gear search is always the local solver.

Free options (no card needed):

- **Google Gemini** (recommended): sign in at https://aistudio.google.com/apikey with a Google account and click "Create API key". On the free tier Google may use the prompts to improve its products.
- **Groq**: sign up at https://console.groq.com/keys and click "Create API Key".

Then:

1. Copy `.env.example` to `.env` (`.env` is git-ignored; never commit it, never paste the key in chat or code).
2. Paste the key after `GEMINI_API_KEY=` (or `GROQ_API_KEY=`).
3. Check the key and see how well the model reads prompts: `python scripts/test_ai.py` (try another model with `python scripts/test_ai.py <model-name>`; put the best one in `WAKFU_LLM_MODEL`).
4. Restart the server. The top bar then says "AI reading on: Gemini". If the key is wrong or the free limit is reached, an orange chip under the prompt says so and the built-in rules take over.

## What it does

- **Prompt box**: reads your request, shows what it understood, fills in the form and searches.
- **Character**: class, level (1–245), elements, secondary mastery, goals, epic and relic sublimation.
- **Solver**: picks one item per slot plus characteristic and Major points to maximize mastery in your weakest element (plus your secondary mastery), while meeting every goal. Respects the game rules: one relic and one epic, two different rings, two-handed weapons block the off-hand, item level up to your level, class start-of-combat bonuses (e.g. Sram +20% crit).
- **Trade-offs**: when the goals can't all be met, it tells you the best you can reach for each goal and lets you apply it in one click.
- **Keep / never use**: click an item to keep it in every build or ban it.
- **Library**: browse every item, every sublimation (with effect text) and every class's spells and passives.

Not counted yet: runes, sublimation effects, conditional effects ("below 50% HP…"), pets and mounts. See `TODO.md`.

## Keeping the data up to date

| What | Where it comes from | How to refresh |
|---|---|---|
| Items, sublimations, recipes (game files) | Ankama's CDN | `python scripts/sync.py` |
| Changes to the hand-written data (`data/manual/`) | [Official patch notes](https://www.wakfu.com/en/mmorpg/news/patch-notes) | `python scripts/patch_notes.py` |
| Which sublimations players use | Wakfuli public builds | `python scripts/wakfuli_sublimations.py` |

`scripts/patch_notes.py` reads every update and hotfix newer than its last run (first run: from 1.89), keeps the changelog lines that may affect the builder's hand-written data (class rules and passives, sublimation effects, item conditions, combat and characteristic rules), and writes them as a checklist to `docs/patch-notes.md`, with the files each line may affect. It also tells you when the game data is behind Ankama's current version, so you know to run `sync.py`. Options: `--since 1.85` to re-read older updates, `--all-lines` to keep every line.

## Community data: which sublimations players use

`scripts/wakfuli_sublimations.py` reads the public builds on [Wakfuli](https://wakfuli.com/builder/public) (no account needed) and counts, per class and level, how many builds use each normal, epic and relic sublimation. The result goes to `data/community/sublimation-popularity.json`.

```
python scripts/wakfuli_sublimations.py                     # every level, 20-245
python scripts/wakfuli_sublimations.py --levels 245        # one level
python scripts/wakfuli_sublimations.py --levels 200,245    # a few levels
python scripts/wakfuli_sublimations.py --levels 170-245    # a range
python scripts/wakfuli_sublimations.py --min-likes 1       # only count builds someone liked
python scripts/wakfuli_sublimations.py --since 2026-06-01  # only count builds updated since then
python scripts/wakfuli_sublimations.py --from-cache --min-likes 1   # recount the last downloads, no new requests
```

After each search, the page shows what is common for your class and level (or for every class, when Wakfuli has fewer than 10 builds of yours there) as chips you can pick. Nothing is used unless you pick it, or write "use the common sublimations" in the prompt.

Scanning a level throws away everything stored for that level and keeps only the fresh download, so the numbers follow the current meta. Levels you don't scan keep their last download; the output file shows when each level was last fetched (`levelsFetchedAt`). Wakfuli builds sit on the usual level steps (20, 35, 50 ... 230, 245), so a range only finds builds at those levels. A full scan takes a few minutes: the script waits a little between requests to be gentle with the site.

## Project layout

| Folder | Contents |
|---|---|
| `app/` | FastAPI backend: data loading (`gamedata.py`), solver (`solver.py`), prompt reading (`prompt.py`), API (`main.py`) |
| `web/` | The web page: `index.html`, `styles.css`, `app.js` (plain JavaScript, no build step) |
| `data/` | Game data the app reads. See `data/README.md` |
| `scripts/` | Rebuild `data/` from Ankama's files (`python scripts/sync.py`) |
| `docs/` | `DATA.md` (file formats) and `SOURCES.md` (where every piece of data came from) |

## API

| Endpoint | Returns |
|---|---|
| `GET /api/meta?lang=en` | Classes, slots, item types, game version, whether AI is on |
| `GET /api/points?level=200` | Characteristic points at a level |
| `GET /api/items?slot=NECK&q=&rarity=&sort=level&max_level=200` | Items with readable stats |
| `GET /api/sublimations?type=epic&lang=fr` | Sublimations with effect text |
| `GET /api/classes/sram` | Class rules, spells and passives |
| `POST /api/parse` `{"prompt": "..."}` | What the prompt asks for |
| `POST /api/solve` `{"char_class": "sram", "level": 200, "min_crit": 85, ...}` | The best build, or trade-offs |

Interactive docs: <http://127.0.0.1:8000/docs>.
