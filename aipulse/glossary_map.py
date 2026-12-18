"""The glossary's word map, at the top of glossary/ (owner, 18 Dec 2026): learn the words by moving around a map of them.
Each topic is a row and Easy, Medium and Hard are its columns, so the map reads easiest to hardest, left to right.
A word's meaning names the words it builds on: pick a word and lines join it to those (learn first) and to the words
whose meanings use it (learn next), and a panel beside the map shows its meaning, each link with the words of the
meaning that make it. The map zooms and drags; the search finds a word on it.
"""
from __future__ import annotations

import json
import re
from html import escape

from . import glossary

QUOTE_WORDS = 4  # a link's words: up to 4 either side of the mention, inside its clause
_CUT = ".;:()—,"
# New to AI: the words the empty panel offers first (our pick: each makes the next easier to read).
STARTER = ["Machine learning", "LLM", "Token", "Prompt", "AI agent"]
STORIES = 3  # the panel's newest stories with the word, from its own page's list (the last 3 months)


def quote(text: str, a: int, b: int) -> str:
    """The clause of a meaning around a mention (text[a:b]), at most QUOTE_WORDS words either side: "Meta's open-weight
    model family", "…that takes an AI agent many steps over a…"."""
    left_at = max(text.rfind(c, 0, a) for c in _CUT) + 1
    right_at = min([i for i in (text.find(c, b) for c in _CUT) if i != -1] + [len(text)])
    left, right = text[left_at:a].split(), text[b:right_at].split()
    words = " ".join(left[-QUOTE_WORDS:] + [text[a:b]] + right[:QUOTE_WORDS])
    return ("…" if len(left) > QUOTE_WORDS else "") + words + ("…" if len(right) > QUOTE_WORDS else "")


def links(spans_of) -> list[tuple[str, str, str]]:
    """Every "builds on": (word, the word its meaning uses, the words of the meaning), from `spans_of(entry)`, the
    mentions the word pages link, as (start, end, id). A product or lab name in a meaning is an example, not a
    word to learn first ("LLM … such as Claude"), so names are left out unless the word is a name itself."""
    group = {e["id"]: e["group"] for e in glossary.ENTRIES}
    return [(e["id"], key, quote(e["def"], a, b)) for e in glossary.ENTRIES for a, b, key in spans_of(e)
            if group[key] != "Names" or e["group"] == "Names"]


def _first_sentence(text: str) -> str:
    m = re.match(r"(.+?(?<!e\.g)(?<!i\.e)[.!?])(?=\s+[A-Z\"(]|$)", text)
    return m.group(1) if m else text


def steps(group: str, uses: dict[str, list[str]], used_by: dict[str, int]) -> list[dict]:
    """A topic's words in learning order: Easy, then Medium, then Hard; within a level, each after the words of its
    topic and level it builds on, then the words most others build on first. A loop is broken at its most used word."""
    rank = {lv: n for n, lv in enumerate(glossary.LEVELS)}
    left = [e for e in glossary.ENTRIES if e["group"] == group]
    inside = {e["id"] for e in left}
    done: set[str] = set()
    out = []

    def key(e: dict) -> tuple:
        return -used_by.get(e["id"], 0), e["term"].lower()

    while left:
        lowest = min(rank[glossary.difficulty(e)] for e in left)
        level = [e for e in left if rank[glossary.difficulty(e)] == lowest]
        same = {e["id"] for e in level}
        ready = [e for e in level if all(u in done or u not in inside or u not in same for u in uses[e["id"]])]
        e = min(ready or level, key=key)
        out.append(e)
        done.add(e["id"])
        left.remove(e)
    return out


