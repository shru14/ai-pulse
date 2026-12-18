"""A static copy of the site for hosts without Python (GitHub Pages).

build() writes the page, the two maps, a daily-digest RSS feed per stream (rss.py) and data.json: every card with its other outlets' versions and bill
lifecycle, plus the header's status. The page sees data-static="1" and filters, searches and pages
data.json in the browser instead of calling /api/items.
"""

from __future__ import annotations

import base64
import csv
import gzip
import io
import json
import re
from html import escape
import shutil
import unicodedata
from collections.abc import Sequence
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import archives, brands, classify, cluster, companies, digest, glossary, jurisdictions, kind_pages, memegen, memes, preferences, rss, shown as shown_before, store
from . import COMPASS, pages, poster, seo, subscribers
from .server import EU_MEMBERS, TEMPLATE

_WORD = re.compile(r"[^\W_]+")


def fold(text: str) -> str:
    """Lowercase without accents ("Véliz" -> "veliz"), as the page folds search words."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def search_text(conn) -> dict[str, str]:
    """Card lead id -> " word word ..." from every outlet's version (the columns full-text search covers)."""
    words: dict[str, set[str]] = {}
    for r in conn.execute("SELECT cluster, title, summary, source, tags, authors FROM items"):
        words.setdefault(r[0], set()).update(_WORD.findall(fold(" ".join(r[1:]))))
    return {k: " " + " ".join(sorted(v)) for k, v in words.items()}


RECENT_DAYS = 92  # a little over the page's longest range short of "All time"
DAILY_FROM = date(2026, 9, 28)  # the first daily email's day: every day since has its full email under daily/


# Bots that gather pages to train AI models. Search engines may read everything; these may not, as Pulse Central only
# reads sites that allow it and carries other publishers' headlines (Google-Extended doesn't affect Google Search).
AI_TRAINING_BOTS = ("GPTBot", "Google-Extended", "CCBot", "ClaudeBot", "anthropic-ai", "Applebot-Extended",
                    "meta-externalagent", "Bytespider", "cohere-training-data-crawler", "Amazonbot")


def robots_txt() -> str:
    """robots.txt: search engines read the site (not the readers' dossier data); AI-training bots read nothing."""
    blocked = "".join(f"User-agent: {bot}\nDisallow: /\n\n" for bot in AI_TRAINING_BOTS)
    return f"{blocked}User-agent: *\nDisallow: /dossier/\n\nSitemap: {rss.SITE}sitemap.xml\n"


UNDATED = ("standards/", *kind_pages.paths())  # pages without a date of their own: they change only when an entry is added


