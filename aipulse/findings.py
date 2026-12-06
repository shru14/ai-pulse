"""Findings (findings/<YYYY-MM>/<slug>/): what our hand-checked tables show each month, a page each to link to and
cite, and the monthly issue's first two sections (monthly.py): What our records show and The month's record.

A finding is a number from Release cards (release_cards.py, major releases since 1 July 2026) or the AI safety hub
(safety.py, 2026), compared with the months before, never a count of our own stories (those depend on the sources we
read, so they stay in the issue's news section). Each finding is made only when its counts are there; a month gets up
to MAX of them, in the order of KINDS, and none rather than a weak one. The record counts what happened that month:
major releases, safety documents and the stages laws passed on the Regulation tracker (bills/).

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


def _short(m: str) -> str:
    return date.fromisoformat(m + "-01").strftime("%b")


def _range(first: str, last: str) -> list[str]:
    out, y, mo = [], *map(int, first.split("-"))
    while f"{y:04d}-{mo:02d}" <= last:
        out.append(f"{y:04d}-{mo:02d}")
        y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    return out


def _of(k: int, n: int) -> str:
    return f"{k} of {n}"


def _place(code: str) -> str:
    return {"US": "US", "EU": "EU", "GB": "UK"}.get(code, (jurisdictions.JURISDICTIONS.get(code) or (code,))[0])


# ---------- The tables ----------

def tables(conn) -> dict:
    """What findings read: the major releases (with whether each has a safety document), the safety documents and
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


# ---------- Charts: thin lines and stems, a value on every mark ----------

W, H, L, R, T, B = 560, 230, 48, 24, 34, 30  # size and margins


def _lines(months: list[str], series: list[dict], top: float = 1.0, ticks=(0, .5, 1), pct: bool = True) -> str:
    """A line a series over the months, a dot and its label ("7 of 10") on every month, this month's dot larger.
    `series`: name, colour, values (shares or counts), labels."""
    n = len(months)
    def x(i):
        return L + (i + .5) * (W - L - R) / n
    def y(v):
        return T + (1 - v / top) * (H - T - B)
    out = [f'<svg class="fd-ch" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(", ".join(s["name"] for s in series))}, by month">']
    for t in ticks:
        out.append(f'<line class="{"ax" if t == 0 else "gl"}" x1="{L}" x2="{W - R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
                   f'<text class="tk" x="{L - 8}" y="{y(t) + 4:.1f}" text-anchor="end">{f"{t:.0%}" if pct else t}</text>')
    for i, m in enumerate(months):
        out.append(f'<text class="mo{" now" if i == n - 1 else ""}" x="{x(i):.1f}" y="{H - 8}" text-anchor="middle">{_short(m)}</text>')
    # labels go above the line's dot, or below it when another series sits just above
    for k, s in enumerate(series):
        pts = [(x(i), y(v)) for i, v in enumerate(s["values"]) if v is not None]
        if len(pts) > 1:
            out.append(f'<polyline fill="none" stroke="{s["colour"]}" stroke-width="2" points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pts)}"/>')
        for i, v in enumerate(s["values"]):
            if v is None:
                continue
            others = [o["values"][i] for j, o in enumerate(series) if j != k and o["values"][i] is not None]
            below = any(0 <= o - v <= top * .15 for o in others) and v > 0
            ly = y(v) + (18 if below else -10)
            out.append(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="{6 if i == n - 1 else 4.5}" fill="{s["colour"]}">'
                       f'<title>{escape(s["name"])}, {_mon(months[i])}: {escape(s["labels"][i])}</title></circle>'
                       f'<text class="vl" x="{x(i):.1f}" y="{ly:.1f}" text-anchor="middle" fill="{s["colour"]}">{escape(s["labels"][i])}</text>')
    if len(series) > 1:
        kx = L
        for s in series:
            out.append(f'<circle cx="{kx + 5}" cy="12" r="5" fill="{s["colour"]}"/><text class="key" x="{kx + 15}" y="16">{escape(s["name"])}</text>')
            kx += 36 + 12 * len(s["name"])  # room for the phone's larger key
    return "".join(out) + "</svg>"


