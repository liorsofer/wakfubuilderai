"""Check that the AI key works and compare AI models on sample prompts.

    python scripts/test_ai.py                      # the model from .env (or the provider's default)
    python scripts/test_ai.py gemini-2.5-flash     # try another model of the same provider

For each sample prompt it prints what the AI understood, which expected fields it got right, and how long it
took. The model with the most right answers at an acceptable speed is the one to put in WAKFU_LLM_MODEL.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app.main  # noqa: E402,F401  (loads .env)
from app.prompt import LAST_AI_ERROR, ai_provider, parse_ai  # noqa: E402

# prompt -> fields the AI must get right (other fields are not checked)
CASES = [
    ("lvl 200 sram 75res 15ap 85crit mastery 5000",
     {"char_class": "sram", "level": 200, "min_res": 75, "min_ap": 15, "min_crit": 85, "min_mastery": 5000}),
    ("focus on melle, rear, crit, ignore zerk",
     {"secondary": ["melee", "rear", "crit"]}),
    ("anatomy 2 eleemnts rear mele crit , 75res 85crit 15 ap",
     {"element_count": 2, "min_res": 75, "min_crit": 85, "min_ap": 15, "epic_sublimation": "Anatomy"}),
    ("cra niveau 230 feu terre, 70% de résistance, 12 PA 6 PM, maîtrise distance",
     {"char_class": "cra", "level": 230, "elements": ["fire", "earth"], "min_res": 70, "min_ap": 12, "min_mp": 6}),
    ("iop nivel 110, 3 elementos, 50 de crítico, sin berserker",
     {"char_class": "iop", "level": 110, "element_count": 3, "min_crit": 50}),
    ("I want a tanky feca around level 170, lots of res like 80%, water earth",
     {"char_class": "feca", "level": 170, "min_res": 80, "elements": ["water", "earth"]}),
    ("85 fire res, rest are 70, 4800 minimum mastery, meelee rear",
     {"min_res_el": {"fire": 85}, "min_res": 70, "min_mastery": 4800, "secondary": ["melee", "rear"]}),
    ("osa 200 4 elem relic alternation 2 epic elementalism 11 pa",
     {"char_class": "osamodas", "level": 200, "element_count": 4, "min_ap": 11}),
]


def same(got, want) -> bool:
    if isinstance(want, dict):
        return isinstance(got, dict) and {k: int(v) for k, v in got.items()} == want
    if isinstance(want, list):
        return isinstance(got, list) and sorted(got) == sorted(want)
    if isinstance(want, str):
        return isinstance(got, str) and got.lower() == want.lower()
    return got == want


def main() -> None:
    p = ai_provider()
    if not p:
        print("No AI key found. Put GEMINI_API_KEY=... (or GROQ_API_KEY=...) in .env at the repo root.")
        return
    if len(sys.argv) > 1:
        os.environ["WAKFU_LLM_MODEL"] = sys.argv[1]
    model = os.environ.get("WAKFU_LLM_MODEL", "").strip() or p["model"]
    print(f"Provider: {p['name']}   model: {model}\n")

    right = total = 0
    seconds = []
    for prompt, want in CASES:
        t0 = time.time()
        got = parse_ai(prompt)
        seconds.append(time.time() - t0)
        if got is None:
            print(f"FAILED  {prompt}\n        error: {LAST_AI_ERROR.get(p['name'], 'no JSON in the answer')}\n")
            total += len(want)
            continue
        ok = [k for k in want if same(got.get(k), want[k])]
        bad = [f"{k}: wanted {want[k]!r}, got {got.get(k)!r}" for k in want if k not in ok]
        right += len(ok)
        total += len(want)
        print(f"{len(ok)}/{len(want)}  {prompt}   ({seconds[-1]:.1f}s)")
        for b in bad:
            print(f"        {b}")
    print(f"\nScore: {right}/{total} fields right, average {sum(seconds) / len(seconds):.1f}s per prompt")


if __name__ == "__main__":
    main()
