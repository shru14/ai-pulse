"""glossary/learn/: learn the glossary's words on a cloud of them (owner, 18 Dec 2026). Every word in one cloud, sized by
how many stories used it in the last 3 months (the most-used in the middle), a dot before each in its level's shade.
A word's meaning names the words it builds on: pick a word and lines join it to those (learn first) and to the words
whose meanings use it (learn next), the rest fade, and a panel beside the cloud shows its meaning, each link with the
words of the meaning that make it, and its newest stories.
"""
from __future__ import annotations

import json
import math
import re
from collections import deque
from html import escape

from . import glossary

QUOTE_WORDS = 4  # a link's words: up to 4 either side of the mention, inside its clause
_CUT = ".;:()—,"
# New to AI: the words the empty panel offers first (our pick: each makes the next easier to read).
STARTER = ["Machine learning", "LLM", "Token", "Prompt", "AI agent"]
STORIES = 3  # the panel's newest stories with the word, from its own page's list (the last 3 months)
SIZES = (14, 34)  # a word's size in px: no story, the most stories (square-root scale between)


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


def cloud_order(counts: dict[str, int]) -> list[dict]:
    """Every word, the most-used in the middle of the cloud: from the most stories down, each placed in turn after
    and before the words so far, so the big words sit in its middle rows and the small ones at its edges."""
    ranked = sorted(glossary.ENTRIES, key=lambda e: (-counts.get(e["id"], 0), e["term"].lower()))
    out: deque[dict] = deque()
    for n, e in enumerate(ranked):
        (out.append if n % 2 == 0 else out.appendleft)(e)
    return list(out)


def size(n: int, most: int) -> int:
    lo, hi = SIZES
    return round(lo + (hi - lo) * math.sqrt(n / most)) if most else lo


def body(arrows: list[tuple[str, str, str]], stories: dict[str, list[dict]] | None = None) -> str:
    """The cloud's section: a search, the cloud (each word a link to its page) beside the panel, and the data the panel
    and lines read. `stories`: each word's stories in the last 3 months, newest first (its size, the panel's list)."""
    stories = stories or {}
    counts = {k: len(cs) for k, cs in stories.items()}
    most = max(counts.values(), default=0)
    words = "\n".join(
        f'<a class="gw" href="/glossary/{e["id"]}/" data-w="{e["id"]}" style="font-size:{size(counts.get(e["id"], 0), most)}px">'
        f'<i class="dot l{glossary.LEVELS.index(glossary.difficulty(e))}"></i>{escape(e["term"])}</a>'
        for e in cloud_order(counts))
    data = {"words": [{"id": e["id"], "t": e["term"], "g": e["group"], "l": glossary.LEVELS.index(glossary.difficulty(e)),
                       "d": _first_sentence(e["def"])} for e in glossary.ENTRIES],
            "links": arrows,
            "news": {k: [{"t": c["title"].strip(), "u": c["url"], "s": c.get("source") or "", "d": c["date"]}
                         for c in cs[:STORIES]] for k, cs in stories.items() if cs},
            "start": [e["id"] for t in STARTER for e in glossary.ENTRIES if e["term"] == t]}
    raw = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    options = "".join(f'<option value="{escape(e["term"])}"></option>'
                      for e in sorted(glossary.ENTRIES, key=lambda e: e["term"].lower()))
    key = "".join(f'<span><i class="dot l{k}"></i>{lv}</span>' for k, lv in enumerate(glossary.LEVELS))
    return (
        '<form class="gm-find" role="search" id="gm-find"><label for="gm-q">Which AI word do you want to understand?'
        '</label><div><input id="gm-q" list="gm-words" autocomplete="off" placeholder="Type a word, such as Token">'
        f'<button type="submit">Show me</button></div><datalist id="gm-words">{options}</datalist>'
        '<p class="gm-note" id="gm-note" hidden></p></form>\n'
        f'<p class="gm-key">{key}<span>The bigger the word, the more stories used it in the last 3 months.</span></p>\n'
        '<div class="gm">\n<div class="gm-cloud" id="gm-map"><svg class="gm-lines" id="gm-lines" aria-hidden="true"></svg>\n'
        f'{words}\n</div>\n<aside class="gm-panel" id="gm-panel" aria-live="polite"></aside>\n</div>\n'
        f'<script type="application/json" id="map-data">{raw}</script>\n{SCRIPT}')


