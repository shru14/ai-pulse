"""Dates ahead: the fixed dates coming up for AI rules, soonest first, on tracker/ (every place) and on each place's
page (its own). Built only from what is already checked: the hand-checked sector rules' dates (sector_rules.HAND:
"From 2 Aug 2026", "ends by 31 Dec 2026") and consultations still open (the official lists read, and consultations.ADDED).
Consultations a government has said it will open, with no date yet, are listed under them (consultations.COMING).
Nothing here is read from outside.
"""
from __future__ import annotations

import re
from datetime import date
from html import escape

from . import consultations, jurisdictions, sector_rules

_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# a dated change in a sector rule's date text: "From 2 Aug 2026", "from about May 2027", "BAIT ends by 31 Dec 2026"
_WHEN = re.compile(r"\b(from about|from|ends by|ends)\s+(?:(\d{1,2}) )?(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
                   r"[a-z]* (20\d\d)\b", re.I)
_ALIASES = {"UK": "GB"}  # the consultations' place names that aren't the tracker's


def code_of(place: str) -> str:
    """A consultation's place name as a tracker place code: "UK" is GB, "India" is IN."""
    names = {m["name"]: code for code, m in jurisdictions.meta().items()}
    return _ALIASES.get(place) or (place if place in jurisdictions.meta() else names.get(place, place))


def _shown(d: date, about: bool, whole_month: bool) -> str:
    text = f"{_MONTHS[d.month - 1]} {d.year}" if whole_month else f"{d.day} {_MONTHS[d.month - 1]} {d.year}"
    return f"About {text}" if about else text


def rule_dates(today: date) -> list[dict]:
    """Each hand-checked sector rule's dated changes from today on: one row per rule and date, though a rule may
    sit under more than one sector."""
    out, seen = [], set()
    for _sector, place, _kind, title, since, _what, url in sector_rules.HAND:
        for m in _WHEN.finditer(since):
            word, day, month, year = m.group(1).lower(), m.group(2), m.group(3).title(), int(m.group(4))
            d = date(year, _MONTHS.index(month) + 1, int(day) if day else 1)
            if (d < today and day) or (not day and (d.year, d.month) < (today.year, today.month)):
                continue
            if (title, d) in seen:
                continue
            seen.add((title, d))
            out.append({"day": d, "shown": _shown(d, word == "from about", not day), "code": place, "title": title,
                        "url": url, "what": "Ends" if word.startswith("ends") else "Takes effect", "exact": bool(day)})
    return out


def consultation_dates(conn, today: date) -> list[dict]:
    """Consultations still open: their last day to respond."""
    saved, now = consultations.load(conn), today.isoformat()
    rows = [r for p in consultations.LISTS for r in saved.get(p, {}).get("rows", [])]
    seen = {r["url"] for r in rows}
    rows += [{"place": p, "title": t, "closes": c, "url": u} for p, t, _w, c, u, _ in consultations.ADDED if u not in seen]
    return [{"day": date.fromisoformat(r["closes"]), "shown": _shown(date.fromisoformat(r["closes"]), False, False),
             "code": code_of(r["place"]), "title": r["title"], "url": r["url"], "what": "Consultation closes", "exact": True}
            for r in {r["url"]: r for r in rows}.values() if r["closes"] >= now]


def rows(conn, today: date) -> list[dict]:
    """Every fixed date ahead, soonest first."""
    return sorted(rule_dates(today) + consultation_dates(conn, today), key=lambda r: (r["day"], r["code"], r["title"]))


def expected(today: date) -> list[dict]:
    """Consultations a government has said it will open, with no fixed date yet."""
    return [{"code": code_of(p), "title": what, "url": url, "when": when, "said": date.fromisoformat(said)}
            for p, what, _who, when, url, said in consultations._coming(today)]


def mine(items: list[dict], code: str) -> list[dict]:
    """A place's rows: a US state's rows count for the US too."""
    return [r for r in items if r["code"] == code or r["code"].split("-")[0] == code]


def section(dated: list[dict], later: list[dict], today: date, links: dict[str, str] | None = None) -> str:
    """The boxed "Dates ahead" table, and the "No fixed date yet" lines under it; "" when there is nothing.
    links: place code → its page, for the place column on tracker/ (a place page shows only its own rows)."""
    if not dated and not later:
        return ""
    names = {code: m["name"] for code, m in jurisdictions.meta().items()}

    def where(code: str) -> str:
        name = escape(names.get(code, code))
        return f'<a href="{links[code]}">{name}</a>' if links and code in links else name

    def left(d: date) -> str:
        n = (d - today).days
        return f'<small class="da-left">{"today" if n == 0 else "in 1 day" if n == 1 else f"in {n} days"}</small>'

    place_col = links is not None
    out = ['<section class="da">\n<h2>Dates ahead</h2>\n<p class="da-note">Fixed dates coming up for AI rules: '
           "rules taking effect or ending, and consultations closing, each linking to the official text."
           + (" Consultations promised with no date yet are listed under it, linking to the report of what the "
              "government said." if later else "") + "</p>\n"]
    if dated:
        head = "<tr><th>What</th>" + ("<th>Place</th>" if place_col else "") + "<th>What happens</th><th>Date</th></tr>"
        trs = "\n".join(f'<tr><td><a href="{escape(r["url"], quote=True)}" rel="noopener">{escape(r["title"])}</a></td>'
                        + (f'<td data-l="Place">{where(r["code"])}</td>' if place_col else "")
                        + f'<td data-l="What happens">{r["what"]}</td>'
                        f'<td data-l="Date">{escape(r["shown"])}{left(r["day"]) if r["exact"] else ""}</td></tr>'
                        for r in dated)
        out.append(f'<div class="gt-wrap"><table class="gt"><thead>{head}</thead><tbody>\n{trs}\n</tbody></table></div>\n')
    if later:
        out.append('<h3>No fixed date yet</h3>\n<ul class="da-later">'
                   + "".join(f'<li>{where(r["code"]) + ": " if place_col else ""}<a href="{escape(r["url"], quote=True)}" '
                             f'rel="noopener">{escape(r["title"])}</a>. {escape(r["when"].rstrip("."))}, '
                             f'said {_shown(r["said"], False, False)}.</li>' for r in later)
                   + "</ul>\n")
    return "".join(out) + "</section>\n"
