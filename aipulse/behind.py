"""Behind the Numbers (monthly/<YYYY-MM>/behind-the-numbers/): a monthly piece, written by hand and approved by the
owner, on that month's strongest finding (findings.py). It answers one question: what we studied, the short answer
with the finding's chart, then what the record shows, what explains it, what it doesn't tell us and what to watch,
with the sources in small print. Neutral: no forecasts, scores or verdicts on companies. A month with no strong
finding has none.

The words are fixed once approved; the chart and the lab table come from the tables. Each piece lists the figures
its words use (`said`), and tests/test_behind.py fails when the tables no longer give them, so the words are
corrected rather than left wrong.
"""
from __future__ import annotations

import re
from collections import Counter
from html import escape
from pathlib import Path

from . import findings, kind_pages, monthly, pages, release_cards, rss

SLUG = "behind-the-numbers/"
NAME = "Behind the Numbers"


def path(month: str) -> str:
    return f"{monthly.path(month)}{SLUG}"


# ---------- The figures the words use ----------

TOP = 4  # a lab with this many major releases gets its own row in the lab table; the rest share one


def _us(month: str, t: dict) -> list[dict]:
    ms = findings._range(release_cards.SINCE[:7], month)
    return [r for r in t["releases"] if r["day"][:7] in ms and r["country"] == "US"]


def _of(rs: list[dict]) -> tuple[int, int]:
    return sum(map(findings._has_doc, rs)), len(rs)


def labs(month: str, t: dict) -> list[tuple[str, int, int]]:
    """(lab, releases, with a safety document) for US labs, most often with one first; small labs share a row."""
    rs = _us(month, t)
    n = Counter(r["lab"] for r in rs)
    big = sorted((lab for lab in n if n[lab] >= TOP), key=lambda lab: (-_of([r for r in rs if r["lab"] == lab])[0] / n[lab], -n[lab], lab))
    out = [(lab, n[lab], _of([r for r in rs if r["lab"] == lab])[0]) for lab in big]
    rest = [r for r in rs if n[r["lab"]] < TOP]
    if rest:
        k = len({r["lab"] for r in rest})
        out.append((f"{k} other US labs", len(rest), _of(rest)[0]))
    return out


def facts(month: str, t: dict) -> dict[str, tuple[int, int]]:
    """Every figure a piece's words can use, as (with a safety document, releases), from the tables."""
    ms = findings._range(release_cards.SINCE[:7], month)
    us = _us(month, t)
    cn = [r for r in t["releases"] if r["day"][:7] in ms and r["country"] == "China"]
    out = {"us": _of(us), "month": _of([r for r in us if r["day"][:7] == month]), "china": _of(cn),
           "closed": _of([r for r in us if not findings._open(r)]), "open": _of([r for r in us if findings._open(r)]),
           "launch day": (sum(r["safety"]["when"] == "day" for r in us), _of(us)[0])}
    for m in ms:
        out[findings._mon(m)] = _of([r for r in us if r["day"][:7] == m])
    for lab, n, k in labs(month, t):
        out[lab] = (k, n)
    return out


# ---------- The pieces, one a month, as approved ----------
# `said`: each figure the words use, as facts() names it. Paragraphs may hold <mark> and links; LABS marks where the
# lab table goes.

LABS = "{labs}"

