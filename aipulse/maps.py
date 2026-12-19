"""Maps (maps/): each feature that records a country, drawn on a world map, one picture a feature. Readers pick a
feature and see its map. Each section has its own maps page (maps/regulation/, maps/releases/, maps/policy/,
maps/infrastructure/), opened by the Maps button on that section's Features panel; it shows only that section's maps.

The list of maps is MAPS below: add a map by adding its row and its function. Only features whose rows carry a place
are here, and maps of the stories we read that name a country (a story counts for each country its tags name).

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
SECTIONS = {"tool": ("Releases", "#009E73", "releases"), "news": ("Industry", "#56B4E9", "industry"),
            "research": ("Research", "#C85BC3", "research"), "reg": ("Regulation", "#F85C48", "regulation"),
            "policy": ("Policy", "#E69F00", "policy"), "infra": ("Infrastructure", "#8BEC8B", "infrastructure")}

# --- colours: each map in its section's colour, see-through fills, the smallest step an outline only ----------------
RED = {"light": ("#C23A2B", "#F28C28"), "dark": ("#FF6A55", "#F28C28")}
TOOLS = {"light": "#009E73", "dark": "#2FC79A"}
INFRA = {"light": ("#487B48", "#8BEC8B"), "dark": ("#8BEC8B", "#487B48")}
AMBER = {"light": ("#916400", "#E69F00"), "dark": ("#E69F00", "#916400")}
NEWS = {"light": ("#0072B2", "#56B4E9"), "dark": ("#56B4E9", "#0072B2")}
RESEARCH = {"light": ("#8E3A8A", "#C85BC3"), "dark": ("#D98AD5", "#8E3A8A")}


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
    elif name in ("amber", "news", "research"):
        own = {"amber": AMBER, "news": NEWS, "research": RESEARCH}[name]
        dark, light = own[theme]
        hi, mid, edge = _rgba(dark, .9), _rgba(own["light"][1], .5), own["light"][1]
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


def _steps(n: float, lo: int, hi: int) -> str:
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


def _in_text(c: str) -> str:
    """A place mid-sentence: "the United Kingdom", "Italy"."""
    from .countries import place
    return place(mapdraw.name(c)) or c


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


# --- maps built from the stories we read: a story counts once for each country its tags name -------------------------

def _year(cards: list[dict], today: date) -> list[dict]:
    """The past year's stories, to `today` (the week's Monday)."""
    since = (today - timedelta(days=365)).isoformat()
    return [c for c in cards if since <= (c.get("date") or "")[:10] < today.isoformat()]


def _then(n: dict, top: list[str], fmt=str) -> str:
    """", then France (29) and Germany (20)." after the first place."""
    more = [f"{_in_text(c)} ({fmt(n[c])})" for c in top[1:3]]
    return f", then {' and '.join(more)}." if more else "."


# label spots for crowded places on the maps below: (dx, dy, alignment) from the country's centre
AT = {"KR": (34, -14, "left"), "JP": (30, 4, "left"), "SG": (22, 10, "left"), "HK": (24, 4, "left"),
      "TW": (24, 0, "left"), "GB": (-16, -6, "right"), "IE": (-14, 10, "right"), "DE": (24, -18, "left"),
      "FR": (-10, 22, "right"), "NL": (-12, -24, "right"), "BE": (-14, 14, "right"), "CH": (-6, 26, "right"),
      "IL": (-14, 12, "right"), "AE": (40, 12, "left"), "BH": (-16, -12, "right"), "SA": (0, 30, "center"),
      "IN": (0, 34, "center"), "US": (0, -26, "center"), "AU": (0, 40, "center"), "MY": (40, 4, "left"),
      "XK": (20, -20, "left"), "UA": (24, -10, "left"), "IR": (10, 26, "center"), "KE": (30, 0, "left"),
      "CA": (0, 0, "center")}


def _lab(c: str, text: str, **at) -> list:
    return _label(c, text, {**AT, **at})


def _num(k: float) -> str:
    return f"{k:,}"


def _story_counts(cards: list[dict], keep) -> collections.Counter:
    n: collections.Counter = collections.Counter()
    for c in cards:
        if keep(c):
            n.update({x for x in map(mapdraw.code, c.get("tags") or []) if x and x not in ("EU", "INTL")})
    return n


def _ranked(n: collections.Counter) -> list[str]:
    return sorted(n, key=lambda c: (-n[c], c))


def _stories(keep, pal: str, lo: int, hi: int, noun: str, legend: str, about: str, verb: str = "named",
             news: bool = True):
    """A map of how many stories of one kind name each country. `noun` is plural ("AI incidents"), `about` how a
    story gets in, for the note."""
    def fn(conn, cards, today) -> dict:
        n = _story_counts(_year(cards, today), keep)
        top = _ranked(n)
        said = (f"In the past year, {noun} {verb} {_say(len(n), 'country', 'countries')}. {_the(top[0])} came up "
                f"most ({n[top[0]]:,}){_then(n, top, '{:,}'.format)}" if n else f"No {noun} named a country this past year.")
        return {"summary": said,
                "panels": [{"palette": pal, "fill": {c: _steps(k, lo, hi) for c, k in n.items()},
                            "labels": [_lab(c, f"{mapdraw.name(c)} {_num(n[c])}") for c in top[:5]]}],
                "keys": [["steps", legend, [["low", f"1 to {lo}" if lo > 1 else "1"],
                                            ["mid", f"{lo + 1} to {hi}"], ["high", f"{hi + 1} or more"]]]],
                "note": f"{about} The past year's {'stories' if news else 'incidents'}; each counts once for each "
                        "country it names."
                        + (" The count follows what the news covers, so places that English-language outlets write "
                           "about weigh more." if news else "")}
    return fn


def _tagged(tag: str, *cats: str):
    return lambda c: tag in (c.get("tags") or []) and (not cats or c["category"] in cats)


incidents = _stories(lambda c: c.get("action") == "incident", "news", 4, 29, "AI incidents", "Incidents recorded there",
                     "Incidents from the AI Incident Database, as our AI incidents page lists them, by the country the "
                     "database gives.", "were recorded in", news=False)
funding = _stories(_tagged("Funding", "news"), "news", 2, 14, "funding stories", "Funding stories naming the country",
                   "Industry stories tagged Funding.")
elections = _stories(_tagged("Elections"), "amber", 2, 9, "stories on AI and elections",
                     "Election stories naming the country", "Stories in every section tagged Elections.")


# a place as release notes and rules write it; "EU" and "EEA" are the members, US states the US
_ZONES: dict[str, tuple[str, ...]] = {"EU": (), "EEA": ("NO", "IS", "LI"), "Illinois": ("US",), "Texas": ("US",)}


def _named(text: str) -> list[str]:
    """Every country a line of text names, in order: "Not licensed in the EU, UK or South Korea" is the EU's
    members, GB and KR. "US$" is money, not a place."""
    import re
    from .server import EU_MEMBERS
    words = sorted({*mapdraw._by_name(), *mapdraw.ALIAS, *_ZONES}, key=len, reverse=True)
    out: list[str] = []
    for m in re.finditer(r"\b(" + "|".join(map(re.escape, words)) + r")\b(?!\$)", text):
        w = m.group(1)
        got = (list(EU_MEMBERS) + list(_ZONES[w]) if w in ("EU", "EEA") else
               list(_ZONES[w]) if w in _ZONES else [mapdraw.code(w)])
        out += [c for c in got if c and c not in out]
    return out


def held_back(conn, cards, today) -> dict:
    from . import release_cards
    from .server import EU_MEMBERS
    rows = [r for r in release_cards.RELEASES if r[8] and r[7] and " only" not in r[7]]  # "US only" says what's in
    n = collections.Counter(c for r in rows for c in _named(r[7]))
    eu = min((n[c] for c in EU_MEMBERS), default=0)
    out = [c for c in _ranked(n) if c not in EU_MEMBERS]
    labels = ([_label("DE", f"EU members {eu}", {"DE": (30, -30, "left")})] if eu else []) + \
             [_lab(c, f"{mapdraw.name(c)} {n[c]}") for c in out[:6]]
    said = (f"{_say(len(rows), 'release', 'releases')} on our Release cards left some places out at launch. "
            + (f"EU members missed {eu} of them" if eu else "")
            + (f"{', and' if eu else ''} {_in_text(out[0]) if eu else _the(out[0])} missed {n[out[0]]}." if out else "."))
    return {"summary": said,
            "panels": [{"palette": "tools", "fill": {c: _steps(k, 1, 2) for c, k in n.items()}, "labels": labels}],
            "keys": [["steps", "Releases not offered there at launch", [["low", "1"], ["mid", "2"], ["high", "3 or more"]]]],
            "note": "Each release card's own note on where it was not offered at launch. A US state left out (Illinois, "
                    "Texas) is shown on the whole US. Releases offered in one place only are not counted."}


def papers(conn, cards, today) -> dict:
    return _paper_map(_year(cards, today), lambda c: True, "AI papers", 99, 999, "papers")


def _paper_map(cards: list[dict], keep, noun: str, lo: int, hi: int, word: str) -> dict:
    from .classify import paper_homes
    homes = paper_homes()
    n: collections.Counter = collections.Counter()
    for c in cards:
        if c["category"] == "research" and keep(c):
            n.update({x for x in (mapdraw.code(homes[t]) for t in c.get("tags") or [] if t in homes) if x})
    top = _ranked(n)
    said = (f"In the past year, {noun} came from labs and scholars in {_say(len(n), 'country', 'countries')}. "
            f"{_the(top[0])} had the most ({n[top[0]]:,}){_then(n, top, '{:,}'.format)}" if n else
            f"No {noun} from a lab or scholar we follow this past year.")
    return {"summary": said,
            "panels": [{"palette": "research", "fill": {c: _steps(k, lo, hi) for c, k in n.items()},
                        "labels": [_lab(c, f"{mapdraw.name(c)} {_num(n[c])}") for c in top[:5]]}],
            "keys": [["steps", f"{word.capitalize()} by a lab or scholar there", [["low", f"1 to {lo}"],
                     ["mid", f"{lo + 1:,} to {hi:,}"], ["high", f"{hi + 1:,} or more"]]]],
            "note": f"The past year's {word}. A {word[:-1]} counts for the country of each company lab or scholar it names. Only the companies "
                    "and scholars we follow have a country, and more of them are in the US and UK than in China, so "
                    "this shows where the people we follow work, not all AI research."}


def _place(p: str) -> str | None:
    """A tracker place ("BR", "US-CA", "OECD") as a country with an outline; None for the EU, groups and the rest."""
    c = p.split("-")[0]
    return c if c in mapdraw.shapes() or c in mapdraw.DOTS else None


def sectors(conn, cards, today) -> dict:
    from . import sector_rules
    rs = [r for r in sector_rules.rules(cards) if _place(r["place"])]
    n = collections.Counter(_place(r["place"]) for r in rs)
    kinds: dict[str, set] = collections.defaultdict(set)
    for r in rs:
        kinds[_place(r["place"]) or ""].add(r["sector"])
    top = _ranked(n)
    eu = sum(1 for r in sector_rules.rules(cards) if r["place"] == "EU")
    said = (f"{len(rs)} rules for one sector of the economy, from {_say(len(n), 'country', 'countries')}. "
            f"{_the(top[0])} has the most ({n[top[0]]}, in {_say(len(kinds[top[0]]), 'sector', 'sectors')}). "
            f"The EU has {eu} more for all its members." if n else "No sector rule on our list yet.")
    return {"summary": said,
            "panels": [{"palette": "red", "fill": {c: _steps(k, 2, 9) for c, k in n.items()},
                        "labels": [_lab(c, f"{mapdraw.name(c)} {n[c]}") for c in top[:5]]}],
            "keys": [["steps", "Rules for one sector", [["low", "1 to 2"], ["mid", "3 to 9"], ["high", "10 or more"]]]],
            "note": "Rules written for one sector (finance, health, schools, work, elections and more), as our Sector "
                    "rules page lists them. EU rules are on the EU, not on each member."}


def govs_and_companies(conn, cards, today) -> dict:
    from . import pacts
    deals = collections.Counter(_codes(r[1] for r in pacts.DEALS))
    acts = collections.Counter(_codes(r[1] for r in list(pacts.ORDERS) + list(pacts.BANS)))
    acts.pop("EU", None)
    deals.pop("EU", None)
    places = set(deals) | set(acts)
    def said(c: str) -> str:
        parts = [_say(k, one, many) for k, one, many in ((deals.get(c, 0), "deal", "deals"),
                                                       (acts.get(c, 0), "action", "actions")) if k]
        return f"{mapdraw.name(c)}: {', '.join(parts)}"
    labels = [_lab(c, said(c))
              for c in sorted(places, key=lambda c: (-(deals.get(c, 0) + acts.get(c, 0)), c))[:10]]
    return {"summary": f"{len(pacts.DEALS)} deals between governments and AI companies, and "
                       f"{len(pacts.ORDERS) + len(pacts.BANS)} investigations, orders and bans, in "
                       f"{_say(len(places), 'country', 'countries')}.",
            "panels": [{"palette": "amber", "fill": {c: _steps(k, 1, 3) for c, k in deals.items()}, "labels": labels,
                        "hatch": sorted(acts)}],
            "keys": [["steps", "Deals with AI companies", [["low", "1"], ["mid", "2 to 3"], ["high", "4 or more"]]],
                     ["swatches", [["stop", "The government investigated, ordered or banned an AI company"]]]],
            "note": "Deals, orders and bans as our AI pacts and orders page records them. A US state's counts are on the "
                    "US; the EU's order is not drawn on its members."}


def _mw(size: str) -> float:
    import re
    m = re.search(r"([\d.]+)\s*(GW|MW)", size or "")
    return float(m.group(1)) * (1000 if m.group(2) == "GW" else 1) if m else 0.0


def _power_words(mw: float) -> str:
    return f"{mw / 1000:.1f} GW" if mw >= 1000 else f"{mw:.0f} MW"


def gigawatts(conn, cards, today) -> dict:
    from . import infra_watch as iw
    mw: dict[str, float] = collections.defaultdict(float)
    for b in iw.BUILDS:
        if (c := mapdraw.code(b[2])) and _mw(b[4]):
            mw[c] += _mw(b[4])
    top = sorted(mw, key=lambda c: (-mw[c], c))
    return {"summary": f"The data-centre builds we track that give a size add up to {_power_words(sum(mw.values()))} in "
                       f"{_say(len(mw), 'country', 'countries')}. {_the(top[0])} plans the most "
                       f"({_power_words(mw[top[0]])}){_then(mw, top, _power_words)}",
            "panels": [{"palette": "infra", "fill": {c: _steps(k, 499, 1999) for c, k in mw.items()},
                        "labels": [_lab(c, f"{mapdraw.name(c)} {_power_words(mw[c])}") for c in top[:5]]}],
            "keys": [["steps", "Power planned for data centres", [["low", "Under 500 MW"], ["mid", "500 MW to 2 GW"],
                                                                 ["high", "Over 2 GW"]]]],
            "note": "Each build's size as its announcement gives it, the first figure where there are two. A build with no "
                    "size is left out, so these are floors."}


SOURCE_WORDS = {"gas": "gas", "renewable": "renewables", "nuclear": "nuclear", "hydrogen": "hydrogen",
                "utility": "the grid"}


def power(conn, cards, today) -> dict:
    from . import infra_watch as iw
    by: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for r in iw.POWER:
        named = _named(r[3].split(";")[0])
        if named and r[5] != "dropped":
            by[named[-1]][r[2]] += 1
    n = {c: sum(v.values()) for c, v in by.items()}
    top = sorted(n, key=lambda c: (-n[c], c))
    def main(c: str) -> str:
        """", mostly gas"; ", nuclear" for one deal or one kind; "" where the deals don't say."""
        src = [(SOURCE_WORDS[k], v) for k, v in by[c].most_common() if k in SOURCE_WORDS]
        if not src:
            return ""
        return f", {src[0][0]}" if len(src) == 1 and src[0][1] == n[c] else f", mostly {src[0][0]}"
    kinds = collections.Counter(r[2] for r in iw.POWER if r[5] != "dropped")
    return {"summary": f"{sum(n.values())} power deals for data centres in {_say(len(n), 'country', 'countries')}: "
                       f"{kinds['gas']} gas, {kinds['nuclear']} nuclear, {kinds['renewable']} renewables. "
                       + (f"{_the(top[0])} has the most ({n[top[0]]}{main(top[0])})." if top else ""),
            "panels": [{"palette": "infra", "fill": {c: _steps(k, 1, 4) for c, k in n.items()},
                        "labels": [_lab(c, f"{mapdraw.name(c)} {n[c]}{main(c)}".replace(", the grid", ", grid"),
                                        MY=(0, 36, "center")) for c in top[:5]]}],
            "keys": [["steps", "Power deals for data centres", [["low", "1"], ["mid", "2 to 4"], ["high", "5 or more"]]]],
            "note": "Deals as our Who powers AI page records them, on the country the deal names. Deals that name no "
                    "country, or only a region, are left off; dropped deals are not counted."}


