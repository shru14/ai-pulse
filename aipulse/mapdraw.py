"""World maps drawn with pyplot, one look for every map on maps/: the section's colour band with a centred title and
question, a centred summary line, an Equal Earth map with a faint graticule, a key and a note. Each map is one SVG
written into its page (no file of its own): drawn light and dark, the colours that differ become CSS variables, so
the page's theme picks them. Its text stays text, in the site's own Archivo.

Country outlines: Natural Earth 1:50m admin-0 countries (public domain; owner chose it over 1:110m on 19 Dec 2026 for
sharper coasts), read once from Natural Earth's GeoJSON and kept as data/map/countries-50m.json: each country by its
ISO_A2_EH code ("-" + its NAME without one), outer rings only, simplified (Douglas-Peucker, 0.08°, under a quarter of
a pixel), islands under 0.05 square degrees left out, coordinates rounded to 0.01°, biggest country first so one
inside another (Lesotho, San Marino) is drawn on top. Font: Archivo, regular only (SIL Open Font Licence, data/map/OFL-archivo.txt), the
site's own, as TTF because pyplot can't read woff2. Nothing here fetches anything.
"""
from __future__ import annotations

import json
import io
import math
import re
import textwrap
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "map"

# Equal Earth (Šavrič, Patterson and Jenny, 2018), cropped to 58°S-84°N so Antarctica's empty band is left out
A1, A2, A3, A4, M = 1.340264, -0.081106, 0.000893, 0.003796, math.sqrt(3) / 2
W, PAD = 1000, 6
SOUTH, NORTH = -58, 84


def _ee(lon: float, lat: float) -> tuple[float, float]:
    lam, phi = math.radians(lon), math.radians(lat)
    t = math.asin(M * math.sin(phi))
    t2, t6 = t * t, t ** 6
    x = 2 * math.sqrt(3) * lam * math.cos(t) / (3 * (9 * A4 * t6 * t2 + 7 * A3 * t6 + 3 * A2 * t2 + A1))
    return x, t * (A1 + A2 * t2 + t6 * (A3 + A4 * t2))


_XMAX = _ee(180, 0)[0]
_SCALE = (W - 2 * PAD) / (2 * _XMAX)
_YTOP = _ee(0, NORTH)[1]
H = int((_YTOP - _ee(0, SOUTH)[1]) * _SCALE + 2 * PAD)


def proj(lon: float, lat: float) -> tuple[float, float]:
    """A point in the map's units, y down."""
    x, y = _ee(lon, lat)
    return PAD + (x + _XMAX) * _SCALE, PAD + (_YTOP - y) * _SCALE


@cache
def shapes() -> dict:
    """{ISO 3166 alpha-2 code: {"name", "names", "rings": [[[lon, lat], ...], ...]}}."""
    return json.loads((DATA / "countries-50m.json").read_text(encoding="utf-8"))


# places too small to see as an outline: drawn as a dot
DOTS = {"SG": (103.8, 1.35), "MU": (57.55, -20.2), "BH": (50.55, 26.07), "MT": (14.4, 35.9), "LU": (6.13, 49.8),
        "HK": (114.17, 22.3), "MV": (73.5, 4.2), "SC": (55.45, -4.68), "LI": (9.55, 47.15), "SM": (12.45, 43.94),
        "MC": (7.42, 43.74), "AD": (1.52, 42.5)}
# how our lists spell a place, where the outlines' names differ
ALIAS = {"US": "US", "USA": "US", "United States": "US", "UK": "GB", "United Kingdom": "GB", "South Korea": "KR",
         "Republic of Korea": "KR", "Türkiye": "TR", "Turkey": "TR", "Czech Republic": "CZ", "Czechia": "CZ",
         "Russia": "RU", "Vietnam": "VN", "Viet Nam": "VN", "Singapore": "SG", "Mauritius": "MU", "Bahrain": "BH",
         "Malta": "MT", "Luxembourg": "LU", "Hong Kong": "HK", "California": "US", "Florida": "US", "US states": "US",
         "Moldova": "MD", "North Macedonia": "MK", "Bosnia and Herzegovina": "BA", "Ivory Coast": "CI",
         "Côte d'Ivoire": "CI", "Côte d\u2019Ivoire": "CI", "UAE": "AE", "Maldives": "MV", "Seychelles": "SC",
         "Liechtenstein": "LI", "San Marino": "SM", "Monaco": "MC", "Andorra": "AD", "Cabo Verde": "CV", "Eswatini": "SZ", "Democratic Republic of the Congo": "CD",
         "Republic of the Congo": "CG", "Congo": "CG", "Laos": "LA", "Syria": "SY", "Iran": "IR", "Tanzania": "TZ",
         "Kyrgyzstan": "KG", "Brunei": "BN", "Timor-Leste": "TL", "Holy See": "VA", "Vatican": "VA"}
