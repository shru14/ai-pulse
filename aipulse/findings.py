"""Findings (findings/<YYYY-MM>/<slug>/): what our hand-checked tables show each month, a page each to link to and
cite, and the monthly issue's first two sections (monthly.py): What our records show and The month's record.

A finding is a number from Release cards (release_cards.py, every new model from the labs we follow since 1 July 2026) or the AI safety hub
(safety.py, 2026), about its own month only (owner, 7 Dec 2026: no figures from other months), never a count of our own stories (those depend on the sources we
read, so they stay in the issue's news section). Each finding is made only when its counts are there; a month gets up
to MAX of them, in the order of KINDS, and none rather than a weak one. The record counts what happened that month:
model releases, safety documents and the stages laws passed on the Regulation tracker (bills/).

Every finding page holds its number, one sentence to quote, a chart, how it was counted, a citation and every row
behind the number with its source. findings/ lists them all.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path

from . import jurisdictions, monthly, pages, release_cards, rss, safety

PATH = "findings/"
MAX = 3  # findings an issue shows
RISK_MIN_DOCS, RISK_MIN = 5, 3  # a risk finding needs this many documents that month, and the risk in this many
COL = {"US": "var(--fd-us)", "China": "var(--fd-cn)"}
ADJ = {"US": "US", "China": "Chinese"}


def _mon(m: str) -> str:
    return date.fromisoformat(m + "-01").strftime("%B")


def _of(k: int, n: int) -> str:
    return f"{k} of {n}"


def _place(code: str) -> str:
    return {"US": "US", "EU": "EU", "GB": "UK"}.get(code, (jurisdictions.JURISDICTIONS.get(code) or (code,))[0])


# ---------- The tables ----------

def tables(conn) -> dict:
    """What findings read: the model releases (with whether each has a safety document), the safety documents and
    every stage a tracked bill passed, with its date."""
    stages = []
    for key, j, title, short, url, hist in conn.execute(
            "SELECT key, jurisdiction, title, short_title, url, history FROM bills"):
        for h in json.loads(hist or "[]"):
            if h.get("date"):
                stages.append({"key": key, "place": j, "title": short or title, "url": url, "stage": h["stage"],
                               "date": h["date"][:10]})
    return {"releases": release_cards.rows(), "docs": safety.docs(), "stages": stages}


def _has_doc(r: dict) -> bool:
    return r["safety"]["when"] != "none"


def _open(r: dict) -> bool:
    return r["weights"] != "Closed"


# ---------- Chart: one line per group, its share filled in, the count and % beside it ----------
# HTML, not a scaled SVG, so the words stay the same size in a wide card, a narrow one and on a phone.

def _dots(rows: list[tuple[str, int, int, str]]) -> str:
    """A row for each (name, with, of, colour): the name, a thin line that is the whole, filled to the share, and "7 of 11 · 64%".
    A group with none is left out: an empty line with "0%" says nothing (owner, 7 Dec 2026)."""
    rows = [r for r in rows if r[1]]
    out = [f'<div class="fd-sh" role="img" aria-label="{escape(", ".join(f"{r[0]}: {_of(r[1], r[2])}" for r in rows))}">']
    for name, k, n, colour in rows:
        v = k / n if n else 0
        out.append(f'<span class="k">{escape(name)}</span>'
                   f'<span class="tr"><i style="width:{v:.1%};background:{colour}"></i></span>'
                   f'<span class="v">{_of(k, n)}<small>{v:.0%}</small></span>')
    return "".join(out) + "</div>"


# ---------- The findings ----------

def _mine(month: str, t: dict) -> list[dict]:
    return [r for r in t["releases"] if r["day"][:7] == month]


def _safety_by_country(month: str, t: dict) -> dict | None:
    """US and Chinese labs: how many of their model releases that month came with a safety document."""
    rs = [r for r in _mine(month, t) if r["country"] in COL]
    tot = {c: (sum(_has_doc(r) for r in rs if r["country"] == c), sum(r["country"] == c for r in rs)) for c in COL}
    if min(n for _, n in tot.values()) < 2:
        return None
    low, high = sorted(COL, key=lambda c: tot[c][0] / tot[c][1])
    if tot[low][0] / tot[low][1] == tot[high][0] / tot[high][1]:
        return None
    kh, nh = tot[high]
    # what is there, not what isn't (owner, 6 Dec 2026): it leads with the labs that published, and who they are
    who = _and(sorted({r["lab"] for r in rs if r["country"] == high and _has_doc(r)}))
    # a release is looked for a safety document until RECHECK days after launch
    late = [r for r in rs if not _has_doc(r) and r["safety"]["checked"]
            < (date.fromisoformat(r["day"]) + timedelta(days=release_cards.RECHECK)).isoformat()]
    return {
        "slug": "safety-documents-by-country", "area": "Releases and safety",
        "big": _of(kh, nh), "small": f"{ADJ[high]} model releases in {_mon(month)} came with a safety document",
        "head": f"From <mark>{who}</mark>.", "why": "",
        "title": f"Safety documents for AI model releases by US and Chinese labs, {monthly.name(month)}",
        "chart": _dots([(f"{ADJ[c]} labs", *tot[c], COL[c]) for c in COL]),
        "read": "Each line is all of that country's model releases this month; the filled part came with a safety document.",
        "method": [("Model release", "A new AI model of any kind from the labs we follow, the same list for US and Chinese labs, found on the lab's own pages, Hugging Face or GitHub, or in a story."),
                   ("Safety document", "A system card, a model card with safety results or a technical report on the lab's own pages, read by hand, on launch day or later."),
                   ("Small counts", f"Chinese labs had {tot['China'][1]} model releases this month, so one release moves the share a lot.")]
                  + ([("Still checked", f"{len(late)} of these releases are under {release_cards.RECHECK} days old; we look for their safety documents until then.")] if late else []),
        "cols": ("Day", "Lab", "Model", "Safety document"),
        "rows": [(release_cards._day(r["day"]), f'{escape(r["lab"])} ({ADJ[r["country"]]})',
                  f'<a href="{escape(r["url"])}" rel="noopener">{escape(r["model"])}</a>',
                  f'<a href="{escape(r["safety"]["url"])}" rel="noopener">Yes</a>' if _has_doc(r) else "None found")
                 for r in sorted(rs, key=lambda r: r["day"], reverse=True)],
        "more": ("/release-cards/", "Release cards"),
    }


def _open_weights(month: str, t: dict) -> dict | None:
    """How many of the month's model releases can be downloaded, and from US and Chinese labs."""
    rs = _mine(month, t)
    if len(rs) < 3:
        return None
    k, n = sum(map(_open, rs)), len(rs)
    by = {c: [r for r in rs if r["country"] == c] for c in COL}
    parts = [f"{ADJ[c]} labs {_of(sum(map(_open, by[c])), len(by[c]))}" for c in COL if len(by[c]) >= 2 and any(map(_open, by[c]))]
    return {
        "slug": "open-weights", "area": "Releases",
        "big": _of(k, n), "small": f"model releases in {_mon(month)} can be downloaded",
        "head": (", ".join(parts) + ".") if parts else "", "why": "",
        "title": f"AI model releases whose weights can be downloaded, {monthly.name(month)}",
        "chart": _dots([("All labs", k, n, "var(--fd-focus)")]
                       + [(f"{ADJ[c]} labs", sum(map(_open, by[c])), len(by[c]), COL[c]) for c in COL if by[c] and any(map(_open, by[c]))]),
        "read": "Each line is all of that group's model releases this month; the filled part can be downloaded (open, or weights only).",
        "method": [("Model release", "A new AI model of any kind from the labs we follow, the same list for US and Chinese labs, found on the lab's own pages, Hugging Face or GitHub, or in a story."),
                   ("Downloadable", "Its weights are on Hugging Face: open (commercial use allowed) or weights only (it isn't). Checked on each model's page and licence.")],
        "cols": ("Day", "Lab", "Model", "Weights"),
        "rows": [(release_cards._day(r["day"]), escape(r["lab"]), f'<a href="{escape(r["url"])}" rel="noopener">{escape(r["model"])}</a>',
                  escape(r["weights"])) for r in sorted(rs, key=lambda r: r["day"], reverse=True)],
        "more": ("/release-cards/", "Release cards"),
    }


