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

import math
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
# Each piece is about its own month only: every figure, the chart and the lab table count that month's releases.


def _mine(month: str, t: dict, country: str) -> list[dict]:
    return [r for r in t["releases"] if r["day"][:7] == month and r["country"] == country]


def _of(rs: list[dict]) -> tuple[int, int]:
    return sum(map(findings._has_doc, rs)), len(rs)


def labs(month: str, t: dict) -> list[tuple[str, int, int]]:
    """(lab, releases, with a safety document) for each US lab that month, most often with one first."""
    rs = _mine(month, t, "US")
    n = Counter(r["lab"] for r in rs)
    k = {lab: _of([r for r in rs if r["lab"] == lab])[0] for lab in n}
    return [(lab, n[lab], k[lab]) for lab in sorted(n, key=lambda lab: (-k[lab] / n[lab], -n[lab], lab))]


def facts(month: str, t: dict) -> dict[str, tuple[int, int]]:
    """Every figure a piece's words can use, as (with a safety document, releases), from that month's rows."""
    us = _mine(month, t, "US")
    general = [r for r in us if release_cards.KIND.get(r["model"]) == "General"]
    out = {"us": _of(us), "china": _of(_mine(month, t, "China")),
           "closed": _of([r for r in us if not findings._open(r)]), "open": _of([r for r in us if findings._open(r)]),
           "general": _of(general), "specialist": _of([r for r in us if r not in general]),
           "launch day": (sum(r["safety"]["when"] == "day" for r in us), _of(us)[0])}
    for lab, n, k in labs(month, t):
        out[lab] = (k, n)
    return out


def chart(month: str, t: dict) -> str:
    """For US and for Chinese labs, the share of the month's model releases with a safety document (findings' chart)."""
    return findings._dots([(f"{findings.ADJ[c]} labs", *_of(_mine(month, t, c)), findings.COL[c]) for c in findings.COL])


READ = "Each line is all of that country's model releases this month; the filled part came with a safety document."


# ---------- The pieces, one a month, as approved ----------
# `said`: each figure the words use, as facts() names it. Paragraphs may hold <mark> and links; LABS marks where the
# lab table goes.

LABS = "{labs}"


def _studied(month: str, us: int, cn: int) -> list[str]:
    return [f"{us + cn} AI model releases in {monthly.name(month)}: {us} from US labs, {cn} from Chinese labs. We "
            "checked each lab's own pages by hand for a safety document with test results, up to 30 days after launch."]


# the same limits hold every month
LIMITS = ("What it doesn't tell us", [
    "A safety document shows that a lab published its testing. It doesn't show that a model is safe, and a missing "
    "one doesn't show that it isn't. We don't grade what the documents say.",
    "A month is a small count. One release more or less moves the share a lot, so this piece reads the month on its "
    "own and doesn't compare it with other months.",
    "The count covers every new model, of any kind, from the labs we follow: the same list of labs for both "
    "countries. Labs we don't follow aren't in it.",
    "We look on the lab's own pages. A document published somewhere else, or given only to a government, isn't "
    "counted.",
    "We read the pages in English: the lab's English-language posts and its model pages on Hugging Face. A document "
    "that a Chinese lab published only in Chinese would not be in this count."])

# labs with no page of their own here: their own site, or their Hugging Face organisation
LINKS = {"Thinking Machines": "https://thinkingmachines.ai/", "Cloudflare": "https://www.cloudflare.com/",
         "MiniMax": "https://www.minimax.io/", "Reflection AI": "https://reflection.ai/", "Writer": "https://writer.com/",
         "Tencent": "https://www.tencent.com/", "Baidu": "https://huggingface.co/baidu",
         "Moonshot": "https://huggingface.co/moonshotai", "StepFun": "https://huggingface.co/stepfun-ai",
         "Z.ai": "https://huggingface.co/zai-org"}

METHOD = [("Model release", "Any new model from the labs we follow, the same list for both countries"),
          ("Safety document", "Safety test results in a system card, model card or technical report, on the lab's own pages"),
          ("General or one job", "As Release cards sorts each model: general-purpose, or built for one job such as voice"),
          ("Labs", "By home country")]


def _finding(month: str) -> str:
    return f"/findings/{month}/safety-documents-by-country/"