def body(arrows: list[tuple[str, str, str]], stories: dict[str, list[dict]] | None = None) -> str:
    """The map's section: a search, the map (a row per topic, a column per level, each word a link to its page) beside
    the panel, and the data the panel and lines read. `stories`: each word's newest stories (cards), which the panel
    lists so a reader sees the word where it came up in the news."""
    stories = stories or {}
    uses: dict[str, list[str]] = {e["id"]: [] for e in glossary.ENTRIES}
    used_by: dict[str, int] = {}
    for a, b, _ in arrows:
        uses[a].append(b)
        used_by[b] = used_by.get(b, 0) + 1
    rows = []
    for group in glossary.GROUPS:
        order = steps(group, uses, used_by)
        cells = []
        for k, lv in enumerate(glossary.LEVELS):
            words = "".join(f'<a class="gw l{k}" href="/glossary/{e["id"]}/" data-w="{e["id"]}">{escape(e["term"])}</a>'
                            for e in order if glossary.difficulty(e) == lv)
            cells.append(f'<div class="gm-cell"><span class="gm-lv">{lv}</span>{words}</div>')
        rows.append(f'<div class="gm-row"><h3 class="gm-topic">{escape(group)}</h3><div class="gm-cells">{"".join(cells)}'
                    '</div></div>')
    data = {"words": [{"id": e["id"], "t": e["term"], "l": glossary.LEVELS.index(glossary.difficulty(e)),
                       "d": _first_sentence(e["def"])} for e in glossary.ENTRIES],
            "links": arrows,
            "news": {k: [{"t": c["title"].strip(), "u": c["url"], "s": c.get("source") or "", "d": c["date"]} for c in cs[:STORIES]]
                     for k, cs in stories.items() if cs},
            "start": [e["id"] for t in STARTER for e in glossary.ENTRIES if e["term"] == t]}
    raw = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    options = "".join(f'<option value="{escape(e["term"])}"></option>'
                      for e in sorted(glossary.ENTRIES, key=lambda e: e["term"].lower()))
    return (
        '<form class="gm-find" role="search" id="gm-find"><label for="gm-q">Which AI word do you want to understand?'
        '</label><div><input id="gm-q" list="gm-words" autocomplete="off" placeholder="Type a word, such as Token">'
        f'<button type="submit">Show me</button></div><datalist id="gm-words">{options}</datalist>'
        '<p class="gm-note" id="gm-note" hidden></p></form>\n'
        '<div class="gm">\n<div class="gm-box-wrap"><div class="gm-zoom" role="group" aria-label="Zoom the map">'
        '<button type="button" data-z="out" aria-label="Zoom out">−</button>'
        '<button type="button" data-z="in" aria-label="Zoom in">+</button>'
        '<button type="button" data-z="fit">Whole map</button></div>\n'
        '<div class="gm-box" id="gm-box"><div class="gm-stage" id="gm-stage"><div class="gm-map" id="gm-map">'
        '<svg class="gm-lines" id="gm-lines" aria-hidden="true"></svg>\n' + "\n".join(rows) + '</div></div></div></div>\n'
        '<aside class="gm-panel" id="gm-panel" aria-live="polite"></aside>\n</div>\n'
        f'<script type="application/json" id="map-data">{raw}</script>\n{SCRIPT}')