def chips(conn, cards, today) -> dict:
    from . import chip_rules as cr
    rows = list(cr.TOOLS) + list(cr.BUYERS) + list(cr.CHINA)
    makers = collections.Counter(_codes(r[1] for r in rows))
    named = {c for r in rows for c in _named(f"{r[2]} {r[3]}") if c != mapdraw.code(r[1])}
    if any(r[1] == "US" for r in cr.TOOLS):
        named.add("CN")  # the US and its allies' tool rules are all about chip plants in China
    named -= {"EU"}
    labels = [_lab(c, f"{mapdraw.name(c)}: {_say(makers[c], 'rule', 'rules')}") for c in _ranked(makers)[:6]]
    return {"summary": f"{len(rows)} chip export rules from {_say(len(makers), 'country', 'countries')}. "
                       f"{_the(_ranked(makers)[0])} has made the most ({makers[_ranked(makers)[0]]}). The rules name "
                       f"{_say(len(named), 'other country', 'other countries')}.",
            "panels": [{"palette": "infra", "fill": {c: _steps(k, 1, 4) for c, k in makers.items()}, "labels": labels,
                        "hatch": sorted(named)}],
            "keys": [["steps", "Chip export rules made", [["low", "1"], ["mid", "2 to 4"], ["high", "5 or more"]]],
                     ["swatches", [["stop", "Named in another country's chip rule"]]]],
            "note": "Rules on chips, chipmaking tools and the minerals they need, as our Chip export rules page lists "
                    "them. The US tool rules count China as named: they are about chip plants there."}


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
    ("sector-rules", "reg", "tracker/sector-specific/", "Sector rules", "AI rules for each sector",
     "Which countries write AI rules for finance, health, schools and work?", sectors),
    ("who-builds-who-rules", "tool", "release-cards/", "Release cards", "Who builds and who rules",
     "Do the countries releasing AI models also write the laws?", builds_and_rules),
    ("held-back-at-launch", "tool", "release-cards/", "Release cards", "Where new models are held back",
     "Which places miss out on new AI models at launch?", held_back),
    ("ai-incidents", "news", "industry/ai-incidents/", "AI incidents", "AI incidents around the world",
     "In which countries have AI harms been recorded?", incidents),
    ("ai-funding", "news", "industry/", "Industry", "AI funding around the world",
     "Which countries' AI companies make funding news?", funding),
    ("ai-papers", "research", "who-publishes-ai-research/", "Who publishes AI research", "Where AI papers come from",
     "Which countries' labs and scholars publish the most AI research?", papers),
    ("ai-pledges", "policy", "ai-pacts-and-orders/", "AI pacts and orders", "AI pledges around the world",
     "Which countries signed the AI summit pledges and the AI treaty?", pledges),
    ("ai-consultations", "policy", "ai-consultations/", "AI consultations", "AI consultations around the world",
     "Which governments are asking the public about AI?", consultations_map),
    ("government-ai-use", "policy", "government-ai-use/", "Government AI use", "Government AI use around the world",
     "Which governments publish how they use AI themselves?", government_ai),
    ("governments-and-ai-companies", "policy", "ai-pacts-and-orders/", "AI pacts and orders",
     "Governments and AI companies", "Which governments strike deals with AI companies, and which act against them?",
     govs_and_companies),
    ("ai-and-elections", "policy", "policy/news/", "Policy news", "AI and elections around the world",
     "Where is AI turning up in elections?", elections),
    ("data-centres", "infra", "data-centre-builds/", "Data-centre builds", "Data centres around the world",
     "Where are AI data centres being built, and where are they being stopped?", data_centres),
    ("pushback-and-permits", "infra", "pushback-and-permits/", "Pushback and permits", "Data-centre decisions around the world",
     "Where are governments approving data centres, and where are they stopping them?", permits),
    ("planned-power", "infra", "data-centre-builds/", "Data-centre builds", "Where the gigawatts are going",
     "How much power are AI data centres planned to draw in each country?", gigawatts),
    ("what-powers-ai", "infra", "who-powers-ai/", "Who powers AI", "What powers AI around the world",
     "Where are power deals for AI data centres being signed?", power),
    ("chip-rules", "infra", "chip-export-rules/", "Chip export rules", "Who controls the chips",
     "Which countries set chip export rules, and which do the rules name?", chips),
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