def _sources(month: str, more=()) -> list[tuple[str, str, str]]:
    return [("Release cards", "/release-cards/", "Every release and its safety document"),
            ("The finding", _finding(month), "Every row behind the number"), *more]


def _piece(month: str, said: dict, answer: list[str], parts: list, links: dict | None = None, more=()) -> dict:
    return {"finding": "safety-documents-by-country",
            "question": f"Which AI releases came with a safety document in {monthly.name(month)[:-5]}?",
            "said": said, "studied": _studied(month, said["us"][1], said["china"][1]), "answer": answer,
            "parts": [*parts, LIMITS] if not more else [*parts, LIMITS, more[0]],
            "links": {**LINKS, "finding page": _finding(month), **(links or {})},
            "sources": _sources(month, more[1] if more else ()), "method": METHOD}


# ---------- The pieces, one a month, each on that month's releases only ----------
# `said`: each figure the words use, as facts() names it. Paragraphs may hold <mark> and links; LABS marks where the
# lab table goes.

PIECES: dict[str, dict] = {
    "2026-07": _piece("2026-07",
        {"us": (9, 15), "china": (0, 4), "closed": (7, 11), "open": (2, 4), "general": (6, 7), "specialist": (3, 8),
         "launch day": (8, 9), "Thinking Machines": (2, 2), "OpenAI": (1, 1), "Anthropic": (1, 1), "Meta": (1, 1),
         "Microsoft": (1, 1), "Google": (3, 5), "Nvidia": (0, 2), "xAI": (0, 2)},
        ["<mark>9 of the 15 US releases</mark> in July came with a safety document, from Anthropic, Google, Meta, "
         "Microsoft, OpenAI and Thinking Machines.",
         "Five of those six labs published one for every release they made in July. Google published one for 3 of "
         "its 5."],
        [("What the record shows", [
            "Each lab's July releases:",
            LABS,
            "Thinking Machines released two models, Inkling and Inkling Small, and published a safety document for "
            "both. Anyone can download their weights.",
            "Eight of the nine came out on launch day. Google's came a day later, for Gemini Robotics 2.",
            "xAI's Grok 4.5 and Grok Voice 2.0, Nvidia's Cosmos 3 Edge and StormScope-Meteosat, and Google's Gemini "
            "3.5 Flash Cyber and Lyria 3.5 had no safety document when we checked.",
            "The four Chinese releases, DeepSeek V4 Flash 0731, Moonshot's Kimi K3, MiniMax H3 and Tencent's Hy3, "
            "had no safety document on the labs' pages when we checked."]),
         ("What explains it", [
            "The records point to two things.",
            "General-purpose models had one far more often. 6 of the 7 came with a safety document; xAI's Grok 4.5 "
            "didn't. 3 of the 8 built for one job did: OpenAI's GPT-Live for voice, Microsoft's MAI-Cyber-1-Flash "
            "for cybersecurity and Google's Gemini Robotics 2 for robots.",
            "Closed models had one more often than open ones. 7 of the 11 US models you can only use through the "
            "lab's own app or service came with a safety document. 2 of the 4 whose weights you can download did, "
            "both from Thinking Machines."])]),
    "2026-08": _piece("2026-08",
        {"us": (3, 13), "china": (0, 11), "closed": (2, 6), "open": (1, 7), "general": (3, 6), "specialist": (0, 7),
         "launch day": (2, 3), "Google": (1, 5), "Meta": (1, 1), "Writer": (1, 1), "OpenAI": (0, 1), "Nvidia": (0, 3),
         "xAI": (0, 1), "IBM": (0, 1)},
        ["<mark>3 of the 13 US releases</mark> in August came with a safety document: Meta's Muse Glimmer, Google's "
         "Gemini 3.7 Flash and Writer's Palmyra X6.",
         "All three were general-purpose models: 3 of the 6 released that month."],
        [("What the record shows", [
            "Each lab's August releases:",
            LABS,
            "Two came out on launch day. Writer's came 4 days later, in Palmyra X6's technical report.",
            "Muse Glimmer was the one model you can download that came with a safety document: 1 of 7. Nvidia's "
            "three releases (Nemotron 3.5 Lightning, NemotronLabs VoiceChat 11B and Alpamayo 2 Super), IBM's Granite "
            "4.2 and Google's WeatherNext Cyclones and TimesFM-3 had none when we checked.",
            "OpenAI's GPT-5.6-Cyber, xAI's Grok 4.6 and Google's Gemini 3.5 Transcribe and Gemini Omni 1.1 Flash had "
            "no safety document when we checked.",
            "The 11 Chinese releases, five from Alibaba, two each from DeepSeek and Z.ai, and one each from MiniMax "
            "and Tencent, had no safety document on the labs' pages when we checked."]),
         ("What explains it", [
            "The records point to two things.",
            "Models built for one job came without one. August had seven: OpenAI's GPT-5.6-Cyber for cybersecurity, "
            "Google's Gemini 3.5 Transcribe and Nvidia's VoiceChat for speech, Google's Gemini Omni 1.1 Flash for "
            "video, Nvidia's Alpamayo 2 Super for driving, and Google's WeatherNext Cyclones and TimesFM-3 for "
            "forecasting.",
            "At Google, a model card isn't always a safety document. Gemini 3.5 Transcribe had a model card, but it "
            "gave no safety test results. We count a document only when it includes results."])]),
    "2026-09": _piece("2026-09",
        {"us": (10, 17), "china": (0, 5), "closed": (10, 15), "open": (0, 2), "general": (9, 10), "specialist": (1, 7),
         "launch day": (10, 10), "OpenAI": (4, 4), "Anthropic": (3, 3), "xAI": (1, 2), "Google": (2, 5),
         "Nvidia": (0, 2), "Meta": (0, 1)},
        ["<mark>10 of the 17 US releases</mark> in September came with a safety document, from Anthropic, Google, "
         "OpenAI and xAI.",
         "Anthropic and OpenAI published one for every release they made in September: seven between them."],
        [("What the record shows", [
            "Each lab's September releases:",
            LABS,
            "Anthropic (Claude Fable 5.1, Claude Opus 5.5 and Claude Sonnet 5.5) and OpenAI (GPT-6 Astra, GPT-6 Sol "
            "and Luna, GPT-6.1 Sol and GPT-Image-2.5) published one for each release. Google published one for "
            "Gemini 3.8 Flash and Gemini 4 Argon, and xAI for Grok 4.7.",
            "All ten came out on launch day.",
            "Meta's Muse Spark 1.3, Google's Gemini 3.8 Live, Gemini 3.8 Flash TTS and WeatherNext 3, xAI's Grok "
            "Voice Transcribe 2.0 and Nvidia's Nemotron 3 Diarization and Nemotron-Labs-Image had no safety document "
            "when we checked. The two Nvidia models were the month's only US releases you can download.",
            "The five Chinese releases, three from Alibaba and one each from DeepSeek and Tencent, had no safety "
            "document on the labs' pages when we checked."]),
         ("What explains it", [
            "The records point to two things.",
            "General-purpose models had one almost every time: 9 of the 10. Meta's Muse Spark 1.3 was the one "
            "without. Models built for one job mostly didn't: 1 of the 7 did, OpenAI's GPT-Image-2.5 for images. "
            "Four of the seven were for speech.",
            "At Google, a model card isn't always a safety document. Gemini 3.8 Live and Gemini 3.8 Flash TTS had "
            "model cards, but they gave no safety test results. We count a document only when it includes "
            "results."])]),
    "2026-10": _piece("2026-10",
        {"us": (7, 16), "china": (0, 9), "closed": (5, 8), "open": (2, 8), "general": (6, 8), "specialist": (1, 8),
         "launch day": (6, 7), "Meta": (2, 2), "OpenAI": (2, 2), "Anthropic": (1, 1), "Reflection AI": (1, 1),
         "Google": (1, 3), "Nvidia": (0, 4), "IBM": (0, 1), "Microsoft": (0, 1), "xAI": (0, 1)},
        ["<mark>7 of the 16 US releases</mark> in October came with a safety document, from Anthropic, Google, Meta, "
         "OpenAI and Reflection AI.",
         "Six were general-purpose models: 6 of the 8 released that month. The seventh was OpenAI's GPT-Live-1.1, "
         "for voice."],
        [("What the record shows", [
            "Each lab's October releases:",
            LABS,
            "Meta published one for both of its releases: Muse Wonder, used through Meta's own service, and Muse "
            "Spark Open, which anyone can download.",
            "Six of the seven came out on launch day. Reflection AI's came 11 days later, with Beam's downloadable "
            "weights.",
            "Nvidia's four Nemotron 3.5 models, Google's Genie 4 and EmbeddingGemma 2, IBM's Granite Speech 5.0, "
            "Microsoft's MAI-Transcribe-2 and xAI's Grok Voice 3.0 had no safety document when we checked.",
            "The nine Chinese releases, three from Tencent and one each from Alibaba, Baidu, DeepSeek, MiniMax, "
            "Moonshot and StepFun, had no safety document on the labs' pages when we checked."]),
         ("What explains it", [
            "The records point to two things.",
            "The kind of model matters. October had eight US models built for one job: five for speech (OpenAI's "
            "GPT-Live-1.1, Microsoft's MAI-Transcribe-2, xAI's Grok Voice 3.0, Nvidia's Nemotron 3.5 Transcribe and "
            "IBM's Granite Speech 5.0), Nvidia's Nemotron 3.5 Parse for reading documents, Google's EmbeddingGemma 2 "
            "for search and its world model Genie 4. Only GPT-Live-1.1 came with a safety document. The two "
            "general-purpose models without one were Nvidia's Nemotron 3.5 Super VL and Bolt.",
            "At Google, a model card isn't always a safety document. Genie 4 had a model card, but it gave no safety "
            "test results. We count a document only when it includes results."])]),
    "2026-11": _piece("2026-11",
        {"us": (9, 21), "china": (0, 7), "closed": (8, 14), "open": (1, 7), "general": (6, 10), "specialist": (3, 11),
         "launch day": (9, 9), "OpenAI": (3, 3), "Thinking Machines": (2, 2), "Anthropic": (1, 1), "Google": (3, 5),
         "Microsoft": (0, 4), "Nvidia": (0, 2), "IBM": (0, 1), "Meta": (0, 1), "Reflection AI": (0, 1),
         "Ricursive Intelligence": (0, 1)},
        ["<mark>9 of the 21 US releases</mark> in November came with a safety document, from Anthropic, Google, "
         "OpenAI and Thinking Machines.",
         "Three of those labs published one for every release they made in November: OpenAI for its three, Thinking "
         "Machines for both of its, Anthropic for its one."],
        [("What the record shows", [
            "Each lab's November releases:",
            LABS,
            "Google released five models and three came with a document: Gemini 4 Neon, Gemini 4 Hydrogen and Gemini "
            "Robotics 2.5. The other two were built for one job: Gemini Omni 1.2 Flash for video and Gemini Decision "
            "1 for classification.",
            "All nine came out on launch day.",
            "Microsoft released four models (MAI-Code-2, MAI-Image-2.7, MAI-Cyber-2-Flash and Aion 1.0) and none "
            "came with a safety document when we checked. Nor did Nvidia's Alpamayo 2 Edge and Nemotron-Labs-Sigma, "
            "IBM's Granite Docling V2, Reflection AI's Iris models, Meta's Muse Ember or Ricursive Intelligence's "
            "Ripple-65B Preview.",
            "The seven Chinese releases, three from Tencent and one each from Alibaba, Baidu, MiniMax and Z.ai, had "
            "no safety document on the labs' pages when we checked."]),
         ("What explains it", [
            "The records point to two things.",
            "General-purpose models had one more often. 6 of the 10 general-purpose US models came with a safety "
            "document. Of the 11 built for one job, 3 did: OpenAI's GPT-6 Cyber and GPT-Image-2.6, and Google's "
            "Gemini Robotics 2.5.",
            "At Google, a model card isn't always a safety document. Gemini Omni 1.2 Flash had a model card, but it "
            "gave no safety test results. We count a document only when it includes results."])],
        links={"RAISE Act": "https://www.nysenate.gov/legislation/bills/2025/S8828"},
        more=(("What to watch", [
            "Most of November's releases without a document are still inside our 30-day window, among them Meta's "
            "Muse Ember, Google's Gemini Decision 1, Microsoft's four models, Alibaba's Qwen4-Max and Z.ai's GLM-5.4. "
            "If a document appears for any of them within 30 days of its launch, the November figure will change, "
            "and the finding page will show it.",
            "On 1 January 2027, New York's RAISE Act, as amended, takes effect, with safety and transparency rules "
            "for frontier AI developers. We'll count releases after that date in the same way."]),
            (("RAISE Act (S8828)", "https://www.nysenate.gov/legislation/bills/2025/S8828", "The law, New York State Senate"),
             ("Dates ahead", "/tracker/", "When it takes effect")))),
}


