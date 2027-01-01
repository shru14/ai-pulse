"""Dates ahead: the fixed dates coming up for AI rules, soonest first, on tracker/ (every place) and on each place's
page (its own). Built only from what is already checked: KEY_DATES (below, each read on its official page), the
hand-checked sector rules' dates (sector_rules.HAND: "From 2 Aug 2026", "ends by 31 Dec 2026") and consultations still
open (the official lists read, and consultations.ADDED). Consultations a government has said it will open, with no date
yet, are listed under them (consultations.COMING). Nothing here is read from outside when the site is built.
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
YEAR = 365  # days: dates further off than this are folded under "Further ahead"
_ALIASES = {"UK": "GB"}  # the consultations' place names that aren't the tracker's

# Key dates for AI rules, each read on its official page on 6 Dec 2026 (robots.txt allowing): (day, place code, the
# rule in plain words, what happens, official page, how the day was worked out where the text gives a period, not a
# day). AI-specific rules, or rules that name AI or automated decisions; reviews the Commission owes itself are left
# out. A row leaves the page by itself once its day has passed. Not confirmed on an official page, so not here (6 Dec):
# India's DPDP Rules main start (sites refuse robots), Illinois SB 315, Oregon SB 1546, Idaho S1297, Nebraska LB 525,
# Georgia SB 540 (sites refuse robots), California SB 1119 and SB 942's later dates, Utah HB 276 (signature).
# The daily job (python -m aipulse dates, a scheduled Claude routine) keeps KEY_DATES right, and the owner approves each
# branch: stories after CHECKED_TO that may report a new or moved date, and on Mondays every row read again on its page.
CHECKED_TO = "2027-01-01"
RECHECKED = "2026-12-06"  # the day every row was last read again on its official page
# stories and pages checked by hand and left out, with why, so they aren't checked again
LEFT_OUT: dict[str, str] = {
    "https://www.channelnewsasia.com/business/new-yorks-ai-safety-law-takes-effect-requiring-developers-report-critical-incidents-within-72-hours-6745791":
        "can't read to check",
}
_EUR = "https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng"
_CT ="https://prdext3.cga.ct.gov/2026/ACT/PA/PDF/2026PA-00015-R00SB-00005-PA.PDF"
_CPPA = "https://www.cppa.ca.gov/announcements/2025/20250923.html"
_PERU = "https://busquedas.elperuano.pe/dispositivo/NL/2436426-1"
_VN = "https://en.baochinhphu.vn/viet-nams-law-on-artificial-intelligence-111260715113551787.htm"
KEY_DATES: list[tuple[str, str, str, str, str, str]] = [
    ("2026-12-09", "EU", "Product Liability Directive (2024/2853): software, AI included, counts as a product",
     "Applies", "https://eur-lex.europa.eu/eli/dir/2024/2853/oj/eng", ""),
    ("2026-12-10", "AU", "Privacy Act: privacy policies must say when computers make decisions about people",
     "Takes effect", "https://www.legislation.gov.au/C2024A00128/asmade/2024-12-10/text/1/epub/OEBPS/document_1/document_1.html", ""),
    ("2027-01-01", "US-NY", "RAISE Act, as amended (S8828): safety and transparency rules for frontier AI developers",
     "Takes effect", "https://www.nysenate.gov/legislation/bills/2025/S8828", ""),
    ("2027-01-01", "US-CO", "Conversational AI services (HB26-1263), including protections for users under 18",
     "Takes effect", "https://leg.colorado.gov/bills/HB26-1263", ""),
    ("2027-01-01", "US-CA", "Privacy agency rules on automated decision-making technology for significant decisions",
     "Takes effect", _CPPA, ""),
    ("2027-01-01", "US-CA", "AI Transparency Act (AB 853): large platforms let users inspect where content came from",
     "Takes effect", "https://apcp.assembly.ca.gov/media/1116", ""),
    ("2027-01-01", "US-WA", "AI companion chatbots (ESHB 2225)", "Takes effect",
     "https://lawfilesext.leg.wa.gov/biennium/2025-26/Htm/Bills/Session%20Laws/House/2225-S.SL.htm", ""),
    ("2027-01-01", "US-CT", "Online safety act (PA 26-15): AI companions need suicide and self-harm protocols",
     "Takes effect", _CT, ""),
    ("2027-01-01", "US-CT", "Online safety act (PA 26-15): large frontier AI developers need a way for staff to report "
     "catastrophic risks", "Deadline", _CT, ""),
    ("2027-01-01", "US", "AI chip export rule on remote access: fewer chip designers count as authorised",
     "Takes effect", "https://www.federalregister.gov/documents/2026/11/19/2026-23529/addressing-remote-access-to-advanced-semiconductors", ""),
    ("2027-01-01", "CN", "Mandatory safety standard for driver-assistance systems (GB 47955-2026)", "Takes effect",
     "https://www.gov.cn/lianbo/202607/content_7074120.htm", ""),
    ("2027-01-14", "EU", "Machinery Regulation (2023/1230): machine-learning safety parts count as high-risk machinery",
     "Applies", "https://eur-lex.europa.eu/eli/reg/2023/1230/oj/eng", ""),
    ("2027-02-17", "US", "AI chip export rule on remote access: data centres serving Macau or D:5 companies need a "
     "licence", "Deadline", "https://www.federalregister.gov/documents/2026/11/19/2026-23529/addressing-remote-access-to-advanced-semiconductors",
     "About: 90 days after the rule took effect on 19 Nov 2026"),
    ("2027-03-01", "VN", "Law on AI: AI systems running before it took effect, outside health, education and finance, "
     "must comply", "Deadline", _VN, "12 months after the law took effect on 1 Mar 2026"),
    ("2027-05-01", "CA", "OSFI model risk guideline (E-23), covering AI and machine-learning models at federally "
     "regulated financial firms", "Takes effect", "https://www.osfi-bsif.gc.ca/en/guidance/guidance-library/guideline-e-23-model-risk-management-2027", ""),
    ("2027-07-01", "US-IA", "Conversational AI services (Senate File 2417)", "Applies",
     "https://www.legis.iowa.gov/docs/publications/LGE/91/attachments/SF2417.html", ""),
    ("2027-07-01", "US-CA", "Companion chatbots (SB 243): first yearly report to the Office of Suicide Prevention",
     "Report due", "https://apcp.assembly.ca.gov/media/1209", ""),
    ("2027-07-01", "CN", "Mandatory safety standard for automated driving systems (GB 44721-2026)", "Takes effect",
     "https://std.samr.gov.cn/gb/search/gbDetailed?id=473DB2F0DC56BDA1E06397BE0A0AB1B7", ""),
    ("2027-08-02", "EU", "AI Act: general-purpose AI models on the market before 2 Aug 2025 must comply", "Deadline",
     "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202401689", ""),
    ("2027-08-02", "EU", "AI Act: every member state has an AI regulatory sandbox running", "Deadline", _EUR, ""),
    ("2027-09-01", "VN", "Law on AI: AI systems in health, education and finance running before it took effect must "
     "comply", "Deadline", _VN, "18 months after the law took effect on 1 Mar 2026"),
    ("2027-09-10", "PE", "AI regulation (DS 115-2025-PCM): AI in transport, commerce and work, and small firms",
     "Deadline", _PERU, "2 years from the day after it was published on 9 Sep 2025"),
    ("2027-10-01", "US-CT", "Online safety act (PA 26-15): notices for automated hiring and work decision tools",
     "Takes effect", _CT, ""),
    ("2027-12-02", "EU", "AI Act: high-risk rules for AI in hiring, credit, education, essential services, policing "
     "and the other Annex III uses", "Applies", _EUR, ""),
    ("2027-12-11", "EU", "Cyber Resilience Act (2024/2847), which covers products that are high-risk AI", "Applies",
     "https://eur-lex.europa.eu/eli/reg/2024/2847/oj/eng", ""),
    ("2028-01-01", "US-CA", "AI Transparency Act (AB 853): camera and phone makers must embed hidden disclosures",
     "Takes effect", "https://apcp.assembly.ca.gov/media/1116", ""),
    ("2028-04-01", "US-CA", "Privacy agency rules: first risk-assessment summaries due", "Report due", _CPPA, ""),
    ("2028-08-02", "EU", "AI Act: high-risk rules for AI in products such as machinery, medical devices and toys",
     "Applies", _EUR, ""),
    ("2028-09-10", "PE", "AI regulation (DS 115-2025-PCM): AI in production, farming, energy and mining, micro firms "
     "and local governments", "Deadline", _PERU, "3 years from the day after it was published on 9 Sep 2025"),
    ("2029-09-10", "PE", "AI regulation (DS 115-2025-PCM): every other use of AI", "Deadline", _PERU,
     "4 years from the day after it was published on 9 Sep 2025"),
    ("2030-08-02", "EU", "AI Act: older high-risk AI used by public authorities must comply", "Deadline", _EUR, ""),
    ("2030-12-31", "EU", "AI Act: AI in the EU's large IT systems (Annex X) must comply", "Deadline",
     "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202401689", ""),
]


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


def key_dates(today: date) -> list[dict]:
    """KEY_DATES from today on. A day worked out "About" a period is shown as about, with no countdown."""
    out = []
    for day, code, title, what, url, how in KEY_DATES:
        d, about = date.fromisoformat(day), how.startswith("About: ")
        if d >= today:
            out.append({"day": d, "shown": _shown(d, about, False), "code": code, "title": title, "url": url,
                        "what": what, "exact": not about, "how": how.removeprefix("About: ")})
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
    return sorted(key_dates(today) + rule_dates(today) + consultation_dates(conn, today), key=lambda r: (r["day"], r["code"], r["title"]))


def expected(today: date) -> list[dict]:
    """Consultations a government has said it will open, with no fixed date yet."""
    return [{"code": code_of(p), "title": what, "url": url, "when": when, "said": date.fromisoformat(said)}
            for p, what, _who, when, url, said in consultations._coming(today)]


def mine(items: list[dict], code: str) -> list[dict]:
    """A place's rows: a US state's rows count for the US too."""
    return [r for r in items if r["code"] == code or r["code"].split("-")[0] == code]


def section(dated: list[dict], later: list[dict], today: date, links: dict[str, str] | None = None,
            own: str | None = None) -> str:
    """The boxed "Dates ahead" table, and the "No fixed date yet" lines under it; "" when there is nothing.
    links: place code → its page, for the place column on tracker/. own: the place whose page it is (its states' rows
    bring the place column back)."""
    if not dated and not later:
        return ""
    names = {code: m["name"] for code, m in jurisdictions.meta().items()}

    def where(code: str) -> str:
        name = escape(names.get(code, code))
        return f'<a href="{links[code]}">{name}</a>' if links and code in links else name

    def left(d: date) -> str:
        n = (d - today).days
        return f'<small class="da-left">{"today" if n == 0 else "in 1 day" if n == 1 else f"in {n} days"}</small>'

    place_col = links is not None or any(r["code"] != own for r in dated + later)  # a place page: only for its states

    def table(items: list[dict]) -> str:
        head = "<tr><th>What</th>" + ("<th>Place</th>" if place_col else "") + "<th>What happens</th><th>Date</th></tr>"
        trs = "\n".join(f'<tr><td><a href="{escape(r["url"], quote=True)}" rel="noopener">{escape(r["title"])}</a></td>'
                        + (f'<td data-l="Place">{where(r["code"])}</td>' if place_col else "")
                        + f'<td data-l="What happens">{r["what"]}</td>'
                        f'<td data-l="Date">{escape(r["shown"])}{left(r["day"]) if r["exact"] else ""}'
                        + (f'<small class="da-how">{escape(r["how"])}</small>' if r.get("how") else "") + "</td></tr>"
                        for r in items)
        return f'<div class="gt-wrap"><table class="gt"><thead>{head}</thead><tbody>\n{trs}\n</tbody></table></div>\n'

    out = ['<section class="da">\n<h2>Dates ahead</h2>\n<p class="da-note">Fixed dates coming up for AI rules: '
           "rules taking effect, deadlines to comply and consultations closing, each linking to the official text."
           + (" Consultations promised with no date yet are listed at the end, linking to the report of what the "
              "government said." if later else "") + "</p>\n"]
    year = [r for r in dated if (r["day"] - today).days <= YEAR]
    further = dated[len(year):]
    if year:
        out.append(table(year))
    if further:
        first, last = (_shown(further[i]["day"], False, True) for i in (0, -1))
        span = first if first == last else f"{first} to {last}"
        out.append(f'<details class="da-more"{"" if year else " open"}><summary>Further ahead: {span} '
                   f'({len(further)} date{"s" if len(further) > 1 else ""})</summary>\n' + table(further) + "</details>\n")
    if later:
        out.append('<h3>No fixed date yet</h3>\n<ul class="da-later">'
                   + "".join(f'<li>{where(r["code"]) + ": " if place_col else ""}<a href="{escape(r["url"], quote=True)}" '
                             f'rel="noopener">{escape(r["title"])}</a>. {escape(r["when"].rstrip("."))}, '
                             f'said {_shown(r["said"], False, False)}.</li>' for r in later)
                   + "</ul>\n")
    return "".join(out) + "</section>\n"


# --- the daily job ---

# a story that may report a date for a rule: taking effect, a deadline, or a date moved
_DATED = re.compile(r"\b(takes? effect|taking effect|took effect|comes? into (force|effect)|coming into (force|effect)|"
                    r"enters? into force|entry into force|in force (from|on)|effective (from|on|date)|compliance "
                    r"(deadline|date)|deadline to comply|must comply by|grace period|transition period|"
                    r"(delay|postpone|push(es|ed)? back|defer)\w*)\b", re.I)


def checked() -> set[str]:
    return {r[4] for r in KEY_DATES} | set(LEFT_OUT)


def candidates(cards: list[dict], since: str = "") -> list[dict]:
    """Policy and Regulation stories from after CHECKED_TO (or `since`, if later) naming AI and a rule's date (taking
    effect, a deadline, a delay), that KEY_DATES and LEFT_OUT don't hold: one per event, newest first."""
    since, done = max(since, CHECKED_TO + "~"), checked()  # '~' sorts after any time of day
    return [c for c in sorted(cards, key=lambda c: c["date"], reverse=True)
            if c["date"] >= since and c.get("category") in ("policy", "regulation")
            and not any(s["url"] in done for s in [c, *(c.get("also") or [])])
            and _DATED.search(f"{c['title']} {c.get('summary') or ''}")
            and consultations._about_ai(c["title"], c.get("summary") or "")]


