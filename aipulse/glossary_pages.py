"""The glossary as pages, like a dictionary: glossary/ lists the past 7 days' words, then every word A to Z, and
glossary/<word>/ has its meaning (other glossary words in it linked), the latest stories that use it, its related terms. The meanings are our own
writing, the part of Pulse Central search engines can rank; the site's Glossary panel stays as it is.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path

from . import biscuits, glossary, glossary_map, og_cards, pages, rss, seo

BOOK = "M4 19.5V5a2 2 0 0 1 2-2h13v16H6.5A2.5 2.5 0 0 0 4 21.5M4 19.5A2.5 2.5 0 0 1 6.5 17H19M9 7h6M9 10.5h4"  # the header band's icon

# A word's latest stories (the last 3 months) as the site's underlines find them, newest first, 10 at a time: the
# newest written into the page as links for search engines (owner, 6 Nov 2026), and all of them as JSON the script
# lists at once, with no download of data.json (owner, 12 Nov 2026).
STORIES_JS = r"""<script>
(() => {
  const ul = document.getElementById("word-stories"), more = document.getElementById("more-stories");
  const NAMES = {tool: "Releases", news: "Industry", research: "Research", regulation: "Regulation tracker",
                 policy: "Policy", infra: "Infra"};
  const day = d => new Date(d.slice(0, 10) + "T00:00:00Z").toLocaleDateString(undefined, {day: "numeric", month: "short", year: "numeric", timeZone: "UTC"});
  const note = text => { const li = document.createElement("li"); li.className = "meta"; li.textContent = text; ul.replaceChildren(li); };
  let list = [], shown = 0;
  const show = () => {
    list.slice(shown, shown += 10).forEach(c => {
      const li = document.createElement("li"), a = document.createElement("a"), meta = document.createElement("div");
      a.href = c.url; a.rel = "noopener"; a.textContent = c.title.trim();
      meta.className = "meta"; meta.textContent = [NAMES[c.category], day(c.date), c.source].filter(Boolean).join(" · ");
      li.append(a, meta); ul.append(li);
    });
    more.hidden = shown >= list.length;
  };
  // the word's stories, written into the page by the build: listed at once, no download
  list = JSON.parse(document.getElementById("story-data").textContent)
    .sort((a, b) => a.date < b.date ? 1 : a.date > b.date ? -1 : 0);
  document.getElementById("stories-count").textContent = list.length + (list.length === 1 ? " story" : " stories");
  more.addEventListener("click", show);
  if(!list.length) return note("No stories used this word in the last 3 months.");
  ul.replaceChildren(); show();
})();
</script>"""

RELATED = 6  # related terms per word: those its meaning names, those whose meanings name it, then its group's
CLOUD = 30  # words in glossary/'s "In the news · past 7 days" cloud
TOGETHER_DAYS, TOGETHER = 30, 14  # a word's page: the words most often in the same stories, over these days
# a word's colour in a cloud, by its group: Okabe-Ito blue, vermillion, bluish green, and ink (colour-blind safe);
# site.css sets them, lighter in dark mode
CLOUD_COLOURS = ["var(--g0)", "var(--g1)", "var(--g2)", "var(--g3)"]


SINGULAR = {"Cosmos", "Mixture of Experts"}  # names ending in "s" that take "is"


def question(e: dict) -> str:
    """A word page's question, for its <title> and link picture, in the words people search ("what is rag"): "What is
    RAG?", "What are scaling laws?" (owner, 24 Nov 2026, from Search Console: those searches saw the pages, rarely clicked)."""
    term = e["term"]
    first, *rest = term.split()
    if (first[1:] == first[1:].lower() and (rest or not e["case"])
            and all(w == w.lower() or w == w.upper() for w in rest)):
        term = term[0].lower() + term[1:]  # "vector database", "sovereign AI"; names stay: "Claude", "Hugging Face"
    return f"What {'are' if _plural(term) else 'is'} {term}?"


