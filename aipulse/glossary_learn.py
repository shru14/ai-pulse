"""glossary/learn/: a guide to the glossary's words, for readers learning AI (owner, 18 Dec 2026). A word's meaning
names the words it builds on, so those come first: search a word and see what to learn before it, the word, and what
to learn after it, each link with the words of the meaning that makes it. Under the search: a first path for
newcomers, then each topic as steps, easiest first, every word after the words it builds on.
"""
from __future__ import annotations

import json
import re
from html import escape

from . import glossary

QUOTE_WORDS = 4  # a link's words: up to 4 either side of the mention, inside its clause
_CUT = ".;:()—,"
# New to AI: the first ten words, in order (our pick: each makes the next easier to read).
STARTER = ["Machine learning", "Neural network", "LLM", "Token", "Prompt", "Chatbot", "Hallucination", "AI agent",
           "GPU", "Data center"]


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


def _tag(e: dict) -> str:
    lv = glossary.difficulty(e)
    return f'<span class="lv l{glossary.LEVELS.index(lv)}">{lv}</span>'


def _card(e: dict, n: int, by_id: dict, uses: dict[str, list[str]]) -> str:
    """A step: its number, the word (it opens its path), its level, its meaning's first sentence, what it builds on."""
    base = [by_id[u]["term"] for u in uses[e["id"]]]
    return (f'<li class="lc"><span class="lc-n">{n}.</span><div><div class="lc-h">'
            f'<a href="#{e["id"]}" data-word="{e["id"]}">{escape(e["term"])}</a>{_tag(e)}</div>'
            f'<p>{escape(_first_sentence(e["def"]))}</p>'
            + (f'<p class="lc-b">Builds on {escape(", ".join(base))}</p>' if base else "") + '</div></li>')


def body(arrows: list[tuple[str, str, str]]) -> str:
    """The page under its header band: the search and a word's path, the first path, the topics as steps."""
    by_id = {e["id"]: e for e in glossary.ENTRIES}
    uses: dict[str, list[str]] = {e["id"]: [] for e in glossary.ENTRIES}
    used_by: dict[str, int] = {}
    for a, b, _ in arrows:
        uses[a].append(b)
        used_by[b] = used_by.get(b, 0) + 1
    terms = {e["term"]: e for e in glossary.ENTRIES}
    start = "\n".join(_card(terms[t], n, by_id, uses) for n, t in enumerate(STARTER, 1))
    order = {g: steps(g, uses, used_by) for g in glossary.GROUPS}
    tabs, lists = [], []
    for k, group in enumerate(glossary.GROUPS):
        tabs.append(f'<button type="button" role="tab" aria-selected="{"true" if not k else "false"}" '
                    f'aria-controls="topic-{k}" id="tab-{k}">{escape(group)}</button>')
        parts, n = [], 0
        for lv in glossary.LEVELS:  # Easy open; Medium and Hard folded until wanted
            es = [e for e in order[group] if glossary.difficulty(e) == lv]
            if es:
                cards = "\n".join(_card(e, n + m, by_id, uses) for m, e in enumerate(es, 1))
                n += len(es)
                parts.append(f'<details class="llevel"{" open" if lv == "Easy" else ""}><summary>{_tag(es[0])} '
                             f'{len(es)} {"word" if len(es) == 1 else "words"}</summary>\n<ol class="lsteps" start="{n - len(es) + 1}">'
                             f'\n{cards}\n</ol></details>')
        lists.append(f'<div class="ltopic" id="topic-{k}" role="tabpanel" aria-labelledby="tab-{k}"{"" if not k else " hidden"}>'
                     + "\n".join(parts) + "</div>")
    data = {"words": [{"id": e["id"], "t": e["term"], "g": e["group"], "l": glossary.LEVELS.index(glossary.difficulty(e)),
                       "d": _first_sentence(e["def"])} for e in glossary.ENTRIES],
            "links": arrows, "order": {g: [e["id"] for e in es] for g, es in order.items()}}
    raw = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    options = "".join(f'<option value="{escape(e["term"])}"></option>'
                      for e in sorted(glossary.ENTRIES, key=lambda e: e["term"].lower()))
    return (
        '<form class="lfind" role="search" id="lfind"><label for="lq">Which AI word do you want to understand?</label>'
        '<div><input id="lq" list="lwords" autocomplete="off" placeholder="Type a word, such as Token or AI agent">'
        f'<button type="submit">Show me</button></div><datalist id="lwords">{options}</datalist>'
        '<p class="lfind-note" id="lnote" hidden></p></form>\n'
        '<section class="lpath" id="lpath" hidden aria-live="polite"></section>\n'
        '<h2>New to AI? Start here</h2>\n<p class="intro">Ten words, in order. Each one makes the next easier to '
        'read.</p>\n'
        f'<ol class="lsteps start">\n{start}\n</ol>\n'
        '<h2>Learn by topic</h2>\n<p class="intro">Every word on a topic, Easy to Hard, each after the words its meaning '
        'uses. Pick a word to see its path.</p>\n'
        f'<div class="ltabs" role="tablist" aria-label="Topics">{"".join(tabs)}</div>\n'
        + "\n".join(lists) + "\n"
        f'<script type="application/json" id="learn-data">{raw}</script>\n{SCRIPT}')