def checked(month: str, t: dict) -> str:
    """The last day we looked at the month's releases by hand."""
    days = [r["safety"]["checked"] for r in t["releases"] if r["day"][:7] == month and r["safety"].get("checked")]
    return release_cards._day(max(days)) if days else ""


# ---------- The piece at a glance (the page's top) ----------
# The piece's figures as one row of rings, so a reader who only looks at the top still gets the answer.

GLANCE = [  # (facts() name, what it counts, colour)
    ("us", "US releases with a safety document", "var(--fd-us)"),
    ("china", "Chinese releases with one", "var(--fd-cn)"),
    ("general", "US general-purpose models with one", "var(--fd-us)"),
    ("specialist", "US models built for one job with one", "var(--fd-us)"),
    ("launch day", "of those documents out on launch day", "var(--fd-us)"),
]


def _ring(k: int, n: int, colour: str) -> str:
    r, w = 26, 5
    arc = 2 * math.pi * r * k / n
    return (f'<svg class="bn-ring" viewBox="0 0 64 64" aria-hidden="true">'
            f'<circle cx="32" cy="32" r="{r}" fill="none" stroke="var(--fd-box)" stroke-width="{w}"/>'
            + (f'<circle cx="32" cy="32" r="{r}" fill="none" stroke="{colour}" stroke-width="{w}" '
               f'stroke-dasharray="{arc:.2f} 999" transform="rotate(-90 32 32)"/>' if k else "")
            + "</svg>")