def sitemap(days: list[date], today: date, pages: Sequence[str] = ()) -> str:
    """sitemap.xml: the pages search engines should index: the front page, the streams', the tracker's pages by
    country and the glossary's (`pages`, paths under the site) and each day's full edition. A glossary word's page
    has no date: its meaning, written by hand, rarely changes; nor has a page in UNDATED."""
    word = lambda p: p in UNDATED or p.startswith("glossary/") and p != "glossary/"
    urls = ([(rss.SITE, today)] + [(f"{rss.SITE}{p}", None if word(p) else today) for p in pages]
            + [(f"{rss.SITE}daily/{d.isoformat()}.html", d) for d in sorted(days, reverse=True)])
    rows = "".join(f"  <url><loc>{u}</loc>" + (f"<lastmod>{d.isoformat()}</lastmod>" if d else "") + "</url>\n"
                   for u, d in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{rows}</urlset>\n'


# Each stream's own address: the page, opened at that stream, with its own title and description for search engines
# (the page sets the same titles, PAGE_TITLE).
STREAM_PAGES = {
    "all": ("all", "All stories", "All AI stories, newest first", "Every AI story from 200+ public sources, newest first."),
    "tool": ("releases", "Releases", "AI model and product releases", rss.FEEDS["releases"][2]),
    "news": ("industry", "Industry", "AI industry news: companies, deals and markets", rss.FEEDS["news"][2]),
    "research": ("research", "Research", "New AI research papers", rss.FEEDS["research"][2]),
    "regulation": ("regulation", "Regulation tracker", "AI regulation tracker: bills, laws and standards by country",
                   rss.FEEDS["regulation"][2]),
    "policy": ("policy", "Policy", "AI policy news: governments, courts and politics", rss.FEEDS["policy"][2]),
    "infra": ("infra", "Infra", "AI data centres and the power, water and land they draw on", rss.FEEDS["infra"][2]),
}


def stream_page(page: str, cat: str, cards: Sequence[dict] = ()) -> str:
    """The front page as `cat`'s own page: its title, description and address, its heading already written, and
    its newest headlines in the HTML for search engines (seo.py), which the page's script replaces once loaded."""
    path, name, title, desc = STREAM_PAGES[cat]
    mine = seo.newest([c for c in cards if cat == "all" or c["category"] == cat], 40)
    if mine:
        page = page.replace('<main id="feed"></main>', f'<main id="feed" data-ssr="1">{seo.feed(mine)}</main>', 1)
    page = page.replace('<section class="section" id="section" hidden>', '<section class="section" id="section">', 1)
    title, desc, url = escape(f"{title} · Pulse Central"), escape(f"{desc} Updated every 6 hours."), f"{rss.SITE}{path}/"
    page = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", page, count=1)
    page = re.sub(r'(<meta (?:name="description"|property="og:description") content=")[^"]*', rf"\g<1>{desc}", page)
    page = re.sub(r'(<meta property="og:title" content=")[^"]*', rf"\g<1>{title}", page, count=1)
    page = re.sub(r'(<link rel="canonical" href="|<meta property="og:url" content=")[^"]*', rf"\g<1>{url}", page)
    return page.replace('<h2 id="sec-title"></h2><p id="sec-desc"></p>',
                        f'<h2 id="sec-title">{escape(name)}</h2><p id="sec-desc">{escape(STREAM_PAGES[cat][3])}</p>', 1)


# What the daily email's sign-up keeps and why (EU GDPR, Art. 13); kept in step with apps-script/Code.gs.
PRIVACY_ROWS = [
    ("Your email address", "To send your email", "Until you unsubscribe"),
    ("Your choices: streams, how often, topics, words, questions", "To pick your stories", "Until you unsubscribe"),
    ("Codes in your links", "So only you can change them", "Until you unsubscribe"),
]


def privacy_page() -> str:
    """The privacy notice: the site keeps nothing about visitors; the daily email keeps only what it needs."""
    rows = "".join(f"<tr><td>{escape(a)}</td><td>{escape(b)}</td><td>{escape(c)}</td></tr>" for a, b, c in PRIVACY_ROWS)
    mail = '<a class="pol-btn" href="mailto:projectaipulse@gmail.com">Email us</a>'
    what = "What Pulse Central keeps about you: nothing about site visitors, and for the daily email only what it needs to send it."
    from . import policies
    # 12 Nov 2026, owner: no header band and no big sections here; the quiet legal layout shared with terms/
    body = policies.doc("Privacy", "Pulse Central is free and non-commercial. Responsible for your data: Pulse Central.", [
        ("The site", '<p>No cookies or ads. Visits are counted anonymously with GoatCounter: the page, the site you came '
                     'from, your browser, system, country and screen size. No IP address, cookie or ID is kept. Your '
                     'settings stay in your own browser. GitHub Pages, which hosts the site, may log IP addresses for '
                     'security.</p>'),
        ("The email", '<p>Only if you sign up, and you can unsubscribe from any email.</p>'
                      f'<table class="mt pv"><thead><tr><th>What we keep</th><th>Why</th><th>How long</th></tr></thead><tbody>{rows}</tbody></table>'
                      '<p>Kept in the project’s Google account and sent from its Gmail. Never sold or shared.</p>'),
        # 12 Nov 2026, owner: one short privacy notice for the whole site, Pulse Pro Engine included
        ("Pulse Pro Engine", '<p>Start a conversation sends your name, email, firm and message to our inbox, only so we can '
                      'reply. A login is set up from the details you send to buy one. Pro pages read your code and files '
                      'in your browser; nothing is uploaded to us. Product details you send us, and any code link, may '
                      'be read with the help of AI tools to prepare your results; we delete them 90 days after your last '
                      'change. A blog comment keeps the name and words you give; '
                      'once approved, both show under the post. Ask by email and we delete it.</p>'),
        ("Your rights", '<p>Ask to see, correct or delete your data by email. You can also complain to your data '
                        f'protection authority.</p><p class="pol-acts">{mail}</p>')], ("terms/", "Terms of service"))
    data = {"@context": "https://schema.org", "@type": "WebPage", "name": "Privacy", "description": what}
    return pages.page("Privacy · Pulse Central", what, "privacy.html", body, data, pages.frame(), None, signup=False)


# What each page needs to draw itself at once, written into it as JSON (id="boot"), so no page waits for
# data.json (6+ MB) to show its stories; data.json is fetched only when a reader searches, filters, changes the
# range or asks for more (owner, 12 Nov 2026). The front and Today pages get the past 8 days' cards (the week's
# tiles, Today in AI, the word of the week); the others only the ticker's last 2 days, in the fields it shows; a
# stream's page also its first view as the page opens it (30 days, 40 cards: the page's state.range and PER_PAGE).
BOOT_WEEK_DAYS, TICKER_DAYS = 8, 2
FIRST_DAYS, FIRST_PER_PAGE = 30, 40
TICKER_FIELDS = ("id", "category", "title", "url", "date", "added_at")
BOOT_META = ("built", "total", "stories", "lastRun", "jurisdictions", "euMembers", "regions", "paperHomes")


def first_view(cards: list[dict], today: date, cat: str) -> dict:
    """A stream's first page as the page's staticPayload() answers it for {category, days: 30, page 1}: its first
    40 cards, the counts per stream, and for the tracker, its map's tallies."""
    since = (today - timedelta(days=FIRST_DAYS)).isoformat()
    base = [c for c in cards if c["date"] >= since]
    counts = {c: 0 for c in FRONT_CATS}
    for c in base:
        counts[c["category"]] = counts.get(c["category"], 0) + 1
    counts["all"] = len(base)
    mine = base if cat == "all" else [c for c in base if c["category"] == cat]
    out = {"items": [{k: v for k, v in c.items() if k != "s"} for c in mine[:FIRST_PER_PAGE]], "page": 1,
           "perPage": FIRST_PER_PAGE, "total": len(mine), "hasMore": len(mine) > FIRST_PER_PAGE, "counts": counts}
    if cat == "regulation":
        national: dict[str, int] = {}
        laws: dict[str, int] = {}
        n = 0
        for c in base:
            if c["category"] == "regulation" and c.get("action") != "expert":
                n += 1
                for j in c.get("jurisdictions") or ():
                    national[j] = national.get(j, 0) + 1
                    if c.get("action") == "law":
                        laws[j] = laws.get(j, 0) + 1
        out["map"] = {"national": national, "laws": laws, "cards": n}
    return {"category": cat, "days": FIRST_DAYS, **out}


def boot(page: str, data: dict, today: date, week: bool = False, cat: str | None = None) -> str:
    """`page` with what it draws first written into it (id="boot"), before its script."""
    days = BOOT_WEEK_DAYS if week else TICKER_DAYS
    since = (today - timedelta(days=days)).isoformat()
    cards = [c for c in data["cards"] if c["date"] >= since]
    b = {k: data[k] for k in BOOT_META} | {"since": since, "lite": not week,
         "cards": [{k: v for k, v in c.items() if k != "s" and (week or k in TICKER_FIELDS)} for c in cards]}
    if cat:
        b["first"] = first_view(data["cards"], today, cat)
    # packed (gzip, then base64) and unpacked by the page: 8 days' cards in full made the front page 1.1 MB, past
    # what many bots and link previews read; packed it is under half that, every field kept (owner, 18 Nov 2026)
    raw = json.dumps(b, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    text = base64.b64encode(gzip.compress(raw, mtime=0)).decode("ascii")
    return page.replace("\n<script>\n// Industry cards", f'\n<script type="application/gzip" id="boot">{text}</script>\n'
                        "<script>\n// Industry cards", 1)


FRONT_CATS = ("tool", "news", "research", "regulation", "policy", "infra")


def front_page(page: str, cards: list[dict], today: date) -> str:
    """The front page, shown, with the past 7 days' story of the week (the most outlets, then the newest, as the
    page picks it) already on its cover for search engines; the page's script redraws the cover once loaded."""
    page = page.replace('<section class="home" id="front" hidden>', '<section class="home" id="front">', 1)
    since, until = (today - timedelta(days=6)).isoformat(), (today + timedelta(days=1)).isoformat()
    week = [c for c in cards if c["category"] in FRONT_CATS and since <= c["date"] < until]
    # Today in AI: the most reported of the last 2 days, as its grid ranks them, until the page draws its own
    two = (today - timedelta(days=1)).isoformat()
    most = sorted((c for c in week if c["date"] >= two), key=lambda c: (len(c.get("also") or []), c["date"]), reverse=True)[:10]
    if most:
        page = page.replace('<div class="today-cards" id="today-grid"><p class="tile-note">Loading today\'s stories…</p></div>',
                            f'<div class="today-cards" id="today-grid"><ul class="ssr-list">{seo.items(most)}</ul></div>', 1)
    if not week:
        return page
    top = max(week, key=lambda c: (len(c.get("also") or []), c["date"]))
    name = escape(STREAM_PAGES[top["category"]][1])
    cover = (f'<article class="mag-cover k-{escape(top["category"])}" id="hero" data-ssr="1"><div class="copy">'
             f'<h2>{seo.link(top)}</h2><span class="mchip">{name}</span>'
             f'<span class="kicker">{seo.day(top["date"])} · {escape(top.get("source") or "")}</span></div></article>')
    return page.replace('<article class="mag-cover" id="hero"><p class="tile-note">Loading the past 7 days\' stories…</p></article>',
                        cover, 1)


def about_page(page: str) -> str:
    """The site's page opened at About (the template holds its text): its own title, description and address."""
    return page_at(page, "about", "About · Pulse Central", "What Pulse Central is, where its stories come from and how it is made.")


def page_at(page: str, path: str, title: str, desc: str) -> str:
    """The site's page with its own title, description and address (/about/, /discussing/), its own part shown."""
    url = f"{rss.SITE}{path}/"  # rss.SITE ends with "/" (it gave ".com//about/" until 6 Nov 2026)
    page = page.replace(f'id="{path}-page" hidden>', f'id="{path}-page">', 1)
    page = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", page, count=1)
    page = re.sub(r'(<meta (?:name="description"|property="og:description") content=")[^"]*', rf"\g<1>{desc}", page)
    page = re.sub(r'(<meta property="og:title" content=")[^"]*', rf"\g<1>{title}", page, count=1)
    return re.sub(r'(<link rel="canonical" href="|<meta property="og:url" content=")[^"]*', rf"\g<1>{url}", page)


def opml(title: str = "Pulse Central") -> str:
    """feeds/all.opml: every stream's RSS feed in one file, for a feed reader to import at once."""
    rows = "".join(f'    <outline type="rss" text="{escape(f"{title} · {name}")}" title="{escape(f"{title} · {name}")}" '
                   f'xmlUrl="{rss.SITE}feeds/{key}.xml" htmlUrl="{rss.SITE}#{category}"/>\n'
                   for key, (category, name, *_) in rss.FEEDS.items())
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<opml version="2.0">\n  <head><title>{title}</title></head>\n'
            f'  <body>\n{rows}  </body>\n</opml>\n')


def tracker_csv(cards: list[dict]) -> str:
    """tracker.csv: the Regulation tracker's official records only (legislatures, OECD.AI, ISO/IEC, IEEE): facts and
    a link to each record, newest first. News outlets' stories in the tracker stay out: their headlines are theirs."""
    from .bills import OFFICIAL_SOURCES
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["date", "countries", "type", "title", "source", "link"])
    for c in sorted((c for c in cards if c["category"] == "regulation" and c["source"] in OFFICIAL_SOURCES),
                    key=lambda c: c["date"], reverse=True):
        w.writerow([c["date"], " ".join(c.get("jurisdictions") or []), c.get("action") or "", c["title"].strip(),
                    c["source"], c["url"]])
    return out.getvalue()