def recheck_due(today: date) -> bool:
    """Every row is read again on its official page once a week (Mondays), or when a week has gone by without it."""
    return today.weekday() == 0 or (today - date.fromisoformat(RECHECKED)).days >= 7


def rows_in(source: str) -> list[tuple[str, ...]]:
    """KEY_DATES as another copy of this module (main's) gives it, its page names (_EUR, ...) filled in."""
    import ast
    names: dict[str, str] = {}

    class Fill(ast.NodeTransformer):  # a page name's value in its place, so literal_eval can read the list
        def visit_Name(self, n):
            return ast.copy_location(ast.Constant(names[n.id]), n) if n.id in names else n

    for node in ast.parse(source).body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            for t in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                if isinstance(t, ast.Name) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    names[t.id] = node.value.value
                elif isinstance(t, ast.Name) and t.id == "KEY_DATES":
                    return [tuple(r) for r in ast.literal_eval(Fill().visit(node.value))]
    return []


def note(base: str, branch: str) -> tuple[str, str, str] | None:
    """The project inbox's note for a dates/<day> branch: each key date it adds, changes or takes out, and what it
    left out; None when it changes nothing. `base` is main's copy of this file."""
    from . import approve
    old, new = rows_in(base), [tuple(r) for r in KEY_DATES]
    had_out = approve.lists_in(base, ("LEFT_OUT",))["LEFT_OUT"]
    by_url_old = {(r[4], r[2]): r for r in old}
    rows = []
    for r in new:
        if r not in old:
            was = by_url_old.get((r[4], r[2]))
            change = f"Changed (was {was[0]}, {was[3]})" if was else "New"
            rows.append((change, r[1], r[2], r[3], r[0], r[5] or "–", r[4]))
    rows += [("Taken out", r[1], r[2], r[3], r[0], r[5] or "–", r[4]) for r in old
             if r not in new and (r[4], r[2]) not in {(n[4], n[2]) for n in new}]
    dropped = [u for u in LEFT_OUT if u not in had_out]
    if not rows and not dropped:
        return None
    return approve.note("Dates ahead", f"date change{'s' * (len(rows) != 1)}", branch,
                        ("Change", "Place", "Rule", "What happens", "Date", "How worked out", "Official page"), rows,
                        dropped)
