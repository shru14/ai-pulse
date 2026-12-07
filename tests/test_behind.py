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


def test_a_piece_counts_its_own_month_only():
    t = tables([rel("2026-07-0" + str(d), "A", "US") for d in range(1, 5)]
               + [rel("2026-08-0" + str(d), "B", "US", doc=d < 3) for d in range(1, 5)]
               + [rel("2026-08-05", "C", "US", doc=False), rel("2026-08-06", "D", "China", doc=False)])
    assert behind.labs("2026-08", t) == [("B", 4, 2), ("C", 1, 0)]
    f = behind.facts("2026-08", t)
    assert f["us"] == (2, 5) and f["china"] == (0, 1) and f["launch day"] == (2, 2) and "A" not in f
    svg = behind.chart("2026-08", t)
    assert svg.count('class="tr"') == 2 and ">2 of 5<small>" in svg and ">0 of 1<small>" in svg and "July" not in svg



def test_the_top_shows_the_pieces_shares_as_rings_in_one_row():
    t = tables([rel("2026-08-01", "A", "US"), rel("2026-08-02", "B", "US", doc=False), rel("2026-08-03", "C", "China", doc=False)])
    top = behind.glance("2026-08", t)
    assert "August at a glance" in top and "1 of 2" in top and "0 of" not in top and top.count('class="bn-rb"') == 3
    assert behind.glance("2026-08", tables([])) == ""
