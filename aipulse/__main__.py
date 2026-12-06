"""Command line: python -m aipulse {collect,serve,run,build,prune}"""

import argparse
import json
import logging
import sys
import threading
import time
import traceback
from datetime import date, datetime, timedelta, timezone
from importlib import import_module

from . import cluster, config, rss, store


def site_data(path: str) -> list[dict]:
    """The stories in the site's data.json, or data.json.gz (the data branch's copy, for the daily cloud jobs)."""
    import gzip
    with (gzip.open if path.endswith(".gz") else open)(path, "rt", encoding="utf-8") as f:
        return json.load(f)["cards"]
from .collect import collect, reclassify, resummarize, retag
from .server import serve

# `bills --only` keys, in the order `bills.sync()` runs them during collection.
BILL_SOURCES = [("us", "US"), ("eu", "EU"), ("uk", "UK"), ("br", "Brazil"), ("au", "Australia"),
                ("cn", "China"), ("in", "India"), ("jp", "Japan"), ("vn", "Vietnam"), ("ch", "Switzerland"),
                ("my", "Malaysia"), ("tw", "Taiwan"), ("kr", "Korea"), ("ie", "Ireland"), ("no", "Norway"),
                ("oecd", "OECD.AI"),
                ("std", "AI standards"), ("aiid", "AI Incident Database")]


HELD = 3  # exit code of a digest the quality check held (an error is 1)
NO_LIST = 4  # exit code when the sign-up web app (the reader list) can't be reached; the day is left for the next chance


