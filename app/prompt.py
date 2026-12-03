"""Turn a plain-language build request into a solver request.

Two layers:
  1. rules: understands English, French and Spanish phrasing like
     "lvl 200 sram, 100 crit, 75% res all elements, max melee mastery, epic elementalism, relic alternation 2"
  2. AI (optional): if GEMINI_API_KEY, GROQ_API_KEY or ANTHROPIC_API_KEY is set in .env, that model reads the prompt too and
     fills in anything the rules missed. The rules' result is always the fallback.
"""

from __future__ import annotations

import json
import os
import re

from .gamedata import ELEMENTS, get_data, normalize

CLASS_WORDS = {
    "bellaphone": ["bellaphone"],
    "cra": ["cra", "crâ", "cras"],
    "ecaflip": ["ecaflip", "eca", "zurcarak", "zurcarák"],
    "eliotrope": ["eliotrope", "elio"],
    "eniripsa": ["eniripsa", "eni", "aniripsa"],
    "enutrof": ["enutrof", "enu", "anutrof"],
    "feca": ["feca", "féca", "fecas"],
    "foggernaut": ["foggernaut", "fogger", "steamer"],
    "huppermage": ["huppermage", "hupper", "hupermago"],
    "iop": ["iop", "yopuka"],
    "masqueraider": ["masqueraider", "masq", "zobal"],
    "osamodas": ["osamodas", "osa"],
    "ouginak": ["ouginak", "ougi", "uginak"],
    "pandawa": ["pandawa", "panda"],
    "rogue": ["rogue", "roublard", "tymador"],
    "sacrier": ["sacrier", "sacrieur", "sacrógrito", "sacro"],
    "sadida": ["sadida", "sadi"],
    "sram": ["sram", "srams"],
    "xelor": ["xelor", "xélor"],
}
ELEMENT_WORDS = {
    "fire": ["fire", "feu", "fuego"],
    "water": ["water", "eau", "agua"],
    "earth": ["earth", "terre", "tierra"],
    "air": ["air", "aire"],
}
SECONDARY_WORDS = {
    "melee": ["melee", "melle", "mele", "meelee", "meele", "mellee", "melle", "mêlée", "melée", "close combat", "cac",
              "cuerpo a cuerpo", "melé"],
    "distance": ["distance", "ranged", "range mastery", "distancia", "dist"],
    "rear": ["rear", "raear", "reer", "rare mastery", "back mastery", "dos", "espalda"],
    "berserk": ["berserk", "berserker", "zerk"],
    "crit": ["crit mastery", "critical mastery", "crit mast", "maîtrise critique", "dominio crítico", "dominio critico"],
}
FOCUS_WORDS = r"(?:focus(?:ed)?(?:\s+on)?|prioriti[sz]e|concentre[rz]?|enfoca(?:r|te)?|priorit[eé]|privil[eé]gier)"
IGNORE_WORDS = r"(?:ignore|ignoring|nullif(?:y|ied)|don'?t care(?: about)?|skip|no need for|sans|ignorer|ignora(?:r)?|sin)"
ROMAN = {"1": "i", "2": "ii", "3": "iii"}


_SPANS: list[tuple[int, int]] = []  # parts of the prompt that a rule understood (reset per parse)


def _num(pattern: str, text: str) -> int | None:
    m = re.search(pattern, text)
    if m:
        _SPANS.append(m.span())
    return int(m.group(1)) if m else None


def _has(words: list[str], text: str) -> bool:
    return any(re.search(rf"(?<![a-zà-ÿ]){re.escape(w)}(?![a-zà-ÿ])", text) for w in words)


