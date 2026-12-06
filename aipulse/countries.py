"""The Regulation tracker by country: a plain page per place (tracker/<place>/) that search engines can index,
and tracker/ listing them; and standards/, every AI standard on the tracker in one place. Official records only (legislatures, OECD.AI, ISO/IEC, IEEE), as in tracker.csv: news
outlets' stories stay on the live tracker, their headlines being theirs. A place gets a page once it has
MIN_RECORDS records, so no page is near empty; the live tracker has the rest.
"""
from __future__ import annotations

import json
import re
import shutil
import unicodedata
from datetime import date
from html import escape
from pathlib import Path

from . import dates_ahead, infra_watch, jurisdictions, pages, rss
from .bills import LABELS, OFFICIAL_SOURCES

MIN_RECORDS = 2  # the owner's choice, 12 Oct 2026 (was 3)
KINDS = [("law", "Laws adopted"), ("proposal", "Proposals"), ("body", "AI bodies")]  # standards: standards/ only


def slug(name: str) -> str:
    """The page's address: accents dropped first, so Türkiye is turkiye, not t-rkiye."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def _old_slug(name: str) -> str:
    """The address before accents were dropped (t-rkiye), kept as a forward to the new one."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


_NEEDS_THE = ("United ", "European ", "Netherlands", "Philippines", "Czech Republic", "Dominican Republic")


def place(name: str) -> str:
    """The name as a sentence uses it: "the United Kingdom", "India"."""
    return f"the {name}" if name.startswith(_NEEDS_THE) else name


def heading(code: str, name: str) -> str:
    return f"AI laws and bills in {place(name)}"


def _day(iso: str) -> str:
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {d:%b %Y}"


def _history(conn, key: str) -> list[dict]:
    if not key:
        return []
    row = conn.execute("SELECT history FROM bills WHERE key = ?", (key,)).fetchone()
    return json.loads(row[0]) if row and row[0] else []


FLAGS = Path(__file__).resolve().parent.parent / "templates" / "flags"  # flag-icons (MIT), 4:3; intl.svg is our own


def flag(code: str) -> str:
    """The place's flag file under flags/: a US state's is the US flag; international bodies get a globe."""
    return "intl.svg" if code == "INTL" else f"{code.split('-')[0].lower()}.svg"


def record(c: dict, place_name: str) -> dict:
    """A record as search engines' labels (schema.org): a law or a bill is Legislation, in force or not yet."""
    kind = c.get("action") or "proposal"
    item = {"@type": "Legislation" if kind in ("law", "proposal") else "CreativeWork", "name": c["title"].strip(),
            "url": c["url"], "datePublished": c["date"][:10]}
    if item["@type"] == "Legislation":
        item.update(legislationJurisdiction=place_name, legislationDate=c["date"][:10],
                    legislationLegalForce="InForce" if kind == "law" else "NotInForce")
    return item


def dataset(records: list[dict], places: list[str], today: date) -> dict:
    """tracker.csv as a Dataset, for Google Dataset Search: what it holds, where and when, and the file."""
    days = sorted({c["date"][:10] for c in records}) or [today.isoformat()]
    return {"@type": "Dataset", "name": "Pulse Central Regulation tracker: AI laws, bills, bodies and standards",
            "description": ("Official records of artificial intelligence laws, bills, regulators and technical "
                            "standards worldwide, from legislatures, OECD.AI, ISO/IEC and IEEE: each record's date, "
                            "countries, type, title, source and link. Updated every 6 hours."),
            "url": f"{rss.SITE}tracker/", "isAccessibleForFree": True,
            "keywords": ["artificial intelligence", "AI regulation", "AI law", "legislation", "AI standards"],
            "creator": {"@type": "Organization", "name": "Pulse Central", "url": rss.SITE},
            "license": "https://github.com/shru14/ai-pulse#credits-and-licences",
            "spatialCoverage": places, "temporalCoverage": f"{days[0]}/{days[-1]}", "dateModified": today.isoformat(),
            "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv",
                              "contentUrl": f"{rss.SITE}tracker.csv"}]}