def picture(key: str, nums: dict, theme: str, monday_iso: str) -> str:
    """Draw one map from its week's numbers: SVG text."""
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
    return mapdraw.draw({"band": SECTIONS[section][1], "title": title, "question": question, "summary": nums["summary"],
                  "panels": panels, "keys": keys,
                  "note": f'{nums["note"]} Data as of Monday {_long(monday_iso)}; the maps are redrawn weekly.'},
                 theme)


def figure(key: str, nums: dict, monday_iso: str) -> str:
    """One map, light and dark in one SVG, ready to sit in its page."""
    title = next(m[4] for m in MAPS if m[0] == key)
    return mapdraw.merge(picture(key, nums, "light", monday_iso), picture(key, nums, "dark", monday_iso), key,
                         escape(f'{title}. {nums["summary"]}', quote=True))


# --- the page -----------------------------------------------------------------------------------------------------

GLOBE = "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"
_JS = """<script>(()=>{const figs=[...document.querySelectorAll('.mp')],btns=[...document.querySelectorAll('.mp-pick a')];
function show(){let k=location.hash.slice(1);if(!figs.some(f=>f.id==='m-'+k))k=figs[0].id.slice(2);
figs.forEach(f=>f.hidden=f.id!=='m-'+k);btns.forEach(b=>b.setAttribute('aria-pressed',b.hash==='#'+k))}
addEventListener('hashchange',show);show()})()</script>"""