def _safety_count(month: str, t: dict) -> dict | None:
    """The month's safety documents: how many, of which kind, and who published them."""
    ds = [d for d in t["docs"] if d["date"][:7] == month]
    n = len(ds)
    if not n:
        return None
    kinds = Counter(d["kind"] for d in ds).most_common()
    k, c = kinds[0]
    who = Counter(safety.PUBLISHERS.get(by, "other") for by in {d["by"] for d in ds})  # publishers, not documents
    head = (f"<mark>{safety.KINDS[k][3][0].upper() + safety.KINDS[k][3][1:]}</mark> led, with {c}."
            + (" From " + _and([f"{who[w]} {name if who[w] != 1 else ONE[w]}" for w, name in PUBLISHED_BY.items() if who[w]]) + "."
               if len(who) > 1 else ""))
    return {
        "slug": "safety-documents", "area": "Safety",
        "big": str(n), "small": f"safety document{'s' * (n != 1)} published in {_mon(month)}",
        "head": head, "why": "",
        "title": f"AI safety documents published in {monthly.name(month)}",
        "chart": _dots([(safety.KINDS[kk][0], cc, n, "var(--fd-focus)") for kk, cc in kinds]),
        "read": "Each line is all of the month's safety documents; the filled part is the share of that kind.",
        "method": [("Safety document", "A system card, evaluation, red-teaming report or safety framework from an AI lab, a government safety institute, an independent evaluator or an industry body."),
                   ("Checked", "Each was read by hand on its publisher's own pages and dated by when it was published.")],
        "cols": ("Day", "Publisher", "Document", "Kind"),
        "rows": [(safety._day(d["date"]), escape(d["by"]), f'<a href="{escape(d["url"])}" rel="noopener">{escape(d["title"])}</a>',
                  safety.KINDS[d["kind"]][0]) for d in sorted(ds, key=lambda d: d["date"], reverse=True)],
        "more": ("/ai-safety-hub/", "AI safety hub"),
    }