def build(conn, cards: list[dict], out: Path, today: date) -> list[str]:
    """Write tracker/ and a page per place with MIN_RECORDS official records or more. Returns their paths.
    Standards are on standards/ alone, and international bodies aren't a place: their records are on the type pages."""
    names = {code: m["name"] for code, m in jurisdictions.meta().items()}
    by_place: dict[str, list[dict]] = {}
    for c in cards:
        if c["category"] == "regulation" and c["source"] in OFFICIAL_SOURCES and c.get("action") != "standard":
            for code in c.get("jurisdictions") or []:
                if code in names and code != "INTL":
                    by_place.setdefault(code, []).append(c)
    places = sorted((code for code, items in by_place.items() if len(items) >= MIN_RECORDS), key=lambda code: names[code])
    parts = pages.frame(conn, len(cards))
    pages.write_css(out)
    back = ("/regulation/", "Back to the live Regulation tracker page")
    note = 'Official records only, each linking to its source.'
    (out / "flags").mkdir(parents=True, exist_ok=True)
    for code in places:
        shutil.copy(FLAGS / flag(code), out / "flags" / flag(code))
    links = {code: f"/tracker/{slug(names[code])}/" for code in places}
    dated, later = dates_ahead.rows(conn, today), dates_ahead.expected(today)
    paths = []
    for code in places:
        name, items = names[code], sorted(by_place[code], key=lambda c: c["date"], reverse=True)
        path = f"tracker/{slug(name)}/"
        sections = []
        for kind, label in KINDS:
            rows = []
            for c in (c for c in items if (c.get("action") or "proposal") == kind):
                steps = _history(conn, c.get("bill", ""))
                stage = LABELS.get(code, LABELS["US"]).get(steps[-1]["stage"], "") if steps else ""
                trail = (" → ".join(f'{escape(s.get("text") or s["stage"])} ({_day(s["date"])})' for s in steps)
                         if len(steps) > 1 else "")
                rows.append((f'<td><a href="{escape(c["url"])}">{escape(c["title"].strip())}</a></td>'
                             f'<td data-l="Source">{escape(c["source"])}</td>', stage, trail, _day(c["date"])))
            if rows:  # a grid per kind; Stage and Steps columns only where a record has them
                staged, stepped = any(r[1] for r in rows), any(r[2] for r in rows)
                head = ("<tr><th>Title</th><th>Source</th>" + ("<th>Stage</th>" if staged else "")
                        + ("<th>Steps</th>" if stepped else "") + "<th>Date</th></tr>")
                body_rows = "\n".join(f'<tr>{cells}' + (f'<td data-l="Stage">{escape(stage)}</td>' if staged else "")
                                      + (f'<td class="gt-steps" data-l="Steps">{trail}</td>' if stepped else "")
                                      + f'<td data-l="Date">{day}</td></tr>' for cells, stage, trail, day in rows)
                sections.append(f'<h2>{label}</h2>\n<div class="gt-wrap"><table class="gt"><thead>{head}</thead><tbody>\n'
                                + body_rows + "\n</tbody></table></div>")
        title = f"{heading(code, name)} · Pulse Central"
        description = (f"AI bills, laws and regulators in {place(name)}"
                       f": official records with their stages and links to the sources, updated every 6 hours.")
        data = {"@context": "https://schema.org", "@type": "ItemList", "name": heading(code, name),
                "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": record(c, name)}
                                    for i, c in enumerate(items[:100])]}
        ask = f"What has {place(name)} decided on AI?"
        body = (pages.band("reg", f'<img src="flags/{flag(code)}" alt="">', "photos/cartoons/pages/tracker.svg",
                           heading(code, name), ask, 'Official records of bills, laws and regulators, newest '
                           'first, each with its stage and a link to the source. <a href="/tracker/">All places</a>')
                + dates_ahead.section(dates_ahead.mine(dated, code), dates_ahead.mine(later, code), today, own=code)
                + "\n".join(sections))
        (out / path).mkdir(parents=True, exist_ok=True)
        (out / path / "index.html").write_text(pages.page(title, description, path, body, data, parts, back, note), encoding="utf-8")
        paths.append(path)
        if (old := _old_slug(name)) != slug(name):  # links to the old address still land on the page
            (out / "tracker" / old).mkdir(parents=True, exist_ok=True)
            (out / "tracker" / old / "index.html").write_text(
                f'<!doctype html><meta charset="utf-8"><link rel="canonical" href="/{path}">'
                f'<meta http-equiv="refresh" content="0; url=/{path}"><a href="/{path}">{escape(name)}</a>', encoding="utf-8")
    buttons = "\n".join(f'<a href="/tracker/{slug(names[code])}/"><img class="flag" src="flags/{flag(code)}" alt="">{escape(names[code])}</a>' for code in places)
    body = (pages.band("reg", "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
                       "photos/cartoons/pages/tracker.svg", "AI laws by country", "Where are AI rules being made?",
                       "The Regulation tracker's official records, a page per place. Places with fewer records are on "
                       'the live tracker. <a href="/standards/">AI standards</a>')
            + (ahead := dates_ahead.section(dated, later, today, links))
            + ("<h2>Places</h2>\n" if ahead else "") + f'<div class="places">\n{buttons}\n</div>')
    data = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": "AI laws by country", "url": f"{rss.SITE}tracker/"},
        dataset([c for code in by_place for c in by_place[code]], [names[code] for code in places], today)]}
    (out / "tracker").mkdir(parents=True, exist_ok=True)
    (out / "tracker" / "index.html").write_text(
        pages.page("AI laws by country · Pulse Central", "AI bills, laws and regulators by country, from official "
              "records, updated every 6 hours.", "tracker/", body, data, parts, back, note), encoding="utf-8")
    return ["tracker/", *paths]


