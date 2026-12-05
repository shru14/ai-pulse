"""Each topic's tree across the site: the topic, our six sections, their four features each, and the rows in each
feature that belong to the story. Built after every feature page, from those pages' own rows (no new data): a row
joins when the topic's own word rule (topics.TOPICS) finds it, the same rule that decides its stories."""
from __future__ import annotations

import re
from html import escape
from html.parser import HTMLParser
from pathlib import Path

from . import topics

# The six sections in the menu's order, with their four features each (the front page's Features rows)
SECTIONS = (
    ("reg", "Regulation", (("rule-echoes/", "Rule echoes"), ("harm-to-rule/", "Harm → rule"),
                           ("ai-in-court/", "AI in court"), ("ai-fines-and-bans/", "AI fines and bans"))),
    ("news", "Industry", (("promises/", "Promised vs shipped"), ("jobs-blamed-on-ai/", "Jobs blamed on AI"),
                          ("who-owns-a-piece-of-whom/", "AI money"), ("ai-buyouts/", "AI buyouts"))),
    ("tool", "Releases", (("models-being-retired/", "Models being retired"), ("release-cards/", "Release cards"),
                          ("lab-timelines/", "Lab timelines"), ("model-economy/", "The model economy"))),
    ("policy", "Policy", (("ai-safety-hub/", "AI safety hub"), ("ai-consultations/", "AI consultations"),
                          ("ai-pacts-and-orders/", "AI pacts and orders"),
                          ("government-ai-use/", "What governments use AI for"))),
    ("research", "Research", (("papers-in-the-news/", "Papers that made the news"),
                              ("new-tests-for-ai/", "New tests for AI"),
                              ("compute-behind-notable-models/", "Compute behind notable models"),
                              ("who-publishes-ai-research/", "Who publishes AI research"))),
    ("infra", "Infra", (("data-centre-builds/", "Data-centre builds"), ("who-powers-ai/", "Who powers AI"),
                        ("pushback-and-permits/", "Pushback & permits"), ("chip-export-rules/", "Chip export rules"))),
)
SHOWN = 6  # rows a feature lists on a topic's page; the rest wait on the feature's own page
MARK = "<!--tree-->"  # where topics.build leaves room for the tree on each topic page
_ROW = {"tr", "li", "details", "article"}
_SKIP = {"script", "style", "header", "footer", "nav", "summary"}  # summary: a folded block's heading, not a row
_VOID = {"br", "img", "input", "meta", "link", "hr", "source", "wbr", "col", "area", "base", "embed", "param", "track"}


class _Rows(HTMLParser):
    """A feature page's data rows: each table row, list item or folded block that cites a source (a link off our
    site) and holds no smaller row of its own, with its text, its first source link and the nearest id to jump to."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[dict] = []  # open row elements
        self.ids: list[str | None] = []  # every open element's id, for the nearest one
        self.tags: list[str] = []
        self.skip = 0
        self.rows: list[dict] = []

    def handle_starttag(self, tag, attrs):
        if tag in _VOID:
            return
        a = dict(attrs)
        self.tags.append(tag)
        self.ids.append(a.get("id"))
        if tag in _SKIP:
            self.skip += 1
        if tag == "a" and self.stack:
            href = a.get("href") or ""
            if href.startswith("http") and "projectaipulse.com" not in href:
                for r in self.stack:
                    r.setdefault("src", href)
        if tag in _ROW:
            self.stack.append({"tag": tag, "text": [], "id": next((i for i in reversed(self.ids) if i), None),
                               "depth": len(self.tags), "inner": False})

    def handle_endtag(self, tag):
        if tag in _VOID or tag not in self.tags:
            return
        while self.tags:  # close what was left open inside it too
            t = self.tags.pop()
            self.ids.pop()
            if t in _SKIP:
                self.skip -= 1
            if self.stack and self.stack[-1]["depth"] == len(self.tags) + 1:
                r = self.stack.pop()
                if r.get("src") and not r["inner"]:
                    self.rows.append({"text": " ".join(" ".join(r["text"]).replace("▾", " ").split()), "src": r["src"], "id": r["id"]})
                if r.get("src") and self.stack:
                    self.stack[-1]["inner"] = True  # a row inside it is the row; it is only the frame
            if t == tag:
                break

    def handle_data(self, data):
        if self.stack and not self.skip:
            for r in self.stack:
                r["text"].append(data)


def rows(html: str) -> list[dict]:
    """The page's data rows, in the order it shows them."""
    p = _Rows()
    p.feed(html)
    return p.rows