def _risk(month: str, t: dict) -> dict | None:
    """The risk most of the month's safety documents looked at."""
    now = [d for d in t["docs"] if d["date"][:7] == month]
    if len(now) < RISK_MIN_DOCS:
        return None
    count = {r: sum(r in (d.get("risks") or ()) for d in now) for r in safety.RISKS}
    ranked = sorted((r for r in count if count[r]), key=lambda r: (-count[r], safety.RISKS[r][0]))
    if not ranked or count[ranked[0]] < RISK_MIN:
        return None
    best, k = ranked[0], count[ranked[0]]
    name = safety.RISKS[best][0]
    then = ranked[1:3]
    return {
        "slug": "risk-" + best, "area": "Safety",
        "big": _of(k, len(now)), "small": f"safety documents in {_mon(month)} looked at {name.lower()}",
        "head": "<mark>The risk they looked at most</mark>"
                + (f", then {_and([f'{safety.RISKS[r][0].lower()} ({count[r]})' for r in then])}." if then else "."),
        "why": f"{name}: {safety.RISKS[best][1][0].lower()}{safety.RISKS[best][1][1:]}",
        "title": f"{name} in AI safety documents, {monthly.name(month)}",
        "chart": _dots([(safety.RISKS[r][0], count[r], len(now), "var(--fd-focus)") for r in ranked[:5]]),
        "read": "Each line is all of the month's safety documents; the filled part looks at that risk. The five most looked at.",
        "method": [("Risk", "The risks a document covers are read from the document itself, by hand."),
                   ("Looked at most", f"Of the {len(safety.RISKS)} risks we tag, the one most of the month's documents cover.")],
        "cols": ("Day", "Publisher", "Document", "Kind"),
        "rows": [(safety._day(d["date"]), escape(d["by"]), f'<a href="{escape(d["url"])}" rel="noopener">{escape(d["title"])}</a>',
                  safety.KINDS[d["kind"]][0]) for d in sorted(now, key=lambda d: d["date"], reverse=True) if best in (d.get("risks") or ())],
        "more": ("/ai-safety-hub/", "AI safety hub"),
    }


KINDS = (_safety_by_country, _open_weights, _safety_count, _risk)  # in this order, the first leads