def parse_rules(prompt: str) -> tuple[dict, list[str]]:
    _SPANS.clear()
    text = " " + prompt.lower().replace("’", "'") + " "
    # resistance for one element: "85 fire res", "85% résistance feu", "fire res 85", "res air 80"
    RES = r"(?:res|résistance|resistance|resistencia|resi)\w*"
    per_el = {}
    for e, words in ELEMENT_WORDS.items():
        w = "(?:" + "|".join(words) + ")"
        for pat in (rf"(?<!\d)(\d{{1,2}})\s*%?\s*{w}\s+{RES}",
                    rf"(?<!\d)(\d{{1,2}})\s*%?\s*{RES}\s+(?:in\s+|of\s+|de\s+|en\s+|au\s+|al\s+|à\s+l'|a\s+la\s+)?{w}(?![a-z])",
                    rf"(?<![a-z]){w}\s+{RES}\s*(?:of\s+|de\s+)?(\d{{1,2}})(?!\d)"):
            mt = re.search(pat, text)
            if mt:
                per_el[e] = int(mt.group(1))
                _SPANS.append(mt.span())
                text = text[:mt.start()] + " " * (mt.end() - mt.start()) + text[mt.end():]  # keep positions
                break
    req: dict = {}
    understood: list[str] = []
    if per_el:
        req["min_res_el"] = per_el
        understood.extend(f"at least {v}% {e} resistance" for e, v in per_el.items())
        # "85 fire res, rest are 70" / "others 70" / "le reste 70": the other elements
        rest = _num(r"(?:the\s+)?(?:rest|others?|other\s+elements?|le\s+reste|les\s+autres|el\s+resto|los\s+dem[aá]s)"
                    r"\s*(?:are|is|at|=|:|à|a|en)?\s*(\d{1,2})(?!\d)", text)
        if rest is not None:
            req["min_res"] = rest
            understood.append(f"at least {rest}% resistance on the other elements")

    for cid, words in CLASS_WORDS.items():
        if _has(words, text):
            req["char_class"] = cid
            understood.append(f"class: {cid}")
            break

    level = _num(r"(?:lvl|level|lv|niv(?:eau)?|nivel)\.?\s*(\d{1,3})", text) or _num(r"(\d{1,3})\s*(?:lvl|level)", text)
    if not level and req.get("char_class"):
        # "155 rogue": a bare number right before the class name is the level
        words = "|".join(re.escape(w) for w in CLASS_WORDS[req["char_class"]])
        level = _num(r"(?<![\d.])(\d{1,3})\s+(?:" + words + r")\b", text)
    if level:
        req["level"] = max(1, min(level, 245))
        understood.append(f"level {req['level']}")

    # a crit ceiling: "max 60 crit", "at most 60% crit", "crit max 60", "60 max crit", "crit under 60"
    MAX_WORDS = r"(?:max(?:imum)?|at\s+most|up\s+to|no\s+more\s+than|under|below|<=?)"
    crit_max = (_num(MAX_WORDS + r"\s*(\d{1,3})\s*%?\s*(?:crit|critical|cc|critique)", text)
                or _num(r"(?:crit|critical|cc|critique)\w*\s*" + MAX_WORDS + r"\s*(\d{1,3})", text)
                or _num(r"(\d{1,3})\s*%?\s*max\s*(?:crit|critical|cc)", text))
    if crit_max is not None:
        req["max_crit"] = min(crit_max, 100)
        understood.append(f"at most {req['max_crit']}% critical hit")
        # take the ceiling out before reading the minimum, so "max 60 crit" is not also read as "at least 60"
        text = re.sub(MAX_WORDS + r"\s*\d{1,3}\s*%?\s*(?:crit|critical|cc|critique)\w*|(?:crit|critical|cc|critique)\w*\s*"
                      + MAX_WORDS + r"\s*\d{1,3}|\d{1,3}\s*%?\s*max\s*(?:crit|critical|cc)\w*", " ", text)
    crit = _num(r"(\d{1,3})\s*%?\s*(?:of\s+)?(?:crit|critical|cc|critique|crítico|critico)", text) or _num(
        r"(?:crit|critical|cc|critique)\w*\s*(?:of\s*)?(\d{1,3})", text
    )
    if crit is not None:
        req["min_crit"] = min(crit, 100)
        understood.append(f"at least {req['min_crit']}% critical hit")

    res = _num(r"(?<!\d)(\d{1,2})\s*%?\s*(?:of\s+)?(?:res|résistance|resistance|resistencia|resi)", text) or _num(
        r"(?:res|résistance|resistance|resistencia|resi)\w*\s*(?:of\s*|de\s*)?(\d{1,2})(?!\d)", text
    )
    if res is not None:
        req["min_res"] = min(res, 90)
        understood.append(f"at least {req['min_res']}% resistance on every element")

    for key, pat in (("min_ap", r"(\d{1,2})\s*(?:ap|pa)(?![a-z])"), ("min_mp", r"(\d{1,2})\s*(?:mp|pm)(?![a-z])"),
                     ("min_range", r"(\d{1,2})\s*(?:range|po|portée|alcance)(?![a-z])"), ("min_wp", r"(\d{1,2})\s*(?:wp|pw)(?![a-z])")):
        n = _num(pat, text)
        if n is not None:
            req[key] = n
            understood.append(f"at least {n} {key[4:].upper()}")

    for key, words, unit in (("min_lock", "lock|tacle|placaje", ""), ("min_dodge", "dodge|esquive|esquiva", ""),
                             ("min_block", "block|parade|anticipaci[oó]n|bloqueo", "%"),
                             ("min_initiative", "initiative|ini|iniciativa", "")):
        n = _num(rf"(?<!\d)(\d{{1,4}})\s*%?\s*(?:{words})(?![a-z])", text) or _num(rf"(?<![a-z])(?:{words})\s*(\d{{1,4}})(?!\d)", text)
        if n is not None:
            req[key] = n
            understood.append(f"at least {n}{unit} {key[4:]}")

    mastery = _num(r"(?<!\d)(\d{3,5})\s*(?:min(?:imum)?\s+|at\s+least\s+|of\s+)?(?:mastery|maîtrise|maitrise|dominio|mast)", text) or _num(
        r"(?:mastery|maîtrise|maitrise|dominio)\s*(?:of\s*|de\s*)?(\d{3,5})(?!\d)(?!\s*%?\s*(?:crit|cc|critique|res|ap|mp|pa|pm|wp|pw|range|po)(?![a-z]))", text
    )
    if mastery is not None:
        req["min_mastery"] = mastery
        understood.append(f"at least {mastery} mastery (elemental + secondary)")

    count = _num(r"(?<![\d.])([0-4])\s*(?:[eé]l[eé][a-zé]*|elem\w*)", text)
    if count is None:  # "one element", "mono element", "bi-element", "un élément", "dos elementos" (typos too)
        word = re.search(r"(?<![a-z])(no|zero|one|single|mono|un|une|uno|two|bi|dual|deux|dos|three|tri|trois|tres|four|quad|quatre|cuatro)"
                         r"[\s-]*(?:[eé]l[eé]\w*|elem\w*)", text)
        if word:
            count = {"no": 0, "zero": 0, "one": 1, "single": 1, "mono": 1, "un": 1, "une": 1, "uno": 1, "two": 2, "bi": 2,
                     "dual": 2, "deux": 2, "dos": 2, "three": 3, "tri": 3, "trois": 3, "tres": 3, "four": 4, "quad": 4,
                     "quatre": 4, "cuatro": 4}[word.group(1)]
    elements = [e for e, words in ELEMENT_WORDS.items() if _has(words, text)]
    if count is not None and not elements:
        req["element_count"] = count
        understood.append(f"{count} element{'s' if count != 1 else ''}, best ones picked" if count else "no element: plain Elemental Mastery only")
    # "air" also appears in words like "repair"; _has() checks word boundaries
    if elements:
        req["elements"] = elements
        understood.append("elements: " + ", ".join(elements))

    # damage inflicted: "don't care about di" lets the builder use Swiftness (+1 MP, -20% DI)
    if re.search(r"(?:don'?t|do not|no)\s+care\s+(?:about\s+|for\s+)?(?:di|damage inflicted)|ignore\s+(?:the\s+)?di\b|di\s+(?:doesn'?t|does not)\s+matter|"
                 r"(?:swiftness|rapidit[eé])\s+(?:ok|allowed|fine)", text):
        req["care_di"] = False
        understood.append("damage inflicted doesn't matter (Swiftness allowed)")
    elif re.search(r"(?:i\s+)?care\s+(?:about\s+|for\s+)?(?:di|damage inflicted)|keep\s+(?:the\s+)?di\b|no\s+swiftness", text):
        req["care_di"] = True
        understood.append("damage inflicted matters (no Swiftness)")

    # sublimations the player won't use: "don't use influence 3", "no Devastate", "without wakfu influence II"
    banned_subs = _banned_subs(text)
    if banned_subs:
        req["banned_subs"] = banned_subs
        understood.append("won't use: " + ", ".join(banned_subs))

    # items by name: "must use clockmaker v", "lock tso helmet", "no eternal sword"
    lock_ids, ban_ids = _item_mentions(text, req.get("level") or 245)
    if lock_ids:
        req["locked"] = lock_ids
        understood.append("must use: " + ", ".join(_item_name(i) for i in lock_ids))
    if ban_ids:
        req["banned"] = ban_ids
        understood.append("won't use: " + ", ".join(_item_name(i) for i in ban_ids))

    # "use the common / meta / popular sublimations": take what Wakfuli players use at this class and level
    if re.search(r"(?:common|popular|meta|usual|standard)\s+(?:sub(?:lim\w*)?s?|scrolls?)|sub(?:lim\w*)?s?\s+(?:from\s+)?(?:the\s+)?meta", text):
        req["use_popular"] = True
        understood.append("use the common sublimations for this class and level")

    # sublimations the player wants by name, with a level: "save2, profit2 x3, bloodstains3"
    required = _required_subs(text, banned_subs)
    if required:
        req["required_subs"] = required
        understood.append("must use: " + ", ".join(f"{n} x{k}" if k > 1 else n for n, k in required.items()))

    # Blood Carapace: some berserk builds need it to get below 50% HP (others get there before the fight)
    if re.search(r"(?:no|without|don'?t\s+need|not?\s+need)\s+(?:a\s+|the\s+)?blood\s*carap?a?ce?|zerk\s+(?:before|pre)[\s-]*fight|carapace\s+sanguine\s+non", text):
        req["blood_carapace"] = False
        understood.append("no Blood Carapace needed")
    elif re.search(r"blood\s*carap?a?ce?|carapace\s+sanguine|carapazón\s+sangriento", text):
        req["blood_carapace"] = True
        understood.append("Blood Carapace level 6 (berserk)")

    # secondary masteries: "focus on melee, rear, crit, ignore zerk"
    ignore_part = " ".join(m.group(1) for m in re.finditer(IGNORE_WORDS + r"\s+([^.;\n]*?)(?=" + FOCUS_WORDS + r"|[.;\n]|$)", text))
    focus_m = re.search(FOCUS_WORDS + r"\s+([^.;\n]*?)(?=" + IGNORE_WORDS + r"|[.;\n]|$)", text)
    focus_part = focus_m.group(1) if focus_m else ""
    in_focus = [sec for sec, words in SECONDARY_WORDS.items() if _has(words, focus_part)]
    if focus_part and re.search(r"(?<![a-z\d])(crit|critical|critique)(?![a-z])", focus_part) and "crit" not in in_focus:
        in_focus.append("crit")  # "focus on melee, rear, crit": crit means critical mastery here
    rest = text.replace(focus_part, " ") if focus_part else text
    # "rear mele crit": a bare "crit" (no number next to it) listed with other masteries means critical mastery
    if not focus_part and any(_has(w, text) for k, w in SECONDARY_WORDS.items() if k != "crit") and re.search(
            r"(?<![\d%])\s(crit|critical|critique)(?=\s*[,.;]|\s+[a-z]|\s*$|\s*\d+\s*%?\s*(?:res|ap|mp|pa|pm|wp|pw|range|po|mast|ma[iî]))", text):
        in_focus.append("crit")
    for part in ignore_part.split():
        rest = rest.replace(part, " ")
    mentioned = [sec for sec, words in SECONDARY_WORDS.items() if _has(words, rest)]
    ignored = [sec for sec, words in SECONDARY_WORDS.items() if _has(words, ignore_part)]
    if re.search(r"(?<![a-z\d])(crit|critical)(?![a-z])", ignore_part):
        ignored.append("crit")
    chosen = [x for x in dict.fromkeys(in_focus + mentioned) if x not in ignored]
    if chosen or ignored:
        req["secondary"] = chosen
        understood.append("focus: " + (", ".join(chosen) or "elemental only"))
        if ignored:
            understood.append("ignore: " + ", ".join(ignored))
    if focus_m:
        _SPANS.append(focus_m.span())

    # sublimations: "alternation2" / "alternation 2" -> "alternation ii"
    subs_text = re.sub(r"([a-zà-ÿ])\s*([1-3])(?![0-9])", lambda m: f"{m.group(1)} {ROMAN[m.group(2)]}", text)
    norm_text = normalize(subs_text)
    data = get_data()
    found: dict[str, tuple[int, str]] = {}
    for sub in data.sublimations:
        if sub["type"] not in ("epic", "relic"):
            continue
        for lang in ("en", "fr", "es"):
            name = (data.sublimation_text[lang].get(str(sub["id"])) or {}).get("name") or ""
            key = normalize(name)
            if len(key) >= 5 and key in norm_text:
                prev = found.get(sub["type"])
                if not prev or len(key) > len(normalize(prev[1])):
                    found[sub["type"]] = (sub["id"], sub["name"])
    for kind, (sid, name) in found.items():
        req[f"{kind}_sublimation"] = sid
        understood.append(f"{kind} sublimation: {name}")

    return req, understood


