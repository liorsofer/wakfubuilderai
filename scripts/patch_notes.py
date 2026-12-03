"""Read Wakfu's official patch notes and list the changes that may affect the builder's data.

Item stats, sublimation levels and the like come straight from Ankama's game files: `python scripts/sync.py`
picks those up. What can go stale is the data written by hand in data/manual/ (class rules and passives,
sublimation effects, item conditions, combat and characteristic rules) and a few rules in app/gamedata.py.
This script reads each update's full changelog (and its hotfixes) on wakfu.com, keeps the lines that touch
those, and writes a report:

    docs/patch-notes.md                     what changed, per version, and which of our files it may affect
    data/community/patch-notes.json         the same, plus the last version read (so the next run only reads new ones)

It also says whether our game data (data/version.json) is behind Ankama's current version.

Usage (from the repo root, with the venv active):
    python scripts/patch_notes.py                  # updates newer than the last run (first run: since 1.89)
    python scripts/patch_notes.py --since 1.85     # re-read everything after 1.85
    python scripts/patch_notes.py --all-lines      # keep every changelog line, not only the relevant ones
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://www.wakfu.com"
LIST = SITE + "/en/mmorpg/news/patch-notes"
STATE = ROOT / "data" / "community" / "patch-notes.json"
REPORT = ROOT / "docs" / "patch-notes.md"
CDN_CONFIG = "https://wakfu.cdn.ankama.com/gamedata/config.json"
DELAY = 0.5  # seconds between requests
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/131.0 Safari/537.36 wakfubuilderai-patch-notes",
           "Accept-Language": "en"}

CLASSES = ["Bellaphone", "Cra", "Ecaflip", "Eliotrope", "Eniripsa", "Enutrof", "Feca", "Foggernaut", "Huppermage", "Iop",
           "Masqueraider", "Osamodas", "Ouginak", "Pandawa", "Rogue", "Sacrier", "Sadida", "Sram", "Xelor"]

# what makes a line worth a look, and which of our files it may affect
STAT = (r"passive|characteristic|aptitude|\bmajor\b|mastery|resistance|critical hit|\bAP\b|\bMP\b|\bWP\b|\brange\b|"
        r"lock|dodge|initiative|block|armor|damage inflicted|heals? (?:performed|received)|\bHP\b|berserk|"
        r"start of (?:combat|fight)|max(?:imum)? (?:AP|MP|WP)")
CATEGORIES = [
    ("Sublimations", r"sublimation|\bepic\b|\brelic\b|shards?|runes?|sockets?",
     "data/manual/sublimation-model.json, data/manual/runes.json"),
    ("Item rules", r"equip|condition|can no longer be equipped|ring|level of|rarity|PvP equipment|Dofus",
     "data/manual/item-conditions.json, data/manual/game-rules.json, data/manual/excluded-items.json"),
    ("Combat and characteristics", STAT, "data/manual/characteristics.json, data/manual/game-rules.json"),
]
CLASS_FILES = "app/gamedata.py (CLASS_BONUSES), data/manual/classes.json, data/manual/spells/<class>.json"
NOISE = (r"dungeon|quest|monster|\bboss|recipe|craft|harvest|achievement|dialogue|haven|kennel|seed|marketplace|"
         r"tooltip|translation|spanish|french|portuguese|visual|animation|sound|icon|preview|fight log|display")


def version_key(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def get(client, url: str) -> str:
    r = client.get(url if url.startswith("http") else SITE + url, follow_redirects=True)
    if r.status_code in (403, 503):
        sys.exit(f"wakfu.com refused the request ({r.status_code}) for {url}. The site may be blocking scripts "
                 "right now: try again later, or from a normal browser session.")
    r.raise_for_status()
    time.sleep(DELAY)
    return r.text


def page_text(page_html: str) -> str:
    """The readable text of the page's main block, one line per source line, like a browser's textContent."""
    m = re.search(r"<main\b.*?</main>", page_html, re.S) or re.search(r"<body\b.*?</body>", page_html, re.S)
    block = m.group(0) if m else page_html
    block = re.sub(r"<(script|style)\b.*?</\1>", " ", block, flags=re.S)
    block = re.sub(r"<br\s*/?>|</(?:p|li|h\d|div|tr)>", "\n", block)
    text = html.unescape(re.sub(r"<[^>]+>", " ", block))
    text = re.sub(r"[ \t\xa0]+", " ", text)
    lines = [ln.strip() for ln in text.split("\n")]
    text = "\n".join(ln for ln in lines if ln)
    end = text.find("LAST UPDATES")
    return text[:end] if end > 0 else text


def list_updates(client, since: str) -> list[dict]:
    """Updates (newest first) newer than `since`, each with its URL and hotfix URLs."""
    found, page = [], 1
    while True:
        body = get(client, LIST + (f"?page={page}" if page > 1 else ""))
        links = re.findall(r'href="(/en/mmorpg/news/patch-notes/\d+-[^"/?#]+)"[^>]*>(.*?)</a>', body, re.S)
        new = 0
        for url, label in links:
            label = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", label))).strip()
            v = re.search(r"\b1\.\d{2,3}\b", label)
            if not v or any(u["url"] == url for u in found):
                continue
            found.append({"version": v.group(0), "title": label, "url": url})
            new += 1
        if not new or version_key(found[-1]["version"]) <= version_key(since):
            break
        page += 1
    # keep the update `since` belongs to as well: it may have new hotfixes
    return [u for u in found if version_key(u["version"]) >= version_key(since)[:2]]


def hotfixes(client, update_url: str) -> list[tuple[str, str]]:
    """(version, url) of every hotfix of an update, from its /patches page (one page per hotfix)."""
    body = get(client, update_url + "/patches")
    out = []
    for url, label in re.findall(r'(?:value|href)="(' + re.escape(update_url) + r'/patches/\d+-[^"]+)"[^>]*>(.*?)<', body, re.S):
        v = re.search(r"\b1\.\d{2,3}\.\d+\b", label) or re.search(r"(\d+)-(\d+)-(\d+)$", url)
        version = v.group(0) if v and "." in v.group(0) else ".".join(v.groups()) if v else url
        if all(u != url for _, u in out):
            out.append((version, url))
    if not out:  # a single hotfix is shown inline, without a list
        m = re.search(r"notes for patch\s*:\s*(.*?)\n", page_text(body))
        if m and (v := re.search(r"\b1\.\d{2,3}\.\d+\b", m.group(1))):
            out.append((v.group(0), update_url + "/patches"))
    return out


def relevant(text: str, all_lines: bool) -> list[dict]:
    """Changelog lines worth a look, with their section and the files they may affect."""
    rows, section, cls = [], "", None
    for line in text.split("\n"):
        if re.match(r"^\d+(\.\d+)*\.\s", line) and len(line) < 60:
            section = line
            cls = next((c for c in CLASSES if c.lower() in line.lower()), None)
            continue
        if len(line) > 400 or not section:
            continue
        if cls:
            if all_lines or re.search(STAT, line, re.I):
                rows.append({"section": section, "category": f"Class: {cls}", "files": CLASS_FILES, "text": line})
            continue
        if re.search(NOISE, line, re.I) and not all_lines:
            continue
        for name, pattern, files in CATEGORIES:
            if re.search(pattern, line, re.I):
                rows.append({"section": section, "category": name, "files": files, "text": line})
                break
        else:
            if all_lines:
                rows.append({"section": section, "category": "Other", "files": "", "text": line})
    return rows


def game_data_status(client) -> str:
    ours = json.loads((ROOT / "data" / "version.json").read_text(encoding="utf-8")).get("gameVersion", "?")
    try:
        current = json.loads(client.get(CDN_CONFIG).text)["version"]
    except Exception as err:  # noqa: BLE001
        return f"Our game data: {ours} (could not read Ankama's current version: {err})"
    if version_key(current) > version_key(ours):
        return f"Our game data: {ours}. Ankama's current version: {current}. Run `python scripts/sync.py` to update items and sublimations."
    return f"Our game data: {ours}, up to date with Ankama ({current})."


def write_report(state: dict) -> None:
    out = [f"# Patch notes that may affect the builder\n",
           f"Made by `scripts/patch_notes.py` on {state['readAt']}. {state['gameData']}\n",
           "Item stats and sublimation levels come from Ankama's game files (`scripts/sync.py`), so they update by "
           "themselves. The lines below are about the data written by hand: check them, then tick or delete.\n"]
    for upd in state["updates"]:
        out.append(f"\n## {upd['version']} – {upd['title']}\n\n{SITE}{upd['url']}\n")
        for part in [upd, *upd.get("hotfixes", [])]:
            if part is not upd:
                out.append(f"\n### Hotfix {part['version']}\n")
            groups: dict[str, list[dict]] = {}
            for row in part["lines"]:
                groups.setdefault(row["category"], []).append(row)
            if not groups:
                out.append("\nNothing that touches the builder's data.\n")
            for cat, rows in sorted(groups.items()):
                out.append(f"\n**{cat}** (may affect: {rows[0]['files'] or '-'})\n")
                out += [f"- [ ] {r['text']}" for r in rows]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(out) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", help="read updates newer than this version (default: the last one read, or 1.88)")
    ap.add_argument("--all-lines", action="store_true", help="keep every changelog line, not only relevant ones")
    args = ap.parse_args()
    old = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    since = args.since or old.get("lastVersionRead", "1.88")

    import httpx
    with httpx.Client(timeout=30, headers=HEADERS) as client:
        updates = list_updates(client, since)
        print(f"reading updates and hotfixes newer than {since}: {', '.join(u['version'] for u in updates) or 'none'}")
        earlier = {u["version"]: u for u in old.get("updates", [])}
        for upd in updates:
            if version_key(upd["version"]) > version_key(since):
                upd["lines"] = relevant(page_text(get(client, upd["url"] + "/details")), args.all_lines)
            else:  # read last time: only look for new hotfixes
                upd["lines"] = earlier.get(upd["version"], {}).get("lines", [])
            upd["hotfixes"] = [h for h in earlier.get(upd["version"], {}).get("hotfixes", [])
                               if version_key(h["version"]) <= version_key(since)]
            for version, url in hotfixes(client, upd["url"]):
                if version_key(version) > version_key(since):
                    upd["hotfixes"].append({"version": version, "url": url,
                                            "lines": relevant(page_text(get(client, url)), args.all_lines)})
            n = len(upd["lines"]) + sum(len(h["lines"]) for h in upd["hotfixes"])
            print(f"  {upd['version']}: {n} line(s) to check, {len(upd['hotfixes'])} hotfix(es)")
        status = game_data_status(client)
    print(status)

    versions = [u["version"] for u in updates] + [h["version"] for u in updates for h in u["hotfixes"]]
    kept = [u for u in old.get("updates", []) if u["version"] not in {x["version"] for x in updates}]
    state = {
        "about": "Patch-note lines that may affect the builder's hand-written data. Made by scripts/patch_notes.py.",
        "readAt": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "lastVersionRead": max(versions + [since], key=version_key),
        "gameData": status,
        "updates": sorted(updates + kept, key=lambda u: version_key(u["version"]), reverse=True),
    }
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False), encoding="utf-8")
    write_report(state)
    print(f"report: {REPORT}")


if __name__ == "__main__":
    main()