PIECES: dict[str, dict] = {
    "2026-11": {
        "finding": "safety-documents-by-country",
        "question": "Which AI releases come with a safety document?",
        "checked": "6 December 2026",
        "said": {"us": (32, 54), "month": (7, 11), "china": (0, 15), "closed": (26, 39), "open": (6, 15),
                 "launch day": (29, 32), "August": (3, 8), "September": (9, 11), "October": (6, 14),
                 "Anthropic": (6, 6), "Thinking Machines": (4, 4), "OpenAI": (7, 8), "Nvidia": (0, 4)},
        "studied": [
            "Every major AI model release by a US or Chinese lab from 1 July to 30 November 2026: 69 releases in all, "
            "54 from US labs and 15 from Chinese labs. For each one we looked on the lab's own pages for a safety "
            "document: a system card, a model card with safety test results, or a technical report with them. We "
            "read each one by hand, on launch day and again for up to 30 days after."],
        "answer": [
            "<mark>32 of the 54 US releases</mark> came with a safety document. In November it was 7 of 11, from "
            "Anthropic, Google, OpenAI and Thinking Machines.",
            "Most of those documents come from a small group of labs. Five labs made 36 of the 54 US releases and "
            "published a document for 28 of them. The other ten US labs made 18 releases and published one for 4."],
        "parts": [
            ("What the record shows", [
                "The share moves a lot from month to month: 3 of 8 in August, 9 of 11 in September. The months with "
                "the highest shares are the months when the large labs released their main models. In September, "
                "Anthropic, Google and OpenAI between them launched nine models, and eight came with a document.",
                "Each lab tends to do the same thing every time:",
                LABS,
                "Anthropic and Thinking Machines published one for every release. OpenAI did so for all but one "
                "(GPT-5.6-Cyber, in August). Nvidia released four models in the Nemotron 3.5 family and none came "
                "with one.",
                "Almost all of them came out on launch day: 29 of the 32. The other three came 1, 4 and 11 days later "
                "(Gemini Robotics 2, Writer's Palmyra X6 and Reflection AI's Beam).",
                "The 15 Chinese releases in these months, from Alibaba, Baidu, DeepSeek, MiniMax, Moonshot, StepFun, "
                "Tencent and Z.ai, had no safety document on the labs' pages when we checked."]),
            ("What explains it", [
                "The records point to three things.",
                "The lab matters more than the month. Most of the change from month to month comes from which labs "
                "released something. October had 14 US releases, the most of any month, and 6 had a document. Seven "
                "of the eight without one came from labs that published one for few or none of their releases: "
                "Nvidia, Cloudflare, xAI and Microsoft.",
                "Closed models had one more often than open ones. 26 of the 39 US models you can only use through "
                "the lab's own app or service came with a safety document. 6 of the 15 whose weights you can "
                "download did. Five of those six came from Meta and Thinking Machines, which published them for open "
                "models as well as closed ones.",
                "At Google, a model card isn't always a safety document. Google published a model card for most of "
                "its releases. For four of the five without a safety document in our count (Gemini 3.5 Transcribe, "
                "Gemini 3.8 Live, Genie 4 and Gemini Omni 1.2 Flash), the model card was there but gave no safety "
                "test results. We count a document only when it includes results."]),
            ("What it doesn't tell us", [
                "A safety document shows that a lab published its testing. It doesn't show that a model is safe, and "
                "a missing one doesn't show that it isn't. We don't grade what the documents say.",
                "The count covers major releases only: models that two or more news outlets reported within three "
                "days of launch. Smaller releases aren't in it.",
                "We look on the lab's own pages. A document published somewhere else, or given only to a "
                "government, isn't counted.",
                "We read the pages in English: the lab's English-language posts and its model pages on Hugging Face. "
                "A document that a Chinese lab published only in Chinese would not be in this count."]),
            ("What to watch", [
                "Four November releases are still inside our 30-day window: Meta's Muse Ember, Google's Gemini "
                "Decision 1, Alibaba's Qwen4-Max and Z.ai's GLM-5.4. If a document appears for any of them within "
                "30 days of its launch, the November figure will change, and the finding page will show it.",
                "On 1 January 2027, New York's RAISE Act, as amended, takes effect, with safety and transparency "
                "rules for frontier AI developers. We'll count releases after that date in the same way."]),
        ],
        # the pages the words name, linked where first named (labs link to their releases page on their own)
        # labs with no page of their own here: their own site, or their Hugging Face organisation, as Release cards shows
        "links": {"RAISE Act": "https://www.nysenate.gov/legislation/bills/2025/S8828",
                  "finding page": "/findings/2026-11/safety-documents-by-country/",
                  "Thinking Machines": "https://thinkingmachines.ai/", "Cloudflare": "https://www.cloudflare.com/",
                  "MiniMax": "https://www.minimax.io/", "Reflection AI": "https://reflection.ai/",
                  "Writer": "https://writer.com/", "Tencent": "https://www.tencent.com/",
                  "Baidu": "https://huggingface.co/baidu", "Moonshot": "https://huggingface.co/moonshotai",
                  "StepFun": "https://huggingface.co/stepfun-ai", "Z.ai": "https://huggingface.co/zai-org"},
        "sources": [
            ("Release cards", "/release-cards/", "Every release and its safety document"),
            ("The finding", "/findings/2026-11/safety-documents-by-country/", "Every row behind the number"),
            ("RAISE Act (S8828)", "https://www.nysenate.gov/legislation/bills/2025/S8828", "The law, New York State Senate"),
            ("Dates ahead", "/tracker/", "When it takes effect"),
        ],
        "method": [
            ("Major release", "Two or more outlets within three days of launch"),
            ("Safety document", "Safety test results in a system card, model card or technical report, on the lab's own pages"),
            ("Labs", "By home country"),
        ],
    },
}