def not_understood(prompt: str) -> list[str]:
    """Number + word bits of the prompt that no rule used (call right after parse_rules)."""
    text = " " + prompt.lower().replace("’", "'") + " "
    out = []
    for m in re.finditer(r"\d+\s*%?\s*[a-zà-ÿ]*", text):
        a, b = m.span()
        if not any(a < e and s < b for s, e in _SPANS) and not re.fullmatch(r"\d+\s*", m.group(0)):
            out.append(m.group(0).strip())
    return out


AI_SYSTEM = """You read build requests for the MMORPG Wakfu and answer with JSON only.
Fields (omit any the user did not say): char_class (one of: %s), level (1-245),
elements (list of fire/water/earth/air), element_count (0-4: "2 elements" without naming them),
secondary (list of the masteries to focus on, from melee/distance/rear/berserk/crit;
crit means critical mastery; "zerk" means berserk; leave out anything the user says to ignore),
min_crit (0-100), min_res (percent on every element, 0-90), min_res_el (object element -> percent, for one element:
"85 fire res, others 70" = min_res 70 and min_res_el {"fire": 85}), min_mastery (elemental + secondary mastery), max_crit (only when the user asks for a crit ceiling, e.g. "max 60 crit"), min_ap, min_mp, min_range, min_wp, min_lock, min_dodge, min_block (percent), min_initiative, care_di (false when the user says damage
inflicted / DI doesn't matter, true when they say it matters), blood_carapace (true when the user needs the Blood Carapace
sublimation to reach berserk, false when they say they don't need it or get berserk before the fight),
banned_subs (list of normal sublimations the user does not want, e.g. "don't use influence 3" -> ["Influence III"],
"no devastate" -> ["Devastate"]; keep the level as a roman numeral when one is given),
use_popular (true when the user asks for the common / meta / popular sublimations of their class and level),
locked_items (item names the user says they must use, e.g. "must use clockmaker v" -> ["Clockmaker V Emblem"]),
banned_items (item names the user does not want), elements only as fire/water/earth/air names (never a number),
required_subs (normal sublimation scrolls the user wants on the build, with how many copies, e.g.
"save2, profit2 x3, bloodstains3" -> {"Save II": 1, "Profit II": 3, "Blood Stains III": 1}),
epic_sublimation (exact English name), relic_sublimation (exact English name).
The user may write in English, French or Spanish.
Community slang: zerk = berserk, ep/eps = epaulettes, res = resistance, crit = critical hit (or critical mastery
when listed with other masteries), PA/PM/PW = AP/MP/WP, elem = elements, sublime = sublimation, lwe = Light Weapons Expert."""