def _stems(months: list[str], values: list[int]) -> str:
    """A thin stem a month, the last (this month) in the accent with its value; the busiest month's value too."""
    n, top = len(months), max(values) or 1
    def x(i):
        return L - 20 + (i + .5) * (W - L + 20 - R) / n
    def y(v):
        return T + (1 - v / top) * (H - T - B)
    peak = values.index(top)
    out = [f'<svg class="fd-ch" viewBox="0 0 {W} {H}" role="img" aria-label="By month">',
           f'<line class="ax" x1="{L - 20}" x2="{W - R}" y1="{y(0):.1f}" y2="{y(0):.1f}"/>']
    for i, (m, v) in enumerate(zip(months, values)):
        now = i == n - 1
        c = "var(--fd-focus)" if now else "var(--fd-ctx)"
        out.append(f'<line x1="{x(i):.1f}" x2="{x(i):.1f}" y1="{y(0):.1f}" y2="{y(v):.1f}" stroke="{c}" stroke-width="3"/>'
                   f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="{6 if now else 4}" fill="{c}"><title>{_mon(m)}: {v}</title></circle>'
                   f'<text class="mo{" now" if now else ""}" x="{x(i):.1f}" y="{H - 8}" text-anchor="middle">{_short(m)}</text>')
        if now or i == peak or n <= 6:
            out.append(f'<text class="vl" x="{x(i):.1f}" y="{y(v) - 11:.1f}" text-anchor="middle" fill="{c if now else "var(--ink)"}">{v}</text>')
    return "".join(out) + "</svg>"


# ---------- The findings ----------

def _safety_by_country(month: str, t: dict) -> dict | None:
    """US and Chinese labs: how many of their major releases since July came with a safety document."""
    first = release_cards.SINCE[:7]
    if month < first:
        return None
    ms = _range(first, month)
    rs = [r for r in t["releases"] if r["day"][:7] in ms and r["country"] in COL]
    tot = {c: (sum(_has_doc(r) for r in rs if r["country"] == c), sum(r["country"] == c for r in rs)) for c in COL}
    if min(n for _, n in tot.values()) < 2:
        return None
    low, high = sorted(COL, key=lambda c: tot[c][0] / tot[c][1])
    if tot[low][0] / tot[low][1] == tot[high][0] / tot[high][1]:
        return None
    series = []
    for c in COL:
        vals, labels = [], []
        for m in ms:
            mine = [r for r in rs if r["country"] == c and r["day"][:7] == m]
            vals.append(sum(map(_has_doc, mine)) / len(mine) if mine else None)
            labels.append(_of(sum(map(_has_doc, mine)), len(mine)) if mine else "")
        series.append({"name": f"{ADJ[c]} labs", "colour": COL[c], "values": vals, "labels": labels})
    since = _mon(first)
    kl, nl = tot[low]
    kh, nh = tot[high]
    now = {c: [r for r in rs if r["country"] == c and r["day"][:7] == month] for c in COL}
    def said(c):
        k, n = sum(map(_has_doc, now[c])), len(now[c])
        if not n:
            return f"{ADJ[c]} labs had no major release"
        return (f"none of the {n} from {'the US' if c == 'US' else 'China'} did" if not k else
                f"{_of(k, n)} {ADJ[c]} releases did")
    head = (f"{ADJ[high]} labs published one for <mark>{_of(kh, nh)}</mark> of their major releases."
            + (f" {ADJ[low]} labs published none." if not kl else f" {ADJ[low]} labs, for {_of(kl, nl)}."))
    why = f"In {_mon(month)}, {said('US')}; {said('China')}."
    why = why[0].upper() + why[1:]
    # a release is looked for a safety document until RECHECK days after launch
    late = [r for r in rs if not _has_doc(r) and r["safety"]["checked"]
            < (date.fromisoformat(r["day"]) + timedelta(days=release_cards.RECHECK)).isoformat()]
    return {
        "slug": "safety-documents-by-country", "area": "Releases and safety",
        "big": _of(kl, nl), "small": f"major {ADJ[low]} model releases since {since} came with a safety document",
        "head": head, "why": why,
        "title": f"Safety documents for major AI releases by US and Chinese labs, {since} to {monthly.name(month)}",
        "chart": _lines(ms, series), "read": "Each dot is one month's major releases from that country's labs; the label says how many came with a safety document.",
        "method": [("Major release", "Two or more news outlets reported it within three days of launch."),
                   ("Safety document", "A system card, a model card with safety results or a technical report on the lab's own pages, read by hand, on launch day or later."),
                   ("Small counts", f"Chinese labs had {tot['China'][1]} major releases in these months, so one release moves the share a lot.")]
                  + ([("Still checked", f"{len(late)} of these releases are under {release_cards.RECHECK} days old; we look for their safety documents until then.")] if late else []),
        "cols": ("Day", "Lab", "Model", "Safety document"),
        "rows": [(release_cards._day(r["day"]), f'{escape(r["lab"])} ({ADJ[r["country"]]})',
                  f'<a href="{escape(r["url"])}" rel="noopener">{escape(r["model"])}</a>',
                  f'<a href="{escape(r["safety"]["url"])}" rel="noopener">Yes</a>' if _has_doc(r) else "None found")
                 for r in sorted(rs, key=lambda r: r["day"], reverse=True)],
        "more": ("/release-cards/", "Release cards"),
    }