def glance(month: str, t: dict) -> str:
    """The page's top: each of the piece's shares as a ring with its count, in one row."""
    f = facts(month, t)
    boxes = [(f[k], what, colour) for k, what, colour in GLANCE if f.get(k) and f[k][0]]  # a 0 says nothing: left out
    if not boxes:
        return ""
    return (f'<section class="fd-box bn-glance"><h2>{escape(monthly.name(month)[:-5])} at a glance</h2><div class="bn-rec">'
            + "".join(f'<div class="bn-rb" role="img" aria-label="{k} of {n} {escape(what)}">{_ring(k, n, colour)}'
                      f'<b>{k} of {n}</b><span>{escape(what)}</span></div>' for (k, n), what, colour in boxes)
            + "</div></section>\n")


# ---------- HTML ----------

def lab_pages() -> dict[str, str]:
    """Each lab with its own page of releases on the site (releases/<lab>/)."""
    have = set(kind_pages.paths())
    return {lab: f"/releases/{kind_pages.slug(lab)}/" for lab in release_cards.COUNTRY
            if f"releases/{kind_pages.slug(lab)}/" in have}


def _labs_table(rows: list[tuple[str, int, int]], links: dict[str, str]) -> str:
    def name(lab):
        return f'<a href="{escape(links[lab])}"{_ext(links[lab])}>{escape(lab)}</a>' if lab in links else escape(lab)
    return ('<div class="fd-scroll"><table class="mt fd-rows bn-labs"><thead><tr><th>Lab</th><th>Model releases</th>'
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
            + glance(month, t)
            + f'<section class="fd-box"><h2>What we studied</h2>{_paras(p["studied"], table, links, used)}</section>\n'
            f'<section class="fd fd-lead"><div class="fd-in"><div><h2 class="bn-h">The short answer</h2>{_paras(p["answer"], table, links, used)}</div>'
            f'<div class="fd-fig">{chart(month, t)}<p class="fd-read">How to read: {escape(READ)}</p></div></div></section>\n'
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
            + f'<tr><th>Checked</th><td>By hand, last on {escape(checked(month, t))}</td></tr></tbody></table></details></section>\n'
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