def title(e: dict) -> str:
    return f"{question(e)} Meaning and definition · Pulse Central AI glossary"


def _plural(term: str) -> bool:
    last = term.split()[-1]
    return (last.endswith("s") and not last.endswith(("ss", "us", "as")) and term not in SINGULAR) or (
        " and " in term and term.replace(" and ", "").isupper())  # "BF16 and FP8"; not "copyright and fair use"


def description(e: dict) -> str:
    """A word page's search snippet as a plain answer: "RAG (Retrieval-augmented generation): the AI first looks up…",
    "Vector database is a database that…" (owner, 24 Nov 2026)."""
    term, meaning = e["term"], _first_sentence(e["def"])
    head, sep, rest = meaning.partition(": ")
    # the meaning opens with the term's long form or short name ("Retrieval-augmented generation:"), not "A speed-up:"
    if (sep and "," not in head and len(head.split()) <= 8 and head.lower() != term.lower()
            and head.split()[0] not in ("A", "An")):
        return f"{term} ({head}): {rest}"[:300]
    if meaning.split()[0] in ("A", "An", "The"):
        return f"{term} {'are' if _plural(term) else 'is'} {meaning[0].lower()}{meaning[1:]}"[:300]
    if meaning[1:2].islower() and not e["case"]:
        meaning = meaning[0].lower() + meaning[1:]  # "Inference: running a model…"; names keep theirs: "Mistral: Mistral AI…"
    return f"{term}: {meaning}"[:300]


def explainer(e: dict) -> str:
    """"How RAG works" under the meaning, for the words with one (glossary.EXPLAIN): the steps, an example and why it
    matters as a boxed table; the meaning itself is in the band above, so it isn't repeated."""
    x = glossary.EXPLAIN.get(e["id"])
    if not x:
        return ""
    term = question(e).split(" ", 2)[2].rstrip("?")  # the word as the question writes it: "RAG", "inference"
    steps = "".join(f"<li>{escape(s)}</li>" for s in x["steps"])
    rows = (("Step by step", f"<ol>{steps}</ol>"), ("Example", escape(x["example"])), ("Why it matters", escape(x["why"])))
    return (f'<h2>{escape(x.get("head") or f"How {term} works")}</h2>\n<table class="explain"><tbody>'
            + "".join(f'<tr><th scope="row">{h}</th><td>{d}</td></tr>' for h, d in rows) + "</tbody></table>\n")


def _first_sentence(text: str) -> str:
    m = re.match(r"(.+?(?<!e\.g)(?<!i\.e)[.!?])(?=\s+[A-Z\"(]|$)", text)  # not at "e.g. the UK"
    return m.group(1) if m else text


def spans(entry: dict) -> list[tuple[int, int, str]]:
    """Where a meaning names other glossary words: (start, end, id), the first mention of each, in order."""
    text = entry["def"]
    found_at: list[tuple[int, int, str]] = []
    for e in glossary.ENTRIES:
        if e["id"] == entry["id"]:
            continue
        found = list(glossary._PATTERNS[e["id"]].finditer(text))  # a word ("parameters") over shorthand ("35B")
        m = next((m for m in found if re.search(r"[A-Za-z]{3}", m.group())), found[0] if found else None)
        if m and not any(m.start() < b and a < m.end() for a, b, _ in found_at):
            found_at.append((m.start(), m.end(), e["id"]))
    return sorted(found_at)


def _links(entry: dict) -> tuple[str, list[str]]:
    """The meaning as HTML, the first mention of each other glossary word linked to its page, and those words' ids."""
    text = entry["def"]
    spans_ = spans(entry)
    out, at = [], 0
    for a, b, key in spans_:
        out += [escape(text[at:a], quote=False), f'<a href="/glossary/{key}/">{escape(text[a:b], quote=False)}</a>']
        at = b
    return "".join(out) + escape(text[at:], quote=False), [key for _, _, key in spans_]