def _open_weights(month: str, t: dict) -> dict | None:
    """How many of the month's major releases can be downloaded, against the month before."""
    first = release_cards.SINCE[:7]
    if month <= first:
        return None
    ms = _range(first, month)
    by = {m: [r for r in t["releases"] if r["day"][:7] == m] for m in ms}
    prev = ms[-2]
    if len(by[month]) < 3 or not by[prev]:
        return None
    k, n = sum(map(_open, by[month])), len(by[month])
    kp, np_ = sum(map(_open, by[prev])), len(by[prev])
    s, sp = k / n, kp / np_
    head = ("The same share as in " if abs(s - sp) < .005 else "Down from " if s < sp else "Up from ") + f"<mark>{_of(kp, np_)} in {_mon(prev)}</mark>."
    cn = [r for r in by[month] if r["country"] == "China"]
    if len(cn) >= 2:
        before = [r for m in ms[:-1] for r in by[m] if r["country"] == "China"]
        head += (f" Chinese labs opened {_of(sum(map(_open, cn)), len(cn))}"
                 + (f", against {_of(sum(map(_open, before)), len(before))} from {_mon(first)} to {_mon(prev)}." if before else "."))
    vals = [sum(map(_open, by[m])) / len(by[m]) if by[m] else None for m in ms]
    top = max(.6, max(v for v in vals if v is not None))
    top = round(top * 10 + .49) / 10
    series = [{"name": "Downloadable", "colour": "var(--fd-focus)", "values": vals,
               "labels": [_of(sum(map(_open, by[m])), len(by[m])) if by[m] else "" for m in ms]}]
    return {
        "slug": "open-weights", "area": "Releases",
        "big": _of(k, n), "small": f"major releases in {_mon(month)} can be downloaded",
        "head": head, "why": "",
        "title": f"Major AI releases whose weights can be downloaded, {monthly.name(month)}",
        "chart": _lines(ms, series, top=top, ticks=(0, top / 2, top)),
        "read": "Share of each month's major releases whose weights can be downloaded (open, or weights only); the label says how many.",
        "method": [("Major release", "Two or more news outlets reported it within three days of launch."),
                   ("Downloadable", "Its weights are on Hugging Face: open (commercial use allowed) or weights only (it isn't). Checked on each model's page and licence.")],
        "cols": ("Day", "Lab", "Model", "Weights"),
        "rows": [(release_cards._day(r["day"]), escape(r["lab"]), f'<a href="{escape(r["url"])}" rel="noopener">{escape(r["model"])}</a>',
                  escape(r["weights"])) for r in sorted(by[month] + by[prev], key=lambda r: r["day"], reverse=True)],
        "more": ("/release-cards/", "Release cards"),
    }


def _ordinal(k: int) -> str:
    return {1: "", 2: "second-", 3: "third-"}.get(k, "")