SAMPLE_PER_STREAM = 4  # stories a section shows in the sample email (daily/sample.html)
# the sample's placeholder stories, by stream: the kind of story each section carries, never a real one (each
# labelled as its row's type: Industry's as news, the tracker's in this order)
SAMPLE_ACTIONS = ("proposal", "law", "body", "standard")
SAMPLE_STORIES = {
    "tool": [("A lab releases a new model", "What it does better, and who can use it."),
             ("An app adds an AI feature", "What changes for its users."),
             ("An open-source model gets an update", "Where to get it, and under what licence."),
             ("A developer tool ships a new version", "What's new in this release.")],
    "news": [("A company raises funding for its AI work", "How much, from whom, and what it's for."),
             ("Two firms sign an AI deal", "What each side gets."),
             ("A chipmaker reports its results", "How AI demand shaped the quarter."),
             ("A startup changes its leadership", "Who's in, who's out, and why.")],
    "research": [("A paper proposes a new training method", "The idea in a sentence, from the abstract."),
                 ("A new benchmark tests what models can't do", "What it measures, and how today's models score."),
                 ("A study looks at AI in the workplace", "What the authors found."),
                 ("A paper makes models smaller and faster", "How, and at what cost to accuracy.")],
    "regulation": [("A bill on AI is introduced", "Where it is now, and what's next."),
                   ("A new AI law is adopted", "What it requires, and from when."),
                   ("A country sets up an AI office", "What it will oversee."),
                   ("A standards body publishes an AI standard", "What it covers.")],
    "policy": [("A government sets out its AI plan", "The main points, as announced."),
               ("A court rules in an AI case", "What was decided, and what it means."),
               ("Lawmakers question a tech company", "What they asked, and what it said."),
               ("Countries agree on AI cooperation", "Who signed, and what they agreed.")],
    "infra": [("A new data centre is announced", "Where, how big, and how it will be powered."),
              ("A report counts AI's energy use", "The headline figure, and how it was measured."),
              ("A grid operator plans for AI demand", "What it expects, and by when."),
              ("A cloud firm signs a clean power deal", "How much power, and from where.")],
}