# The cloud at work: pick a word (click, search, ?w= in the address) and lines join it to the words its meaning uses
# (learn first, solid) and the words whose meanings use it (learn next, dashed); the rest fade. The panel says why.
SCRIPT = r"""<script>
(() => {
  const D = JSON.parse(document.getElementById("map-data").textContent), LV = ["Easy", "Medium", "Hard"];
  const W = {}, byTerm = {}, uses = {}, usedBy = {};
  D.words.forEach(w => { W[w.id] = w; byTerm[w.t.toLowerCase()] = w.id; uses[w.id] = []; usedBy[w.id] = []; });
  D.links.forEach(([a, b, q]) => { uses[a].push({id: b, q}); usedBy[b].push({id: a, q}); });
  const map = document.getElementById("gm-map"), svg = document.getElementById("gm-lines"), panel = document.getElementById("gm-panel");
  const q = document.getElementById("gm-q"), note = document.getElementById("gm-note"), NS = "http://www.w3.org/2000/svg";
  const pill = {}; map.querySelectorAll("a[data-w]").forEach(a => pill[a.dataset.w] = a);
  const make = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text) x.textContent = text; return x; };
  let picked = null;
  function at(id) {  // a word's box inside the cloud
    const r = pill[id].getBoundingClientRect(), m = map.getBoundingClientRect();
    return {x: r.left - m.left, y: r.top - m.top, w: r.width, h: r.height};
  }
  function edge(b, fx, fy) {  // where the line from (fx, fy) to b's middle meets b's edge
    const cx = b.x + b.w / 2, cy = b.y + b.h / 2, dx = fx - cx, dy = fy - cy;
    const t = Math.min(Math.abs(b.w / 2 / (dx || 1e-9)), Math.abs(b.h / 2 / (dy || 1e-9)));
    return [cx + dx * Math.min(t, 1), cy + dy * Math.min(t, 1)];
  }
  function line(from, to, cls) {  // from the word learned first to the word after it, an arrow at its end
    const a = at(from), b = at(to);
    const [x1, y1] = edge(a, b.x + b.w / 2, b.y + b.h / 2), [x2, y2] = edge(b, a.x + a.w / 2, a.y + a.h / 2);
    const mx = (x1 + x2) / 2 - (y2 - y1) * 0.15, my = (y1 + y2) / 2 + (x2 - x1) * 0.15;  // a slight bend
    const p = document.createElementNS(NS, "path");
    p.setAttribute("d", `M${x1},${y1} Q${mx},${my} ${x2},${y2}`);
    p.setAttribute("class", cls); p.setAttribute("marker-end", "url(#gm-arrow)"); svg.append(p);
  }
  function draw() {
    svg.setAttribute("width", map.clientWidth); svg.setAttribute("height", map.clientHeight);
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
    const intro = make("p", "gm-hint", "Pick any word in the cloud to see its meaning and how it connects to the others.");
    panel.replaceChildren(intro, list("New to AI? Start with", D.start.map(id => item(id, "")), ""));
  }
  function pick(id, scroll) {
    const w = W[id]; if (!w) return;
    picked = id; note.hidden = true; q.value = w.t;
    const near = new Set([id, ...uses[id].map(u => u.id), ...usedBy[id].map(u => u.id)]);
    map.classList.add("on");
    Object.entries(pill).forEach(([k, a]) => { a.classList.toggle("near", near.has(k)); a.classList.toggle("here", k === id); });
    draw();
    const head = make("div", "gm-head"), close = make("button", "gm-x", "Close"); close.type = "button";
    close.addEventListener("click", clear);
    head.append(make("h3", "", w.t), close);
    const tags = make("p", "gm-tags"); tags.append(make("span", `lv l${w.l}`, LV[w.l]), make("span", "gm-grp", w.g));
    const page = make("a", "gm-go", `Read the full ${w.t} page`); page.href = `/glossary/${id}/`;
    panel.replaceChildren(head, tags, make("p", "gm-def", w.d), page,
      list("Learn these first", uses[id].map(u => item(u.id, u.q)), "Nothing first: start with this word."),
      list("Then learn", usedBy[id].map(u => item(u.id, u.q)), "No other word builds on it yet."),
      list("In the news", (D.news[id] || []).map(story), "No story has used it in the last 3 months."));
    history.replaceState(null, "", `${location.pathname}?w=${id}`);
    if (scroll) pill[id].scrollIntoView({behavior: "smooth", block: "center"});
  }
  function clear() {
    picked = null; map.classList.remove("on"); Object.values(pill).forEach(a => a.classList.remove("near", "here"));
    draw(); empty(); q.value = ""; history.replaceState(null, "", location.pathname);
  }
  map.addEventListener("click", ev => {
    const a = ev.target.closest("a[data-w]"); if (!a) return;
    ev.preventDefault(); pick(a.dataset.w, false);
    if (matchMedia("(max-width:900px)").matches) panel.scrollIntoView({behavior: "smooth"});  // a phone: the panel is below
  });
  document.getElementById("gm-find").addEventListener("submit", ev => {
    ev.preventDefault();
    const v = q.value.trim().toLowerCase(); if (!v) return;
    const id = byTerm[v] || D.words.find(w => w.t.toLowerCase().includes(v))?.id;
    if (id) pick(id, true);
    else { note.textContent = "That word isn't in the glossary yet. Try another, or pick one in the cloud."; note.hidden = false; }
  });
  q.addEventListener("change", () => { const id = byTerm[q.value.trim().toLowerCase()]; if (id) pick(id, true); });
  let wide = map.clientWidth;
  addEventListener("resize", () => { if (map.clientWidth !== wide) { wide = map.clientWidth; draw(); } });
  empty();
  const w0 = new URLSearchParams(location.search).get("w"); if (W[w0]) pick(w0, false);
})();
</script>"""
