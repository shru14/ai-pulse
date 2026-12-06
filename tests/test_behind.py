"""Behind the Numbers (behind.py): the words are written by hand, so each figure they use must still be what the
tables give; when a table changes, this fails and the words are corrected."""
import pytest

from aipulse import behind, findings, release_cards


def rel(day, lab, country, weights="Closed", doc=True):
    return {"day": day, "lab": lab, "country": country, "model": f"{lab} {day}", "weights": weights, "url": "https://x/r",
            "safety": {"when": "day" if doc else "none", "url": "https://x/s" if doc else "", "checked": "2026-12-06"}}


def tables(releases):
    return {"releases": list(releases), "docs": [], "stages": []}


@pytest.mark.parametrize("month", sorted(behind.PIECES))
def test_every_figure_in_the_words_is_what_the_tables_give(month):
    t = {"releases": release_cards.rows(), "docs": [], "stages": []}
    got = behind.facts(month, t)
    p = behind.PIECES[month]
    assert {k: got.get(k) for k in p["said"]} == p["said"]
    assert findings._safety_by_country(month, t)["slug"] == p["finding"]  # its finding is still made


def test_lab_table_gives_big_labs_a_row_and_groups_the_rest():
    t = tables([rel("2026-07-0" + str(d), "A", "US") for d in range(1, 5)]
               + [rel("2026-07-0" + str(d), "B", "US", doc=d < 7) for d in range(5, 9)]
               + [rel("2026-08-01", "C", "US", doc=False), rel("2026-08-02", "D", "US")])
    assert behind.labs("2026-08", t) == [("A", 4, 4), ("B", 4, 2), ("2 other US labs", 2, 1)]
    f = behind.facts("2026-08", t)
    assert f["us"] == (7, 10) and f["August"] == (1, 2) and f["launch day"] == (7, 7)