def sample_cards(cards: list[dict], day: date) -> list[dict]:
    """A day's cards with every word of theirs replaced by a placeholder: the email's format, none of its content."""
    seen: dict[str, int] = {}
    out = []
    for c in sorted((c for c in cards if (c.get("date") or "")[:10] == day.isoformat()), key=lambda c: c["id"]):
        k = seen[c["category"]] = seen.get(c["category"], 0) + 1
        if k <= SAMPLE_PER_STREAM:
            title, summary = SAMPLE_STORIES.get(c["category"], SAMPLE_STORIES["news"])[k - 1]
            out.append({**c, "title": title, "summary": summary, "source": f"Outlet {'ABCD'[k - 1]}",
                        "kind": "news" if c["category"] == "news" else c.get("kind"),
                        "action": SAMPLE_ACTIONS[k - 1] if c["category"] == "regulation" else c.get("action"), "url": rss.SITE, "also": [], "tags": [], "jurisdictions": [],
                        "authors": ""})
    return out


def web_edition(html: str, path: str, description: str, title: str | None = None) -> str:
    """A daily email made a page search engines read well (the email itself is unchanged): its description, its
    one address (daily/latest.html points to the dated page), the link preview, and its opening line as the heading."""
    url = f"{rss.SITE}{path}"
    if title:
        new = f"<title>{escape(title)}</title>"
        html = re.sub(r"<title>.*?</title>", lambda m: new, html, count=1)
    found = re.search(r"<title>(.*?)</title>", html)
    title = found.group(1) if found else escape(description)  # an email without a title: its description, not a crash
    head = (f'<meta name="description" content="{escape(description)}"><link rel="canonical" href="{url}">'
            f'<meta property="og:title" content="{title}"><meta property="og:description" content="{escape(description)}">'
            f'<meta property="og:url" content="{url}"><meta property="og:image" content="{rss.SITE}og-pulse.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            f'<meta name="twitter:card" content="summary_large_image">{pages.counter()}')
    html = html.replace("</title>", "</title>" + head, 1).replace("<html>", '<html lang="en">', 1)
    return re.sub(r'<div style="(font-size:22px;font-weight:bold;line-height:1.3;margin:0 0 8px)">(.*?)</div>',
                  r'<h1 style="\1">\2</h1>', html, count=1)


def edition_description(html: str, day: date) -> str:
    """A day's page description: the day, how many stories, the streams."""
    read = re.search(r"We read (\d+ stor(?:y|ies) from \d+ sources?)", html)
    return (f"Pulse Daily, {digest.long_day(day)}: " + (f"{read.group(1)} " if read else "stories ")
            + "on AI releases, industry, research, laws, policy and infrastructure.")


def sample_page(cards: list[dict], day: date, out: Path | None = None) -> str | None:
    """daily/sample.html: what the daily email looks like (the poster email), with placeholder stories (the front
    page links to it), and its meme where the email has one (its picture saved beside the page, so search engines
    can index it)."""
    sample = sample_cards(cards, day)
    page = digest.build(sample, list(rss.FEEDS), day, layout="poster")
    if not page:
        return None
    note = ('<div style="max-width:640px;margin:16px auto;padding:12px 16px;border:3px solid #000;background:#F0E442;'
            'font:600 15px Arial,sans-serif;color:#000">A sample of the daily email. '
            '<a href="/#subscribe" style="color:#000">Subscribe to get the real time every morning →</a>'
            # the email's parts from every day so far (archives.py), boxed links in one line
            '<div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:10px">' + "".join(
                f'<a href="/daily/{p}/" style="flex:1 1 auto;white-space:nowrap;padding:6px 8px;border:2px solid #000;border-radius:6px;font-size:13px;'
                f'background:#fff;color:#000;text-decoration:none;font-weight:600">{escape(a[2])}</a>'
                for p, a in archives.ARCHIVES.items())
            + '<a href="/daily/" style="flex:1 1 auto;white-space:nowrap;padding:6px 8px;border:2px solid #000;border-radius:6px;font-size:13px;'
              'background:#fff;color:#000;text-decoration:none;font-weight:600">Every daily edition</a></div></div>')
    html = re.sub(r"<body[^>]*>", lambda m: m.group(0) + note, page[2], count=1)
    # The meme the email shows (the week's on a Sunday), as a picture beside the page, never inside it
    week = digest.weekly(day)
    meme = (memes.of_the_week(sample, day - timedelta(days=day.weekday())) if week else memes.of_the_day(sample, day))
    picture = meme and memes.render(meme)
    digest.INLINE.pop(digest.MEME_WEEK_CID if week else digest.MEME_CID, None)
    if picture and out:
        name = f"meme-of-the-{'week' if week else 'day'}.{'png' if digest._kind(picture) == 'png' else 'jpg'}"
        (out / "daily" / name).write_bytes(picture)
        html = re.sub(r'src="(?:cid:meme-of-the-(?:day|week)@aipulse|' + re.escape(rss.SITE)
                      + r'daily/[\d-]+-(?:week-)?meme\.(?:png|jpg))"', f'src="{name}"', html)
    return web_edition(html, "daily/sample.html", "What the Pulse Daily email looks like: the day's hot story, top "
                       "news, word and meme of the day, every story by who it matters to, with sample stories.",
                       "Sample daily email · Pulse Central")


def daily_index(conn, total: int, days: list[date], out: Path) -> None:
    """daily/: every day's email as a page, newest first, by month; Sunday's email (it covers the Saturday) also
    brings the week in AI."""
    from . import pages
    months: dict[str, list[str]] = {}
    for d in sorted(days, reverse=True):
        sunday = " <span class=\"grp\">Sunday's email: the week in AI</span>" if digest.weekly(d) else ""
        months.setdefault(f"{d:%B %Y}", []).append(
            f'<li><a href="/daily/{d.isoformat()}.html">{digest.long_day(d)}</a>{sunday}</li>')
    body = (pages.band("news", "M3 6h18v12H3zM3 6l9 7 9-7", "photos/cartoons/pages/daily.svg", "Daily editions",
                       "What was in each morning's email?",
                       "Every morning's email as a page: the day before in AI, every story from every stream in one "
                       "tagged table. On Sundays the email is the weekly edition: the week in AI (Monday to Saturday), "
                       'then Saturday\'s stories. <a href="/#subscribe">Get it in your inbox</a>')
            + '<nav class="places one" aria-label="Daily archives">' + "".join(
                f'<a href="/daily/{p}/">{escape(a[2])}</a>' for p, a in archives.ARCHIVES.items()) + "</nav>\n"
            + "\n".join(f'<h2>{m}</h2>\n<ul class="days">\n' + "\n".join(rows) + "\n</ul>" for m, rows in months.items()))
    data = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Pulse Daily editions",
            "url": f"{rss.SITE}daily/"}
    pages.write_css(out)
    (out / "daily" / "index.html").write_text(pages.page(
        "Daily AI news, every edition · Pulse Central", "Every Pulse Daily email as a page: the day's AI releases, "
        "industry news, research, laws and policy in one table. On Sundays, the week in AI.", "daily/", body, data,
        pages.frame(conn, total), ("/", "Back to Pulse Central")), encoding="utf-8")