def related(entry: dict, named: list[str]) -> list[dict]:
    by_id = {e["id"]: e for e in glossary.ENTRIES}
    naming = [e["id"] for e in glossary.ENTRIES if e["id"] != entry["id"] and glossary.mentions(entry["id"], e["def"])]
    group = [e["id"] for e in glossary.ENTRIES if e["group"] == entry["group"] and e["id"] != entry["id"]]
    ids = list(dict.fromkeys(named + naming + group))
    return [by_id[i] for i in ids[:RELATED]]


def cloud(counts: list[tuple[dict, int]], label: str, small: bool = False) -> str:
    """Words sized by how many stories use them (the busiest biggest), A to Z, each linking to its page. `small`:
    smaller words in a roomier box (a word's page)."""
    if not counts:
        return ""
    top = max(n for _, n in counts)
    lo, span = (13, 9) if small else (14, 14)
    words = []
    for e, n in sorted(counts, key=lambda x: x[0]["term"].lower()):
        size = lo + round(span * (math.log(n) / math.log(top) if top > 1 else 1))
        colour = CLOUD_COLOURS[glossary.GROUPS.index(e["group"]) % len(CLOUD_COLOURS)]
        words.append(f'<a href="/glossary/{e["id"]}/" style="font-size:{size}px;color:{colour}"'
                     f'{" class=big" if size >= (20 if small else 23) else ""} title="{n} {"story" if n == 1 else "stories"}">'
                     f'{escape(e["term"])}</a>')
    return (f'<div class="cloud{" roomy" if small else ""}" aria-label="{escape(label)}">' + "\n".join(words)
            + "</div>")


def _row(e: dict) -> str:
    """A word in a list: its name, group, and its meaning's first sentence."""
    return (f'<li><div><a href="/glossary/{e["id"]}/">{escape(e["term"])}</a>'
            f'<span class="grp">{escape(e["group"])}</span></div>'
            f'<div class="short">{escape(_first_sentence(e["def"]))}</div></li>')


def _page(*args, **kw) -> str:
    """pages.page, marked gloss-page: the glossary's calm look in pages.css (no bold, thin lines; owner, 17 Dec 2026)."""
    return pages.page(*args, **kw).replace('<main class="cp">', '<main class="cp gloss-page">', 1)


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}"