# a label's spot, where a country's own box centre falls badly (far-flung islands, long coasts)
CENTRE = {"US": (-98, 39), "FR": (2.3, 46.6), "NO": (9, 61), "CA": (-100, 56), "RU": (95, 62), "GB": (-2.2, 53.5),
          "MY": (108, 9), "ID": (114, -2), "NZ": (172, -41), "CL": (-71, -33), "JP": (138, 36), "IT": (12.5, 42.5)}


@cache
def _by_name() -> dict[str, str]:
    return {n: code for code, s in shapes().items() if not code.startswith("-") for n in s["names"]}


def code(name: str) -> str | None:
    """A place as our lists write it ("United States", "US (Pentagon)", "California (Attorney General)") as its
    two-letter code; "EU" for the European Union; None where no outline matches."""
    base = name.split(" (")[0].strip()
    if base in ("EU", "European Union", "the European Union"):
        return "EU"
    return ALIAS.get(base) or _by_name().get(base)


def name(c: str) -> str:
    fixed = {"US": "United States", "SG": "Singapore", "MU": "Mauritius", "EU": "European Union", "HK": "Hong Kong",
             "BH": "Bahrain", "MT": "Malta", "LU": "Luxembourg", "MV": "Maldives", "SC": "Seychelles",
             "LI": "Liechtenstein", "SM": "San Marino", "MC": "Monaco", "AD": "Andorra"}
    return fixed.get(c) or shapes().get(c, {}).get("name", c)


def centre(c: str) -> tuple[float, float]:
    """Where a country's label goes: a fixed spot, else the middle of its biggest outline's box."""
    if c in DOTS:
        return DOTS[c]
    if c in CENTRE:
        return CENTRE[c]
    ring = max(shapes()[c]["rings"], key=len)
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


# --- drawing -------------------------------------------------------------------------------------------------------

THEMES = {
    "light": dict(bg="#FFFFFF", ink="#000000", muted="#3B3B3B", line="#000000", land="#FFFFFF", sea="#F5F8FA",
                  rim="#C8D0D6", grid="#E3E9ED", edge="#B8BEC4"),
    "dark": dict(bg="#0F1115", ink="#F2F2F2", muted="#C9C9C9", line="#F2F2F2", land="#16191F", sea="#0B0D10",
                 rim="#3A404A", grid="#1E232A", edge="#4A505A"),
}
WIDTH, DPI = 10.6, 150  # inches, dots per inch: 1590 px wide


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["hatch.linewidth"] = 1.1
    return plt


@cache
def _fonts():
    from matplotlib.font_manager import FontProperties
    # the file measures the text; family and weight are what the SVG asks the page's fonts for
    # one weight throughout, regular (owner, 19 Dec 2026: decent, not bold)
    return {"body": FontProperties(family="Archivo", weight="normal", fname=DATA / "archivo-latin-400-normal.ttf")}