def main():
    p = argparse.ArgumentParser(prog="aipulse", description="Track AI releases, news and policy.")
    p.add_argument("--db", default="aipulse.db", help="SQLite database file (default: aipulse.db)")
    p.add_argument("--log", help="append all output to this file (for scheduled or windowless runs)")
    p.add_argument("--verbose", action="store_true", help="also show each page, paper or logo that failed to load "
                                                         "and was skipped until the next run")
    sub = p.add_subparsers(dest="cmd")
    p.set_defaults(cmd="run", host="127.0.0.1", port=8000, every_hours=6)

    c = sub.add_parser("collect", help="fetch all sources once and store new stories")
    c.add_argument("--max-age-days", type=int, default=3)
    c.add_argument("--labs", action="store_true",
                   help="only the labs' and companies' own blogs (the quick run between full updates)")

    s = sub.add_parser("serve", help="serve the feed page and JSON API")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)

    r = sub.add_parser("run", help="serve AND collect on a timer (simplest always-on setup)")
    r.add_argument("--host", default="127.0.0.1")
    r.add_argument("--port", type=int, default=8000)
    r.add_argument("--every-hours", type=float, default=6)

    sub.add_parser("reclassify", help="re-run the sorting and tagging rules over stored stories")
    sub.add_parser("resummarize", help="re-clean stored headlines and fill in headline-only summaries")
    sub.add_parser("evaluate", help="score the sorting rules against hand-labelled stories")
    sub.add_parser("sources", help="show each source's health: last success, failures in a row, last error")
    sub.add_parser("regroup", help="regroup every stored story into cards (one card per event)")
    sub.add_parser("status", help="Markdown summary of the feed and failing sources (for the run page)")
    sub.add_parser("maintain", help="end-of-run upkeep: SQLite's check, planner statistics, and VACUUM when over a fifth is empty")
    da = sub.add_parser("db-alert", help="email the project inbox that a run's database was not saved (pages.yml)")
    da.add_argument("why", help="what happened, in a sentence or two")
    sa = sub.add_parser("source-alert", help="email the project inbox about sources that just started failing (once each)")
    sa.add_argument("--dry-run", metavar="FILE", help="write the email's HTML to FILE instead of sending it")
    bf = sub.add_parser("backfill", help="one-time history: every stream back to --since (default 2023-01-01)")
    bf.add_argument("--since", default="2023-01-01", help="start date, YYYY-MM-DD")
    bf.add_argument("--only", action="append", choices=["feeds", "official", "research", "papers"],
                    help="run just these groups (repeatable)")
    hi = sub.add_parser("history", help="a new stream's sources back to 2023, a few minutes a run (resumes)")
    hi.add_argument("--stream", required=True, help="the stream's category, e.g. infra")
    hi.add_argument("--minutes", type=float, default=12, help="stop after this long; the next run carries on")
    bl = sub.add_parser("bills", help="sync AI bills' stages from official records (US, EU, UK, Canada, Brazil, Australia, China, India, "
                                        "Japan, Vietnam, Switzerland, Malaysia, Taiwan, Korea) and OECD.AI")
    bl.add_argument("--eu-since", type=int, help="also discover EU procedures from this year on (one-time backfill)")
    bl.add_argument("--us-days", type=int, help="look at US bills updated in the last N days (default: since last sync)")
    bl.add_argument("--max-pages", type=int, default=40, help="congress.gov pages of 250 updated bills per run")
    bl.add_argument("--only", choices=[k for k, _ in BILL_SOURCES], help="sync just one source")

    b = sub.add_parser("build", help="write a static copy of the site (for GitHub Pages)")
    b.add_argument("--out", default="site", help="output folder, replaced (default: site)")
    b.add_argument("--compass-open", action="store_true", help="leave Pulse Compass's pages readable: a local preview "
                   "only, never for publishing (aipulse/access.py)")
    cu = sub.add_parser("compass-user", help="set who can log in to Pulse Compass: asks for the password, saves it to the "
                        "site's secret and rebuilds the site")
    cu.add_argument("action", choices=("add", "remove", "list"), help="add also changes an existing user's password")
    cu.add_argument("name", nargs="?", help="the username")

    dg = sub.add_parser("digest", help="email one day's digest (the four 6-hour updates) to an address")
    who = dg.add_mutually_exclusive_group(required=True)
    who.add_argument("--to", help="recipient address")
    who.add_argument("--subscribers", action="store_true",
                     help="every confirmed subscriber, each with their streams (from the sign-up web app)")
    dg.add_argument("--streams", default=",".join(rss.FEEDS), help="comma-separated streams (default: all)")
    dg.add_argument("--day", help="UTC day, YYYY-MM-DD (default: yesterday)")
    dg.add_argument("--dry-run", metavar="FILE", help="write the email's HTML to FILE instead of sending it")
    dg.add_argument("--layout", choices=["short", "full", "poster"], default="poster",
                    help="poster (the daily email since 25 Oct 2026): hot story, top news, word and meme, lanes, every "
                         "story by stream; short (the email before): the ten that mattered most, then headlines; full: "
                         "every story in one table")
    dg.add_argument("--since", default="", help="the newest arrival the last email saw (its --seen); stories dated "
                    "before the day that arrived after it go in too")
    dg.add_argument("--seen", metavar="FILE", help="write the newest arrival this email sees to FILE (the next one's --since)")
    dg.add_argument("--no-list-alert", action="store_true",
                    help="don't email the project inbox if the reader list can't be reached (it already was today)")
    gl = sub.add_parser("glossary", help="words recent stories use that the glossary doesn't explain yet (to write up by hand)")
    gl.add_argument("--data", metavar="FILE", help="read the stories from the site's data.json (or data.json.gz) instead "
                    "of the database")
    ms = sub.add_parser("meme-stories", help="the day's stories a meme may use, and the templates (for the memes job)")
    ms.add_argument("--data", required=True, metavar="FILE", help="the site's data.json (or data.json.gz)")
    ms.add_argument("--day", help="YYYY-MM-DD (default today, UTC); a Saturday gives the week's (Monday to Saturday)")
    mc = sub.add_parser("meme-check", help="check the day's written meme (memes_written.py) and draw it")
    mc.add_argument("--data", required=True, metavar="FILE", help="the site's data.json (or data.json.gz)")
    mc.add_argument("--day", help="YYYY-MM-DD (default today, UTC)")
    mc.add_argument("--out", metavar="FILE", help="write the finished picture to FILE (a .jpg, never in the repo)")
    gn = sub.add_parser("glossary-note", help="email the project inbox the words a glossary/ branch adds, to approve")
    gn.add_argument("--base", required=True, metavar="FILE", help="main's aipulse/glossary.py, to compare with")
    gn.add_argument("--branch", required=True, help="the branch the words are on (glossary/<day>)")
    gn.add_argument("--dry-run", metavar="FILE", help="write the email's HTML to FILE instead of sending it")
    pr = sub.add_parser("promises", help="promises the matcher finds that aren't checked yet, and launches it finds for "
                        "checked ones (to check by hand and add to promises.CHECKED)")
    pr.add_argument("--data", metavar="FILE", help="add the stories in the site's data.json (or data.json.gz) the "
                    "database doesn't have (the daily job's seed database ends where the data file's 3 months begin)")
    jb = sub.add_parser("jobs", help="job-cut stories not checked yet for Jobs blamed on AI (to check by hand and add to "
                        "jobs.CHECKED or jobs.LEFT_OUT)")
    jb.add_argument("--days", type=int, default=30, help="stories from the last DAYS days (default 30; 0 for all since 2023)")
    jb.add_argument("--data", metavar="FILE", help="read the stories from the site's data.json (or data.json.gz) instead "
                    "of the database")
    ct = sub.add_parser("court", help="lawsuit stories not checked yet for AI in court (to check by hand and add to "
                        "court.CASES as a case or a step, or to court.LEFT_OUT)")
    tp = sub.add_parser("topics", help="stories carrying a topic's tags that its words miss (to check by hand and add to "
                        "topics.ADDED or topics.LEFT_OUT)")
    tp.add_argument("--unfollowed", action="store_true", help="instead, the stories no topic follows, most-carried "
                    "first (to spot new storylines for topics.NEW_STORYLINES)")
    tp.add_argument("--storylines", action="store_true", help="instead, groups of more than 5 unfollowed stories that "
                    "read alike (the local story model): new storylines for topics.NEW_STORYLINES")
    pp = sub.add_parser("press", help="stories that may report on a paper, not checked yet for Papers that made the "
                        "news (to check by hand and add to press.CHECKED or press.LEFT_OUT)")
    sh = sub.add_parser("safety", help="stories that may be a new safety document, not checked yet for the AI safety "
                        "hub (to check by hand and add to safety.DOCS or safety.LEFT_OUT)")
    iw = sub.add_parser("infra", help="Infra stories not checked yet for its features (to check by hand and add to "
                        "infra_watch.BUILDS, POWER or DECISIONS, or to infra_watch.LEFT_OUT)")
    ow = sub.add_parser("owners", help="stories not checked yet for AI money: stakes in AI labs (owners.DEALS or LEFT_OUT) and "
                        "$1B+ rounds and compute deals (ai_money.ROUNDS, COMPUTE or SKIPPED)")
    da = sub.add_parser("dates", help="stories not checked yet for Dates ahead, and on Mondays its key dates to read "
                        "again (to check by hand and update dates_ahead.KEY_DATES or dates_ahead.LEFT_OUT)")
    cs = sub.add_parser("consultations", help="stories and official list entries not checked yet for AI consultations "
                        "(to check by hand and add to consultations.ADDED or consultations.LEFT_OUT)")
    rc = sub.add_parser("releases", help="release stories not checked yet for Release cards (to check by hand and add "
                        "to release_cards.RELEASES or release_cards.LEFT_OUT)")
    lt = sub.add_parser("timelines", help="stories of price changes and new places not checked yet for Lab timelines (to "
                        "check by hand and add to lab_timelines.PRICES, PLACES or LEFT_OUT)")
    me = sub.add_parser("economy", help="Release cards models with a launch price not checked yet for The model economy "
                        "(to find the model before it in the same line and add to model_economy.BEFORE or LEFT_OUT)")
    pa = sub.add_parser("pacts", help="stories of a government acting on or with an AI company, or of pledge news, not "
                        "checked yet for AI pacts and orders (to check by hand and add to pacts.DEALS, BANS, ORDERS or "
                        "LEFT_OUT)")
    fb = sub.add_parser("fines", help="stories of a regulator fining, banning or settling with a company over AI, not "
                        "checked yet for AI fines and bans (to check by hand and add to fines.BANS, FINES or LEFT_OUT)")
    cr = sub.add_parser("chips", help="stories of a government setting, easing or pausing an export rule on AI chips, "
                        "chipmaking tools or the metals chips need, not checked yet for Chip export rules (to check by "
                        "hand and add to chip_rules.TOOLS, BUYERS, CHINA or LEFT_OUT)")
    bo = sub.add_parser("buyouts", help="stories of a company being bought, merged or hired away whole, not checked "
                        "yet for AI buyouts (to check by hand and add to buyouts.DEALS or buyouts.LEFT_OUT)")
    co = sub.add_parser("companies", help="startup stories not checked yet for Company of the day (to write up by hand "
                        "in companies.PROFILES, or add to companies.LEFT_OUT)")
    co.add_argument("--social", metavar="FILE", help="the site's social.json, for AI launches on Hacker News")
    us = sub.add_parser("uses", help="finance stories naming AI, not checked yet for AI in finance (to check by hand "
                        "and add to finance_uses.USES or finance_uses.LEFT_OUT)")
    rd = sub.add_parser("ready-check", help="read every Ready-made tools page once and print what moved since the last "
                        "reading (nothing is edited: the ready routine drafts any change for approval)")
    rd.add_argument("--seen", required=True, help="the last reading, kept outside the repo")
    rd.add_argument("--accept", action="store_true", help="the changes are handled: keep the new reading")
    rd.add_argument("--page", help="print the text of one page instead")
    mk = sub.add_parser("mistakes", help="stories of AI going wrong at a firm, not checked yet for Pulse Compass's "
                        "Mistakes to avoid (to check by hand and add to mistakes.MISTAKES or mistakes.LEFT_OUT)")
    gv = sub.add_parser("govai", help="stories of a government publishing a list of the AI it uses, not checked yet "
                        "for What governments use AI for, and the hand-kept lists read again (to check by hand and "
                        "update gov_ai.OTHERS, RECHECK or LEFT_OUT)")
    nt = sub.add_parser("tests", help="Research papers naming a benchmark, not checked yet for New tests for AI (to "
                        "check by hand and add to new_tests.TESTS or new_tests.LEFT_OUT)")
    tb = sub.add_parser("tests-beaten", help="later arXiv papers naming a test on New tests for AI, to check by hand "
                        "for a better result on the same measure (and add to new_tests.BEATEN)")
    tb.add_argument("--since", default="", help="announced after this day (default: new_tests.BEATS_CHECKED_TO)")
    bl = sub.add_parser("backlog", help="a feature's stories not checked yet between two days, from every headline: the "
                        "database joined with the data file (for filling a feature back, a batch at a time)")
    bl.add_argument("feature", choices=["court", "jobs", "press", "safety", "owners", "consultations", "releases",
                                        "timelines", "pacts", "tests", "fines", "chips", "buyouts"])
    bl.add_argument("--from", dest="start", required=True, metavar="DAY", help="the first day (YYYY-MM-DD)")
    bl.add_argument("--to", dest="end", required=True, metavar="DAY", help="the day after the last (YYYY-MM-DD)")
    bl.add_argument("--data", metavar="FILE", help="add the stories in the site's data.json (or data.json.gz) the "
                    "database doesn't have")
    bl.add_argument("--two-outlets", action="store_true", help="only stories another outlet also reported")
    for q in (ct, tp, pp, sh, iw, ow, cs, da, rc, lt, me, pa, nt, fb, cr, bo, gv, us, mk, co):
        q.add_argument("--days", type=int, default=0, help="stories from the last DAYS days only (default 0: all)")
        q.add_argument("--data", metavar="FILE", help="read the stories from the site's data.json (or data.json.gz) "
                       "instead of the database")
    for name, module in (("court", "court"), ("press", "press"), ("safety", "safety"), ("infra", "infra_watch"),
                         ("owners", "owners"), ("consultations", "consultations"), ("releases", "release_cards"),
                         ("timelines", "lab_timelines"), ("pacts", "pacts"), ("tests", "new_tests"), ("fines", "fines"),
                         ("chips", "chip_rules"), ("promises", "promises"), ("buyouts", "buyouts"), ("govai", "gov_ai"),
                         ("prices", "planner"), ("uses", "finance_uses"), ("mistakes", "mistakes"), ("topics", "topics"),
                         ("companies", "companies"), ("memes", "memes_written"), ("dates", "dates_ahead")):
        q = sub.add_parser(f"{name}-note", help=f"email the project inbox what a {name}/ branch adds, to approve")
        q.add_argument("--base", required=True, metavar="FILE", help=f"main's aipulse/{module}.py, to compare with")
        q.add_argument("--branch", required=True, help=f"the branch the drafts are on ({name}/<day>)")
        q.add_argument("--dry-run", metavar="FILE", help="write the email's HTML to FILE instead of sending it")
        if name == "owners":
            q.add_argument("--base-money", metavar="FILE", help="main's aipulse/ai_money.py (AI money's $1B+ deals)")
    jn = sub.add_parser("jobs-note", help="email the project inbox the cuts a jobs/ branch adds, to approve")
    jn.add_argument("--base", required=True, metavar="FILE", help="main's aipulse/jobs.py, to compare with")
    jn.add_argument("--branch", required=True, help="the branch the cuts are on (jobs/<day>)")
    jn.add_argument("--dry-run", metavar="FILE", help="write the email's HTML to FILE instead of sending it")
    sub.add_parser("board", help="keep today's leaderboard ranks (the start of the day's and each story's best)")
    sub.add_parser("week-word", help="keep the word of the last finished week, which the next weeks' words skip")
    sub.add_parser("memes", help="ask Gemini (GEMINI_API_KEY, free tier) for last week's meme once and keep it")
    em = sub.add_parser("embed", help="story vectors for the weekly dossier's search (offline model; new or changed stories)")
    em.add_argument("--limit", type=int, help="at most this many stories this run (the first run has them all to do)")
    ds = sub.add_parser("dossiers", help="the week's dossier for every reader's question, kept for the site and the "
                                         "Sunday email (offline model; reads the questions with DIGEST_LIST_KEY)")
    ds.add_argument("--interest", action="append", help="these instead of the readers' (testing)")
    li = sub.add_parser("listen", help="the day's two-minute clips, each reader setup's (offline voice; reads the readers' "
                                       "settings with DIGEST_LIST_KEY, never who they are)")
    li.add_argument("--dir", default="site/listen", help="the site's listen folder, kept between runs")
    li.add_argument("--day", help="YYYY-MM-DD (default: yesterday)")
    tv = sub.add_parser("topic-voice", help="Follow the story's spoken beats into the built site (offline voice, as "
                                            "listen); clips kept in --cache are copied, new ones spoken once")
    tv.add_argument("--site", default="site", help="the built site")
    tv.add_argument("--cache", default="topic-clips", help="spoken clips kept between runs")
    mo = sub.add_parser("monthly", help="the monthly issues' summaries still due (offline open-source model)")
    mo.add_argument("--due", action="store_true", help="only say whether one is due: exit 0 if so, 1 if not")
    mo.add_argument("--limit", type=int, default=4, help="at most this many months this run (newest first)")
    mo.add_argument("--month", help="write this month's (YYYY-MM) again")
    sub.add_parser("audit", help="check every source's robots.txt and terms again (on a PC, monthly; see aipulse/terms.py)")
    pr = sub.add_parser("prune", help="delete stories older than N days")
    pr.add_argument("--keep-days", type=int, default=365)

    a = p.parse_args()
    if a.log:
        sys.stdout = sys.stderr = open(a.log, "a", encoding="utf-8", buffering=1)
    # warnings and progress from inside the modules (logging.getLogger(__name__)); the commands' own results stay print()
    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.INFO, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")

    if a.cmd == "collect":
        print(f"[{datetime.now():%Y-%m-%d %H:%M}] Collecting")
        conn = store.connect(a.db)
        from .sources import SOURCES
        sources = [x for x in SOURCES if x["category"] == "tool"] if a.labs else SOURCES
        print(f"[{datetime.now():%Y-%m-%d %H:%M}] Added {collect(conn, sources, max_age_days=a.max_age_days)} new stories.")
        if not a.labs:  # the front page's "People are discussing" (Hacker News), once per full run
            from . import social
            try:
                print(f"Hacker News: {social.hacker_news(conn)} AI threads")
            except Exception as e:
                print(f"Hacker News: not read ({e})")
            from . import retired  # the labs' deprecation pages, for Models being retired
            print(f"Models being retired: {retired.refresh(conn)}")
            from . import consultations  # governments' official lists of consultations, for AI consultations
            try:
                print(f"AI consultations: {consultations.refresh(conn)}")
            except Exception as e:  # the page keeps the rows last read; the stories are already saved
                print(f"AI consultations: not read ({e})")
            from . import compute  # Epoch AI's dataset of notable models, for Compute behind notable models
            try:
                print(f"Compute behind notable models: {compute.refresh(conn)}")
            except Exception as e:
                print(f"Compute behind notable models: not read ({e})")
            from . import code_links, new_tests, press  # the papers' own code and demo links, for those two pages
            try:
                papers = [*new_tests.TESTS, *(r["link"] for r in press.CHECKED.values())]
                print(f"Code and demo links: {code_links.refresh(conn, papers)}")
            except Exception as e:
                print(f"Code and demo links: not read ({e})")
            from . import gov_ai  # three governments' registers of the AI they use, once a day
            try:
                print(f"What governments use AI for: {gov_ai.refresh(conn)}")
            except Exception as e:
                print(f"What governments use AI for: not read ({e})")
    elif a.cmd == "serve":
        store.connect(a.db).close()
        serve(a.db, a.host, a.port)
    elif a.cmd == "run":
        def loop():
            while True:
                try:
                    conn = store.connect(a.db)
                    try:
                        print(f"[{datetime.now():%Y-%m-%d %H:%M}] Collected {collect(conn)} new stories.")
                    finally:
                        conn.close()
                except Exception:  # keep the timer alive; the next cycle retries
                    print(f"[{datetime.now():%Y-%m-%d %H:%M}] Collection failed:")
                    traceback.print_exc()
                time.sleep(a.every_hours * 3600)
        threading.Thread(target=loop, daemon=True).start()
        serve(a.db, a.host, a.port)
    elif a.cmd == "reclassify":
        conn = store.connect(a.db)
        print(f"Re-sorted {reclassify(conn)} stories; re-tagged {retag(conn)}; "
              f"regrouped {cluster.assign(conn, days=None)}.")
    elif a.cmd == "resummarize":
        conn = store.connect(a.db)
        print(f"Updated {resummarize(conn)} stories; regrouped {cluster.assign(conn, days=None)}.")
    elif a.cmd == "regroup":
        print(f"{cluster.assign(store.connect(a.db), days=None)} stories moved to a different card.")
    elif a.cmd == "evaluate":
        from .evaluate import evaluate, print_report
        print_report(evaluate())
    elif a.cmd == "audit":
        from .audit import run as audit
        return 1 if audit() else 0
    elif a.cmd == "sources":
        from .sources import SOURCES
        rows = store.source_health(store.connect(a.db), [s["url"] for s in SOURCES])
        tracked = {r["url"] for r in rows}
        failing = [r for r in rows if r["failing"]]
        print(f"{len(rows)} sources checked, {len(failing)} failing ({store.FAILING_AFTER}+ runs in a row)")
        for r in rows:
            state = "FAILING" if r["failing"] else f"{r['failures']} fail" if r["failures"] else "ok"
            last_ok = r["last_success"][:16].replace("T", " ") or "never"
            print(f"  {state:8} {r['name'][:48]:48} last ok (UTC) {last_ok:16} {r['last_error'][:60]}")
        never = [s for s in SOURCES if s["url"] not in tracked]
        if never:
            print(f"  {len(never)} sources not fetched yet")
    elif a.cmd == "bills":
        from . import bills
        conn = store.connect(a.db)
        since = datetime.now(timezone.utc) - timedelta(days=a.us_days) if a.us_days else None
        years = list(range(a.eu_since, date.today().year + 1)) if a.eu_since else None
        results = {}
        sync_fns = {"uk": bills.sync_uk, "br": bills.sync_brazil, "au": bills.sync_australia,
                    "cn": bills.sync_china, "in": bills.sync_india, "jp": bills.sync_japan, "vn": bills.sync_vietnam,
                    "ch": bills.sync_switzerland, "my": bills.sync_malaysia, "tw": bills.sync_taiwan,
                    "kr": bills.sync_korea, "ie": bills.sync_ireland, "no": bills.sync_norway,
                    "oecd": bills._oecd_sync,
                    "std": bills._standards_sync, "aiid": bills._incidents_sync}
        runs = {"us": lambda: bills.sync_congress(conn, since=since, max_pages=a.max_pages),
                "eu": lambda: bills.sync_europarl(conn, years=years)}
        for name, label in BILL_SOURCES:
            run = runs.get(name) or (lambda fn=sync_fns[name]: fn(conn))
            if a.only and a.only != name:
                continue
            try:  # one source failing (e.g. congress.gov's rate limit) doesn't stop the others
                results[name] = run()
            except Exception as exc:
                results[name] = f"failed ({exc})"
        cluster.assign(conn, days=None)
        tracked = conn.execute("SELECT jurisdiction, stage, COUNT(*) FROM bills GROUP BY 1, 2 ORDER BY 1, 2").fetchall()
        print("Bills changed stage: " + "; ".join(f"{label}: {results.get(k, 'skipped')}" for k, label in BILL_SOURCES) + ". Tracking: " + ", ".join(f"{j} {s} {n}" for j, s, n in tracked))
    elif a.cmd == "board":
        from . import today
        conn = store.connect(a.db)
        cards, _ = store.cards(conn, days=today.BUZZ_DAYS + 1, limit=10**6)
        day = today.record(conn, cards)
        print(f"Today's board: {len(day['start'])} starting ranks, {len(day['peak'])} stories in the top {today.TOP}")
    elif a.cmd == "week-word":
        from . import digest
        conn = store.connect(a.db)
        cards, _ = store.cards(conn, days=(date.today() - digest.yesterday()).days + 9, limit=10**6)
        day, word = digest.record_week_word(conn, cards, date.today())
        print(f"Word of the week ending {day}: {word}")
    elif a.cmd == "memes":
        from . import memegen
        conn = store.connect(a.db)
        cards, _ = store.cards(conn, days=16, limit=10**6)
        memegen.prepare(conn, cards, make=True)
        from . import memes
        print("Meme of the week:", "by Gemini" if ("week", memes.last_week(date.today())) in memes.GENERATED else "rule-based")
    elif a.cmd == "build":
        from .static import build
        print(f"Wrote {build(store.connect(a.db), a.out, a.compass_open)} cards to {a.out}/")
    elif a.cmd == "compass-user":
        from . import access
        access.manage(a.action, a.name)
    elif a.cmd == "status":
        from .collect import status_report
        print(status_report(store.connect(a.db)))
    elif a.cmd == "maintain":
        try:
            r = store.maintain(store.connect(a.db))
        except ValueError as e:
            print(f"::error::{e}")
            raise SystemExit(1) from None
        print(f"SQLite check: {r['check']}; {r['empty']} of {r['pages']} pages empty" + ("; vacuumed" if r["vacuumed"] else ""))
    elif a.cmd == "db-alert":
        # 21 Nov 2026 (backend plan, fix 1): the seed used though a backup exists, or a run that lost many stories
        from html import escape
        from . import digest
        if not config.digest_email():
            raise SystemExit("DIGEST_EMAIL isn't set, so nothing was sent")
        text = (f"{a.why}\n\nThe site was still built. To bring a backup back by hand: Actions > a recent full run > "
                "Artifacts > database, or the database-backups release (weekly copies, kept 8 weeks).")
        para = '<p style="font-family:Arial,sans-serif;font-size:15px">'
        digest.send(digest.sender(), "Pulse Central: the database was not saved", text,
                    para + escape(text).replace("\n\n", "</p>" + para) + "</p>")
        print("Sent to the project inbox.")
    elif a.cmd == "source-alert":
        # Sources failing store.FAILING_AFTER runs in a row, told once each (it resets when one works again)
        from . import digest
        from .collect import source_alert
        from .consultations import LISTS
        from .sources import SOURCES
        conn = store.connect(a.db)
        # the news sources, the official lists AI consultations reads (consultations.refresh logs them) and Epoch AI's
        # dataset (compute.refresh logs it)
        # and the lists What governments use AI for reads (gov_ai.refresh logs them)
        from .compute import CSV
        from .gov_ai import PLACES
        rows = store.newly_failing(conn, [s["url"] for s in SOURCES] + [url for url, _ in LISTS.values()] + [CSV]
                                   + [p[3] for p in PLACES.values()])
        if not rows:
            print("No source has newly stopped working.")
        elif a.dry_run:
            open(a.dry_run, "w", encoding="utf-8").write(source_alert(rows)[2])
            print(f"{len(rows)} newly failing -> wrote {a.dry_run}")
        elif not config.digest_email():
            print(f"{len(rows)} newly failing; DIGEST_EMAIL isn't set, so nothing was sent")
        else:
            note = source_alert(rows)
            digest.send(digest.sender(), *note)
            store.mark_alerted(conn, [r["url"] for r in rows])
            print(f"Sent to the project inbox: {note[0]}")
    elif a.cmd == "backfill":
        from datetime import date as _date
        from .backfill import run as backfill
        conn = store.connect(a.db)
        print(f"Added {backfill(conn, _date.fromisoformat(a.since), a.only)} stories.")
    elif a.cmd == "history":
        from .backfill import stream_history
        print(f"Added {stream_history(store.connect(a.db), a.stream, a.minutes)} stories.")
    elif a.cmd == "digest":
        from . import digest
        streams = [x.strip() for x in a.streams.split(",") if x.strip()]
        if not streams or any(x not in rss.FEEDS for x in streams):
            sys.exit(f"streams must be among: {', '.join(rss.FEEDS)}")
        from . import quality
        if a.subscribers:
            streams = list(rss.FEEDS)  # the check covers every stream, whoever chose what
        day = date.fromisoformat(a.day) if a.day else digest.yesterday()
        conn = store.connect(a.db)
        digest.load_week_words(conn)  # the words of the week shown so far, which Sunday's skips
        from . import shown
        shown.load(conn)  # every word and meme of the day shown so far, which the email never shows again
        # The day, and the four weeks before it (what a usual day looks like; Sunday's word of the week, never
        # the week before's, is worked out from 3 weeks back)
        cards, _ = store.cards(conn, days=(date.today() - day).days + max(quality.HISTORY_DAYS, 28) + 2, limit=10**6)
        from . import memegen
        # the day's meme by Gemini, if GEMINI_API_KEY is set; Sunday's email has the week's instead
        memegen.prepare(conn, cards, day=day, make=True)
        # Late arrivals: stories dated before the day that came in after the last email was built, so they go in
        # this one (only with --since, the last email's --seen; an old marker without a time adds none)
        since = a.since if "T" in a.since else None
        first = dict(conn.execute("SELECT cluster, MIN(added_at) FROM items GROUP BY cluster"))
        for c in cards:  # each story's first arrival among its outlets (digest.late)
            c["first_added"] = first.get(c["id"]) or c.get("added_at")
        if a.seen:
            open(a.seen, "w", encoding="utf-8").write(conn.execute("SELECT MAX(added_at) FROM items").fetchone()[0] or "")
        # The quality check looks at the day's own stories, as before
        by_stream = digest.by_streams(cards, streams, day)
        counts = {x: len(v) for x, v in by_stream.items()}
        arrived = {x: len(v) - counts[x] for x, v in digest.by_streams(cards, streams, day, since).items()}
        if any(arrived.values()):
            print(f"Late arrivals (dated before {day}, came in after the last email): {arrived}")
        for c in digest.left_out(cards, streams, day, since):
            print(f"Left out (doesn't name AI): {c['title']!r} ({c['source']})")
        found = quality.problems(by_stream, cards, day)
        if found:
            # Held for everyone: nothing is sent to readers; the project inbox gets what's wrong (a dry run
            # only writes it). The run fails with HELD, so GitHub shows it red and the day counts as handled
            # (digest.yml doesn't retry a held day, so the alert comes once).
            note = quality.alert(day, found, streams)
            print(f"HELD: {len(found)} problem(s) in the {day} digest {counts}:", *(f"  - {p}" for p in found), sep="\n")
            if a.dry_run:
                open(a.dry_run, "w", encoding="utf-8").write(note[2])
                print(f"alert -> wrote {a.dry_run}")
            else:
                digest.send(digest.sender(), *note)
                print(f"Alert sent to the project inbox: {note[0]}")
            sys.exit(HELD)
        # A story whose link is dead is left out of every email (logged by headline)
        dead = quality.dead_links(digest.by_streams(cards, streams, day, since))
        for c in dead:
            print(f"Left out (dead link): {c['title']!r} ({c['source']})")
        if dead:
            gone = {c["url"] for c in dead}
            cards = [c for c in cards if c.get("url") not in gone]
            counts = {x: len(v) for x, v in digest.by_streams(cards, streams, day).items()}
        if a.subscribers:
            from . import subscribers
            # Each confirmed reader gets their own streams and choices; nothing on a day their streams were empty.
            # Only counts are printed: addresses never appear in the (public) logs.
            key = config.digest_list_key()
            try:
                readers = subscribers.current(key, config.digest_signup_url())
            except (OSError, ValueError) as e:  # urllib errors are OSErrors; a page that isn't JSON is a ValueError
                print(f"Reader list unreachable: {e}")
                if not (a.dry_run or a.no_list_alert):
                    digest.send(digest.sender(), *quality.list_alert(day, str(e)))
                    print("Alert sent to the project inbox")
                sys.exit(NO_LIST)
            from . import weekly
            # Sunday's email (the day is a Saturday): a reader with questions gets the note of their weekly dossier
            dossier = (lambda prefs: weekly.note(conn, key, prefs.get("interests") or [], day)) if digest.weekly(day) else (lambda prefs: None)
            # a weekly reader gets Sunday's email only (the day is a Saturday); daily readers get every one
            weekly_only = sum(1 for r in readers.values() if r[3].get("often") == "weekly")
            readers = digest.due(readers, day)
            emails = [(to, *built, one_click) for to, (chosen, one_click, link, prefs) in readers.items()
                      if (built := digest.build(cards, chosen, day, link, a.layout, prefs=prefs, dossier=dossier(prefs), since=since,
                                               listen=True))]
            if a.dry_run:
                tuned = sum(1 for r in readers.values() if any(v for k, v in r[3].items() if k != "often"))
                print(f"Checked, no problems: {len(emails)} of {len(readers)} subscribers would get the {day} digest "
                      f"({tuned} with their own choices; {weekly_only} weekly only) {counts}")
            else:
                print(f"Checked, no problems. Sent the {day} digest to {digest.send_all(emails)} of {len(readers)} subscribers "
                      f"({weekly_only} weekly only{'' if digest.weekly(day) else ', not today'}) {counts}")
            return
        link, prefs, note = "", None, None
        if config.digest_list_key() and a.to:
            # a sample to a subscriber's own address (the project inbox): their own email, with their link, choices
            # and dossier, as they'd get it; the address itself never appears in the log
            from . import subscribers as sb, weekly as wk
            key = config.digest_list_key()
            mine = sb.current(key, config.digest_signup_url()).get(a.to.lower())
            if mine:
                streams, _, link, prefs = mine
                note = wk.note(conn, key, prefs.get("interests") or [], day) if digest.weekly(day) else None
            print(f"Sample as the subscriber's own email: {'yes' if mine else 'no, not subscribed'}")
        email = digest.build(cards, streams, day, link, a.layout, prefs=prefs, dossier=note, since=since, listen=True)
        if a.dry_run:
            open(a.dry_run, "w", encoding="utf-8").write(digest.preview(email[2]))
            print(f"Checked, no problems: {email[0]} {counts} -> wrote {a.dry_run}")
        else:
            digest.send(a.to, *email)
            print(f"Checked, no problems. Sent: {email[0]} {counts}")
    elif a.cmd in ("meme-stories", "meme-check"):
        # The evening memes job: what it may joke about, then a check of what it wrote (memes_written.py)
        from . import memes, memes_written
        day = date.fromisoformat(a.day) if a.day else datetime.now(timezone.utc).date()
        kind, when = ("week", day - timedelta(days=5)) if day.weekday() == 5 else ("day", day)
        cards = site_data(a.data)
        if a.cmd == "meme-stories":
            print(f"Write the meme under the key \"{kind}:{when.isoformat()}\" in WRITTEN.\n")
            print(memes_written.brief(cards, kind, when, memes_written.recent_templates(day)))
        else:
            meme = memes_written.WRITTEN.get(f"{kind}:{when.isoformat()}")
            ok = meme and memes_written.checked(meme, cards, kind, when)
            if not ok:
                sys.exit(f"{kind}:{when.isoformat()}: " + ("no meme written" if not meme else
                         "fails a check (a template's fields, a caption over 72 characters, a headline not "
                         "copied exactly from meme-stories, a number not in a headline, or a banned word)"))
            picture = memes.render(ok)
            if a.out and picture:
                open(a.out, "wb").write(picture)
            print(f"{kind}:{when.isoformat()} passes: {ok['format']} | " + " | ".join(memes.captions(ok))
                  + (f"\nPicture: {a.out}" if a.out and picture else ""))
    elif a.cmd == "glossary":
        from . import glossary
        if a.data:  # the site's own data.json (the daily glossary job has no database)
            recent = site_data(a.data)
        else:
            recent, _ = store.cards(store.connect(a.db), days=glossary.CANDIDATE_DAYS, limit=10**6)
        print(f"{len(glossary.ENTRIES)} entries. Not explained yet, used in the last {glossary.CANDIDATE_DAYS} days "
              f"by {glossary.CANDIDATE_OUTLETS}+ outlets (outlets, stories, a headline):")
        for w in glossary.candidates(recent):
            print(f"  {w['word']} ({w['outlets']}, {w['stories']}): {w['examples'][0]}")
    elif a.cmd == "promises":
        from . import promises
        found, _ = store.cards(store.connect(a.db), limit=10**9)
        if a.data:
            have = {c["url"] for c in found}
            found += [c for c in site_data(a.data) if c["url"] not in have]
        todo = promises.candidates(found, date.today())
        print(f"{len(promises.CHECKED)} checked. To check ({len(todo)}): the promise, then the launch the matcher suggests")
        for p in todo:
            print(f"  {p['date']} {p['company']}: {p['title']}\n    {p['url']}")
            if p.get("launch"):
                print(f"    -> {p['launch']['date']} {p['launch']['title']}\n       {p['launch']['url']}")
    elif a.cmd == "backlog":
        import importlib
        m = importlib.import_module("aipulse." + {"releases": "release_cards", "timelines": "lab_timelines",
                                                  "tests": "new_tests", "chips": "chip_rules"}.get(a.feature, a.feature))
        found, _ = store.cards(store.connect(a.db), limit=10**9)
        if a.data:
            have = {c["url"] for c in found}
            found += [c for c in site_data(a.data) if c["url"] not in have]
        found = [c for c in found if a.start <= c["date"][:10] < a.end]
        if a.two_outlets:
            found = [c for c in found if any(s["source"] != c["source"] for s in c.get("also") or [])]
        m.CHECKED_TO = "0"  # the window decides, not the day the daily job has checked up to
        todo = m.candidates(found, a.start)
        print(f"{a.feature}: {len(m.LEFT_OUT)} left out. To check from {a.start} to before {a.end} ({len(todo)}):")
        for c in todo:
            print(f"  {c['date']} {c['source']}: {c['title']}\n    {c['url']}")
    elif a.cmd == "jobs":
        from . import jobs
        # the site's own data.json for the daily job, which has no database (its last 3 months)
        found = site_data(a.data) if a.data else store.cards(store.connect(a.db), limit=10**9)[0]
        since = (date.today() - timedelta(days=a.days)).isoformat() if a.days else jobs.SINCE
        todo = jobs.candidates(found, since)
        print(f"{len(jobs.CHECKED)} checked, {len(jobs.LEFT_OUT)} left out. To check from {since} ({len(todo)}):")
        for c in todo:
            print(f"  {c['date']} {c['source']}: {c['title']}\n    {c['url']}")
    elif a.cmd == "consultations":
        # the daily job's to-check list: our stories of governments asking the public about AI, and the official lists'
        # consultations that name AI only in their summary (read live)
        from . import consultations as cs
        found = site_data(a.data) if a.data else store.cards(store.connect(a.db), limit=10**9)[0]
        since = (date.today() - timedelta(days=a.days)).isoformat() if a.days else ""
        todo = cs.candidates(found, since)
        print(f"{len(cs.ADDED)} added by hand, {len(cs.LEFT_OUT)} left out. Stories to check after "
              f"{max(since, cs.CHECKED_TO)} ({len(todo)}):")
        for c in todo:
            print(f"  {c['date']} {c['source']}: {c['title']}\n    {c['url']}")
        try:
            more = cs.summary_only()
            print(f"Official list entries naming AI only in their summary ({len(more)}):")
            for r in more:
                print(f"  {r['place']}, closes {r['closes']}, {r['who']}: {r['title']}\n    {r['url']}\n    "
                      f"Summary: {r['summary'][:600]}")
        except Exception as e:
            print(f"Official lists not read ({e})")
    elif a.cmd == "dates":
        # the daily job's to-check list for Dates ahead: stories that may report a rule's date, and the key dates to read
        # again on their official pages when a recheck is due
        from . import dates_ahead as da
        found = site_data(a.data) if a.data else store.cards(store.connect(a.db), limit=10**9)[0]
        since = (date.today() - timedelta(days=a.days)).isoformat() if a.days else ""
        todo = da.candidates(found, since)
        print(f"{len(da.KEY_DATES)} key dates, {len(da.LEFT_OUT)} left out. Stories to check after "
              f"{max(since, da.CHECKED_TO)} ({len(todo)}):")
        for c in todo:
            print(f"  {c['date']} {c['source']}: {c['title']}\n    {c['url']}")
        if da.recheck_due(date.today()):
            ahead = [r for r in da.KEY_DATES if r[0] >= date.today().isoformat()]
            print(f"Recheck due (last {da.RECHECKED}): read each again on its official page ({len(ahead)}):")
            for r in ahead:
                print(f"  {r[0]} {r[1]}: {r[2]} ({r[3]}){' [' + r[5] + ']' if r[5] else ''}\n    {r[4]}")
        else:
            print(f"No recheck due (last {da.RECHECKED}).")
    elif a.cmd == "govai":
        # the daily job's to-check list for What governments use AI for: stories of a government's list of its own AI,
        # and each hand-kept list's page read again (live)
        from . import gov_ai
        found = site_data(a.data) if a.data else store.cards(store.connect(a.db), limit=10**9)[0]
        since = (date.today() - timedelta(days=a.days)).isoformat() if a.days else ""
        todo = gov_ai.candidates(found, since)
        print(f"{len(gov_ai.OTHERS)} lists kept by hand, {len(gov_ai.RECHECK)} to recheck, {len(gov_ai.LEFT_OUT)} left "
              f"out. Stories to check after {max(since, gov_ai.CHECKED_TO)} ({len(todo)}):")
        for c in todo:
            print(f"  {c['date']} {c['source']}: {c['title']}\n    {c['url']}")
        print("Hand-kept lists read again:")
        for place, shown, now in gov_ai.recheck():
            print(f"  {place}: shown '{shown}'; {now}")
    elif a.cmd == "tests-beaten":
        from . import new_tests
        found = new_tests.beat_candidates(a.since or new_tests.BEATS_CHECKED_TO)
        print(f"{len(new_tests.BEATEN)} beaten. Later papers naming a test, after "
              f"{a.since or new_tests.BEATS_CHECKED_TO} ({len(found)}):")
        for c in found:
            print(f"  {c['test']}: {c['date']} {c['title']}\n    {c['url']}")
            for x in c["said"]:
                print(f"      > {x}")
    elif a.cmd == "topics":
        from . import topics
        found = site_data(a.data) if a.data else store.cards(store.connect(a.db), limit=10**9)[0]
        since = (date.today() - timedelta(days=a.days)).isoformat() if a.days else ""
        if a.storylines:
            groups = topics.storylines(found, since)
            print(f"Possible new storylines from {since or 'the start'} ({len(groups)}), most recently active first:")
            for g in groups:
                print(f"\n  {len(g)} stories, {g[0]['date']} to {g[-1]['date']}:")
                for c in g:
                    print(f"    {c['date']} {c['source']}: {c['title']}\n      {c['url']}\n      {c.get('summary') or ''}")
            return
        if a.unfollowed:
            rest = topics.unfollowed(found, since)
            print(f"In no topic from {since or 'the start'} ({len(rest)}), most-carried first:")
            for c in rest[:300]:
                print(f"  {c['date']} ({1 + len(c.get('also') or [])} outlets) {c['source']}: {c['title']}\n    {c['url']}\n"
                      f"    {c.get('summary') or c.get('s') or ''}")
            return
        alike = topics.near(found, since)  # the local story model's finds; {} without the model
        todo = topics.candidates(found, since, alike)
        print(f"{sum(map(len, topics.ADDED.values()))} added, {len(topics.LEFT_OUT)} left out. To check from {since or 'the start'} ({len(todo)}):")
        for c in todo:
            print(f"  {c['date']} {c['source']}: {c['title']}\n    {c['url']}\n    Topics: {', '.join(c['for'])}\n    {c.get('summary') or c.get('s') or ''}")
            for slug, title in c["like"].items():
                print(f"    Reads like {slug}'s: {title}")
    elif a.cmd == "ready-check":
        from . import ready_tools
        if a.page:
            print(ready_tools.read_page(a.page))
        elif a.accept:
            ready_tools.accept(a.seen)
        else:
            ready_tools.check(a.seen)
    elif a.cmd in ("court", "press", "safety", "infra", "owners", "releases", "timelines", "economy", "pacts", "tests",
                   "fines", "chips", "buyouts", "uses", "mistakes", "companies"):
        from . import (buyouts, companies, chip_rules, court, fines, infra_watch, lab_timelines, model_economy, new_tests, owners, pacts,
                       press, release_cards, safety)
        # Pulse Compass's lists: only in the private repo's checkout (aipulse/__init__.py)
        finance_uses = import_module(".finance_uses", __package__) if a.cmd == "uses" else None
        mistakes = import_module(".mistakes", __package__) if a.cmd == "mistakes" else None
        m = {"court": court, "press": press, "safety": safety, "infra": infra_watch, "owners": owners,
             "releases": release_cards, "timelines": lab_timelines, "economy": model_economy, "pacts": pacts,
             "tests": new_tests, "fines": fines, "chips": chip_rules, "buyouts": buyouts, "uses": finance_uses,
             "mistakes": mistakes, "companies": companies}[a.cmd]
        # the site's own data.json for the daily job, which has no database (its last 3 months)
        found = site_data(a.data) if a.data else store.cards(store.connect(a.db), limit=10**9)[0]
        start = getattr(m, "SINCE", "")
        since = max(start, (date.today() - timedelta(days=a.days)).isoformat()) if a.days else start
        todo = m.candidates(found, since)
        day = since  # the plain date: `since` becomes a label below
        since = since if m not in (infra_watch, owners, release_cards, lab_timelines, pacts, new_tests, fines, chip_rules, buyouts, finance_uses, mistakes, companies) else f"after {max(since, m.CHECKED_TO)}"
        done = (f"{len(court.CASES)} cases" if m is court else f"{len(press.CHECKED)} checked" if m is press
                else f"{len(safety.DOCS)} documents" if m is safety else f"{len(owners.DEALS)} deals" if m is owners
                else f"{len(release_cards.RELEASES)} releases" if m is release_cards
                else f"{len(lab_timelines.PRICES) + len(lab_timelines.PLACES)} changes" if m is lab_timelines
                else f"{len(model_economy.BEFORE)} pairs" if m is model_economy
                else f"{len(pacts.DEALS) + len(pacts.BANS) + len(pacts.ORDERS)} rows" if m is pacts
                else f"{len(new_tests.TESTS)} tests" if m is new_tests
                else f"{len(fines.BANS) + len(fines.FINES)} rows" if m is fines
                else f"{len(chip_rules.TOOLS) + len(chip_rules.BUYERS) + len(chip_rules.CHINA)} rows" if m is chip_rules
                else f"{len(buyouts.DEALS)} deals" if m is buyouts
                else f"{len(finance_uses.USES)} uses" if m is finance_uses
                else f"{len(mistakes.MISTAKES)} cases" if m is mistakes
                else f"{len(companies.PROFILES)} profiles" if m is companies
                else f"{len(infra_watch.BUILDS) + len(infra_watch.POWER) + len(infra_watch.DECISIONS)} rows")
        print(f"{done}, {len(m.LEFT_OUT)} left out. To check from {since} ({len(todo)}):")
        for c in todo:
            print(f"  {c['date']} {c['source']}: {c['title']}\n    {c['url']}")
        if m is companies and a.social:  # startups launching on Hacker News, the most points first
            more = companies.launches(json.load(open(a.social, encoding="utf-8")), since if a.days else "")
            print(f"Launches on Hacker News ({len(more)}):")
            for t in more:
                print(f"  {t['date']} {t['points']} points, {t['comments']} comments: {t['title']}\n    {t['url']}\n    {t['hn']}")
        if m is owners:  # AI money's $1B+ rounds and compute deals, on the same page
            from . import ai_money
            more = ai_money.candidates(found, day if a.days else "")
            print(f"AI money: {len(ai_money.ROUNDS)} rounds, {len(ai_money.COMPUTE)} compute deals, {len(ai_money.SKIPPED)} "
                  f"left out. To check after {ai_money.CHECKED_TO} ({len(more)}):")
            for c in more:
                print(f"  {c['date']} {c['source']}: {c['title']}\n    {c['url']}")
        if m is release_cards:
            due = release_cards.safety_due()
            print(f"Safety reports to look for again ({len(due)}): {', '.join(due) or 'none'}")
    elif a.cmd in ("court-note", "press-note", "safety-note", "infra-note", "owners-note", "consultations-note",
                   "releases-note", "timelines-note", "pacts-note", "tests-note", "promises-note", "fines-note",
                   "chips-note", "buyouts-note", "govai-note", "prices-note", "uses-note", "mistakes-note", "topics-note", "companies-note",
                   "memes-note", "dates-note"):
        # A court/, press/, safety/ or infra/<day> branch's drafts, to the project inbox for approval
        from . import (buyouts, chip_rules, companies, consultations, court, digest, fines, gov_ai, infra_watch, lab_timelines,
                       memes_written, new_tests, owners, pacts, press, promises, release_cards, safety, topics)
        from . import dates_ahead
        # Pulse Compass's lists: only in the private repo's checkout (aipulse/__init__.py)
        planner = import_module(".planner", __package__) if a.cmd == "prices-note" else None
        finance_uses = import_module(".finance_uses", __package__) if a.cmd == "uses-note" else None
        mistakes = import_module(".mistakes", __package__) if a.cmd == "mistakes-note" else None
        m = {"court-note": court, "press-note": press, "safety-note": safety, "infra-note": infra_watch,
             "owners-note": owners, "consultations-note": consultations, "releases-note": release_cards,
             "timelines-note": lab_timelines, "pacts-note": pacts, "tests-note": new_tests,
             "promises-note": promises, "fines-note": fines, "chips-note": chip_rules, "buyouts-note": buyouts,
             "govai-note": gov_ai, "prices-note": planner, "uses-note": finance_uses,
             "mistakes-note": mistakes, "topics-note": topics, "companies-note": companies,
             "memes-note": memes_written, "dates-note": dates_ahead}[a.cmd]
        extra = [open(a.base_money, encoding="utf-8").read()] if getattr(a, "base_money", None) else []
        note = m.note(open(a.base, encoding="utf-8").read(), a.branch, *extra)
        if not note:
            print("Nothing new on this branch.")
        elif a.dry_run:
            open(a.dry_run, "w", encoding="utf-8").write(note[2])
            print(f"{note[0]} -> wrote {a.dry_run}")
        elif not config.digest_email():
            print(f"{note[0]}; DIGEST_EMAIL isn't set, so nothing was sent")
        else:
            digest.send(digest.sender(), *note)
            print(f"Sent to the project inbox: {note[0]}")
    elif a.cmd == "jobs-note":
        # A jobs/<day> branch's new cuts, to the project inbox for approval (.github/workflows/jobs-note.yml)
        from . import digest, jobs
        had, had_out = jobs.lists_in(open(a.base, encoding="utf-8").read())
        new = {u: c for u, c in jobs.CHECKED.items() if u not in had}
        dropped = [u for u in jobs.LEFT_OUT if u not in had_out]
        if not new and not dropped:
            print("No new cuts on this branch.")
        elif a.dry_run:
            open(a.dry_run, "w", encoding="utf-8").write(jobs.note(new, dropped, a.branch)[2])
            print(f"{len(new)} new cuts -> wrote {a.dry_run}")
        elif not config.digest_email():
            print(f"{len(new)} new cuts; DIGEST_EMAIL isn't set, so nothing was sent")
        else:
            note = jobs.note(new, dropped, a.branch)
            digest.send(digest.sender(), *note)
            print(f"Sent to the project inbox: {note[0]}")
    elif a.cmd == "glossary-note":
        # A glossary/<day> branch's new words, to the project inbox for approval (.github/workflows/glossary-note.yml)
        import importlib.util
        from . import digest, glossary
        spec = importlib.util.spec_from_file_location("base_glossary", a.base)
        base = importlib.util.module_from_spec(spec); spec.loader.exec_module(base)
        had = {e["term"] for e in base.ENTRIES}
        new = [e for e in glossary.ENTRIES if e["term"] not in had]
        if not new:
            print("No new glossary words on this branch.")
        elif a.dry_run:
            open(a.dry_run, "w", encoding="utf-8").write(glossary.note(new, a.branch)[2])
            print(f"{len(new)} new words -> wrote {a.dry_run}")
        elif not config.digest_email():
            print(f"{len(new)} new words; DIGEST_EMAIL isn't set, so nothing was sent")
        else:
            note = glossary.note(new, a.branch)
            digest.send(digest.sender(), *note)
            print(f"Sent to the project inbox: {note[0]}")
    elif a.cmd == "embed":
        from . import embed
        embed.update(store.connect(a.db), limit=a.limit)
    elif a.cmd == "monthly":
        from . import monthly
        conn = store.connect(a.db)
        monthly.connect(conn)
        today = datetime.now(timezone.utc).date()
        if a.due:
            due = monthly.due(conn, today)
            print(f"monthly: {len(due)} summaries due" + (f", newest {due[0]}" if due else ""))
            sys.exit(0 if due else 1)
        if a.month:
            conn.execute("DELETE FROM monthly WHERE month = ?", (a.month,))
            conn.commit()
        monthly.summarise(conn, today, limit=a.limit, only=a.month)
    elif a.cmd == "dossiers":
        from . import embed, subscribers, weekly
        key = config.digest_list_key()
        if not key or not embed.available():
            print("dossiers: skipped (needs DIGEST_LIST_KEY and the embedding model)")
        else:
            try:
                wanted = a.interest or subscribers.interests(key)
            except Exception as e:  # e.g. the web app not yet updated to send them: last run's dossiers stay
                print(f"dossiers: skipped, the interests couldn't be read ({type(e).__name__})")
            else:
                weekly.prepare(store.connect(a.db), wanted, key, datetime.now(timezone.utc).date())
    elif a.cmd == "listen":
        from pathlib import Path
        from . import audio, digest, subscribers
        day = date.fromisoformat(a.day) if a.day else digest.yesterday()
        cards, _ = store.cards(store.connect(a.db), days=(date.today() - day).days + 8, limit=10**6)
        setups, key = {}, config.digest_list_key()
        try:  # each distinct setup once (readers who set the same share a clip)
            for streams, _, _, prefs in digest.due(subscribers.current(key), day).values() if key else ():
                setups.setdefault(audio.setup(streams, prefs), (streams, prefs))
        except Exception as e:  # the list unreachable: the everyone clip still goes
            print(f"listen: readers' settings couldn't be read ({type(e).__name__}); only the everyone clip")
        setups.pop("everyone", None)  # always made
        spoken = audio.make(cards, day, list(setups.values()), Path(a.dir))
        print(f"listen: {day}, everyone + {len(setups)} reader setups, {spoken} clip(s) spoken this run")
    elif a.cmd == "topic-voice":
        from pathlib import Path
        from . import topics
        print(f"topic-voice: {topics.speak(Path(a.site), Path(a.cache))} clip(s) spoken this run")
    elif a.cmd == "prune":
        print(f"Deleted {store.prune(store.connect(a.db), a.keep_days)} old stories.")


if __name__ == "__main__":
    main()