# The map at work: pick a word (click, search, ?w= in the address) and it lights up with lines to the words its meaning
# uses (learn first) and the words whose meanings use it (learn next); the rest fade. The panel says why each is linked.
SCRIPT = r"""<script>
(() => {
  const D = JSON.parse(document.getElementById("map-data").textContent), LV = ["Easy", "Medium", "Hard"];
  const W = {}, byTerm = {}, uses = {}, usedBy = {};
  D.words.forEach(w => { W[w.id] = w; byTerm[w.t.toLowerCase()] = w.id; uses[w.id] = []; usedBy[w.id] = []; });
  D.links.forEach(([a, b, q]) => { uses[a].push({id: b, q}); usedBy[b].push({id: a, q}); });
  const box = document.getElementById("gm-box"), stage = document.getElementById("gm-stage"), map = document.getElementById("gm-map");
  const svg = document.getElementById("gm-lines"), panel = document.getElementById("gm-panel");
  const q = document.getElementById("gm-q"), note = document.getElementById("gm-note"), NS = "http://www.w3.org/2000/svg";
  const pill = {}; map.querySelectorAll("a[data-w]").forEach(a => pill[a.dataset.w] = a);
  const make = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text) x.textContent = text; return x; };
  let scale = 1, picked = null;
  // zoom: the map keeps its own size and is scaled; the stage takes the scaled size so the box scrolls over it
  function zoom(s, cx, cy) {
    const old = scale; scale = Math.min(1.6, Math.max(0.15, s));
    cx = cx ?? box.clientWidth / 2; cy = cy ?? box.clientHeight / 2;
    const mx = (box.scrollLeft + cx) / old, my = (box.scrollTop + cy) / old;
    map.style.transform = `scale(${scale})`;
    stage.style.width = map.offsetWidth * scale + "px"; stage.style.height = map.offsetHeight * scale + "px";
    box.scrollLeft = mx * scale - cx; box.scrollTop = my * scale - cy;
  }
  // the map spreads over the whole box (at least 760px, its words then wrap less); a phone opens it at 0.6 (drag to
  // move); Whole map shows all of it
  const spread = () => { map.style.width = Math.max(760, box.clientWidth) + "px"; };
  const fit = () => { spread(); zoom(Math.min(1, Math.max(0.6, box.clientWidth / map.offsetWidth)), 0, 0); draw(); };
  const whole = () => zoom(Math.min(box.clientWidth / map.offsetWidth, box.clientHeight / map.offsetHeight), 0, 0);
  document.querySelectorAll(".gm-zoom button").forEach(b => b.addEventListener("click", () =>
    b.dataset.z === "fit" ? whole() : zoom(scale * (b.dataset.z === "in" ? 1.25 : 0.8))));
  // drag the map to move around it (a click on a word still picks it)
  let drag = null, moved = false;
  box.addEventListener("pointerdown", ev => { if (ev.button) return; drag = {x: ev.clientX, y: ev.clientY, l: box.scrollLeft, t: box.scrollTop}; moved = false; });
  addEventListener("pointermove", ev => {
    if (!drag) return; const dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
    if (Math.abs(dx) + Math.abs(dy) > 4) { moved = true; box.classList.add("dragging"); }
    if (moved) { box.scrollLeft = drag.l - dx; box.scrollTop = drag.t - dy; }
  });
  addEventListener("pointerup", () => { drag = null; box.classList.remove("dragging"); });
  // a word's place on the unscaled map
  function at(id) {
    const r = pill[id].getBoundingClientRect(), m = map.getBoundingClientRect();
    return {x: (r.left - m.left) / scale, y: (r.top - m.top) / scale, w: r.width / scale, h: r.height / scale};
  }
  function line(from, to, cls) {  // from the word learned first to the word after it, an arrow at its end
    const a = at(from), b = at(to), ac = a.x + a.w / 2, bc = b.x + b.w / 2;
    let x1, x2; const y1 = a.y + a.h / 2, y2 = b.y + b.h / 2;
    if (Math.abs(ac - bc) < (a.w + b.w) / 2) { x1 = ac; x2 = bc; } else if (ac < bc) { x1 = a.x + a.w; x2 = b.x; } else { x1 = a.x; x2 = b.x + b.w; }
    const p = document.createElementNS(NS, "path"), bend = Math.max(30, Math.abs(x2 - x1) / 2) * (x2 >= x1 ? 1 : -1);
    p.setAttribute("d", `M${x1},${y1} C${x1 + bend},${y1} ${x2 - bend},${y2} ${x2},${y2}`);
    p.setAttribute("class", cls); p.setAttribute("marker-end", "url(#gm-arrow)"); svg.append(p);
  }
  function draw() {
    svg.setAttribute("width", map.offsetWidth); svg.setAttribute("height", map.offsetHeight);
    svg.innerHTML = '<defs><marker id="gm-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L8,4 L0,8 z"/></marker></defs>';
    if (!picked) return;
    uses[picked].forEach(u => line(u.id, picked, "first"));
    usedBy[picked].forEach(u => line(picked, u.id, "next"));
  }
  function item(id, why) {
    const li = make("li"), b = make("button", "", W[id].t); b.type = "button";
    b.addEventListener("click", () => pick(id, true)); li.append(b, make("span", `lv l${W[id].l}`, LV[W[id].l]));
    if (why) li.append(make("p", "", `“${why}”`)); return li;
  }
  function story(c) {  // a story that uses the word: its headline (to the story), its outlet and day
    const li = make("li", "gm-story"), a = make("a", "", c.t); a.href = c.u; a.rel = "noopener";
    const d = new Date(c.d + "T12:00:00Z").toLocaleDateString("en-GB", {day: "numeric", month: "short", timeZone: "UTC"});
    li.append(a, make("p", "", [c.s, d].filter(Boolean).join(" · "))); return li;
  }
  function list(head, items, none) {
    const part = make("div", "gm-part"); part.append(make("h4", "", head));
    if (items.length) { const ul = make("ul"); items.forEach(x => ul.append(x)); part.append(ul); } else part.append(make("p", "gm-none", none));
    return part;
  }
  function empty() {
    const intro = make("p", "gm-hint", "Pick any word on the map to see its meaning and how it connects to the others.");
    panel.replaceChildren(intro, list("New to AI? Start with", D.start.map(id => item(id, "")), ""));
  }
  function pick(id, centre) {
    const w = W[id]; if (!w) return;
    picked = id; note.hidden = true; q.value = w.t;
    const near = new Set([id, ...uses[id].map(u => u.id), ...usedBy[id].map(u => u.id)]);
    map.classList.add("on");
    Object.entries(pill).forEach(([k, a]) => { a.classList.toggle("near", near.has(k)); a.classList.toggle("here", k === id); });
    draw();
    const head = make("div", "gm-head"), close = make("button", "gm-x", "Close"); close.type = "button";
    close.addEventListener("click", clear);
    head.append(make("h3", "", w.t), close);
    const page = make("a", "gm-go", `Read the full ${w.t} page`); page.href = `/glossary/${id}/`;
    panel.replaceChildren(head, make("span", `lv l${w.l}`, LV[w.l]), make("p", "gm-def", w.d), page,
      list("Learn these first", uses[id].map(u => item(u.id, u.q)), "Nothing first: start with this word."),
      list("Then learn", usedBy[id].map(u => item(u.id, u.q)), "No other word builds on it yet."),
      list("In the news", (D.news[id] || []).map(story), "No story has used it in the last 3 months."));
    history.replaceState(null, "", `${location.pathname}?w=${id}`);
    if (centre) {
      const p = at(id);
      box.scrollTo({left: (p.x + p.w / 2) * scale - box.clientWidth / 2, top: (p.y + p.h / 2) * scale - box.clientHeight / 2, behavior: "smooth"});
    }
  }
  function clear() {
    picked = null; map.classList.remove("on"); Object.values(pill).forEach(a => a.classList.remove("near", "here"));
    draw(); empty(); q.value = ""; history.replaceState(null, "", location.pathname);
  }
  map.addEventListener("click", ev => {
    const a = ev.target.closest("a[data-w]"); if (!a) return;
    ev.preventDefault(); if (!moved) pick(a.dataset.w, false);
  });
  document.getElementById("gm-find").addEventListener("submit", ev => {
    ev.preventDefault();
    const v = q.value.trim().toLowerCase(); if (!v) return;
    const id = byTerm[v] || D.words.find(w => w.t.toLowerCase().includes(v))?.id;
    if (id) { pick(id, true); document.getElementById("gm-find").scrollIntoView({behavior: "smooth"}); }
    else { note.textContent = "That word isn't in the glossary yet. Try another, or pick one on the map."; note.hidden = false; }
  });
  q.addEventListener("change", () => { const id = byTerm[q.value.trim().toLowerCase()]; if (id) pick(id, true); });
  let wide = box.clientWidth;
  addEventListener("resize", () => { if (box.clientWidth !== wide) { wide = box.clientWidth; fit(); } });
  fit(); empty();
  const w0 = new URLSearchParams(location.search).get("w"); if (W[w0]) pick(w0, true);
})();
</script>"""