def _map(ax, t: dict, style, labels, hatches) -> None:
    """style(code) -> dict(face, edge, lw, hatch) or None for plain land; labels: (code or (lon, lat), text, dx, dy,
    ha, white); hatches: {code: colour}, a second fact laid over the fill."""
    from matplotlib.patches import Polygon
    f = _fonts()
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.set_aspect("equal")
    ax.axis("off")
    lats = [la / 2 for la in range(SOUTH * 2, NORTH * 2 + 1)]
    rim = [proj(-180, la) for la in lats] + [proj(180, la) for la in reversed(lats)]
    ax.add_patch(Polygon(rim, closed=True, facecolor=t["sea"], edgecolor=t["rim"], lw=.9, zorder=0))
    for lon in range(-150, 180, 30):
        xs, ys = zip(*[proj(lon, la) for la in lats])
        ax.plot(xs, ys, color=t["grid"], lw=.6, zorder=1)
    for lat in (-30, 0, 30, 60):
        xs, ys = zip(*[proj(lo, lat) for lo in range(-180, 181, 2)])
        ax.plot(xs, ys, color=t["grid"], lw=.6, zorder=1)
    for c, s in shapes().items():
        st = style(c) or {}
        for ring in s["rings"]:
            ax.add_patch(Polygon([proj(*p) for p in ring], closed=True, facecolor=st.get("face", t["land"]),
                                 edgecolor=st.get("edge", t["edge"]), lw=st.get("lw", .45), hatch=st.get("hatch"),
                                 zorder=3 if st else 2, joinstyle="round"))
    for c, colour in (hatches or {}).items():
        for ring in shapes().get(c, {}).get("rings", []):
            ax.add_patch(Polygon([proj(*p) for p in ring], closed=True, facecolor="none", edgecolor=colour, lw=.9,
                                 hatch="////", zorder=4))
    for c, spot in DOTS.items():
        st = style(c)
        if st and not st.get("hatch"):
            x, y = proj(*spot)
            face = st.get("face")
            ax.scatter([x], [y], s=26, color=face if face not in (None, "none") else st.get("edge"),
                       edgecolor=t["bg"], linewidth=1, zorder=5)
    for spot, text, dx, dy, ha, white in labels:
        x, y = proj(*(spot if isinstance(spot, (tuple, list)) else centre(spot)))
        tx = ax.text(x + dx, y + dy, text, fontproperties=f["body"], fontsize=9.5, ha=ha, va="center",
                     color="#FFFFFF" if white else t["ink"], zorder=6)
        if not white:
            tx.set_gid("halo" + t["land"][1:])  # a land-coloured outline round the text, added in the SVG (_slim)


