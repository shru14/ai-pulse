"""Maps (maps/): each feature that records a country, drawn on a world map, one picture a feature. Readers pick a
feature on the page (grouped by section, in each section's colour) and see its map; each section's Features panel on
the front page has a Maps button that opens its maps.

The list of maps is MAPS below: add a map by adding its row and its function. Only features whose rows carry a place
are here (Industry's and Research's features name companies, not countries, so they have none yet).

The maps change once a week (owner, 18 Dec 2026): the first build of each ISO week works out every map's numbers
and keeps them in the database (meta "maps"); later builds that week draw from that copy, so a map shows the week's
Monday data. Drawn with pyplot (aipulse/mapdraw.py) from data we already hold: nothing is fetched.
"""
from __future__ import annotations

import collections
import json
from datetime import date, timedelta
from html import escape
from pathlib import Path

from . import mapdraw, pages, rss

PATH = "maps/"
KEY = "maps"  # meta: this week's numbers for every map

# section key (the stream), its name on the page, its band colour, the hash a front-page button opens
SECTIONS = {"reg": ("Regulation", "#F85C48", "regulation"), "tool": ("Releases", "#009E73", "releases"),
            "policy": ("Policy", "#E69F00", "policy"), "infra": ("Infrastructure", "#8BEC8B", "infrastructure")}

# --- colours: each map in its section's colour, see-through fills, the smallest step an outline only ----------------
RED = {"light": ("#C23A2B", "#F28C28"), "dark": ("#FF6A55", "#F28C28")}
TOOLS = {"light": "#009E73", "dark": "#2FC79A"}
INFRA = {"light": ("#487B48", "#8BEC8B"), "dark": ("#8BEC8B", "#487B48")}
AMBER = {"light": ("#916400", "#E69F00"), "dark": ("#E69F00", "#916400")}


def _rgba(hex_: str, a: float) -> tuple[float, float, float, float]:
    return (int(hex_[1:3], 16) / 255, int(hex_[3:5], 16) / 255, int(hex_[5:7], 16) / 255, a)


def palette(name: str, theme: str) -> dict[str, dict]:
    """A map's fills by class, for one theme. Each is a style for mapdraw: face, edge, lw, hatch."""
    mid: str | tuple
    if name == "rules":
        law, orange = RED[theme]
        return {"law": dict(face=_rgba(law, .9), edge=_rgba(law, .9), lw=.45),
                "proposal": dict(face=_rgba(orange, .6), edge=orange, lw=.45),
                "body": dict(face="none", edge=orange, lw=1.1),
                "eu": dict(face="none", edge=law, lw=.6, hatch="////")}
    if name == "red":
        law, orange = RED[theme]
        hi, mid, edge = _rgba(law, .9), _rgba(orange, .6), orange
    elif name == "tools":
        g = TOOLS[theme]
        hi, mid, edge = _rgba(g, .9), _rgba(g, .45), g
    elif name in ("infra", "permits"):
        dark, light = INFRA[theme]
        hi, mid, edge = _rgba(dark, .95), light, INFRA[theme][0]
    elif name == "amber":
        dark, light = AMBER[theme]
        hi, mid, edge = _rgba(dark, .9), _rgba(AMBER["light"][1], .5), AMBER["light"][1]
    else:
        raise KeyError(name)
    out: dict[str, dict] = {"low": dict(face="none", edge=edge, lw=1.1), "mid": dict(face=mid, edge=edge, lw=.45),
           "high": dict(face=hi, edge=edge, lw=.45)}
    if name == "permits":  # approvals in green, a refusal or pause as a red hatch over it, only stops in red
        out = {"approved": dict(face=_rgba(INFRA[theme][0], .9), edge=INFRA[theme][0], lw=.45),
               "mixed": dict(face=_rgba(INFRA[theme][0], .9), edge=RED[theme][0], lw=.9, hatch="////"),
               "stopped": dict(face=_rgba(RED[theme][0], .9), edge=RED[theme][0], lw=.45),
               "review": dict(face="none", edge=INFRA[theme][0], lw=1.1)}
    out["stop"] = dict(face="none", edge=RED[theme][0], hatch="////")
    return out