# AI providers, tried in this order; the first one with a key in .env is used.
# Gemini and Groq have free tiers; both speak the OpenAI "chat completions" format.
PROVIDERS = [
    # flash-lite: 29/30 on scripts/test_ai.py at ~1 s; the bigger flash model is often overloaded on the free tier
    {"name": "gemini", "key": "GEMINI_API_KEY", "model": "gemini-flash-lite-latest",
     "backup": ["gemini-flash-latest"],  # tried when the main model is overloaded (503) or too slow
     "think": "minimal",  # reading a prompt needs no long thinking; it's much faster without
     "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"},
    {"name": "groq", "key": "GROQ_API_KEY", "model": "llama-3.3-70b-versatile", "backup": ["llama-3.1-8b-instant"],
     "url": "https://api.groq.com/openai/v1/chat/completions"},
    {"name": "anthropic", "key": "ANTHROPIC_API_KEY", "model": "claude-sonnet-5-5",
     "url": "https://api.anthropic.com/v1/messages"},
]
ALLOWED = {
    "char_class": str, "level": int, "elements": list, "element_count": int, "secondary": list,
    "min_crit": int, "max_crit": int, "min_res": int, "min_mastery": int, "min_ap": int, "min_mp": int, "min_range": int, "min_wp": int, "min_lock": int, "min_dodge": int, "min_block": int, "min_initiative": int, "care_di": bool, "blood_carapace": bool, "banned_subs": list, "required_subs": "subs", "use_popular": bool, "locked_items": list, "banned_items": list,
    "epic_sublimation": str, "relic_sublimation": str, "min_res_el": dict,
}
LAST_AI_ERROR: dict[str, str] = {}  # shown by /api/meta so a wrong key is easy to spot