def draw(m: dict, theme: str) -> str:
    """One map's picture as SVG text. m: band (colour), title, question, summary, panels [(subtitle, style, labels, hatches)],
    keys [("steps", title, [(swatch, words)]) or ("swatches", [(swatch, words)])], note. A swatch is a style dict."""
    plt = _plt()
    from matplotlib.patches import FancyBboxPatch, Rectangle
    f, t = _fonts(), THEMES[theme]
    m_in, band_h, gap = .35, .95, .25
    n = len(m["panels"])
    sub = .3 if any(p[0] for p in m["panels"]) else 0
    pw = (WIDTH - 2 * m_in - gap * (n - 1)) / n
    map_h = min(4.6, pw * H / W)
    summary = textwrap.wrap(m["summary"], 118)
    note = textwrap.wrap(m["note"], 150)
    blocks = [("summary", len(summary) * 12.5 / 72 * 1.45 + .2), ("maps", map_h + sub + .05)]
    blocks += [("key", .85 if k[0] == "steps" else .34) for k in m["keys"]]
    blocks.append(("note", len(note) * 9.5 / 72 * 1.45 + .12))
    height = .25 + band_h + gap + sum(h for _, h in blocks) + .3
    fig = plt.figure(figsize=(WIDTH, height), dpi=DPI, facecolor=t["bg"])
    fy = lambda inches: 1 - inches / height  # noqa: E731  (figure y from inches down the page)
    fx = lambda inches: inches / WIDTH  # noqa: E731
    fig.patches.append(FancyBboxPatch((fx(m_in), fy(.25 + band_h)), 1 - 2 * m_in / WIDTH, band_h / height,
                                      boxstyle="round,pad=0,rounding_size=0.006", transform=fig.transFigure,
                                      facecolor=m["band"], edgecolor=t["line"], lw=1.6))
    fig.text(.5, fy(.58), m["title"], fontproperties=f["body"], fontsize=21, color="#000000", ha="center", va="center")
    fig.text(.5, fy(.95), m["question"], fontproperties=f["body"], fontsize=11.5, color="#000000", ha="center",
             va="center")
    top = .25 + band_h + gap
    keys = iter(m["keys"])
    r = fig.canvas.get_renderer()
    for kind, h in blocks:
        if kind == "summary":
            fig.text(.5, fy(top + .1), "\n".join(summary), fontproperties=f["body"], fontsize=12.5, color=t["ink"],
                     ha="center", va="top", ma="center", linespacing=1.45)
        elif kind == "maps":
            for i, (subtitle, style, labels, hatches) in enumerate(m["panels"]):
                left = m_in + i * (pw + gap)
                if subtitle:
                    fig.text(fx(left + pw / 2), fy(top + .12), subtitle, fontproperties=f["body"], fontsize=11,
                             color=t["ink"], ha="center", va="top")
                ax = fig.add_axes([fx(left), fy(top + h), fx(pw), (h - sub) / height])
                ax.set_facecolor("none")
                _map(ax, t, style, labels, hatches)
        elif kind == "key":
            k = next(keys)
            if k[0] == "steps":
                _, title, cells = k
                fig.text(.5, fy(top + .1), title, fontproperties=f["body"], fontsize=10, color=t["muted"],
                         ha="center", va="top")
                cw = 1.05
                x0 = (WIDTH - cw * len(cells)) / 2
                for j, (sw, words) in enumerate(cells):
                    x = x0 + j * cw
                    fig.patches.append(Rectangle((fx(x), fy(top + .48)), fx(cw), .13 / height, transform=fig.transFigure,
                                                 facecolor=sw.get("face", "none"), edgecolor=sw.get("edge", "none"),
                                                 lw=sw.get("lw", 0)))
                    fig.text(fx(x + cw / 2), fy(top + .6), words, fontproperties=f["body"], fontsize=9,
                             color=t["muted"], ha="center", va="top")
            else:
                entries = k[1]
                widths = []
                for _, words in entries:
                    probe = fig.text(0, 0, words, fontproperties=f["body"], fontsize=10)
                    widths.append(probe.get_window_extent(r).width / DPI)
                    probe.remove()
                x = (WIDTH - (sum(.22 + w for w in widths) + .3 * (len(entries) - 1))) / 2
                y = top + .16
                for (sw, words), w in zip(entries, widths):
                    fig.patches.append(Rectangle((fx(x), fy(y + .07)), fx(.15), .15 / height, transform=fig.transFigure,
                                                 facecolor=sw.get("face", "none"),
                                                 edgecolor=sw.get("edge", sw.get("face", "none")), lw=sw.get("lw", 1),
                                                 hatch=sw.get("hatch")))
                    fig.text(fx(x + .22), fy(y), words, fontproperties=f["body"], fontsize=10, color=t["muted"],
                             va="center")
                    x += .22 + w + .3
        else:
            fig.text(.5, fy(top + .06), "\n".join(note), fontproperties=f["body"], fontsize=9.5, color=t["muted"],
                     ha="center", va="top", ma="center", linespacing=1.45)
        top += h
    buf = io.StringIO()
    with plt.rc_context({"svg.fonttype": "none", "svg.hashsalt": "map"}):
        fig.savefig(buf, format="svg", facecolor=t["bg"], metadata={"Date": None})
    plt.close(fig)
    return buf.getvalue()


# --- one SVG for the page: both themes, small ------------------------------------------------------------------------

_THEMED = re.compile(r"(#[0-9a-fA-F]{6}\b|(?<=opacity: )[0-9.]+)")  # what may differ between light and dark


def _n(v: float) -> str:
    """A number as short as it goes: 0.5 -> .5, -0.5 -> -.5, 3.0 -> 3."""
    t = f"{v:.1f}".rstrip("0").rstrip(".")
    return "0" if t in ("-0", "") else t.replace("0.", ".", 1) if t.startswith(("0.", "-0.")) else t


def _round(d: re.Match) -> str:
    """A path's points to 0.1 of a unit (about 0.15 px on the page), each line point written from the last: the
    outlines are most of the file's weight. Rounded first, then differenced, so nothing drifts along a coastline."""
    out, last = [], None
    for cmd, args in re.findall(r"([A-Za-z])([^A-Za-z]*)", d.group(1)):
        pts = [round(float(v), 1) for v in args.split()]
        if cmd == "L" and last and len(pts) == 2:
            dx, dy = round(pts[0] - last[0], 1), round(pts[1] - last[1], 1)
            pair = _n(dx) + ("" if dy < 0 else " ") + _n(dy)
            # after an l, SVG reads more numbers as more l points
            out.append(("" if dx < 0 else " ") + pair if out and out[-1][:1] in "l -.0123456789" else "l" + pair)
        else:
            out.append(cmd + " ".join(_n(v) for v in pts).replace(" -", "-"))
        if len(pts) >= 2:
            last = pts[-2:]
    return 'd="' + "".join(out) + '"'