SEAL = True  # the Pulse Pro Engine login: off 5 Nov 2026, back on 6 Nov 2026 (owner: one password, product pages + samples open)
SOURCE_CHECK = False  # Source check stays hidden until it stops flagging correct sentences (owner, 5 Nov 2026)


def build(conn, out: str | Path, compass_open: bool = False) -> int:
    """Write the static site into `out` (replaced). Returns how many cards it holds."""
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    cards, _ = store.cards(conn, limit=10**9, eu_members=EU_MEMBERS)
    shown = digest.load_week_words(conn)  # the words of the week shown so far (the email's and its sample's)
    shown_before.load(conn)  # every word and meme of the day shown so far, which no later day shows again
    text = search_text(conn)
    brands.add_logos(conn, cards, lookups=400)
    icons = {c["logo"]["src"] for c in cards if c.get("logo", {}).get("src")}
    if icons:
        (out / "brand-icons").mkdir()
        for src in icons:
            shutil.copy(brands.ICON_DIR / Path(src).name, out / src)
    shutil.copytree(TEMPLATE.parent / "fonts", out / "fonts")  # the page's own fonts (no Google Fonts)
    shutil.copytree(TEMPLATE.parent / "photos", out / "photos")  # our own cartoons (topics, monthly issues)
    (out / "privacy.html").write_text(privacy_page(), encoding="utf-8")
    (out / "feeds").mkdir()
    for name in rss.FEEDS:
        (out / "feeds" / f"{name}.xml").write_bytes(rss.feed_xml(name, cards))
    (out / "feeds" / "all.opml").write_text(opml(), encoding="utf-8")  # every stream's feed in one file
    (out / "tracker.csv").write_text(tracker_csv(cards), encoding="utf-8")
    # Each recent day's full email (every story, every stream, one tagged table) as a page: every daily email
    # links to it, whatever streams its reader chose.
    (out / "daily").mkdir()
    # The newest is also daily/latest.html: the front page's "See yesterday's full table".
    today = datetime.now(timezone.utc).date()
    published = []
    for back in range((today - DAILY_FROM).days, 0, -1):
        day = today - timedelta(days=back)
        email = digest.build(cards, list(rss.FEEDS), day, layout="full", web=True)
        if email:
            published.append(day)
            html = web_edition(email[2], f"daily/{day.isoformat()}.html", edition_description(email[2], day))
            for name in (day.isoformat(), "latest"):
                (out / "daily" / f"{name}.html").write_text(html, encoding="utf-8")
            lanes = poster.lanes_html(cards, day)  # the day's lanes, which the poster email's Pick your lane rows open
            if lanes:
                (out / "daily" / f"{day.isoformat()}-lanes.html").write_text(web_edition(
                    lanes, f"daily/{day.isoformat()}-lanes.html", f"Pulse Central, {digest.long_day(day)}: the day's AI stories "
                    "sorted by who they matter to: researchers, policy and law, investors, founders, builders."), encoding="utf-8")
    idf = cluster.idf_weights(cards)
    for d in published:  # every day's meme as a picture, which the poster email and daily/memes/ show
        memegen.prepare(conn, cards, today, day=d)
        archives.record(conn, cards, d, idf)  # the day's word and meme, kept as shown (oldest day first)
        meme = memes.of_the_day(cards, d)
        if meme and (picture := memes.render(meme)):
            (out / "daily" / f"{d.isoformat()}-meme.{'png' if digest._kind(picture) == 'png' else 'jpg'}").write_bytes(picture)
        if digest.weekly(d):  # Sunday's email has the meme of the week instead (as poster._week_word_and_meme makes it)
            week = memes.of_the_week([c for c in cards if (c.get("date") or "") <= d.isoformat()], d - timedelta(days=d.weekday()))
            if week and (picture := memes.render(week)):
                (out / "daily" / f"{d.isoformat()}-week-meme.{'png' if digest._kind(picture) == 'png' else 'jpg'}").write_bytes(picture)
    for d in reversed(published):  # the day's Gemini meme, if the "memes" step made one (no call here)
        memegen.prepare(conn, cards, today, day=d)
        if (sample := sample_page(cards, d, out)):
            break
    else:
        sample = None
    if sample:  # the front page's "See what the email looks like"
        (out / "daily" / "sample.html").write_text(sample, encoding="utf-8")
    daily_index(conn, len(cards), published, out)  # daily/: every edition, by month
    # the email's memes, words, top news and companies, an archive page each (daily/memes/, ...), for search engines
    archive_paths = archives.build(conn, cards, published, len(cards), out)
    from . import topics
    for c in cards:
        c["s"] = text.get(c["id"], "")
        if (part := topics.part_of(c)):  # its "Part of" link to the topic's page
            c["topics"] = part
        c.pop("cluster", None)
        if c["date"] < (today - timedelta(days=2)).isoformat():  # arrival times only for the ticker's two days
            c.pop("added_at", None)
    # The page loads data.json at once (the 7, 30 and 90-day views); older cards go into one file per
    # year under archive/, fetched only when someone picks "All time".
    recent_since = (datetime.now(timezone.utc).date() - timedelta(days=RECENT_DAYS)).isoformat()
    recent = [c for c in cards if c["date"] >= recent_since]
    years: dict[str, list[dict]] = {}
    for c in cards:
        if c["date"] < recent_since:
            years.setdefault(c["date"][:4], []).append(c)
    if years:
        (out / "archive").mkdir()
    archive = []
    for year, year_cards in sorted(years.items(), reverse=True):
        (out / "archive" / f"{year}.json").write_text(json.dumps(year_cards, separators=(",", ":")), encoding="utf-8")
        archive.append({"file": f"archive/{year}.json", "cards": len(year_cards)})
    # "total": every card of all time, so the front page's count needs no archive file
    data = {"built": datetime.now(timezone.utc).isoformat(timespec="seconds"), "cards": recent, "archive": archive,
            "total": len(cards),
            "stories": store.story_count(conn), "lastRun": store.last_run(conn),
            "jurisdictions": jurisdictions.meta(), "euMembers": sorted(EU_MEMBERS),
            "regions": {k: v[0] for k, v in jurisdictions.REGIONS.items()}, "paperHomes": classify.paper_homes()}
    (out / "data.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    # with the recent words of the week, which the front page's word skips as the email's does
    words = {d.isoformat(): w for d, w in shown.items() if d >= today - timedelta(weeks=digest.WORD_WEEKS + 2)}
    (out / "glossary.json").write_text(json.dumps({**glossary.payload(cards, today), "weekWords": words},
                                                  separators=(",", ":")), encoding="utf-8")
    memegen.prepare(conn, cards, today)  # the last finished week's Gemini meme, if one was made (no call here)
    meme = memes.payload(cards, today)
    (out / "meme.json").write_text(json.dumps(meme, separators=(",", ":")), encoding="utf-8")
    (out / "startup.json").write_text(json.dumps(companies.front(cards, today), separators=(",", ":")), encoding="utf-8")
    made = memes.of_the_front(cards, today)[0] if meme["image"] else None
    jpeg = memes.render(made) if made else None
    if jpeg:  # the finished picture: the template with the week's captions written on
        (out / "memes").mkdir(exist_ok=True)
        (out / meme["image"]).write_bytes(jpeg)
    from . import social, today as board
    (out / "today.json").write_text(json.dumps(board.payload(conn, recent, today), separators=(",", ":")), encoding="utf-8")
    (out / "social.json").write_text(json.dumps(social.payload(conn), separators=(",", ":")), encoding="utf-8")
    (out / "tags.json").write_text(json.dumps(preferences.options(cards, today), separators=(",", ":")), encoding="utf-8")

    page = TEMPLATE.read_text(encoding="utf-8")
    page = page.replace("<html ", '<html data-static="1" ', 1)
    page = subscribers.fill(page).replace("</head>", pages.counter() + "</head>", 1)
    (out / "index.html").write_text(boot(front_page(page, recent, today), data, today, week=True), encoding="utf-8")
    (out / "about").mkdir()
    (out / "about" / "index.html").write_text(boot(about_page(page), data, today), encoding="utf-8")  # the same page, opened at About
    (out / "discussing").mkdir()
    (out / "discussing" / "index.html").write_text(boot(page_at(page, "discussing", "People are discussing · Pulse Central",
        "The most-discussed AI threads on Hacker News in the last two days."), data, today), encoding="utf-8")
    (out / "saved").mkdir()  # the reader's bookmarks (kept in their browser): not in the sitemap
    (out / "saved" / "index.html").write_text(boot(page_at(page, "saved", "Saved stories · Pulse Central",
        "The stories you saved on Pulse Central, kept in this browser."), data, today), encoding="utf-8")
    (out / "today").mkdir()
    (out / "today" / "index.html").write_text(boot(page_at(page, "today", "Today in AI · Pulse Central",
        "Today's AI stories, ranked by how many outlets carry them."), data, today, week=True), encoding="utf-8")
    for cat, (path, *_) in STREAM_PAGES.items():  # /policy/ and the rest: the same page, opened at that stream
        (out / path).mkdir()
        (out / path / "index.html").write_text(boot(stream_page(page, cat, recent), data, today, cat=cat), encoding="utf-8")
    # readers' weekly dossiers: the page, and each interest's section the full run kept (weekly.prepare)
    from . import weekly
    (out / "dossier.html").write_text((TEMPLATE.parent / "dossier.html").read_text(encoding="utf-8"), encoding="utf-8")
    # the Sunday email's "Get my dossier" button opens it, to ask the dossier's questions
    (out / "ask.html").write_text(subscribers.fill((TEMPLATE.parent / "ask.html").read_text(encoding="utf-8")), encoding="utf-8")
    # the daily email's review strip opens it: six questions, sent to the project inbox (not in the sitemap)
    (out / "review").mkdir()
    (out / "review" / "index.html").write_text(subscribers.fill((TEMPLATE.parent / "review.html").read_text(encoding="utf-8")),
                                               encoding="utf-8")
    weekly.publish(conn, out, today)
    weekly.publish_vectors(conn, out, today)  # the dossier page's search by meaning, in the reader's browser
    (out / "robots.txt").write_text(robots_txt(), encoding="utf-8")
    from . import countries
    places = archive_paths + countries.build(conn, cards, out, today)  # the tracker by country (tracker/), for search engines
    places += countries.standards_page(conn, cards, out)  # every AI standard on the tracker (standards/)
    places += countries.type_pages(conn, cards, out)  # laws adopted, bills, AI bodies: every place's, one page each
    from . import sector_rules
    places += sector_rules.page(conn, cards, out)  # rules written for AI in one sector (tracker/sector-specific/)
    places += kind_pages.build(conn, cards, out)  # each stream's stories split into pages (industry/opinion/, releases/openai/, ...)
    from . import glossary_pages
    places += glossary_pages.build(conn, cards, out, today)  # the glossary as a page per word (glossary/)
    places += topics.build(conn, cards, out, today)  # storylines followed over time, a page each (topics/)
    from . import monthly
    places += monthly.build(conn, cards, out, today)  # a booklet for each month that is over (monthly/)
    from . import insights
    places += insights.build(conn, cards, out, today)  # each issue's month in numbers (monthly/<month>/insights/)
    from . import court, echoes, harms, infra_watch, jobs, press, promises, safety
    places += echoes.build(conn, cards, out, today)  # the tracker's subjects spreading place to place (rule-echoes/)
    places += promises.build(conn, cards, out, today)  # companies' promises and their launches (promises/)
    places += harms.build(conn, cards, out, today)  # AI harms by subject beside the rules on it (harm-to-rule/)
    places += jobs.build(conn, cards, out, today)  # job cuts linked to AI, by the reason the company gave (jobs-blamed-on-ai/)
    places += press.build(conn, cards, out, today)  # research papers the news reported on, by subject (papers-in-the-news/)
    places += court.build(conn, cards, out, today)  # lawsuits against AI makers and where each stands (ai-in-court/)
    places += safety.build(conn, cards, out, today)  # system cards, evaluations, red-teaming and frameworks (ai-safety-hub/)
    places += infra_watch.build(conn, cards, out, today)  # data-centre builds, power deals and permits (Infra's features)
    from . import retired
    places += retired.build(conn, cards, out, today)  # models the labs have set a shut-down date for (Releases' feature)
    from . import owners
    places += owners.build(conn, cards, out, today)  # AI money: $1B+ deals, stakes in AI labs, money that comes back (Industry's feature)
    from . import buyouts
    places += buyouts.build(conn, cards, out, today)  # every AI company bought in 2026 (Industry's feature)
    from . import consultations
    places += consultations.build(conn, cards, out, today)  # governments asking the public about AI (Policy's feature)
    from . import fines
    places += fines.build(conn, cards, out, today)  # regulators' bans, fines and settlements over AI (Regulation's feature)
    from . import chip_rules
    places += chip_rules.build(conn, cards, out, today)  # what AI chips may go to China, and every chip export rule (Infra's feature)
    from . import pacts
    places += pacts.build(conn, cards, out, today)  # pledges governments signed and what they made AI companies do (Policy's feature)
    from . import gov_ai
    places += gov_ai.build(conn, cards, out, today)  # what governments' own registers say they use AI for (Policy's feature)
    from . import policies
    places += policies.build(conn, cards, out)  # the terms of service for the whole site (owner, 12 Nov 2026); privacy stays at privacy.html
    from . import release_cards
    places += release_cards.build(conn, cards, out, today)  # every major model release: weights, licence, price (Releases' feature)
    from . import lab_timelines
    places += lab_timelines.build(conn, cards, out, today)  # each lab's releases, price changes and shutdowns by month (Releases' feature)
    from . import model_economy
    places += model_economy.build(conn, cards, out, today)  # launch prices against the model before, and shutdown warning (Releases' feature)
    if COMPASS:  # the paid product and what's built from it, from the private repo (aipulse/__init__.py)
        from . import sectors  # type: ignore[attr-defined]  # private repo, joined to the package at run time
        places += sectors.build(conn, cards, out, today)  # AI by industry: finance's uses (Pro: no sitemap)
        from . import planner  # type: ignore[attr-defined]  # private repo, joined to the package at run time
        from . import adoption, planner_example, planner_flow  # type: ignore[attr-defined]  # private repo, joined to the package at run time
        places += planner.build(conn, cards, out)  # models that fit a finance firm's limits
        places += planner_flow.build(conn, cards, out)  # the planner's first steps: explore AI products, a few questions
        places += planner_example.build(conn, cards, out)  # the planner's last step: the reader's report, from their answers
        places += adoption.build(conn, cards, out)  # the planner's product page, playbook, mistakes and rule book (Pro: no sitemap)
        from . import coding_tools, patterns, ready_tools, source_check, workflows, workshop  # type: ignore[attr-defined]  # private repo, joined to the package at run time
        places += ready_tools.build(conn, cards, out)  # products a firm can buy instead of building, by job (Pro: no sitemap)
        places += patterns.build(conn, cards, out)  # how each kind of AI product is built (Pro: no sitemap)
        # Source check: hidden (owner, 5 Nov 2026) until it stops flagging correct sentences
        if SOURCE_CHECK:
            places += source_check.build(conn, cards, out)  # which parts of an AI's output to check against its source (no sitemap)
        places += coding_tools.build(conn, cards, out)  # find, cost and try an AI coding tool (Pro: no sitemap)
        places += workshop.build(conn, cards, out)  # a helper for people running hands-on AI sessions (Pro: no sitemap)
        places += workflows.build(conn, cards, out)  # how each job splits into AI, plain code and a person (Pro: no sitemap)
    from . import compute, new_tests
    places += new_tests.build(conn, cards, out, today)  # new benchmarks in the papers we read and their best scores (Research's feature)
    places += compute.build(conn, cards, out, today)  # Epoch AI's training-compute estimates for notable models (Research's feature)
    from . import publishers
    places += publishers.build(conn, cards, out, today)  # company papers by company, the rising subject, top researchers (Research's feature)
    from . import maps
    places += maps.build(conn, cards, out, today)  # each feature that records a country, on a world map, redrawn weekly (maps/)
    from . import story_tree
    story_tree.build(out)  # each topic's rows across the six sections' features, on its page (after every feature)
    (out / "sitemap.xml").write_text(sitemap(published, today, [f"{p}/" for p, *_ in STREAM_PAGES.values()] + ["daily/", "about/", "discussing/", "today/"] + ["daily/sample.html"] * bool(sample) + places), encoding="utf-8")
    shutil.copy(TEMPLATE.parent / "og.png", out / "og-pulse.png")  # the link preview image (our own drawing); a new name on 10 Nov so apps drop the old yellow one
    for icon in ("favicon.ico", "apple-touch-icon.png"):  # the tab and phone home-screen icons (our own drawing)
        shutil.copy(TEMPLATE.parent / icon, out / icon)
    (out / ".nojekyll").write_text("")
    # 6 Nov 2026, owner: the login is back on: one username (access.CLIENT), the visitor types only the password
    if SEAL and COMPASS and not compass_open:  # last of all: nothing paid leaves the build readable (aipulse/access.py)
        from . import access
        access.seal(out, conn, cards)
    return len(cards)