def ai_provider() -> dict | None:
    for p in PROVIDERS:
        if os.environ.get(p["key"], "").strip():
            return p
    return None


def _clean(raw: dict) -> dict:
    """Keep only known fields with sane types, so a confused model can't break the solver."""
    out = {}
    for k, kind in ALLOWED.items():
        v = raw.get(k)
        if v in (None, "", []):
            continue
        try:
            if kind is int:
                v = int(v)
            elif kind is bool:
                v = v if isinstance(v, bool) else str(v).lower() in ("true", "yes", "1")
            elif kind == "subs":
                v = {str(n): int(k) for n, k in v.items()} if isinstance(v, dict) else {}
                if not v:
                    continue
            elif kind is dict:
                v = {str(e).lower(): int(n) for e, n in v.items() if str(e).lower() in ELEMENTS} if isinstance(v, dict) else {}
                if not v:
                    continue
            elif kind is list:
                v = [str(x).lower() for x in v] if isinstance(v, list) else [str(v).lower()]
            else:
                v = str(v)
        except (TypeError, ValueError):
            continue
        if k == "max_crit" and not 0 < v < 100:
            continue  # 0 or 100 from the AI means "no ceiling"
        if k == "min_range" and v == 0:
            continue  # the AI often answers 0 for "not mentioned"; a real "0 range" is read by the rules
        out[k] = v
    if "char_class" in out:
        out["char_class"] = out["char_class"].lower()
        if out["char_class"] not in CLASS_WORDS:
            out.pop("char_class")
    if "elements" in out:  # the AI sometimes answers ["2"] for "2 elements"
        out["elements"] = [e for e in out["elements"] if e in ELEMENTS]
        if not out["elements"]:
            out.pop("elements")
    if "secondary" in out:
        out["secondary"] = ["berserk" if x == "zerk" else x for x in out["secondary"]
                            if x in ("melee", "distance", "rear", "berserk", "zerk", "crit")]
    return out


