"""Word biscuits: glossary words to play with, on a page of their own, glossary/biscuits/ (owner, 18 Dec 2026). Three jars, Easy, Medium
and Hard, each with its level's most-used words of the last 3 months; a picked jar pours them into a bowl as biscuits to
drag and throw, and a biscuit put on the plate shows its meaning and the words to have first and to try next (the Learn
page's hand-picked links). Writes glossary/biscuits.json; templates/biscuits.js draws it."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from . import glossary, glossary_map

JAR = 14  # words in a jar (the page shows 9 on phones)
SIZES = 14, 42  # a biscuit's text in px: no story, the most stories in 3 months (square-root scale between)


def payload(links: list[tuple[str, str, str]], counts: dict[str, int]) -> dict:
    """The jars and their words: each word's meaning, level, topic, size and its learn-first and learn-next words."""
    most = max(counts.values(), default=0) or 1
    first: dict[str, list[list[str]]] = {e["id"]: [] for e in glossary.ENTRIES}
    after: dict[str, list[list[str]]] = {e["id"]: [] for e in glossary.ENTRIES}
    for a, b, how in links:
        first[a].append([b, how])
        after[b].append([a, how])
    words = {e["id"]: {"id": e["id"], "t": e["term"], "l": glossary_map.lv(e), "d": glossary_map._first_sentence(e["def"]),
                       "g": e["group"], "tg": glossary_map.slug(e["group"]),
                       "px": round(SIZES[0] + (SIZES[1] - SIZES[0]) * (counts.get(e["id"], 0) / most) ** .5),
                       "first": first[e["id"]], "next": after[e["id"]]} for e in glossary.ENTRIES}
    jars = [[w["id"] for w in sorted((w for w in words.values() if w["l"] == lv), key=lambda w: (-w["px"], w["t"]))[:JAR]]
            for lv in range(len(glossary.LEVELS))]
    used = {k for j in jars for k in j}
    used |= {k for j in list(used) for k, _ in words[j]["first"] + words[j]["next"]}
    return {"words": {k: words[k] for k in sorted(used)}, "jars": jars, "count": len(glossary.ENTRIES)}


# the page's toy: biscuits.js fills it (and hides it if the data can't load)
SECTION = ('<div class="biscuits" id="biscuits"><div class="wb" id="wb"><div class="wb-wait"></div></div></div>\n'
           '<script src="/glossary/biscuits.js" defer></script>\n')


def write(out: Path, links: list[tuple[str, str, str]], counts: dict[str, int]) -> None:
    (out / "glossary" / "biscuits.json").write_text(json.dumps(payload(links, counts), ensure_ascii=False), encoding="utf-8")
    shutil.copy(Path(__file__).resolve().parent.parent / "templates" / "biscuits.js", out / "glossary" / "biscuits.js")
