"""Findings (findings.py): numbers from the hand-checked tables, made only when their counts are there."""
from aipulse import findings


def rel(day, lab, country, weights="Closed", doc=True):
    return {"day": day, "lab": lab, "country": country, "model": f"{lab} {day}", "weights": weights, "url": "https://x/r",
            "safety": {"when": "day" if doc else "none", "url": "https://x/s" if doc else "", "checked": "2026-12-06"}}


def doc(day, kind="card", risks=()):
    return {"date": day, "by": "Lab", "kind": kind, "title": f"Doc {day}", "url": "https://x/d", "risks": risks}


def tables(releases=(), docs=(), stages=()):
    return {"releases": list(releases), "docs": list(docs), "stages": list(stages)}


def test_safety_by_country_needs_both_countries_and_says_none():
    t = tables([rel("2026-07-02", "A", "US"), rel("2026-07-09", "B", "US", doc=False), rel("2026-08-01", "C", "US"),
                rel("2026-07-03", "D", "China", doc=False), rel("2026-08-04", "E", "China", doc=False)])
    f = findings._safety_by_country("2026-08", t)
    assert f["big"] == "0 of 2" and "Chinese" in f["small"]
    assert "<mark>2 of 3</mark>" in f["head"] and "Chinese labs published none." in f["head"]
    assert f["why"] == "In August, 1 of 1 US releases did; none of the 1 from China did."
    assert len(f["rows"]) == 5
    assert findings._safety_by_country("2026-06", t) is None  # before Release cards start
    assert findings._safety_by_country("2026-07", tables(t["releases"][:2])) is None  # no Chinese release: no comparison


def test_open_weights_compares_with_the_month_before():
    t = tables([rel("2026-07-01", "A", "US", "Open"), rel("2026-07-02", "B", "US", "Open"), rel("2026-07-03", "C", "US"),
                rel("2026-08-01", "D", "US", "Weights only"), rel("2026-08-02", "E", "US"), rel("2026-08-03", "F", "US"),
                rel("2026-08-04", "G", "US")])
    f = findings._open_weights("2026-08", t)
    assert f["big"] == "1 of 4" and f["head"].startswith("Down from <mark>2 of 3 in July</mark>")
    assert findings._open_weights("2026-07", t) is None  # nothing before it to compare with


def test_safety_count_ranks_the_month_and_names_the_kind_that_led():
    t = tables(docs=[doc("2026-01-05")] * 2 + [doc("2026-02-05")] * 5 + [doc("2026-03-05", "eval")] * 3)
    f = findings._safety_count("2026-03", t)
    assert f["big"] == "3" and "second-busiest month of 2026" in f["head"] and "February’s 5" in f["head"]
    assert "Evaluations led, with 3." in f["head"]
    assert findings._safety_count("2026-01", t) is None  # one month: nothing to compare


def test_risk_finding_needs_enough_documents_and_a_rise():
    before = [doc("2026-01-05", risks=("cyber",))] * 5
    now = [doc("2026-02-05", risks=("cbrn",))] * 4 + [doc("2026-02-06", risks=("cyber",))]
    f = findings._risk("2026-02", tables(docs=before + now))
    assert f["slug"] == "risk-cbrn" and f["big"] == "4 of 5" and "<mark>0 of 5</mark>" in f["head"]
    assert findings._risk("2026-02", tables(docs=before + now[:3])) is None  # too few documents that month


def test_month_findings_keep_the_order_and_a_citation():
    t = tables(docs=[doc("2026-01-05")] * 2 + [doc("2026-02-05")] * 5)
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