# ---------- HTML ----------

def lab_pages() -> dict[str, str]:
    """Each lab with its own page of releases on the site (releases/<lab>/)."""
    have = set(kind_pages.paths())
    return {lab: f"/releases/{kind_pages.slug(lab)}/" for lab in release_cards.COUNTRY
            if f"releases/{kind_pages.slug(lab)}/" in have}


def _labs_table(rows: list[tuple[str, int, int]], links: dict[str, str]) -> str:
    def name(lab):
        return f'<a href="{escape(links[lab])}"{_ext(links[lab])}>{escape(lab)}</a>' if lab in links else escape(lab)
    return ('<div class="fd-scroll"><table class="mt fd-rows bn-labs"><thead><tr><th>Lab</th><th>Major releases</th>'
            '<th>With a safety document</th></tr></thead><tbody>'
            + "".join(f"<tr><td>{name(lab)}</td><td>{n}</td><td>{k}</td></tr>" for lab, n, k in rows)
            + "</tbody></table></div>")


def _linked(p: str, links: dict[str, str], used: set[str]) -> str:
    """A paragraph with each name in `links` linked where the page first names it."""
    for name in sorted(links, key=len, reverse=True):
        if name in used:
            continue
        p, n = re.subn(rf"(?<![\w/>-]){re.escape(name)}(?![\w<])",
                       f'<a class="bn-a" href="{escape(links[name])}"{_ext(links[name])}>{escape(name)}</a>', p, count=1)
        if n:
            used.add(name)
    return p


def _paras(ps: list[str], table: str, links: dict[str, str], used: set[str]) -> str:
    return "".join(table if p == LABS else f"<p>{_linked(p, links, used)}</p>" for p in ps)


def _ext(url: str) -> str:
    return ' rel="noopener"' if url.startswith("http") else ""


def cite(month: str) -> str:
    p = PIECES[month]
    return f'Pulse Central ({month[:4]}). "{p["question"]}" {NAME}, {monthly.name(month)}. {rss.SITE}{path(month)}'