# each section's maps page: its question on the header band
QUESTIONS = {"reg": "Where in the world are AI rules being written, enforced and tested in court?",
             "tool": "Where in the world are AI models built, and where are they held back?",
             "news": "Where in the world is AI money going, and where is AI going wrong?",
             "research": "Where in the world does AI research come from?",
             "policy": "Where in the world are governments signing, consulting on, using and fighting over AI?",
             "infra": "Where in the world are AI data centres, their power and their chips?"}


def button(key: str) -> str:
    """A map's button: its title without "around the world"."""
    title = next(m[4] for m in MAPS if m[0] == key)
    return title.removesuffix(" around the world")


def section_path(sec: str) -> str:
    return f"{PATH}{SECTIONS[sec][2]}/"


def body(sec: str, week: dict, svgs: dict[str, str]) -> str:
    """One section's maps page: a button for each of its features that has a map, the picked map below, its SVG
    (`svgs`, by map) in the page itself."""
    name, colour, slug = SECTIONS[sec]
    own = [m for m in MAPS if m[1] == sec]
    figs = []
    for k, _, path, feat, _, _, _ in own:
        figs.append(f'<figure class="mp" id="m-{k}">{svgs[k]}<figcaption>'
                    f'<a class="mp-go" href="/{path}">Open {escape(feat)}</a></figcaption></figure>')
    # each button names the page itself: the pages' <base href="/"> would send a bare #key to the front page
    pick = ("" if len(own) == 1 else f'<nav class="mp-pick" style="--f:{colour}" aria-label="Pick a map">'
            + "".join(f'<a href="/{section_path(sec)}#{k}">{escape(button(k))}</a>' for k, *_ in own) + "</nav>")
    intro = ("Where it happens, on a world map." if len(own) == 1 else
             f"{escape(name)}, where it happens, on world maps. Pick one to see its map.")
    head = pages.band(sec, GLOBE, "", f"{name} maps", QUESTIONS[sec], intro)
    head = head.replace('<img class="fh-art" src="" alt="" aria-hidden="true">', "")
    return '<div class="mpg">\n' + head + pick + "\n" + "\n".join(figs) + "\n</div>\n" + _JS