def _main(html: str) -> str:
    """The page's own content, without the site's frame around it."""
    m = re.search(r"<main\b.*?</main>", html, re.S)
    return m.group(0) if m else html


def found(site: Path) -> dict[str, dict[str, list[dict]]]:
    """For each topic, its rows in each feature: {slug: {feature path: [row, ...]}}."""
    out: dict[str, dict[str, list[dict]]] = {slug: {} for slug in topics.TOPICS}
    for _, _, feats in SECTIONS:
        for path, _ in feats:
            f = site / path / "index.html"
            if not f.exists():
                continue
            seen: set[str] = set()
            for r in rows(_main(f.read_text(encoding="utf-8"))):
                if r["src"] in seen:  # one record shown twice on the page (under two headings): once here
                    continue
                seen.add(r["src"])
                for slug in topics.TOPICS:
                    words, exclude = topics._RULES[slug]
                    if words.search(r["text"]) and not (exclude and exclude.search(r["text"])):
                        out[slug].setdefault(path, []).append(r)
    return out


def _clip(text: str, n: int = 170) -> str:
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


def html(name: str, mine: dict[str, list[dict]]) -> str:
    """The tree, folded until a reader opens it: the topic at the root, each section with rows on the story a
    branch, each feature with rows a leaf with its rows folded inside. Sections and features without any stay out."""
    total = sum(len(v) for v in mine.values())
    if not total:
        return ""
    feats = sum(1 for v in mine.values() if v)
    secs = []
    for stream, label, fl in SECTIONS:
        leaves = []
        for path, fname in fl:
            got = mine.get(path, [])
            if not got:
                continue
            items = "".join(
                f'<li><a href="{escape(r["src"])}" target="_blank" rel="noopener">{escape(_clip(r["text"]))}</a></li>'
                for r in got[:SHOWN])
            more = len(got) - SHOWN
            go = f'/{path}' + (f'#{escape(got[0]["id"])}' if len(got) == 1 and got[0]["id"] else "")
            leaves.append(
                f'<li class="tr-f"><details><summary><span class="tr-fn">{escape(fname)}</span>'
                f'<span class="tr-n">{len(got)}</span></summary><ul class="tr-rows">{items}</ul>'
                f'<a class="tr-go" href="{go}">'
                + (f"See all {len(got)} in {escape(fname)}" if more > 0 else f"Open {escape(fname)}")
                + "</a></details></li>")
        if leaves:
            n_sec = sum(len(mine.get(p, ())) for p, _ in fl)
            secs.append(f'<li class="tr-s" style="--f:var(--f-{stream})"><span class="tr-sn">'
                        f'<i aria-hidden="true"></i>{label}<span class="tr-n">{n_sec}</span></span>'
                        f'<ul class="tr-leaves">{"".join(leaves)}</ul></li>')
    return ('<details class="tree" id="across"><summary class="tr-head"><h2>Across Pulse Central</h2>'
            f'<span class="tr-root"><span>{escape(name)}</span> shows up in {total} row{"s" * (total != 1)} across '
            f'{feats} of our features</span></summary>'
            '<div class="tr-body"><button type="button" class="tr-all" aria-pressed="false">Open all</button>'
            f'<ul class="tr-secs">{"".join(secs)}</ul></div></details>\n' + TREE_JS)


TREE_JS = r"""<script>
document.querySelectorAll(".tree .tr-all").forEach(b => b.addEventListener("click", () => {
  const on = b.getAttribute("aria-pressed") !== "true";
  b.closest(".tree").querySelectorAll(".tr-f details").forEach(d => d.open = on);
  b.setAttribute("aria-pressed", on); b.textContent = on ? "Close all" : "Open all";
}));
</script>"""


def build(site: Path) -> int:
    """Put each topic's tree on its page, where topics.build left room. Returns how many pages got one."""
    done = 0
    for slug, mine in found(site).items():
        f = site / topics.path(slug) / "index.html"
        if not f.exists():
            continue
        page = f.read_text(encoding="utf-8")
        if MARK not in page:
            continue
        tree = html(topics.TOPICS[slug]["name"], mine)
        f.write_text(page.replace(MARK, tree), encoding="utf-8")
        done += bool(tree)
    return done