def _page(month: str, f: dict, t: dict, parts) -> str:
    p = PIECES[month]
    links = {**lab_pages(), **p.get("links", {})}
    used: set[str] = set()
    table = _labs_table(labs(month, t), links)
    body = (f'<div class="mi fdp bnp">\n<div class="topic-hero ins-hero"><img class="photo" src="/photos/cartoons/pages/monthly.svg" alt="">'
            f'<div class="over"><span class="kind">Pulse Central · {NAME}</span>'
            f'<span class="num">{monthly.name(month)}</span><h1>{escape(p["question"])}</h1></div></div>\n'
            f'<section class="fd-box"><h2>What we studied</h2>{_paras(p["studied"], table, links, used)}</section>\n'
            f'<section class="fd fd-lead"><div class="fd-in"><div><h2 class="bn-h">The short answer</h2>{_paras(p["answer"], table, links, used)}</div>'
            f'<div class="fd-fig">{f["chart"]}<p class="fd-read">How to read: {escape(f["read"])}</p></div></div></section>\n'
            + "".join(f'<section class="fd-box"><h2>{escape(h)}</h2>{_paras(ps, table, links, used)}</section>\n' for h, ps in p["parts"])
            + f'<section class="fd-box fd-cite-box"><h2>Cite this piece</h2><p class="fd-cite">{escape(cite(month))}</p>'
            f'<div class="fd-acts"><button class="fd-btn p" type="button" data-cite="{escape(cite(month))}">Copy citation</button>'
            f'<a class="fd-btn" href="/{f["path"]}">Open the finding</a></div></section>\n'
            '<section class="bn-src"><details class="bn-fold"><summary><span class="bn-k">Sources</span>'
            + "".join(f'<a class="bn-hl" href="{escape(u)}"{_ext(u)}>{escape(w)}</a>' for w, u, _ in p["sources"])
            + '</summary><table class="bn-st"><thead><tr><th>Source</th><th>What it gives</th></tr></thead><tbody>'
            + "".join(f'<tr><td><a href="{escape(u)}"{_ext(u)}>{escape(w)}</a></td><td>{escape(g)}</td></tr>' for w, u, g in p["sources"])
            + '</tbody></table></details><details class="bn-fold"><summary><span class="bn-k">How we counted</span></summary>'
            '<table class="bn-st"><tbody>'
            + "".join(f"<tr><th>{escape(k)}</th><td>{escape(v)}</td></tr>" for k, v in p["method"])
            + f'<tr><th>Checked</th><td>By hand, last on {escape(p["checked"])}</td></tr></tbody></table></details></section>\n'
            f'<nav class="issue-nav ins-nav"><a href="/{monthly.path(month)}">The {monthly.name(month)} issue</a>'
            f'<a href="/{f["path"]}">The finding</a></nav>\n</div>\n{findings.CITE_JS}')
    plain = " ".join(p["answer"]).replace("<mark>", "").replace("</mark>", "")
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": p["question"], "description": plain,
          "url": f"{rss.SITE}{path(month)}", "author": {"@type": "Organization", "name": "Pulse Central"},
          "publisher": {"@type": "Organization", "name": "Pulse Central"}, "isPartOf": f"{rss.SITE}{monthly.path(month)}"}
    return pages.page(f'{p["question"]} · {NAME} · Pulse Central', plain, path(month), body, ld, parts,
                      (f"/{monthly.path(month)}", f"The {monthly.name(month)} issue"))


def build(conn, out: Path, issues: list[str], found: dict, parts) -> dict[str, str]:
    """Each issue's piece, when it has one and its finding is there. `found`: each month's findings (findings.build).
    Returns month -> the piece's question, for the issue's link."""
    t = findings.tables(conn)
    made = {}
    for m in issues:
        p = PIECES.get(m)
        f = next((f for f in found.get(m, ([], []))[0] if p and f["slug"] == p["finding"]), None)
        if not p or not f:
            continue
        (out / path(m)).mkdir(parents=True, exist_ok=True)
        (out / path(m) / "index.html").write_text(_page(m, f, t, parts), encoding="utf-8")
        made[m] = p["question"]
    return made


def link(month: str, question: str) -> str:
    """The issue's way in, under What our records show."""
    return (f'<a class="ins-link bn-link" href="/{path(month)}"><span><span class="label">{NAME}</span>'
            f'<b>{escape(question)}</b>The month\'s strongest finding, in depth.</span>'
            '<span class="ins-go">Read the piece</span></a>')