# maps/ itself: the old address that held every section's maps; its links (maps/#regulation) go to that section's page
_OLD = ("<!doctype html><meta charset=\"utf-8\"><title>Maps · Pulse Central</title><meta name=\"robots\" content=\"noindex\">"
        "<script>const s={%s};location.replace('/%s'+(s[location.hash.slice(1)]||'%s'))</script>"
        "<p><a href=\"/%s\">See the maps</a></p>")


def build(conn, cards: list[dict], out: Path, today: date) -> list[str]:
    week = week_numbers(conn, cards, today)
    made = []
    for sec, (name, _, slug) in SECTIONS.items():
        own = [m for m in MAPS if m[1] == sec]
        where = out / section_path(sec)
        where.mkdir(parents=True, exist_ok=True)
        svgs = {key: figure(key, week["maps"][key], week["monday"]) for key, *_ in own}
        feats = ", ".join(m[3] for m in own)
        what = f"Pulse Central's {name} features that record a country, each on a world map: {feats}."
        data = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{name} maps",
                "description": what, "url": f"{rss.SITE}{section_path(sec)}"}
        (where / "index.html").write_text(
            pages.page(f"{name} maps · Pulse Central", what, section_path(sec), body(sec, week, svgs), data,
                       pages.frame(conn, len(cards)), ("/", "Back to Pulse Central"),
                       f"Redrawn every week from our own pages' data. These maps show data as of Monday "
                       f"{_long(week['monday'])}."), encoding="utf-8")
        made.append(section_path(sec))
    first = SECTIONS["reg"][2] + "/"
    slugs = ",".join(f'"{slug}":"{slug}/"' for _, _, slug in SECTIONS.values())
    (out / PATH / "index.html").write_text(_OLD % (slugs, PATH, first, section_path("reg")), encoding="utf-8")
    return made