def build(conn, cards: list[dict], out: Path, today: date) -> list[str]:
    """Write glossary/ and a page per word. Returns their paths."""
    parts = pages.frame(conn, len(cards))
    # the glossary's own pages need no Glossary button in their masthead
    parts = (re.sub(r'\s*<a class="subscribe-btn gl-open".*?</a>', "", parts[0], flags=re.S), parts[1])
    pages.write_css(out)
    # each recent story's glossary words: the past 7 days' counts (the cloud) and which words share stories
    week, since = (today - timedelta(days=7)).isoformat(), (today - timedelta(days=TOGETHER_DAYS)).isoformat()
    recent: Counter[str] = Counter()
    together: dict[str, Counter[str]] = {e["id"]: Counter() for e in glossary.ENTRIES}
    three = (today - timedelta(days=92)).isoformat()  # data.json's last 3 months, which the word's list reads
    latest: dict[str, list[dict]] = {}  # each word's stories, for the headlines in its page's HTML (seo.py)
    for c in cards:
        if (c.get("date") or "") < min(since, three):
            continue
        ids = glossary.terms_in(f"{c.get('title') or ''} {c.get('summary') or ''}")
        for i in ids if c.get("url") and c.get("title") else ():
            latest.setdefault(i, []).append(c)
        if c["date"] < since:
            continue
        if c["date"] >= week:
            recent.update(ids)
        for i in ids:
            together[i].update(j for j in ids if j != i)
    by_id = {e["id"]: e for e in glossary.ENTRIES}
    words = sorted(glossary.ENTRIES, key=lambda e: e["term"].lower())
    home = f"{rss.SITE}glossary/"
    note = 'Plain-English meanings, written by hand. The Glossary button on every page of the site opens them too.'
    paths = []
    for e in words:
        path = f"glossary/{e['id']}/"
        meaning, named = _links(e)
        n = recent[e["id"]]
        seen = (f"Mentioned in {n} {'story' if n == 1 else 'stories'} in the last 7 days." if n
                else "Not in the last 7 days' stories.")
        if e["added"] > glossary.LAUNCH.isoformat():
            seen += f" Added to the glossary on {_day(e['added'])}."
        body = (pages.band("research", BOOK, "photos/cartoons/pages/glossary.svg", e["term"], f"What does {e['term']} mean?",
                           meaning, f'<span class="kind"><i>AI glossary</i><i>{escape(e["group"])}</i><i class="lv l{glossary.LEVELS.index(glossary.difficulty(e))}">{glossary.difficulty(e)}</i></span>')
                + f'<p class="intro">{seen}</p>\n'
                + f'<p class="gl-map"><a href="/glossary/learn/?w={e["id"]}">What to learn before and after {escape(e["term"])}</a></p>\n'
                + explainer(e)
                + (f'<h2>Often in the same stories</h2>\n<p class="intro">The words that came up with {escape(e["term"])} '
                   f'in the last {TOGETHER_DAYS} days\' stories; the bigger, the more often.</p>\n'
                   + cloud([(by_id[i], k) for i, k in together[e["id"]].most_common(TOGETHER)], "Often in the same stories",
                           small=True)
                   if together[e["id"]] else "")
                + '<h2>Related terms</h2>\n<ul class="terms small">\n' + "\n".join(_row(r) for r in related(e, named))
                + "\n</ul>\n"
                f'<h2 id="stories">Latest stories with this word</h2>\n'
                f'<p class="intro"><span id="stories-count">The stories</span> in the last 3 months where the glossary '
                f'marks {escape(e["term"])}, from every stream, newest first.</p>\n'
                f'<ul id="word-stories" data-match="{escape(json.dumps(e["match"]))}"{" data-case=1" if e["case"] else ""}'
                f'{" data-ssr=1" if latest.get(e["id"]) else ""}>'
                + (seo.items(seo.newest(latest[e["id"]], 10)) if latest.get(e["id"]) else
                   '<li class="meta">Loading the stories…</li>') + '</ul>\n'
                '<button type="button" class="more-stories" id="more-stories" hidden>Show more stories</button>\n'
                + seo.data("story-data", latest.get(e["id"], []), ("category", "title", "url", "date", "source"))
                + STORIES_JS)
        data = {"@context": "https://schema.org", "@type": "DefinedTerm", "name": e["term"], "description": e["def"],
                "url": f"{rss.SITE}{path}", "inDefinedTermSet": home}
        (out / path).mkdir(parents=True, exist_ok=True)
        image = f"og/glossary/{e['id']}.png"  # the link preview: the question and the meaning (aipulse/og_cards.py)
        og_cards.draw(out / image, "AI glossary", og_cards.GLOSSARY, question(e), _first_sentence(e["def"]),
                      f"projectaipulse.com/{path.rstrip('/')}")
        (out / path / "index.html").write_text(_page(
            title(e), description(e),
            path, body, data, parts, ("/glossary/", "Back to the AI glossary (all words)"), note, image), encoding="utf-8")
        paths.append(path)
    letters: dict[str, list[dict]] = {}
    for e in words:
        letters.setdefault(e["term"][0].upper() if e["term"][0].isalpha() else "#", []).append(e)
    jump = "".join(f'<a href="/glossary/#{"num" if k == "#" else k}">{k}</a>' for k in letters)
    sections = "\n".join(f'<section><h2 id="{"num" if k == "#" else k}">{k}</h2>\n<ul class="terms">\n'
                         + "\n".join(_row(e) for e in es) + "\n</ul></section>" for k, es in letters.items())
    body = (pages.band("research", BOOK, "photos/cartoons/pages/glossary.svg", "AI glossary",
                       "What do the hard words in AI news mean?", f"The hard words in AI news, in plain English: "
                       f"{len(words)} words, A to Z. New words are added as new stories use them.")
            + '<p class="gl-map"><a href="/glossary/learn/">Learn AI words</a><a href="/glossary/biscuits/">Word biscuits</a></p>\n'
            + ('<h2>In the news · past 7 days</h2>\n<p class="intro">The glossary words in the last 7 days\' stories; '
               'the bigger the word, the more stories used it.</p>\n'
               + cloud([(by_id[i], n) for i, n in recent.most_common(CLOUD)], "In the news · past 7 days") if recent else "")
            + f'<h2>A to Z</h2>\n<nav class="letters" aria-label="Jump to a letter">{jump}</nav>\n'
            + f'<div id="az">\n{sections}\n</div>')
    data = {"@context": "https://schema.org", "@type": "DefinedTermSet", "name": "Pulse Central glossary", "url": home,
            "hasDefinedTerm": [{"@type": "DefinedTerm", "name": e["term"], "url": f"{rss.SITE}glossary/{e['id']}/"}
                               for e in words]}
    (out / "glossary").mkdir(parents=True, exist_ok=True)
    (out / "glossary" / "index.html").write_text(_page(
        "AI glossary: the hard words in AI news, in plain English · Pulse Central",
        f"{len(words)} AI words explained in plain English, from LLM and tokens to compute, agents and AI law. Written by hand.",
        "glossary/", body, data, parts, ("/", "Back to Pulse Central"), note), encoding="utf-8")
    # learn the words along routes (glossary_map.py), a page of its own so the glossary stays short (owner, 18 Dec 2026)
    (out / "glossary" / "learn").mkdir(parents=True, exist_ok=True)
    (out / "glossary" / "learn" / "index.html").write_text(_page(
        "Learn AI words: where to start and what comes next · Pulse Central",
        f"All {len(words)} AI words by topic: which to learn first, what each builds on, and what to learn next.",
        "glossary/learn/", pages.band("research", BOOK, "photos/cartoons/pages/glossary.svg", "Learn AI words",
                                      "Where do I start, and what comes next?",
                                      "Short routes through the words, in the order to learn them. Pick a word to see "
                                      "what to learn before it and after it, and where it came up in the news.")
        + glossary_map.body(glossary_map.links(), {k: seo.newest(cs, len(cs)) for k, cs in latest.items()}, today,
                            {k: [i for i, _ in v.most_common(glossary_map.WITH)] for k, v in together.items() if v}),
        {"@context": "https://schema.org", "@type": "WebPage", "name": "Learn AI words", "url": f"{home}learn/"},
        parts, ("/glossary/", "Back to the AI glossary (all words)"), note)
        .replace('<main class="cp gloss-page">', '<main class="cp gloss-page gloss-learn">', 1), encoding="utf-8")
    # Word biscuits: the words to play with, a page of its own, a button on the glossary (owner, 18 Dec 2026)
    biscuits.write(out, glossary_map.links(), {k: len(cs) for k, cs in latest.items()})
    (out / "glossary" / "biscuits").mkdir(parents=True, exist_ok=True)
    (out / "glossary" / "biscuits" / "index.html").write_text(_page(
        "Word biscuits: play with AI words · Pulse Central",
        "Three jars of AI words, Easy, Medium and Hard. Pour them out, put one on your plate and taste its meaning.",
        "glossary/biscuits/", pages.band("research", BOOK, "photos/cartoons/pages/glossary.svg", "Word biscuits",
                                         "Which AI word do you fancy?",
                                         "Pick a jar, then put a biscuit on your plate to taste it.")
        + biscuits.SECTION,
        {"@context": "https://schema.org", "@type": "WebPage", "name": "Word biscuits", "url": f"{home}biscuits/"},
        parts, ("/glossary/", "Back to the AI glossary (all words)"), note)
        .replace('<main class="cp gloss-page">', '<main class="cp gloss-page gloss-learn">', 1), encoding="utf-8")
    return ["glossary/", *paths, "glossary/learn/", "glossary/biscuits/"]