def _steps(n: int, lo: int, hi: int) -> str:
    return "low" if n <= lo else "mid" if n <= hi else "high"


def _label(c: str, text: str, at: dict | None = None, white: bool = False) -> list:
    """A label under its country, or where `at` puts it: {code: (dx, dy, ha)}."""
    dx, dy, ha = (at or {}).get(c, (0, 30, "center"))
    return [c, text, dx, dy, ha, white]


def _the(c: str) -> str:
    """A place as a sentence starts with it: "The United States", "Italy"."""
    from .countries import place
    said = place(mapdraw.name(c)) or c
    return said[:1].upper() + said[1:]


def _codes(places) -> list[str]:
    """Places as their two-letter codes; a place no outline matches is left off the map."""
    return [c for c in map(mapdraw.code, places) if c]


def _say(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


# --- each map's numbers: a dict that JSON keeps -------------------------------------------------------------------

def _rule_status(cards: list[dict]) -> dict[str, dict[str, int]]:
    """Each place's official tracker records by kind (laws, proposals, AI bodies), as tracker/ counts them."""
    from .bills import OFFICIAL_SOURCES
    out: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for c in cards:
        if c["category"] == "regulation" and c["source"] in OFFICIAL_SOURCES and c.get("action") != "standard":
            for j in c.get("jurisdictions") or []:
                out[j.split("-")[0]][c.get("action") or "proposal"] += 1
    return {k: dict(v) for k, v in out.items()}


def _rule_fill(rec: dict[str, dict[str, int]]) -> dict[str, str]:
    from .server import EU_MEMBERS
    fill = {}
    for c, r in rec.items():
        if c in ("EU", "INTL"):
            continue
        fill[c] = "law" if r.get("law") else "proposal" if r.get("proposal") else "body"
    for c in EU_MEMBERS:
        if fill.get(c) != "law":
            fill[c] = "eu"
    return fill


RULES_KEY = ["swatches", [["law", "Law adopted"], ["proposal", "Proposals only"], ["body", "AI body only"],
                          ["eu", "EU member: the EU AI Act applies"]]]


def rules(conn, cards, today) -> dict:
    rec = _rule_status(cards)
    places = [c for c in rec if c not in ("EU", "INTL")]
    law = sum(1 for c in places if rec[c].get("law"))
    prop = sum(1 for c in places if not rec[c].get("law") and rec[c].get("proposal"))
    body = len(places) - law - prop
    return {"summary": f"{law} places have adopted an AI law on our tracker. {prop} have proposals only, and {body} "
                       "have set up an AI body but have no law or proposal yet.",
            "panels": [{"palette": "rules", "fill": _rule_fill(rec), "labels": []}], "keys": [RULES_KEY],
            "note": "Each country is shaded by the furthest step in its official records (legislatures and OECD.AI)."}


def fines_and_bans(conn, cards, today) -> dict:
    from . import fines
    rows = [(b[2], b[1], b[3]) for b in fines.BANS] + [(f[2], f[1], f[3]) for f in fines.FINES]
    n = collections.Counter(_codes(r[0] for r in rows))
    regs: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for country, reg, _ in rows:
        if c := mapdraw.code(country):
            regs[c][reg] += 1
    at = {"NL": (6, -40, "center"), "FR": (-10, 22, "right"), "GR": (14, 20, "left"), "IT": (16, 6, "left"),
          "GB": (-18, 4, "right"), "MY": (0, -18, "center"), "KR": (16, 4, "left")}
    labels = [_label(c, f"{mapdraw.name(c)} {k}" + (f" · {regs[c].most_common(1)[0][0]}" if k > 1 else ""), at)
              for c, k in n.items()]
    (reg, country), most = collections.Counter((r[1], r[0]) for r in rows).most_common(1)[0]
    company = collections.Counter(r[2].split(" (")[0] for r in rows).most_common(1)[0][0]
    company_places = len({r[0] for r in rows if r[2].split(" (")[0] == company})
    return {"summary": f"{len(rows)} AI fines and bans by regulators in {len(n)} countries. {_the(mapdraw.code(country) or country)}'s {reg} acted "
                       f"{most} times, more than any other regulator. {company} was fined in {company_places} "
                       "countries, more than any other company.",
            "panels": [{"palette": "red", "fill": {c: _steps(k, 1, 3) for c, k in n.items()}, "labels": labels}],
            "keys": [["steps", "Fines and bans", [["low", "1"], ["mid", "2 or 3"], ["high", "4 or more"]]]],
            "note": "On the country of the regulator that acted. The name is the regulator that acted most there."}


def court(conn, cards, today) -> dict:
    from . import court as cases
    n = collections.Counter(_codes(c["where"] for c in cases.CASES))
    us = n.get("US", 0)
    labels = [_label(c, f"{mapdraw.name(c)} {k}", {"GB": (-18, 0, "right"), "FR": (-10, 22, "right"),
                                                     "DE": (18, -8, "left")}) for c, k in n.items()]
    return {"summary": f"{len(cases.CASES)} lawsuits against AI makers on our list, filed in {len(n)} countries. "
                       f"{us} of them are in the US.",
            "panels": [{"palette": "red", "fill": {c: _steps(k, 1, 9) for c, k in n.items()}, "labels": labels}],
            "keys": [["steps", "Lawsuits", [["low", "1"], ["mid", "2 to 9"], ["high", "10 or more"]]]],
            "note": "Each case on the country of the court it was filed in."}


def rule_echoes(conn, cards, today) -> dict:
    from . import echoes
    subjects = echoes.echoes(cards)
    n = collections.Counter(p["code"] for s in subjects for p in s["places"] if p["code"] not in ("EU", "INTL"))
    top = max(n, key=lambda c: (n[c], c)) if n else ""
    fill = {c: _steps(k, 1, 4) for c, k in n.items()}
    labels = [_label(c, f"{mapdraw.name(c)} {n[c]}") for c in sorted(n, key=lambda c: -n[c])[:5]]
    said = (f"{_say(len(subjects), 'AI subject has', 'AI subjects have')} been taken up by two places or more. "
            f"{_the(top)} has taken up {n[top]} of them, more than any other place." if n else
            "No AI subject has been taken up by two places or more yet.")
    return {"summary": said,
            "panels": [{"palette": "red", "fill": fill, "labels": labels}],
            "keys": [["steps", "Shared subjects taken up", [["low", "1"], ["mid", "2 to 4"], ["high", "5 or more"]]]],
            "note": "A subject in common is not a claim that one place copied another. EU records are on the EU, not "
                    "on each member."}


def harm_to_rule(conn, cards, today) -> dict:
    from . import harms
    subjects = harms.subjects(cards)
    n = collections.Counter(r["code"] for s in subjects for r in s["rules"] if r["code"] not in ("EU", "INTL"))
    top = max(n, key=lambda c: (n[c], c)) if n else ""
    labels = [_label(c, f"{mapdraw.name(c)} {n[c]}") for c in sorted(n, key=lambda c: -n[c])[:5]]
    said = (f"{sum(n.values())} rules on {_say(len(subjects), 'harm subject', 'harm subjects')}, from "
            f"{_say(len(n), 'country', 'countries')}. {_the(top)} has the most ({n[top]})." if n else
            "No rules on an AI harm subject on our list yet.")
    return {"summary": said,
            "panels": [{"palette": "red", "fill": {c: _steps(k, 1, 4) for c, k in n.items()}, "labels": labels}],
            "keys": [["steps", "Rules on a harm subject", [["low", "1"], ["mid", "2 to 4"], ["high", "5 or more"]]]],
            "note": "Rules that came after harms on the same subject: \"followed by\", never \"caused\"."}


def builds_and_rules(conn, cards, today) -> dict:
    from . import release_cards
    rs = release_cards.rows()
    n = collections.Counter(_codes(r["country"] for r in rs if r["country"]))
    since = min(r["day"] for r in rs) if rs else today.isoformat()
    rec = _rule_status(cards)
    fill = {c: "low" if k < 10 else "mid" if k < 50 else "high" for c, k in n.items()}
    spot = {"US": ((-100, 40), 0, 0, "center"), "CN": ((100, 33), 0, 0, "center"), "FR": ((2, 46), -14, 22, "right"),
            "DE": ((10, 51), 22, -2, "left"), "GB": ((-2, 54), -16, -10, "right")}
    labels = [[list(spot[c][0]) if c in spot else c, str(k), *(spot[c][1:] if c in spot else (0, 30, "center")),
               fill[c] == "high"] for c, k in n.items()]
    us_law, cn_law = rec.get("US", {}).get("law", 0), rec.get("CN", {}).get("law", 0)
    us_prop = rec.get("US", {}).get("proposal", 0)
    laws = [[[-100, 40], f"{us_law} laws", 0, 0, "center", False], [[100, 33], f"{cn_law} laws", 0, 0, "center", True]]
    return {"summary": f"US and Chinese labs made {n.get('US', 0) + n.get('CN', 0)} of the {len(rs)} model releases "
                       f"since {_long(since)}. China has adopted {cn_law} AI laws on our tracker. The US has {us_prop} "
                       + (f"proposals and {us_law} adopted national law{'s' * (us_law != 1)}." if us_law else
                          "proposals and no adopted national law yet."),
            "panels": [{"subtitle": "Where models come from", "palette": "tools", "fill": fill, "labels": labels},
                       {"subtitle": "Where AI laws are adopted", "palette": "rules", "fill": _rule_fill(rec),
                        "labels": laws}],
            "keys": [["steps", f"Model releases since {_long(since)}", [["low", "1 to 9"], ["mid", "10 to 49"],
                                                                        ["high", "50 or more"]], "tools"], RULES_KEY],
            "note": "Models: releases on our Release cards, by the lab's home country as the stories give it. Laws: "
                    "national records on our tracker, so laws passed by US states are not counted."}


def pledges(conn, cards, today) -> dict:
    from . import pacts
    signed: dict[str, int] = collections.Counter()
    for p in pacts.PLEDGES:
        for who in {c for raw in p[4] if (c := mapdraw.code(pacts.SAME.get(raw, raw))) and c != "EU"}:
            signed[who] += 1
    total = len(pacts.PLEDGES)
    fill = {c: "low" if k == 1 else "mid" if k <= 3 else "high" for c, k in signed.items()}
    at = {"US": (0, 0, "center"), "CN": (0, 0, "center"), "GB": (-16, -14, "right")}
    labels = [_label(c, f"{mapdraw.name(c)}: {signed.get(c, 0)} of {total}", at)
              for c in ("US", "CN", "GB")]
    every = sorted(mapdraw.name(c) for c, k in signed.items() if k == total)
    return {"summary": f"{len(signed)} countries signed at least one of {total} AI pledges: {total - 1} summit "
                       f"statements and the Council of Europe's AI treaty. "
                       + (f"{' and '.join(every)} signed all {total}." if 0 < len(every) <= 3 else
                          f"{len(every)} signed all {total}."),
            "panels": [{"palette": "amber", "fill": fill, "labels": labels}],
            "keys": [["steps", "Pledges signed", [["low", "1"], ["mid", "2 or 3"], ["high", f"4 or {total}"]]]],
            "note": "From each pledge's official signatory list. The EU's own signatures are not shown on its members."}


def consultations_map(conn, cards, today) -> dict:
    from . import consultations as cs
    saved = cs.load(conn)
    seen = {r["url"] for p in cs.LISTS for r in saved.get(p, {}).get("rows", [])}
    rows = [r for p in cs.LISTS for r in saved.get(p, {}).get("rows", [])] + [
        {"place": p, "closes": c} for p, _, _, c, u, _ in cs.ADDED if u not in seen]
    past = (today - timedelta(days=cs.PAST)).isoformat()
    shown = [r for r in rows if r["closes"] >= past]
    n = collections.Counter(_codes(r["place"] for r in shown))
    eu = n.pop("EU", 0)
    labels = [_label(c, f"{mapdraw.name(c)} {k}", {"GB": (-18, 0, "right")}) for c, k in n.items() if c]
    if eu:
        labels.append([[8, 47], f"EU {eu}", 0, 0, "center", False])
    return {"summary": f"{_say(len(shown), 'consultation', 'consultations')} on AI open now or closed in the past "
                       f"6 months, from {len(n) + bool(eu)} governments.",
            "panels": [{"palette": "amber", "fill": {c: _steps(k, 1, 3) for c, k in n.items() if c},
                        "labels": labels}],
            "keys": [["steps", "Consultations", [["low", "1"], ["mid", "2 or 3"], ["high", "4 or more"]]]],
            "note": "From the official lists of the UK, the US, the EU and Canada, and others checked by hand. The EU's "
                    "are labelled over Europe, not shaded on its members."}


def government_ai(conn, cards, today) -> dict:
    from . import gov_ai
    read = set(_codes(v[2] for v in gov_ai.PLACES.values()))
    listed = set(_codes(o[0] for o in gov_ai.OTHERS)) - read
    fill = {**{c: "high" for c in read if c}, **{c: "low" for c in listed if c}}
    at = {"GB": (-18, 0, "right"), "NL": (6, 24, "center"), "EE": (16, -6, "left"), "NO": (-14, -10, "right")}
    labels = [_label(c, mapdraw.name(c), at) for c in fill]
    return {"summary": f"{len(fill)} governments publish a list of how they use AI themselves. We read {len(read)} of "
                       "the lists in full.",
            "panels": [{"palette": "amber", "fill": fill, "labels": labels}],
            "keys": [["swatches", [["high", "We read its list in full"], ["low", "Its list is linked, with its own count"]]]],
            "note": "Each government's own register of its AI uses, as our Government AI use page reads it."}


def data_centres(conn, cards, today) -> dict:
    from . import infra_watch as iw
    builds = collections.Counter(_codes(b[2] for b in iw.BUILDS))
    stops = collections.Counter(_codes(d[1] for d in iw.DECISIONS if d[5] in ("paused", "blocked", "refused", "limits")))
    at = {"US": (0, -26, "center"), "FI": (34, 0, "left"), "MY": (40, 4, "left"), "AU": (0, 40, "center")}
    labels = [_label(c, f"{mapdraw.name(c)}: {builds[c]} builds" + (f", {stops[c]} stopped" if stops.get(c) else ""), at)
              for c, _ in builds.most_common(5)]
    top = builds.most_common(1)[0][0] if builds else "US"
    return {"summary": f"{len(iw.BUILDS)} data-centre builds in {len(builds)} countries. {_the(top)} has the "
                       f"most ({builds[top]}). {_say(stops.get(top, 0), 'decision', 'decisions')} there paused, limited, "
                       "blocked or refused a build.",
            "panels": [{"palette": "infra", "fill": {c: _steps(k, 1, 5) for c, k in builds.items()}, "labels": labels,
                        "hatch": sorted(c for c in stops if c)}],
            "keys": [["steps", "Data-centre builds", [["low", "1"], ["mid", "2 to 5"], ["high", "6 or more"]]],
                     ["swatches", [["stop", "A government paused, limited, blocked or refused at least one build here"]]]],
            "note": "Builds and decisions as our Data-centre builds and Pushback and permits pages record them."}


def permits(conn, cards, today) -> dict:
    from . import infra_watch as iw
    ok = collections.Counter(_codes(d[1] for d in iw.DECISIONS if d[5] == "approved"))
    no = collections.Counter(_codes(d[1] for d in iw.DECISIONS if d[5] in ("paused", "blocked", "refused", "limits")))
    review = set(_codes(d[1] for d in iw.DECISIONS if d[5] == "review"))
    places = set(ok) | set(no) | review
    fill = {c: "mixed" if ok.get(c) and no.get(c) else "approved" if ok.get(c) else "stopped" if no.get(c) else "review"
            for c in places}
    at = {"US": (0, -26, "center"), "GB": (-18, 0, "right"), "BE": (16, -14, "left"), "HR": (16, 10, "left"),
          "IE": (-14, 10, "right"), "ES": (-10, 20, "right"), "FI": (30, 0, "left")}
    labels = [_label(c, f"{mapdraw.name(c)}: {ok.get(c, 0)} approved, {no.get(c, 0)} stopped", at)
              for c in sorted(places, key=lambda c: -(ok.get(c, 0) + no.get(c, 0)))[:4]]
    return {"summary": f"{len(iw.DECISIONS)} decisions on data centres in {len(places)} countries: "
                       f"{sum(ok.values())} approved, {sum(no.values())} paused, limited, blocked or refused.",
            "panels": [{"palette": "permits", "fill": fill, "labels": labels}],
            "keys": [["swatches", [["approved", "Approved only"], ["mixed", "Approved and stopped"],
                                   ["stopped", "Stopped only"], ["review", "Under review"]]]],
            "note": "Decisions by governments, councils and grid operators, as our Pushback and permits page records them."}


# key, section, feature page, its name, title, question, function. The page lists them in this order.
MAPS = [
    ("ai-rules", "reg", "tracker/", "Regulation tracker", "AI rules around the world",
     "Which countries have adopted AI laws, and which are still at proposals?", rules),
    ("fines-and-bans", "reg", "ai-fines-and-bans/", "AI fines and bans", "AI fines and bans around the world",
     "Which countries' regulators fine and block AI companies?", fines_and_bans),
    ("ai-in-court", "reg", "ai-in-court/", "AI in court", "AI in court around the world",
     "Where are AI makers being sued?", court),
    ("rule-echoes", "reg", "rule-echoes/", "Rule echoes", "Rule echoes around the world",
     "Which countries take up the same AI subjects as others?", rule_echoes),
    ("harm-to-rule", "reg", "harm-to-rule/", "Harm → rule", "Rules on AI harms around the world",
     "Which countries have written rules on the harms AI is causing?", harm_to_rule),
    ("who-builds-who-rules", "tool", "release-cards/", "Release cards", "Who builds and who rules",
     "Do the countries releasing AI models also write the laws?", builds_and_rules),
    ("ai-pledges", "policy", "ai-pacts-and-orders/", "AI pacts and orders", "AI pledges around the world",
     "Which countries signed the AI summit pledges and the AI treaty?", pledges),
    ("ai-consultations", "policy", "ai-consultations/", "AI consultations", "AI consultations around the world",
     "Which governments are asking the public about AI?", consultations_map),
    ("government-ai-use", "policy", "government-ai-use/", "Government AI use", "Government AI use around the world",
     "Which governments publish how they use AI themselves?", government_ai),
    ("data-centres", "infra", "data-centre-builds/", "Data-centre builds", "Data centres around the world",
     "Where are AI data centres being built, and where are they being stopped?", data_centres),
    ("pushback-and-permits", "infra", "pushback-and-permits/", "Pushback and permits", "Data-centre decisions around the world",
     "Where are governments approving data centres, and where are they stopping them?", permits),
]


def _long(iso: str) -> str:
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {d:%B %Y}"


def monday(today: date) -> date:
    return today - timedelta(days=today.weekday())


def week_numbers(conn, cards: list[dict], today: date) -> dict:
    """This ISO week's numbers for every map: kept in meta, worked out by the week's first build."""
    week = "%d-W%02d" % today.isocalendar()[:2]
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (KEY,)).fetchone() if conn else None
    saved = json.loads(row[0]) if row else {}
    if saved.get("week") == week and set(saved.get("maps", {})) == {m[0] for m in MAPS}:
        return saved
    start = monday(today)
    upto = [c for c in cards if (c.get("date") or "")[:10] < start.isoformat()] or cards
    saved = {"week": week, "monday": start.isoformat(),
             "maps": {key: fn(conn, upto, start) for key, *_, fn in MAPS}}
    if conn:
        try:
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (KEY, json.dumps(saved)))
            conn.commit()
        except Exception:  # a read-only copy of the database: draw from the numbers anyway, just don't keep them
            pass
    return saved