def _black(e: re.Match) -> str:
    """pyplot leaves out a fill that is black, SVG's default: say it, so light and dark line up colour for colour."""
    tag, attrs, end = e.groups()
    if ' style="' not in attrs:
        return f'<{tag}{attrs} style="fill: #000000"{end}>'
    if "fill:" in attrs.split(' style="', 1)[1].split('"', 1)[0]:
        return e.group()
    attrs = attrs.replace(' style="', ' style="fill: #000000; ', 1)
    return f"<{tag}{attrs}{end}>"


def _slim(svg: str, key: str) -> str:
    svg = svg[svg.index("<svg"):]
    svg = re.sub(r"<metadata>.*?</metadata>", "", svg, flags=re.S)
    svg = re.sub(r'(?<= )d="([^"]*)"', _round, svg)
    svg = re.sub(r">\s+<", "><", svg).strip()
    svg = re.sub(r' transform="rotate\(-0 [^"]*\)"', "", svg)
    svg = re.sub(r' (x|y)="(-?\d+\.\d+)"', lambda v: f' {v.group(1)}="{round(float(v.group(2)), 1)}"', svg)
    svg = re.sub(r"<(path|text|rect|use)\b([^>]*?)(/?)>", _black, svg)
    # a label's outline: SVG strokes the text under its fill, so the label stays text (pyplot's own outline is shapes)
    svg = re.sub(r'<g id="halo([0-9a-fA-F]{6})"><text([^>]*) style="',
                 r'<g><text\2 style="paint-order: stroke; stroke: #\1; stroke-width: 2.6; stroke-linejoin: round; ', svg)
    # ids something points at (clips, hatches, dots) are numbered in order under the map's name: pyplot names them
    # from their colours, so light and dark would differ, and two maps on a page could clash; the rest go
    used = set(re.findall(r'(?:url\(#|href="#)([^)"]+)', svg))
    order: dict[str, int] = {}
    svg = re.sub(r' id="([^"]+)"', lambda i: f' id="{key}-{order.setdefault(i.group(1), len(order))}"'
                 if i.group(1) in used else "", svg)
    return re.sub(r'(url\(#|href="#)([^)"]+)', lambda r: f"{r.group(1)}{key}-{order[r.group(2)]}", svg)


def merge(light: str, dark: str, key: str, label: str) -> str:
    """The light and dark drawings of one map as one inline SVG: what differs is a CSS variable set by the theme.
    `key` keeps its ids apart from the other maps on the page; `label` is what a screen reader says."""
    a, b = _THEMED.split(_slim(light, key)), _THEMED.split(_slim(dark, key))
    if len(a) != len(b) or a[::2] != b[::2]:
        raise ValueError(f"{key}: the light and dark drawings differ in more than colour")
    names: dict[tuple[str, str], str] = {}
    for i in range(1, len(a), 2):
        if a[i] != b[i]:
            a[i] = f"var(--{names.setdefault((a[i], b[i]), f'k{len(names)}')})"
    pick = f'svg[data-map="{key}"]'
    lit = ";".join(f"--{n}:{l}" for (l, _), n in names.items())
    drk = ";".join(f"--{n}:{d}" for (_, d), n in names.items())
    css = (f"{pick}{{{lit}}}:root[data-theme=dark] {pick}{{{drk}}}"
           f"@media (prefers-color-scheme:dark){{:root:not([data-theme=light]) {pick}{{{drk}}}}}")
    svg = "".join(a)
    head = svg[:svg.index(">") + 1]
    head = re.sub(r' (width|height)="[^"]*"', "", head).replace(
        "<svg ", f'<svg data-map="{key}" role="img" aria-label="{label}" ', 1)
    return head + f"<style>{css}</style>" + svg[len(svg[:svg.index('>') + 1]):]
