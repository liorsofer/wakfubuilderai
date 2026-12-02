"""Download the official game data files from Ankama's CDN into wakfu-data/.

    https://wakfu.cdn.ankama.com/gamedata/config.json          -> current version
    https://wakfu.cdn.ankama.com/gamedata/<version>/<type>.json -> one file per type

Usage (from the repo root):
    python scripts/download_data.py                  # current version from config.json
    python scripts/download_data.py --version 1.94.3.64
    python scripts/download_data.py --list           # show what would be downloaded

If config.json is blocked or stale (Ankama has said it can have cache issues), pass --version.
If every request returns 403 Forbidden, your network is blocking Ankama: try without a VPN,
or from another network. Only the standard library is used.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

CDN = "https://wakfu.cdn.ankama.com/gamedata"
FALLBACK_VERSION = "1.94.3.64"  # last version known to work; update when you sync

# Every file type the CDN publishes. All of them are used by scripts/build_data.py.
TYPES = (
    "items",
    "actions",
    "states",
    "equipmentItemTypes",
    "itemTypes",
    "itemProperties",
    "jobsItems",
    "recipes",
    "recipeCategories",
    "recipeIngredients",
    "recipeResults",
    "blueprints",
    "resources",
    "resourceTypes",
    "collectibleResources",
    "harvestLoots",
)

HEADERS = {"User-Agent": "wakfubuilderai-data-sync/1.0"}


def fetch(url: str, retries: int = 3) -> bytes:
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=120) as resp:
                return resp.read()
        except urllib.error.HTTPError as err:
            if err.code in (403, 404) or attempt == retries:
                raise
        except urllib.error.URLError:
            if attempt == retries:
                raise
        time.sleep(2 * attempt)
    raise RuntimeError("unreachable")


def current_version() -> str | None:
    try:
        return json.loads(fetch(f"{CDN}/config.json"))["version"]
    except Exception as err:  # noqa: BLE001 - any failure means "fall back"
        print(f"could not read config.json ({err}); falling back", file=sys.stderr)
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", help="game data version; default: read config.json")
    parser.add_argument("--out", default="wakfu-data", help="folder to save the files in")
    parser.add_argument("--list", action="store_true", help="only print the URLs")
    args = parser.parse_args()

    version = args.version or current_version() or FALLBACK_VERSION
    urls = {name: f"{CDN}/{version}/{name}.json" for name in TYPES}
    print(f"game data version: {version}")
    if args.list:
        for url in urls.values():
            print(url)
        return

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    failed = []
    for name, url in urls.items():
        try:
            data = fetch(url)
            json.loads(data)  # make sure it is valid JSON before saving
        except Exception as err:  # noqa: BLE001
            print(f"FAIL  {name}: {err}")
            failed.append(name)
            continue
        (out / f"{name}.json").write_bytes(data)
        print(f"ok    {name}  ({len(data) / 1_000_000:.1f} MB)")

    (out / "version.txt").write_text(version + "\n", encoding="utf-8")
    if failed:
        raise SystemExit(f"{len(failed)} file(s) failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