def picture(key: str, nums: dict, theme: str, path: Path, monday_iso: str) -> None:
    """Draw one map from its week's numbers."""
    _, section, _, _, title, question, _ = next(m for m in MAPS if m[0] == key)
    pal = {}

    def styles(name: str) -> dict:
        if name not in pal:
            pal[name] = palette(name, theme)
        return pal[name]

    panels = []
    first = nums["panels"][0]["palette"]
    for p in nums["panels"]:
        s, fill = styles(p["palette"]), p["fill"]
        stop = styles(first)["stop"]["edge"] if first != "rules" else None
        panels.append((p.get("subtitle"), lambda c, s=s, fill=fill: s.get(fill.get(c)) if fill.get(c) else None,
                       [(tuple(lb[0]) if isinstance(lb[0], list) else lb[0], *lb[1:]) for lb in p["labels"]],
                       {c: stop for c in p.get("hatch", [])}))
    keys: list[tuple] = []
    for k in nums["keys"]:
        if k[0] == "steps":
            s = styles(k[3] if len(k) > 3 else first)
            keys.append(("steps", k[1], [(s[cls], words) for cls, words in k[2]]))
        else:
            s = styles("rules" if k is not None and k[1] and k[1][0][0] == "law" else first)
            keys.append(("swatches", [(s[cls], words) for cls, words in k[1]]))
    mapdraw.draw({"band": SECTIONS[section][1], "title": title, "question": question, "summary": nums["summary"],
                  "panels": panels, "keys": keys,
                  "note": f'{nums["note"]} Data as of Monday {_long(monday_iso)}; the maps are redrawn weekly.'},
                 theme, path)


