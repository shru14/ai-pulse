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
    assert all(m["summary"] for m in week["maps"].values())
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


def test_each_section_has_its_own_maps_page(tmp_path, monkeypatch):
    from aipulse import maps
    drawn = []
    monkeypatch.setattr(maps, "figure", lambda key, nums, monday: drawn.append(key) or f'<svg data-map="{key}"></svg>')
    made = maps.build(_db(tmp_path), [], tmp_path, date(2026, 12, 18))
    assert made == [maps.section_path(sec) for sec in maps.SECTIONS]
    assert sorted(drawn) == sorted(m[0] for m in maps.MAPS)  # one SVG a map, light and dark in it
    for sec, (name, _, slug) in maps.SECTIONS.items():
        page = (tmp_path / "maps" / slug / "index.html").read_text(encoding="utf-8")
        assert f"<h1>{name} maps</h1>" in page and "Monday 14 December 2026" in page
        for key, s, *_ in maps.MAPS:  # only this section's maps, drawn into its folder
            assert (f'id="m-{key}"' in page) == (s == sec), (slug, key)
            if s == sec:  # the map sits in the page: no file of its own, no link to open it alone
                assert f'<figure class="mp" id="m-{key}"><svg data-map="{key}"></svg>' in page
        main = page.split("<main", 1)[1].split("</main>", 1)[0]
        assert ".png" not in main and "<img" not in main
        assert not [f for f in (tmp_path / "maps" / slug).iterdir() if f.name != "index.html"]
        own = [m for m in maps.MAPS if m[1] == sec]
        assert ('class="mp-pick"' in page) == (len(own) > 1)  # a button a feature; none when there is one map
        assert 'class="fh-d"' not in main  # the band holds no intro: it would repeat the question
        if len(own) > 1:  # buttons name the page itself: <base href="/"> sends a bare #key to the front page
            assert f'href="/maps/{slug}/#{own[1][0]}"' in page and 'href="#' not in main
    old = (tmp_path / "maps" / "index.html").read_text(encoding="utf-8")  # maps/#policy still lands on policy
    assert "noindex" in old and '"policy":"policy/"' in old


def test_every_section_has_maps():
    from aipulse import maps
    assert {m[1] for m in maps.MAPS} == set(maps.SECTIONS)
    assert len({maps.button(m[0]) for m in maps.MAPS}) == len(maps.MAPS)  # no two buttons alike


def test_places_named_in_a_line():
    from aipulse import maps
    from aipulse.server import EU_MEMBERS
    got = maps._named("Not licensed in the EU, UK or South Korea")
    assert set(got) == set(EU_MEMBERS) | {"GB", "KR"}
    assert maps._named("A US$ 1.25bn plan") == []  # money, not a place
    assert maps._named("OpenAI's Project Camellia, Georgia, US")[-1] == "US"  # the last place is the country


def test_story_maps_count_the_past_year_only():
    from aipulse import maps
    old = {"category": "news", "date": "2025-01-01", "tags": ["France"], "action": "incident"}
    new = {"category": "news", "date": "2026-11-01", "tags": ["France", "United States"], "action": "incident"}
    nums = maps.incidents(None, [old, new], date(2026, 12, 14))
    assert nums["panels"][0]["fill"] == {"FR": "low", "US": "low"}
    assert "2 countries" in nums["summary"]


def test_one_map_draws_as_one_svg_for_both_themes():
    import re
    from aipulse import maps
    nums = maps.chips(None, [], date(2026, 12, 14))
    svg = maps.figure("chip-rules", nums, "2026-12-14")
    assert svg.startswith('<svg data-map="chip-rules" role="img" aria-label="Who controls the chips.')
    assert svg.count("<svg") == 1 and "<?xml" not in svg and "<metadata" not in svg
    light, dark = re.search(r"\{(--k0:[^}]*)\}:root\[data-theme=dark\][^{]*\{([^}]*)\}", svg).groups()
    assert "--k0:#ffffff" in light and "--k0:#0f1115" in dark  # the page's theme picks the colours
    assert "font: 21px 'Archivo'" in svg and "font: 9.5px 'Archivo'" in svg and "Black" not in svg and " 600 " not in svg  # text stays text
    assert ">United States: 9 rules<" in svg and "paint-order: stroke" in svg  # a label is text with its outline
    ids = re.findall(r' id="([^"]+)"', svg)
    assert ids and all(i.startswith("chip-rules-") for i in ids)  # apart from the other maps' on the page
    assert len(svg) < 300_000  # the 1:50m outlines (19 Dec 2026); about a fifth of that once gzipped


def test_every_place_on_our_lists_is_on_the_map():
    """A place no outline matches would drop off its map and out of its count without a word."""
    from aipulse import court, fines, gov_ai, infra_watch, mapdraw, pacts
    names = ([b[2] for b in infra_watch.BUILDS] + [d[1] for d in infra_watch.DECISIONS]
             + [r[2] for r in list(fines.BANS) + list(fines.FINES)] + [c["where"] for c in court.CASES]
             + [v[2] for v in gov_ai.PLACES.values()] + [o[0] for o in gov_ai.OTHERS]
             + [pacts.SAME.get(raw, raw) for p in pacts.PLEDGES for raw in p[4]])
    bodies = {"African Union Commission", "IFAD"}  # signers that are not countries
    assert {n for n in names if not mapdraw.code(n)} <= bodies
