"""Findings (findings.py): numbers from the hand-checked tables, made only when their counts are there."""
from aipulse import findings


def rel(day, lab, country, weights="Closed", doc=True):
    return {"day": day, "lab": lab, "country": country, "model": f"{lab} {day}", "weights": weights, "url": "https://x/r",
            "safety": {"when": "day" if doc else "none", "url": "https://x/s" if doc else "", "checked": "2026-12-06"}}


def doc(day, kind="card", risks=()):
    return {"date": day, "by": "Lab", "kind": kind, "title": f"Doc {day}", "url": "https://x/d", "risks": risks}


def tables(releases=(), docs=(), stages=()):
    return {"releases": list(releases), "docs": list(docs), "stages": list(stages)}


def test_safety_by_country_counts_its_own_month_only():
    t = tables([rel("2026-07-02", "A", "US"), rel("2026-08-09", "B", "US", doc=False), rel("2026-08-01", "C", "US"),
                rel("2026-07-03", "D", "China"), rel("2026-08-04", "E", "China", doc=False),
                rel("2026-08-05", "F", "China", doc=False)])
    f = findings._safety_by_country("2026-08", t)
    assert f["big"] == "1 of 2" and f["small"] == "major US model releases in August came with a safety document"
    assert f["head"] == "From <mark>C</mark>." and "none" not in f["head"]
    assert len(f["rows"]) == 4 and "July" not in f["chart"] and ">1 of 2<" in f["chart"]
    assert findings._safety_by_country("2026-07", t) is None  # one Chinese release that month: no comparison


def test_open_weights_counts_its_own_month_only():
    t = tables([rel("2026-07-01", "A", "US", "Open"), rel("2026-08-01", "D", "US", "Weights only"), rel("2026-08-02", "E", "US"),
                rel("2026-08-03", "F", "China", "Open"), rel("2026-08-04", "G", "China")])
    f = findings._open_weights("2026-08", t)
    assert f["big"] == "2 of 4" and f["head"] == "US labs 1 of 2, Chinese labs 1 of 2." and len(f["rows"]) == 4
    assert findings._open_weights("2026-07", t) is None  # too few releases that month


def test_safety_count_names_the_kind_that_led_and_who_published():
    t = tables(docs=[doc("2026-02-05")] * 5 + [doc("2026-03-05", "eval")] * 3 + [doc("2026-03-06")])
    f = findings._safety_count("2026-03", t)
    assert f["big"] == "4" and f["head"].startswith("<mark>Evaluations</mark> led, with 3.") and "February" not in f["head"]
    assert findings._safety_count("2026-04", t) is None  # nothing that month


def test_risk_finding_names_the_risk_looked_at_most():
    now = [doc("2026-02-05", risks=("cbrn",))] * 4 + [doc("2026-02-06", risks=("cyber",))]
    f = findings._risk("2026-02", tables(docs=now))
    assert f["slug"] == "risk-cbrn" and f["big"] == "4 of 5" and f["head"].startswith("<mark>The risk they looked at most</mark>")
    assert findings._risk("2026-02", tables(docs=now[:3])) is None  # too few documents that month


def test_month_findings_keep_the_order_and_a_citation():
    t = tables(docs=[doc("2026-02-05")] * 2)
    fs = findings.month_findings("2026-02", t)
    assert [f["slug"] for f in fs] == ["safety-documents"]
    assert fs[0]["cite"].startswith('Pulse Central (2026). "AI safety documents') and fs[0]["path"] == "findings/2026-02/safety-documents/"
    assert findings.month_findings("2026-01", t) == []  # no finding rather than a weak one


def test_record_counts_what_happened():
    t = tables([rel("2026-08-01", "A", "US", "Open"), rel("2026-08-02", "A", "China")], [doc("2026-08-03")],
               [{"key": "k", "place": "US", "title": "t", "url": "u", "stage": "introduced", "date": "2026-08-04"}])
    boxes = findings.record("2026-08", t)
    assert [b["title"] for b in boxes] == ["Major model releases", "Bill and law stages", "Safety documents"]
    assert boxes[0]["sub"] == "1 from US labs, 1 from Chinese labs" and ("Most releases", "A, 2") in boxes[0]["rows"]
    assert boxes[1]["rows"] == [("Introduced", "US 1")]
    assert findings.record("2026-06", t) == []