TYPE_PAGES = {  # the Regulation strip's buttons: one kind of record from every place, path → (kind, title, question, intro)
    "tracker/laws-adopted/": ("law", "AI laws adopted", "Which places have passed AI laws?",
                              "Laws, decrees and rules on AI that governments have adopted, from every place on the "
                              "tracker, by place, newest first, each linking to the official text."),
    "tracker/bills/": ("proposal", "AI bills", "Which AI bills are lawmakers working on?",
                       "AI bills put before legislatures, from every place on the tracker, by place, newest first, each with "
                       "its latest stage and a link to the legislature's page."),
    "tracker/ai-bodies/": ("body", "AI bodies", "Who has been set up to oversee AI?",
                           "AI offices, councils, units and panels that governments have set up, from every place on "
                           "the tracker, by place, newest first, each linking to its record on OECD.AI."),
}


GROUP_SCRIPT = """<script>
document.querySelectorAll('.tp-grp tbody').forEach(b=>{const f=()=>{let last=null;[...b.rows].forEach(r=>{if(r.hidden)return;
const p=r.cells[0].dataset.f;r.classList.toggle('tp-rep',p===last);last=p})};
new MutationObserver(f).observe(b,{subtree:true,attributes:true,attributeFilter:['hidden']});f()});
</script>
"""  # a place's name only on its first shown row, kept right as the column filters hide rows


def type_pages(conn, cards: list[dict], out: Path) -> list[str]:
    """TYPE_PAGES: one kind of official record from every place, as one table grouped by place, newest first in each, with the Infra pages'
    column filters (place, stage, source, month). A place with its own page (build, run first) links to it."""
    names = {code: m["name"] for code, m in jurisdictions.meta().items()}
    records = [c for c in cards if c["category"] == "regulation" and c["source"] in OFFICIAL_SOURCES]
    with_page = {p.name for p in (out / "tracker").iterdir() if p.is_dir()} if (out / "tracker").exists() else set()
    parts = pages.frame(conn, len(cards))
    back = ("/regulation/", "Back to the live Regulation tracker page")
    note = 'Official records only, each linking to its source.'
    (out / "flags").mkdir(parents=True, exist_ok=True)
    paths = []
    for path, (kind, title, question, intro) in TYPE_PAGES.items():
        items = sorted((c for c in records if (c.get("action") or "proposal") == kind), key=lambda c: c["date"], reverse=True)
        if not items:
            continue
        bills = kind == "proposal"

        def place(c):
            return names.get(next((x for x in c.get("jurisdictions") or [] if x in names), "INTL"), "International")
        items.sort(key=lambda c: (place(c) == "International", place(c)))  # by place (A to Z, International last), newest first in each
        rows = []
        for c in items:
            code = next((code for code in c.get("jurisdictions") or [] if code in names), "INTL")
            name = names.get(code, "International")
            where = escape(name)
            if (FLAGS / flag(code)).exists():
                shutil.copy(FLAGS / flag(code), out / "flags" / flag(code))
                where = f'<img class="flag" src="/flags/{flag(code)}" alt="">{where}'
            if slug(name) in with_page:
                where = f'<a href="/tracker/{slug(name)}/">{where}</a>'
            stage = ""
            if bills:
                steps = _history(conn, c.get("bill", ""))
                stage = f'<td class="tp-stage">{escape(LABELS.get(code, LABELS["US"]).get(steps[-1]["stage"], "") if steps else "") or "–"}</td>'
            where = f"<span>{where}</span>"
            rows.append(f'<tr><td class="tp-where" data-f="{escape(name)}">{where}</td><td class="tp-title"><a href="{escape(c["url"])}">'
                        f'{escape(c["title"].strip())}</a></td>{stage}<td class="tp-src">{escape(c["source"])}</td>'
                        f'<td class="tp-date" data-f="{date.fromisoformat(c["date"][:10]):%b %Y}">{_day(c["date"])}</td></tr>')
        head = ("<tr><th>Place</th><th data-nof>Title</th>" + ("<th>Stage</th>" if bills else "")
                + "<th>Source</th><th data-seen>Date</th></tr>")
        noun = {"law": "laws", "proposal": "bills", "body": "bodies"}[kind]
        others = " · ".join(f'<a href="/{p}">{t[1]}</a>' for p, t in TYPE_PAGES.items() if p != path)
        body = ('<div class="iw">' + pages.band("reg", "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
                                                "photos/cartoons/pages/tracker.svg", title, question,
                                                f'{intro} <a href="/tracker/">AI laws by country</a> · {others}')
                + f'<div class="iw-fbar"></div><p class="iw-count" aria-live="polite">Showing <b>{len(rows)}</b> of {len(rows)} '
                  f'{noun}. Pick a ▾ to filter. <button type="button" class="iw-clear" hidden>Clear filters</button></p>\n'
                + f'<div class="iw-wrap"><table class="mt tp-t iw-t tp-grp"><thead>{head}</thead><tbody>\n' + "\n".join(rows)
                + f"\n</tbody></table></div></div>\n{infra_watch.SCRIPT}\n{GROUP_SCRIPT}")
        data = {"@context": "https://schema.org", "@type": "ItemList", "name": title,
                "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": record(c, names.get(
                    next((x for x in c.get("jurisdictions") or [] if x in names), "INTL"), "International"))}
                    for i, c in enumerate(items[:100])]}
        (out / path).mkdir(parents=True, exist_ok=True)
        (out / path / "index.html").write_text(pages.page(f"{title} · Pulse Central", intro, path, body, data, parts, back, note),
                                               encoding="utf-8")
        paths.append(path)
    return paths