def _and(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def month_findings(month: str, t: dict) -> list[dict]:
    out = [f for f in (k(month, t) for k in KINDS) if f][:MAX]
    for f in out:
        f["month"] = month
        f["path"] = f"{PATH}{month}/{f['slug']}/"
        f["cite"] = f'Pulse Central ({month[:4]}). "{f["title"]}." {rss.SITE}{f["path"]}'
    return out


# ---------- The month's record ----------

STAGE_NAMES = {"in_force": "Came into force", "signed": "Signed", "passed_legislature": "Passed", "passed_chamber": "Passed a chamber",
               "introduced": "Introduced", "vetoed": "Rejected or vetoed", "withdrawn": "Withdrawn"}


def record(month: str, t: dict) -> list[dict]:
    """The boxes of The month's record: a title, the count, a line under it, short rows, and the table it comes from."""
    out = []
    rs = [r for r in t["releases"] if r["day"][:7] == month]
    if month >= release_cards.SINCE[:7] and rs:
        where = Counter(r["country"] or "Other" for r in rs).most_common()
        labs = Counter(r["lab"] for r in rs).most_common()
        top = [lab for lab, n in labs if n == labs[0][1]]
        out.append({"title": "Model releases", "n": len(rs),
                    "sub": ", ".join(f"{n} from {ADJ.get(c, c)} labs" for c, n in where),
                    "rows": [("Weights", f"{sum(map(_open, rs))} downloadable · {sum(not _open(r) for r in rs)} closed"),
                             ("With a safety document", _of(sum(map(_has_doc, rs)), len(rs)))]
                    + ([("Most releases", f"{_and(top)}, {labs[0][1]}")] if labs[0][1] > 1 else []),
                    "go": ("/release-cards/", "Release cards")})
    st = [s for s in t["stages"] if s["date"][:7] == month]
    if st:
        by = Counter(s["stage"] for s in st)
        rows = []
        for k in STAGE_NAMES:
            if by[k]:
                places = Counter(_place(s["place"]) for s in st if s["stage"] == k).most_common(3)
                rows.append((STAGE_NAMES[k], " · ".join(f"{p} {n}" for p, n in places)))
        n_places = len({s["place"] for s in t["stages"]})
        out.append({"title": "Bill and law stages", "n": len(st),
                    "sub": f"Stages passed by bills in the {n_places} places the tracker follows",
                    "rows": rows[:4], "go": ("/tracker/", "Regulation tracker")})
    ds = [d for d in t["docs"] if d["date"][:7] == month]
    if ds:
        kinds = Counter(d["kind"] for d in ds).most_common()
        who = Counter(safety.PUBLISHERS.get(d["by"], "other") for d in ds)
        out.append({"title": "Safety documents", "n": len(ds),
                    "sub": ", ".join(f"{who[k]} from {w}" for k, w in PUBLISHED_BY.items() if who[k]),
                    "rows": [(safety.KINDS[k][0], str(n)) for k, n in kinds],
                    "go": ("/ai-safety-hub/", "AI safety hub")})
    return out


ONE = {"lab": "AI lab", "institute": "safety institute", "evaluator": "evaluator", "industry": "industry body",
       "panel": "expert panel", "other": "other"}
PUBLISHED_BY = {"lab": "AI labs", "institute": "safety institutes", "evaluator": "evaluators", "industry": "industry bodies",
                "panel": "expert panels", "other": "others"}


# ---------- HTML ----------

def card(f: dict, lead: bool = False) -> str:
    """A finding in the issue: its number, the sentence to quote, its chart, and the buttons to its page."""
    words = (f'<div class="fd-tag">{"Finding of the month · " if lead else ""}{escape(f["area"])}</div>'
             f'<div class="fd-big">{escape(f["big"])}<small>{escape(f["small"])}</small></div>'
             f'<p class="fd-head">{f["head"]}</p>' + (f'<p class="fd-why">{escape(f["why"])}</p>' if f["why"] else ""))
    acts = (f'<div class="fd-acts"><a class="fd-btn p" href="/{f["path"]}">Open the finding</a>'
            f'<button class="fd-btn" type="button" data-cite="{escape(f["cite"])}">Copy citation</button></div>')
    chart = f'<div class="fd-fig">{f["chart"]}<p class="fd-read">How to read: {escape(f["read"])}</p></div>'
    return (f'<section class="fd{" fd-lead" if lead else ""}"><div class="fd-in"><div>{words}{acts if lead else ""}</div>{chart}</div>'
            f'<p class="fd-cite">{escape(f["cite"])}</p>{"" if lead else acts}</section>')


def section(fs: list[dict]) -> str:
    if not fs:
        return ""
    rest = "".join(card(f) for f in fs[1:])
    if len(fs) == 2:  # one more finding: the full width, as the lead
        return card(fs[0], lead=True) + rest
    return card(fs[0], lead=True) + (f'<div class="fd-two">{rest}</div>' if rest else "")


def record_html(boxes: list[dict]) -> str:
    return '<div class="fd-rec">' + "".join(
        f'<section class="fd-box"><h3>{escape(b["title"])}</h3><div class="fd-n">{b["n"]}</div>'
        f'<p class="fd-sub">{escape(b["sub"])}</p><table class="fd-t"><tbody>'
        + "".join(f'<tr><th>{escape(k)}</th><td>{escape(v)}</td></tr>' for k, v in b["rows"])
        + f'</tbody></table><a class="fd-btn" href="{b["go"][0]}">{escape(b["go"][1])}</a></section>' for b in boxes) + "</div>"


CITE_JS = r"""<script>
document.addEventListener("click", e => {
  const b = e.target.closest("[data-cite]");
  if(!b) return;
  const done = () => { const t = b.textContent; b.textContent = "Copied"; setTimeout(() => b.textContent = t, 1600); };
  (navigator.clipboard ? navigator.clipboard.writeText(b.dataset.cite) : Promise.reject()).then(done, () => window.prompt("Copy this citation:", b.dataset.cite));
});
</script>"""


def _page(f: dict, parts) -> str:
    m = f["month"]
    body = (f'<div class="mi fdp">\n<div class="topic-hero ins-hero"><img class="photo" src="/photos/cartoons/pages/monthly.svg" alt="">'
            f'<div class="over"><span class="kind">Pulse Central · Finding · {escape(f["area"])}</span>'
            f'<span class="num">{monthly.name(m)}</span><h1>{escape(f["big"])} {escape(f["small"])}</h1></div></div>\n'
            f'<section class="fd fd-lead"><div class="fd-in"><div><div class="fd-big">{escape(f["big"])}<small>{escape(f["small"])}</small></div>'
            f'<p class="fd-head">{f["head"]}</p>' + (f'<p class="fd-why">{escape(f["why"])}</p>' if f["why"] else "")
            + f'</div><div class="fd-fig">{f["chart"]}<p class="fd-read">How to read: {escape(f["read"])}</p></div></div></section>\n'
            f'<section class="fd-box fd-cite-box"><h2>Cite this finding</h2><p class="fd-cite">{escape(f["cite"])}</p>'
            f'<div class="fd-acts"><button class="fd-btn p" type="button" data-cite="{escape(f["cite"])}">Copy citation</button>'
            f'<a class="fd-btn" href="{f["more"][0]}">{escape(f["more"][1])}</a></div></section>\n'
            f'<section class="fd-box"><h2>Every row behind the number</h2><div class="fd-scroll"><table class="mt fd-rows"><thead><tr>'
            + "".join(f"<th>{c}</th>" for c in f["cols"]) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in f["rows"]) + "</tbody></table></div></section>\n"
            '<section class="fd-box"><h2>About these counts</h2><table class="fd-t"><tbody>'
            + "".join(f"<tr><th>{escape(k)}</th><td>{escape(v)}</td></tr>" for k, v in f["method"]) + "</tbody></table></section>\n"
            f'<nav class="issue-nav ins-nav"><a href="/{monthly.path(m)}">The {monthly.name(m)} issue</a><a href="/{PATH}">All findings</a></nav>\n'
            f'</div>\n{CITE_JS}')
    plain = f'{f["big"]} {f["small"]}. ' + f["head"].replace("<mark>", "").replace("</mark>", "")
    ld = {"@context": "https://schema.org", "@type": "Dataset", "name": f["title"], "description": plain,
          "url": f"{rss.SITE}{f['path']}", "creator": {"@type": "Organization", "name": "Pulse Central"},
          "temporalCoverage": m}
    return pages.page(f'{f["title"]} · Pulse Central', plain, f["path"], body, ld, parts,
                      (f"/{monthly.path(m)}", f"The {monthly.name(m)} issue"))


