"""Count which sublimations players use, per class and level, from Wakfuli's public builds.

Reads https://wakfuli.com public builds (no account needed) through the same API the site uses,
and writes data/community/sublimation-popularity.json:

    classes -> class id -> level -> {"builds": n, "normal": [...], "epic": [...], "relic": [...]}
    allClasses -> level -> same, every class together

For each sublimation: "pct" = % of the counted builds that use it, and for normal ones
"avgCopies" = how many copies those builds carry on average (Influence III x2 -> 2.0).
Builds with no sublimation at all (drafts) are skipped.

Usage (from the repo root, with the venv active):
    python scripts/wakfuli_sublimations.py                    # every level, 20-245
    python scripts/wakfuli_sublimations.py --levels 245       # one level
    python scripts/wakfuli_sublimations.py --levels 200,245   # a few levels
    python scripts/wakfuli_sublimations.py --levels 170-245   # a range
    python scripts/wakfuli_sublimations.py --min-likes 1      # only count builds someone liked
    python scripts/wakfuli_sublimations.py --since 2026-06-01 # only count builds updated since then

Scanning a level throws away everything stored for that level and keeps only the new download;
levels you don't scan keep their last download. The downloads live in wakfu-data/wakfuli-builds.json
(git-ignored); --from-cache recounts them with other filters without downloading anything.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "community" / "sublimation-popularity.json"
CACHE = ROOT / "wakfu-data" / "wakfuli-builds.json"
API = "https://api.wakfuli.com/api/v2/builds"
PAGE_SIZE = 50
DELAY = 0.3  # seconds between requests: be gentle with a community site

# Wakfuli class ids -> this project's class ids (data/manual/classes.json)
CLASS_MAP = {"roublard": "rogue", "sacrieur": "sacrier", "steamer": "foggernaut", "zobal": "masqueraider"}
KEEP_MIN_PCT = 5.0  # keep sublimations used by at least this % of builds...
KEEP_TOP = 30       # ...or among the 30 most used


def parse_levels(text: str) -> list[int]:
    """'170-245' -> 170..245, '200,245' -> [200, 245], mixes allowed."""
    out: set[int] = set()
    for part in text.split(","):
        part = part.strip()
        if "-" in part:
            a, b = (int(x) for x in part.split("-", 1))
            out.update(range(min(a, b), max(a, b) + 1))
        elif part:
            out.add(int(part))
    return sorted(x for x in out if 1 <= x <= 245)


def fetch_level(client, level: int, max_pages: int) -> list[dict]:
    builds = []
    for page in range(1, max_pages + 1):
        r = client.get(API, params={"page": page, "limit": PAGE_SIZE, "level": level})
        r.raise_for_status()
        body = r.json()
        builds += body.get("data", [])
        time.sleep(DELAY)
        if not body.get("meta", {}).get("hasNextPage"):
            break
    return builds


def slim(build: dict) -> dict | None:
    """Keep only what the counts need. None for builds without class or sublimations."""
    cls = build.get("characterClass")
    if not cls:
        return None
    normal, epic, relic = [], None, None
    for s in build.get("sublimations") or []:
        data = s.get("sublimationData") or {}
        if not data:
            continue
        # keep the id: Wakfuli answers in French, the id gives our English name (see english_name)
        name = data.get("id") or s.get("sublimationDataID") or data.get("name")
        params = data.get("sublimation_parameters") or {}
        if params.get("isEpic"):
            epic = name
        elif params.get("isRelic"):
            relic = name
        else:
            normal.append(name)
    if not (normal or epic or relic):
        return None
    return {"uuid": build.get("uuid"), "class": CLASS_MAP.get(cls, cls), "level": build.get("level"),
            "likes": build.get("likeCount") or 0, "version": build.get("version"),
            "updatedAt": build.get("updatedAt"), "normal": normal, "epic": epic, "relic": relic}


def english_names() -> dict[int, str]:
    """Sublimation id -> English name, from data/game/sublimations/ (same ids as Wakfuli)."""
    names = {}
    for kind in ("normal", "epic", "relic"):
        path = ROOT / "data" / "game" / "sublimations" / f"{kind}.json"
        if path.exists():
            names.update({s["id"]: s["name"] for s in json.loads(path.read_text(encoding="utf-8"))})
    return names


def english(builds: list[dict]) -> list[dict]:
    names = english_names()
    name = lambda x: names.get(x, f"id:{x}") if isinstance(x, int) else x  # noqa: E731
    return [{**b, "normal": [name(x) for x in b["normal"]], "epic": b["epic"] and name(b["epic"]),
             "relic": b["relic"] and name(b["relic"])} for b in builds]


def summarize(builds: list[dict]) -> dict:
    n = len(builds)
    used, copies, epic, relic = Counter(), Counter(), Counter(), Counter()
    for b in builds:
        per = Counter(b["normal"])
        for name, k in per.items():
            used[name] += 1
            copies[name] += k
        if b["epic"]:
            epic[b["epic"]] += 1
        if b["relic"]:
            relic[b["relic"]] += 1

    def top(counter: Counter, with_copies: bool = False) -> list[dict]:
        rows = []
        for i, (name, k) in enumerate(counter.most_common()):
            pct = round(100 * k / n, 1)
            if pct < KEEP_MIN_PCT and i >= KEEP_TOP:
                break
            row = {"name": name, "pct": pct}
            if with_copies:
                row["avgCopies"] = round(copies[name] / k, 2)
            rows.append(row)
        return rows

    return {"builds": n, "normal": top(used, True), "epic": top(epic), "relic": top(relic)}


def count(builds: list[dict], min_likes: int, since: str | None) -> dict:
    keep = [b for b in builds if b["likes"] >= min_likes and (not since or (b["updatedAt"] or "") >= since)]
    by_class: dict[str, dict[int, list]] = defaultdict(lambda: defaultdict(list))
    by_level: dict[int, list] = defaultdict(list)
    for b in keep:
        by_class[b["class"]][b["level"]].append(b)
        by_level[b["level"]].append(b)
    return {
        "totalBuilds": len(keep),
        "allClasses": {str(lv): summarize(bs) for lv, bs in sorted(by_level.items())},
        "classes": {cls: {str(lv): summarize(bs) for lv, bs in sorted(levels.items())}
                    for cls, levels in sorted(by_class.items())},
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--levels", default="20-245", help="levels to scan, e.g. 245, 200,245 or 170-245 (default: all, 20-245)")
    ap.add_argument("--max-pages", type=int, default=40, help=f"pages of {PAGE_SIZE} builds per level (default 40)")
    ap.add_argument("--min-likes", type=int, default=0, help="only count builds with at least this many likes")
    ap.add_argument("--since", help="only count builds updated on or after this date (YYYY-MM-DD)")
    ap.add_argument("--from-cache", action="store_true", help="recount wakfu-data/wakfuli-builds.json, no download")
    args = ap.parse_args()
    levels = parse_levels(args.levels)

    # stored downloads, per level: {"245": {"fetchedAt": "2026-12-02", "builds": [...]}}
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if not isinstance(cache, dict):
        cache = {}
    if not args.from_cache:
        import httpx
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with httpx.Client(timeout=30, headers={"User-Agent": "wakfubuilderai (sublimation stats script)"}) as client:
            for lv in levels:
                got = fetch_level(client, lv, args.max_pages)
                kept = [s for s in map(slim, got) if s]
                if got:
                    print(f"level {lv}: {len(got)} builds, {len(kept)} with sublimations")
                    cache[str(lv)] = {"fetchedAt": today, "builds": kept}  # replaces the old data of this level
                else:
                    cache.pop(str(lv), None)  # no builds at this level any more
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    builds = english([b for entry in cache.values() for b in entry["builds"]])
    fetched = {lv: entry["fetchedAt"] for lv, entry in sorted(cache.items(), key=lambda kv: int(kv[0]))}

    found = sorted({b["level"] for b in builds})
    result = {
        "about": "Share of Wakfuli public builds using each sublimation, per class and level. "
                 "Made by scripts/wakfuli_sublimations.py; run it again to refresh.",
        "source": "https://wakfuli.com/builder/public",
        "countedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "levelsFetchedAt": fetched,  # level -> date of its last download
        "levelsWithBuilds": found,
        "filters": {"minLikes": args.min_likes, "since": args.since},
        **count(builds, args.min_likes, args.since),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\n{result['totalBuilds']} builds counted, levels {found} -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    sys.exit(main())