# --- the page -----------------------------------------------------------------------------------------------------

GLOBE = "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"
_JS = """<script>(()=>{const figs=[...document.querySelectorAll('.mp')],btns=[...document.querySelectorAll('.mp-pick a')];
const first={%s};
function show(){let k=location.hash.slice(1);k=first[k]||k;if(!figs.some(f=>f.id==='m-'+k))k=figs[0].id.slice(2);
figs.forEach(f=>f.hidden=f.id!=='m-'+k);btns.forEach(b=>b.setAttribute('aria-pressed',b.hash==='#'+k))}
addEventListener('hashchange',show);show()})()</script>"""


def body(week: dict) -> str:
    groups, figs = [], []
    for sec, (name, colour, _) in SECTIONS.items():
        own = [m for m in MAPS if m[1] == sec]
        if not own:
            continue
        groups.append(f'<div class="mp-pick" style="--f:{colour}"><span class="mp-sec">{escape(name)}</span><div>'
                      + "".join(f'<a href="#{k}">{escape(feat)}</a>' for k, _, _, feat, *_ in own) + "</div></div>")
        for k, _, path, feat, title, _, _ in own:
            alt = escape(f'{title}. {week["maps"][k]["summary"]}', quote=True)
            pics = "".join(f'<a class="mp-{t[0]}" href="/{PATH}{k}-{t}.png"><img src="/{PATH}{k}-{t}.png" alt="{alt}" '
                           'loading="lazy" width="1590"></a>' for t in ("light", "dark"))  # opens full size
            figs.append(f'<figure class="mp" id="m-{k}">{pics}<figcaption>'
                        f'<a class="mp-go" href="/{path}">Open {escape(feat)}</a></figcaption></figure>')
    first = ",".join(f'"{h}":"{next(m[0] for m in MAPS if m[1] == sec)}"' for sec, (_, _, h) in SECTIONS.items())
    head = pages.band("all", GLOBE, "", "Maps", "Where in the world is each part of the AI story happening?",
                      "Each feature that records a country, on a world map. Pick one to see its map.")
    head = head.replace('<img class="fh-art" src="" alt="" aria-hidden="true">', "")
    return ('<div class="mpg">\n' + head + '<nav class="mp-groups" aria-label="Pick a map">' + "".join(groups)
            + "</nav>\n" + "\n".join(figs) + "\n</div>\n" + _JS % first)


def build(conn, cards: list[dict], out: Path, today: date) -> list[str]:
    week = week_numbers(conn, cards, today)
    (out / PATH).mkdir(parents=True, exist_ok=True)
    for key, nums in week["maps"].items():
        for theme in ("light", "dark"):
            picture(key, nums, theme, out / PATH / f"{key}-{theme}.png", week["monday"])
    what = "Each Pulse Central feature that records a country, on a world map: AI rules, fines, lawsuits, pledges, data centres and more."
    data = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Maps", "description": what,
            "url": f"{rss.SITE}{PATH}"}
    (out / PATH / "index.html").write_text(
        pages.page("Maps · Pulse Central", what, PATH, body(week), data, pages.frame(conn, len(cards)), ("/", "Back to Pulse Central"),
                   f"Redrawn every week from our own pages' data. These maps show data as of Monday {_long(week['monday'])}."),
        encoding="utf-8")
    return [PATH]