# A word's path: the words its meaning uses (and theirs, up to two steps back), basics first; the word; the words whose
# meanings use it. A word that neither uses nor is used by another gets its topic's steps either side of it instead.
SCRIPT = r"""<script>
(() => {
  const D = JSON.parse(document.getElementById("learn-data").textContent), LV = ["Easy", "Medium", "Hard"];
  const W = {}; D.words.forEach(w => W[w.id] = w);
  const byTerm = {}; D.words.forEach(w => byTerm[w.t.toLowerCase()] = w.id);
  const uses = {}, usedBy = {}; D.words.forEach(w => { uses[w.id] = []; usedBy[w.id] = []; });
  D.links.forEach(([a, b, q]) => { uses[a].push({id: b, q}); usedBy[b].push({id: a, q}); });
  const box = document.getElementById("lpath"), q = document.getElementById("lq"), note = document.getElementById("lnote");
  const make = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text) x.textContent = text; return x; };
  // the words to learn first: what its meaning uses, then what those use, basics (the furthest back) first
  function before(id) {
    const depth = {}, seen = new Set([id]); let ring = [id];
    for (let d = 1; d <= 2 && ring.length; d++) {
      const next = [];
      ring.forEach(r => uses[r].forEach(u => { if (!seen.has(u.id)) { seen.add(u.id); depth[u.id] = {d, via: r, q: u.q}; next.push(u.id); } }));
      ring = next;
    }
    return Object.keys(depth).sort((a, b) => depth[b].d - depth[a].d || W[a].l - W[b].l).slice(0, 4).map(k => ({id: k, ...depth[k]}));
  }
  function card(id, why, main) {
    const w = W[id], c = make("div", "pc" + (main ? " main" : "")), h = make("div", "pc-h");
    const name = main ? make("h3", "", w.t) : make("button", "", w.t);
    if (!main) { name.type = "button"; name.addEventListener("click", () => go(id)); }
    h.append(name, make("span", `lv l${w.l}`, LV[w.l])); c.append(h, make("p", "", w.d));
    if (why) c.append(make("p", "pc-q", why));
    if (main) { const a = make("a", "pc-go", `Read the full ${w.t} page`); a.href = `/glossary/${id}/`; c.append(a); }
    return c;
  }
  function column(head, items) {
    const col = make("div", "pcol"); col.append(make("h3", "pcol-h", head));
    items.forEach(x => col.append(x)); return col;
  }
  function go(id, scroll = true) {
    const w = W[id]; if (!w) return;
    note.hidden = true; q.value = w.t;
    const first = before(id), next = usedBy[id].slice().sort((a, b) => W[a.id].l - W[b.id].l).slice(0, 4);
    let fhead = "Learn these first", nhead = "Then learn", fc, nc;
    if (first.length || next.length) {
      fc = first.map(f => card(f.id, f.via === id ? `${w.t}'s meaning: “${f.q}”` : `${W[f.via].t}'s meaning: “${f.q}”`));
      nc = next.map(n => card(n.id, `Its meaning: “${n.q}”`));
    } else {  // no word links to it: its topic's steps either side of it
      const order = D.order[w.g], at = order.indexOf(id);
      fhead = `Easier on ${w.g}`; nhead = `Next on ${w.g}`;
      fc = order.slice(Math.max(0, at - 3), at).map(k => card(k, ""));
      nc = order.slice(at + 1, at + 4).map(k => card(k, ""));
    }
    if (!fc.length) fc = [make("p", "pnone", "Nothing first: start with this word.")];
    if (!nc.length) nc = [make("p", "pnone", "No other word builds on it yet.")];
    const head = make("div", "lpath-h"); head.append(make("h2", "", `Your path to ${w.t}`));
    const clear = make("button", "lpath-x", "Close"); clear.type = "button";
    clear.addEventListener("click", () => { box.hidden = true; history.replaceState(null, "", location.pathname); q.value = ""; });
    head.append(clear);
    const flow = make("div", "lflow");
    flow.append(column(fhead, fc), make("div", "larrow", "→"), column("The word", [card(id, "", true)]),
                make("div", "larrow", "→"), column(nhead, nc));
    box.replaceChildren(head, flow); box.hidden = false;
    history.replaceState(null, "", `#${id}`);
    if (scroll) box.scrollIntoView({behavior: "smooth", block: "start"});
  }
  document.getElementById("lfind").addEventListener("submit", ev => {
    ev.preventDefault();
    const v = q.value.trim().toLowerCase(); if (!v) return;
    const id = byTerm[v] || D.words.find(w => w.t.toLowerCase().includes(v))?.id;
    if (id) go(id); else { note.textContent = "That word isn't in the glossary yet. Try another, or pick one below."; note.hidden = false; }
  });
  q.addEventListener("change", () => { const id = byTerm[q.value.trim().toLowerCase()]; if (id) go(id); });
  document.addEventListener("click", ev => {  // a step's word opens its path
    const a = ev.target.closest("a[data-word]"); if (!a) return;
    ev.preventDefault(); go(a.dataset.word);
  });
  const tabs = [...document.querySelectorAll(".ltabs button")];
  tabs.forEach(t => t.addEventListener("click", () => tabs.forEach(x => {
    const on = x === t; x.setAttribute("aria-selected", String(on)); document.getElementById(x.getAttribute("aria-controls")).hidden = !on;
  })));
  const hash = decodeURIComponent(location.hash.slice(1)); if (W[hash]) go(hash, false);
})();
</script>"""