def _safety_count(month: str, t: dict) -> dict | None:
    """The month's safety documents against every month of the year so far."""
    first = month[:4] + "-01"
    ms = _range(max(first, safety.SINCE[:7]), month)
    if len(ms) < 2:
        return None
    by = {m: [d for d in t["docs"] if d["date"][:7] == m] for m in ms}
    n = len(by[month])
    if not n:
        return None
    vals = [len(by[m]) for m in ms]
    rank = 1 + sum(v > n for v in vals)
    if rank <= 3:
        above = [m for m in ms if len(by[m]) > n]
        head = (f"The <mark>{_ordinal(rank)}busiest month of {month[:4]}</mark> so far"
                + (f", after {_and([f'{_mon(m)}’s {len(by[m])}' for m in above])}." if above else "."))
    else:
        avg = sum(vals[:-1]) / len(vals[:-1])
        head = f"{'Fewer' if n < avg else 'More'} than <mark>the {month[:4]} average of {avg:.0f} a month</mark> before it."
    kinds = Counter(d["kind"] for d in by[month])
    (k, c), = kinds.most_common(1)
    head += f" {safety.KINDS[k][3][0].upper() + safety.KINDS[k][3][1:]} led, with {c}."
    return {
        "slug": "safety-documents", "area": "Safety",
        "big": str(n), "small": f"safety document{'s' * (n != 1)} published in {_mon(month)}",
        "head": head, "why": "",
        "title": f"AI safety documents published each month of {month[:4]}, to {monthly.name(month)}",
        "chart": _stems(ms, vals),
        "read": "Safety documents published each month: system cards, evaluations, red-teaming reports and safety frameworks.",
        "method": [("Safety document", "A system card, evaluation, red-teaming report or safety framework from an AI lab, a government safety institute, an independent evaluator or an industry body."),
                   ("Checked", "Each was read by hand on its publisher's own pages and dated by when it was published.")],
        "cols": ("Day", "Publisher", "Document", "Kind"),
        "rows": [(safety._day(d["date"]), escape(d["by"]), f'<a href="{escape(d["url"])}" rel="noopener">{escape(d["title"])}</a>',
                  safety.KINDS[d["kind"]][0]) for d in sorted(by[month], key=lambda d: d["date"], reverse=True)],
        "more": ("/ai-safety-hub/", "AI safety hub"),
    }


def _risk(month: str, t: dict) -> dict | None:
    """The risk whose share of safety documents rose most against the months of the year before."""
    ms = _range(max(month[:4] + "-01", safety.SINCE[:7]), month)
    if len(ms) < 2:
        return None
    by = {m: [d for d in t["docs"] if d["date"][:7] == m] for m in ms}
    now, before = by[month], [d for m in ms[:-1] for d in by[m]]
    if len(now) < RISK_MIN_DOCS or len(before) < RISK_MIN_DOCS:
        return None
    def share(ds, r):
        return sum(r in (d.get("risks") or ()) for d in ds) / len(ds)
    best = max(safety.RISKS, key=lambda r: (share(now, r) - share(before, r), share(now, r)))
    k = sum(best in (d.get("risks") or ()) for d in now)
    if k < RISK_MIN or share(now, best) <= share(before, best):
        return None
    kb = sum(best in (d.get("risks") or ()) for d in before)
    name = safety.RISKS[best][0]
    vals = [share(by[m], best) if by[m] else None for m in ms]
    labels = [_of(sum(best in (d.get("risks") or ()) for d in by[m]), len(by[m])) if by[m] else "" for m in ms]
    return {
        "slug": "risk-" + best, "area": "Safety",
        "big": _of(k, len(now)), "small": f"safety documents in {_mon(month)} looked at {name.lower()}",
        "head": f"Up from <mark>{_of(kb, len(before))}</mark> earlier in {month[:4]}: the risk that rose most.",
        "why": f"{name}: {safety.RISKS[best][1][0].lower()}{safety.RISKS[best][1][1:]}",
        "title": f"{name} in AI safety documents, {monthly.name(month)}",
        "chart": _lines(ms, [{"name": name, "colour": "var(--fd-focus)", "values": vals, "labels": labels}]),
        "read": f"Share of each month's safety documents that look at {name.lower()}; the label says how many.",
        "method": [("Risk", "The risks a document covers are read from the document itself, by hand."),
                   ("Rose most", f"Of the {len(safety.RISKS)} risks we tag, the one whose share grew most against the months of {month[:4]} before.")],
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
               "introduced": "Introduced", "vetoed": "Vetoed", "withdrawn": "Withdrawn"}


def record(month: str, t: dict) -> list[dict]:
    """The boxes of The month's record: a title, the count, a line under it, short rows, and the table it comes from."""
    out = []
    rs = [r for r in t["releases"] if r["day"][:7] == month]
    if month >= release_cards.SINCE[:7] and rs:
        where = Counter(r["country"] or "Other" for r in rs).most_common()
        labs = Counter(r["lab"] for r in rs).most_common()
        top = [lab for lab, n in labs if n == labs[0][1]]
        out.append({"title": "Major model releases", "n": len(rs),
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
