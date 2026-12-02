"""Turn the community sublimation Google Sheet into wakfu-data/sublimations-sheet-1.88.json.

Sheet: "Sublimations by level - 1.88", tab "Sublis list" (normal sublimations, English, game 1.88)
    https://docs.google.com/spreadsheets/d/1ycftob374COKJ1tcyfnddH4txin1ra8oMppVoSHZgAY

Only the "Sublis list" tab is used. The "wakfu.how data" tab is deliberately ignored.

Usage (from the repo root):
    python scripts/import_sublimation_sheet.py --download        # fetch the sheet as .xlsx, then import
    python scripts/import_sublimation_sheet.py path/to/sheet.xlsx # import a file you exported yourself

Needs: pip install openpyxl
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.request
from pathlib import Path

from build_data import pretty

SHEET_ID = "1ycftob374COKJ1tcyfnddH4txin1ra8oMppVoSHZgAY"
EXPORT_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=xlsx"
TAB = "Sublis list"
GAME_VERSION = "1.88"
OUT = Path("wakfu-data") / f"sublimations-sheet-{GAME_VERSION}.json"

# Column numbers in the tab (1-based): name, rune colors, description, rarity, per level, max level, obtained from
COL = {"name": 1, "colors": 2, "description": 6, "rarity": 7, "perLevel": 8, "maxLevel": 9, "obtainedFrom": 10}
BAND_RE = re.compile(r"Level \d+-\d+$")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("xlsx", nargs="?", help="exported .xlsx file (omit with --download)")
    parser.add_argument("--download", action="store_true", help="download the sheet first")
    args = parser.parse_args()

    import openpyxl  # imported here so the other scripts don't need it

    if args.download:
        path = Path("wakfu-data") / "sublimations-sheet.xlsx"
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(EXPORT_URL, timeout=120) as resp:
            path.write_bytes(resp.read())
        print(f"downloaded {path}")
    elif args.xlsx:
        path = Path(args.xlsx)
    else:
        raise SystemExit("give an .xlsx file or use --download")

    ws = openpyxl.load_workbook(path, data_only=True)[TAB]
    merged = {}  # merged cells: every cell in the range gets the top-left value
    for rng in ws.merged_cells.ranges:
        value = ws.cell(rng.min_row, rng.min_col).value
        for r in range(rng.min_row, rng.max_row + 1):
            for c in range(rng.min_col, rng.max_col + 1):
                merged[(r, c)] = value

    def cell(r: int, c: int) -> str:
        value = merged.get((r, c), ws.cell(r, c).value)
        return str(value).strip() if value is not None else ""

    rows, band = [], None
    for r in range(2, ws.max_row + 1):
        name = cell(r, COL["name"])
        if not name or name.startswith("Go To"):
            continue
        if BAND_RE.match(name):
            band = name
            continue
        max_level = re.sub(r"[\[\]]", "", cell(r, COL["maxLevel"]))
        rows.append(
            {
                "name": name,
                "colors": cell(r, COL["colors"]),
                "description": cell(r, COL["description"]),
                "rarity": cell(r, COL["rarity"]),
                "perLevel": cell(r, COL["perLevel"]),
                "maxLevel": int(max_level) if max_level.isdigit() else None,
                "obtainedFrom": cell(r, COL["obtainedFrom"]) or None,
                "levelBand": band,
            }
        )

    doc = {
        "source": f'Google Sheet "Sublimations by level - {GAME_VERSION}", tab "{TAB}"',
        "url": f"https://docs.google.com/spreadsheets/d/{SHEET_ID}",
        "gameVersion": GAME_VERSION,
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(pretty(doc) + "\n", encoding="utf-8", newline="\n")
    print(f"ok  {len(rows)} sublimations -> {OUT}")


if __name__ == "__main__":
    main()