def _ask(p: dict, key: str, model: str, system: str, prompt: str) -> str:
    """One call to the provider; returns the model's text. Raises on HTTP errors and timeouts."""
    import httpx

    if p["name"] == "anthropic":
        resp = httpx.post(p["url"], timeout=20, headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                          json={"model": model, "max_tokens": 400, "system": system,
                                "messages": [{"role": "user", "content": prompt}]})
        resp.raise_for_status()
        return "".join(b.get("text", "") for b in resp.json().get("content", []))
    body = {"model": model, "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    if p.get("think"):
        body["reasoning_effort"] = p["think"]
    resp = httpx.post(p["url"], timeout=15, headers={"Authorization": f"Bearer {key}"}, json=body)
    # some models refuse a thinking level: try "low", then no setting at all
    for fallback in ("low", None):
        text = resp.text.lower()
        if not (resp.status_code == 400 and "reasoning_effort" in body and ("think" in text or "reasoning" in text)):
            break
        if fallback:
            body["reasoning_effort"] = fallback
        else:
            body.pop("reasoning_effort")
        resp = httpx.post(p["url"], timeout=15, headers={"Authorization": f"Bearer {key}"}, json=body)
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"] or ""


NO_WORDS = (r"(?:do\s*n[o']?t\s+(?:want\s+(?:to\s+)?)?(?:use|using)|not\s+(?:use|using)|never\s+use|no|without|avoid|ban|skip|exclude|"
            r"sans|pas\s+de|sin|ni)")
SUB_SLANG = {"lwe": "light weapons expert", "devas": "devastate", "zerk crit": "berserk critical"}
ROMAN_OF = {"1": "I", "2": "II", "3": "III", "i": "I", "ii": "II", "iii": "III"}


def _canon_sub(name: str) -> str | None:
    """'influence 3' / 'Influence III' / 'influence' -> the builder's name for that scroll or family."""
    from .sublimations import all_names
    m = re.fullmatch(r"\s*(.+?)\s*(?:lvl\s*|level\s*)?(iii|ii|i|[123])?\s*", name.lower())
    if not m:
        return None
    base, lv = m.group(1), m.group(2)
    for n in all_names():
        if re.sub(r"\s+(I|II|III)$", "", n).lower() == base:
            fam = re.sub(r"\s+(I|II|III)$", "", n)
            return f"{fam} {ROMAN_OF[lv]}" if lv else fam
    return None


def _banned_subs(text: str) -> list[str]:
    from .sublimations import all_names
    fams = sorted({re.sub(r"\s+(I|II|III)$", "", n) for n in all_names()}, key=len, reverse=True)
    for short, full in SUB_SLANG.items():
        text = re.sub(rf"(?<![a-z]){short}(?=[\s\d]|i{{1,3}}(?![a-z])|$|[,.;])", full, text)
    out = []
    for fam in fams:
        words = r"\s*".join(re.escape(w) for w in fam.lower().split())
        pat = (NO_WORDS + r"\s+(?:the\s+|any\s+)?(?<![a-z])(" + words + r")(?![a-z])\s*(?:lvl\s*|level\s*)?(iii|ii|i|[123])?(?![a-z0-9])")
        for m in re.finditer(pat, text):
            name = _canon_sub(fam + (" " + m.group(2) if m.group(2) else ""))
            if name and name not in out:
                out.append(name)
        text = re.sub(words, " ", text)  # "wakfu influence" must not also count as "influence"
    return out


YES_ITEM = r"(?:must\s+(?:use|have|wear|include)|lock|always\s+use|i\s+want|with\s+the|wear|use\s+the|include)"


def _item_name(item_id: int) -> str:
    return get_data().items[item_id].public()["name"]


def _typo_distance(a: str, b: str) -> int:
    """Edits between two words (insert, delete, change, swap two neighbours): 'stasifcation' -> 'satisfaction' is 3."""
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def _close(word: str, name_words: list[str]) -> bool:
    """A typo of one of the name's words: short words must be exact, longer ones may have a few typos."""
    if word in name_words:
        return True
    allowed = 3 if len(word) >= 10 else 2 if len(word) >= 7 else 1 if len(word) >= 5 else 0
    return allowed > 0 and any(abs(len(w) - len(word)) <= allowed and _typo_distance(word, w) <= allowed for w in name_words)


def find_item(phrase: str, level: int) -> int | None:
    """'clockmaker v' -> the id of 'Clockmaker V Emblem': every word of the phrase is a word of the name
    (so 'v' never matches 'VI'); the fewest extra words wins, then the highest level up to the character's.
    "(lvl 20)" in the phrase picks that item level. If no name matches exactly, typos are allowed
    ('stasifcation ring' -> Satisfaction Ring)."""
    text = phrase.lower()
    want_level = _num(r"(?:lvl|level|lv)\.?\s*(\d{1,3})", text)
    text = re.sub(r"\(?\s*(?:lvl|level|lv)\.?\s*\d{1,3}\s*\)?", " ", text)
    words = re.findall(r"[a-z0-9'éèêàç-]+", text)
    if not words or not any(len(w) >= 4 for w in words):
        return None
    items = [(it, re.findall(r"[a-z0-9'éèêàç-]+", it.public()["name"].lower()))
             for it in get_data().items.values() if it.level <= level]
    for exact in (True, False):
        best = None
        for it, name in items:
            if all((w in name) if exact else _close(w, name) for w in words):
                key = (it.level == want_level, -(len(name) - len(words)), it.level, it.rarity)
                if best is None or key > best[0]:
                    best = (key, it.id)
        if best:
            return best[1]
    return None


def _item_mentions(text: str, level: int) -> tuple[list[int], list[int]]:
    from .sublimations import all_names
    sub_words = {w for n in all_names() for w in n.lower().split()}
    found = {"lock": [], "ban": []}
    for kind, verbs in (("ban", NO_WORDS), ("lock", YES_ITEM)):
        for m in re.finditer(verbs + r"\s+(?:the\s+|an?\s+)?([^,.;\n]+?)(?=\s+and\s+|[,.;\n]|$)", text):
            words = m.group(1).split()
            if words and all(w.rstrip("0123456789") in sub_words or w in ("i", "ii", "iii") for w in words[:2]):
                continue  # a sublimation ("no vital influence"), handled elsewhere
            for n in range(len(words), 0, -1):  # longest phrase first: "clockmaker v emblem please" -> "clockmaker v emblem"
                item = find_item(" ".join(words[:n]), level)
                if item:
                    if item not in found[kind]:
                        found[kind].append(item)
                    break
    return found["lock"], [i for i in found["ban"] if i not in found["lock"]]


def _required_subs(text: str, banned: list[str]) -> dict[str, int]:
    """Scrolls named with a level ("profit2 x3", "2x save ii", "blood stains 3") and not after a "no"."""
    from .sublimations import all_names
    fams = sorted({re.sub(r"\s+(I|II|III)$", "", n) for n in all_names()}, key=len, reverse=True)
    for short, full in SUB_SLANG.items():
        text = re.sub(rf"(?<![a-z]){short}(?=[\s\d]|i{{1,3}}(?![a-z])|$|[,.;])", full, text)
    out: dict[str, int] = {}
    for fam in fams:
        words = r"\s*".join(re.escape(w) for w in fam.lower().split())
        pat = (r"(?:(\d)\s*x\s*)?(?<![a-z])(" + words + r")\s*(?:lvl\s*|level\s*)?(iii|ii|i|[123])(?![a-z0-9])"
               r"(?:\s*(?:x|\*|×)\s*(\d)(?!\d))?")
        for m in re.finditer(pat, text):
            before = text[max(0, m.start() - 25):m.start()]
            if re.search(NO_WORDS + r"\s+(?:the\s+|any\s+)?$", before):
                continue
            name = _canon_sub(fam + " " + m.group(3))
            if name and name not in banned:
                out[name] = out.get(name, 0) + int(m.group(1) or m.group(4) or 1)
        text = re.sub(words, " ", text)
    return out


def _sublimation_hint() -> str:
    """The epic and relic sublimation names, so a bare name like "anatomy" lands in the right field."""
    subs = get_data().sublimations
    names = {k: ", ".join(sorted({x["name"] for x in subs if x["type"] == k})) for k in ("epic", "relic")}
    return (f"\nA sublimation named without the word epic/relic still counts: epic sublimations are {names['epic']}."
            f"\nRelic sublimations are {names['relic']}.")


def parse_ai(prompt: str) -> dict | None:
    p = ai_provider()
    if not p:
        return None
    import httpx

    key = os.environ[p["key"]].strip()
    chosen = os.environ.get("WAKFU_LLM_MODEL", "").strip()
    models = [chosen or p["model"]] + [m for m in p.get("backup", []) if m != chosen]
    system = AI_SYSTEM % ", ".join(CLASS_WORDS) + _sublimation_hint()
    errors = []
    for model in models:
        try:
            text = _ask(p, key, model, system, prompt)
            match = re.search(r"\{.*\}", text, re.S)
            LAST_AI_ERROR.pop(p["name"], None)
            return _clean(json.loads(match.group(0))) if match else None
        except (httpx.TimeoutException, httpx.HTTPStatusError) as exc:
            code = getattr(getattr(exc, "response", None), "status_code", None)
            errors.append(f"{model}: {'timed out' if code is None else code}")
            if code not in (None, 429, 503):
                errors.append(exc.response.text[:200])
            if code not in (None, 429, 500, 502, 503, 504):
                break  # a wrong key or a bad request won't get better on another model
        except Exception as exc:  # noqa: BLE001 - the rules are the fallback
            errors.append(f"{model}: {exc}")
            break
    LAST_AI_ERROR[p["name"]] = "; ".join(errors)
    return None


def _sub_id_by_name(name: str, kind: str) -> int | None:
    key = normalize(re.sub(r"\s([1-3])$", lambda m: " " + ROMAN[m.group(1)], name.strip().lower()))
    data = get_data()
    for sub in data.sublimations:
        if sub["type"] == kind and normalize(sub["name"]) == key:
            return sub["id"]
    return None


def parse(prompt: str) -> dict:
    req, understood = parse_rules(prompt)
    missed = not_understood(prompt)
    source = "rules"
    ai = parse_ai(prompt)
    if ai:
        source = "ai"
        for kind in ("epic", "relic"):
            name = ai.pop(f"{kind}_sublimation", None)
            if isinstance(name, str) and f"{kind}_sublimation" not in req:
                sid = _sub_id_by_name(name, kind)
                if sid:
                    req[f"{kind}_sublimation"] = sid
                    understood.append(f"{kind} sublimation: {name} (AI)")
        if isinstance(ai.get("secondary"), list) and "secondary" in req:
            extra = [x for x in ai.pop("secondary") if x not in req["secondary"]]
            if extra:  # the AI caught a mastery the rules missed (e.g. a typo)
                req["secondary"] = req["secondary"] + extra
                understood.append(f"focus: + {', '.join(extra)} (AI)")
        if isinstance(ai.get("banned_subs"), list):
            extra = [n for n in (_canon_sub(x) for x in ai.pop("banned_subs")) if n and n not in req.get("banned_subs", [])]
            if extra:
                req["banned_subs"] = req.get("banned_subs", []) + extra
                understood.append(f"won't use: {', '.join(extra)} (AI)")
        for field, key in (("locked_items", "locked"), ("banned_items", "banned")):
            names = ai.pop(field, None)
            if isinstance(names, list):
                ids = [i for i in (find_item(n, req.get("level") or 245) for n in names) if i and i not in req.get(key, [])]
                if ids:
                    req[key] = req.get(key, []) + ids
                    understood.append(("must use: " if key == "locked" else "won't use: ") + ", ".join(_item_name(i) for i in ids) + " (AI)")
        if isinstance(ai.get("required_subs"), dict):
            got = {}
            for n, k in ai.pop("required_subs").items():
                name = _canon_sub(n)
                if name and name not in req.get("required_subs", {}):
                    got[name] = k
            if got:
                req["required_subs"] = {**req.get("required_subs", {}), **got}
                understood.append("must use: " + ", ".join(f"{n} x{k}" for n, k in got.items()) + " (AI)")
        for k, v in ai.items():
            if k not in req and v not in (None, "", []):
                req[k] = v
                understood.append(f"{k}: {v} (AI)")
    if "elements" in req:
        req["elements"] = [e for e in req["elements"] if e in ELEMENTS]
        if not req["elements"]:
            req.pop("elements")
    if ai:
        missed = []  # the AI read the whole prompt
    prov = ai_provider()
    err = LAST_AI_ERROR.get(prov["name"], "") if prov and not ai else ""
    names = {i: _item_name(i) for i in req.get("locked", []) + req.get("banned", [])}
    return {"request": req, "understood": understood, "notUnderstood": missed, "source": source, "itemNames": names,
            "aiProvider": prov["name"] if prov else None, "aiError": err}