def _month(c: dict) -> str:
    """ISO gives only a standard's month of publication (standards.py dates it the 1st)."""
    d = date.fromisoformat(c["date"][:10])
    return f"{d:%b %Y}" if c["source"] == "ISO/IEC" else _day(c["date"])


def standards_page(conn, cards: list[dict], out: Path) -> list[str]:
    """standards/: the tracker's published AI standards, ISO/IEC's and IEEE's (with our own line on what each
    covers) and national ones (OECD.AI), newest first, each linking to its official page. No date of its own:
    the list changes only when a standard is added."""
    from .standards import SOURCES
    names = {code: m["name"] for code, m in jurisdictions.meta().items()}
    items = sorted((c for c in cards if c["category"] == "regulation" and c.get("action") == "standard"
                    and c["source"] in OFFICIAL_SOURCES), key=lambda c: c["date"], reverse=True)
    if not items:
        return []
    groups = [(f"International: {src}", [c for c in items if c["source"] == src]) for src in SOURCES]
    groups.append(("National", [c for c in items if c["source"] not in SOURCES]))
    sections = []
    for label, rows in groups:
        if not rows:
            continue
        lines = []
        for c in rows:
            where = ", ".join(names.get(code, code) for code in c.get("jurisdictions") or [] if code != "INTL")
            meta = " · ".join(x for x in (f"Published {_month(c)}", c["source"], where) if x)
            lines.append(f'<li><a href="{escape(c["url"])}">{escape(c["title"].strip())}</a>'
                         f'<div class="meta">{escape(meta)}</div>'
                         + (f'<div class="what">{escape(c["summary"])}</div>' if c["source"] in SOURCES and c.get("summary") else "")
                         + "</li>")
        sections.append(f"<section>\n<h2>{escape(label)}</h2>\n<ul>\n" + "\n".join(lines) + "\n</ul>\n</section>")
    parts = pages.frame(conn, len(cards))
    back = ("/regulation/", "Back to the live Regulation tracker page")
    note = 'Official records only, each linking to its source.'
    body = ('<div class="sd">\n' + pages.band("reg", "M6 3h9l4 4v14H6zM15 3v4h4M9 12h7M9 16h7", "photos/cartoons/pages/standards.svg",
                                               "AI standards", "Which AI standards have been published?",
                                               "Published standards for AI from ISO/IEC, IEEE and national bodies, newest "
                                               'first, each linking to its official page. <a href="/tracker/">AI laws by country</a>')
            + '<div class="cols">\n' + "\n".join(sections) + "\n</div>\n</div>")
    data = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": "AI standards", "url": f"{rss.SITE}standards/"},
        {"@type": "ItemList", "name": "AI standards", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "item": record(c, "International")} for i, c in enumerate(items)]}]}
    (out / "standards").mkdir(parents=True, exist_ok=True)
    (out / "standards" / "index.html").write_text(pages.page(
        "AI standards: ISO/IEC, IEEE and national · Pulse Central",
        "Published AI standards from ISO/IEC (JTC 1/SC 42), IEEE and national standards bodies: what each covers, "
        "when it was published and a link to its official page.", "standards/", body, data, parts, back, note),
        encoding="utf-8")
    return ["standards/"]
