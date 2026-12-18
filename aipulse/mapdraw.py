"""World maps drawn with pyplot, one look for every map on maps/: the section's colour band with a centred title and
question, a centred summary line, an Equal Earth map with a faint graticule, a key and a note. Light and dark.

Country outlines: Natural Earth 1:110m admin-0 countries (public domain), kept as data/map/countries-110m.json with
coordinates rounded to 0.01°. Fonts: Archivo and Archivo Black (SIL Open Font Licence, data/map/OFL-*.txt), the
site's own, as TTF because pyplot can't read woff2. Nothing here fetches anything.
"""
from __future__ import annotations

import json
import math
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
    return json.loads((DATA / "countries-110m.json").read_text(encoding="utf-8"))


# places too small for the 1:110m outlines: drawn as a dot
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
    return {"body": FontProperties(fname=DATA / "archivo-latin-400-normal.ttf"),
            "semi": FontProperties(fname=DATA / "archivo-latin-600-normal.ttf"),
            "head": FontProperties(fname=DATA / "archivo-black-latin-400-normal.ttf")}


def _map(ax, t: dict, style, labels, hatches) -> None:
    """style(code) -> dict(face, edge, lw, hatch) or None for plain land; labels: (code or (lon, lat), text, dx, dy,
    ha, white); hatches: {code: colour}, a second fact laid over the fill."""
    import matplotlib.patheffects as pe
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
        tx = ax.text(x + dx, y + dy, text, fontproperties=f["semi"], fontsize=9.5, ha=ha, va="center",
                     color="#FFFFFF" if white else t["ink"], zorder=6)
        if not white:
            tx.set_path_effects([pe.withStroke(linewidth=2.6, foreground=t["land"])])


def draw(m: dict, theme: str, path: Path) -> None:
    """One map's picture. m: band (colour), title, question, summary, panels [(subtitle, style, labels, hatches)],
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
    fig.text(.5, fy(.58), m["title"], fontproperties=f["head"], fontsize=21, color="#000000", ha="center", va="center")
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
                    fig.text(fx(left + pw / 2), fy(top + .12), subtitle, fontproperties=f["semi"], fontsize=11,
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
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI, facecolor=t["bg"])
    plt.close(fig)
