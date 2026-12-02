"""Re-download everything that can be fetched automatically, then rebuild data/.

Steps:
  1. download_data.py            Ankama CDN game data -> wakfu-data/
  2. import_sublimation_sheet.py community sheet      -> wakfu-data/sublimations-sheet-1.88.json
  3. pretty_raw.py               make the raw files readable
  4. build_data.py               wakfu-data/ -> data/game/ and data/text/
  5. build_sublimations.py       sublimation lists -> data/game/sublimations/

data/manual/ is never touched. Wiki data (classes, characteristics, formulas) is copied by hand:
see docs/SOURCES.md for the pages and what to check.

Usage (from the repo root):
    python scripts/sync.py                    # current game version
    python scripts/sync.py --version 1.95.0.1
    python scripts/sync.py --skip-sheet       # keep the existing sheet copy
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent


def run(script: str, *args: str) -> None:
    print(f"\n=== {script} {' '.join(args)}")
    subprocess.run([sys.executable, str(SCRIPTS / script), *args], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", help="game data version (default: read from Ankama's config.json)")
    parser.add_argument("--skip-sheet", action="store_true", help="don't re-download the sublimation sheet")
    args = parser.parse_args()

    run("download_data.py", *(["--version", args.version] if args.version else []))
    version = (Path("wakfu-data") / "version.txt").read_text(encoding="utf-8").strip()

    if not args.skip_sheet:
        run("import_sublimation_sheet.py", "--download")

    run("pretty_raw.py")
    run("build_data.py", "--version", version)
    run("build_sublimations.py")
    print(f"\ndone: data/ rebuilt from game data {version}. Review the changes with `git diff --stat data/`.")


if __name__ == "__main__":
    main()
