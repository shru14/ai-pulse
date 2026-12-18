"""maps/: each feature that records a country, on a world map, redrawn weekly."""
import json
from datetime import date


def _db(where):
    from aipulse import store
    return store.connect(where / "t.db")


def test_place_names_become_codes():
    from aipulse import mapdraw
    assert mapdraw.code("United States") == mapdraw.code("US (Pentagon)") == mapdraw.code("California (Attorney General)") == "US"
    assert mapdraw.code("UK") == mapdraw.code("United Kingdom") == "GB"
    assert mapdraw.code("European Union") == mapdraw.code("EU") == "EU"
    assert mapdraw.code("Singapore") == "SG" and "SG" in mapdraw.DOTS  # too small to outline: a dot
    assert mapdraw.code("Atlantis") is None
    assert mapdraw.name("US") == "United States"


def test_numbers_are_kept_for_the_week_and_redone_the_next(tmp_path):
    from aipulse import maps
    conn = _db(tmp_path)
    week = maps.week_numbers(conn, [], date(2026, 12, 18))  # empty: every map still says something
    assert week["week"] == "2026-W51" and week["monday"] == "2026-12-14"
    assert set(week["maps"]) == {m[0] for m in maps.MAPS}
    assert week["maps"]["rule-echoes"]["summary"] == "No AI subject has been taken up by two places or more yet."
    kept = json.loads(conn.execute("SELECT value FROM meta WHERE key = 'maps'").fetchone()[0])
    assert kept == json.loads(json.dumps(week))
    conn.execute("UPDATE meta SET value = ? WHERE key = 'maps'", (json.dumps(kept | {"marker": 1}),))
    assert maps.week_numbers(conn, [], date(2026, 12, 20))["marker"] == 1  # same week: the kept copy
    assert "marker" not in maps.week_numbers(conn, [], date(2026, 12, 21))  # a new week: worked out again


def test_every_fill_has_a_style_and_every_key_a_swatch():
    from aipulse import maps
    week = maps.week_numbers(None, [], date(2026, 12, 18))
    for key, nums in week["maps"].items():
        for p in nums["panels"]:
            styles = maps.palette(p["palette"], "light")
            assert set(p["fill"].values()) <= set(styles), key
        for k in nums["keys"]:
            cells = k[2] if k[0] == "steps" else k[1]
            assert cells and all(len(c) == 2 for c in cells), key


def test_page_has_a_button_per_map_and_each_sections_first(tmp_path, monkeypatch):
    from aipulse import maps
    drawn = []
    monkeypatch.setattr(maps, "picture", lambda key, nums, theme, path, monday: drawn.append((key, theme)))
    assert maps.build(_db(tmp_path), [], tmp_path, date(2026, 12, 18)) == ["maps/"]
    assert len(drawn) == 2 * len(maps.MAPS)  # light and dark
    page = (tmp_path / "maps" / "index.html").read_text(encoding="utf-8")
    for key, *_ in maps.MAPS:
        assert f'href="#{key}"' in page and f'id="m-{key}"' in page and f'src="/maps/{key}-dark.png"' in page
    assert '"regulation":"ai-rules"' in page and '"infrastructure":"data-centres"' in page  # the front page's buttons
    assert "Monday 14 December 2026" in page


def test_one_map_draws(tmp_path):
    from aipulse import maps
    nums = maps.government_ai(None, [], date(2026, 12, 14))
    maps.picture("government-ai-use", nums, "dark", tmp_path / "g.png", "2026-12-14")
    assert (tmp_path / "g.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_every_place_on_our_lists_is_on_the_map():
    """A place no outline matches would drop off its map and out of its count without a word."""
    from aipulse import court, fines, gov_ai, infra_watch, mapdraw, pacts
    names = ([b[2] for b in infra_watch.BUILDS] + [d[1] for d in infra_watch.DECISIONS]
             + [r[2] for r in list(fines.BANS) + list(fines.FINES)] + [c["where"] for c in court.CASES]
             + [v[2] for v in gov_ai.PLACES.values()] + [o[0] for o in gov_ai.OTHERS]
             + [pacts.SAME.get(raw, raw) for p in pacts.PLEDGES for raw in p[4]])
    bodies = {"African Union Commission", "IFAD"}  # signers that are not countries
    assert {n for n in names if not mapdraw.code(n)} <= bodies