def build(conn, out: Path, issues: list[str], parts) -> tuple[dict[str, tuple[list[dict], list[dict]]], list[str]]:
    """Each issue's findings and record (for monthly.py), every finding's page and findings/. Returns them and the
    pages' paths."""
    t = tables(conn)
    each = {m: (month_findings(m, t), record(m, t)) for m in issues}
    paths = []
    for m, (fs, _) in each.items():
        for f in fs:
            (out / f["path"]).mkdir(parents=True, exist_ok=True)
            (out / f["path"] / "index.html").write_text(_page(f, parts), encoding="utf-8")
            paths.append(f["path"])
    rows = "".join(f'<tr><td>{monthly.name(m)}</td><td><a href="/{f["path"]}">{escape(f["big"])} {escape(f["small"])}</a></td>'
                   f'<td>{escape(f["area"])}</td></tr>' for m in reversed(issues) for f in each[m][0])
    what = ("Numbers from the tables we check by hand, each with its chart, how it was counted, a citation and every row "
            "behind it. Each month's findings open its monthly issue.")
    body = ('<div class="ft">\n' + pages.band("all", "M4 19h16M7 16V9M12 16V5M17 16v-4", "photos/cartoons/pages/monthly.svg", "Findings",
                                              "What do our records show?", escape(what))
            + '<div class="fd-scroll"><table class="mt fd-rows"><thead><tr><th>Month</th><th>Finding</th><th>About</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div></div>')
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Findings", "description": what, "url": f"{rss.SITE}{PATH}"}
    (out / PATH).mkdir(parents=True, exist_ok=True)
    (out / PATH / "index.html").write_text(pages.page("Findings · Pulse Central", what, PATH, body, ld, parts, ("/monthly/", "All monthly issues")),
                                           encoding="utf-8")
    return each, [PATH, *paths]
