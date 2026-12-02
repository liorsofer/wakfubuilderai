"""Re-format the raw CDN files in wakfu-data/ so they are readable.

Only whitespace changes: the data itself stays exactly the same.

Usage (from the repo root):
    python scripts/pretty_raw.py
"""

import json
from pathlib import Path

from build_data import pretty


def main() -> None:
    for path in sorted(Path("wakfu-data").glob("*.json")):
        with path.open(encoding="utf-8") as fh:
            data = json.load(fh)
        text = pretty(data) + "\n"
        assert json.loads(text) == data, f"formatting changed the data in {path}"
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"ok  {path.name}")


if __name__ == "__main__":
    main()
