"""Fetch and parse RSS 2.0 / Atom feeds with the standard library only."""

from __future__ import annotations

import gzip
import html
import json
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit

from . import config

USER_AGENT = "AIPulse/1.0 (+https://github.com/shru14/ai-pulse; personal news reader)"
ROBOT_NAME = "AIPulse"  # the name robots.txt rules are matched against
ATOM = "{http://www.w3.org/2005/Atom}"
DC = "{http://purl.org/dc/elements/1.1/}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"
RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
RSS1 = "{http://purl.org/rss/1.0/}"
GZIP_MAGIC = bytes([0x1F, 0x8B])

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


# Rate limits and temporary server errors are retried; anything else (404, 403, bad XML) fails at once.
RETRY_STATUS = {429, 500, 502, 503, 504}
ATTEMPTS = 3
BACKOFF = 2.0  # seconds before the 2nd attempt; each later wait is 3x longer (2s, 6s)
MAX_WAIT = 60.0


def _retry_after(err: urllib.error.HTTPError) -> float | None:
    value = err.headers.get("Retry-After") if err.headers else None
    try:
        return float(value) if value else None
    except ValueError:
        return None  # an HTTP date; fall back to our own backoff


# ---------- Only what a site allows ----------
# Every request first checks the site's robots.txt, and a URL it disallows is never fetched. The only
# exceptions are official APIs whose published terms allow programmatic use, although their robots.txt
# (written for search crawlers) disallows everything:
#   export.arxiv.org  arXiv's API: https://info.arxiv.org/help/api/tou.html (metadata CC0; at most one
#                     request every 3 seconds, which the arXiv sources' "pause" keeps)
#   www.wikidata.org  Wikidata's API: https://www.mediawiki.org/wiki/API:Etiquette (serial requests with
#                     a descriptive User-Agent)
# and official services with no robots.txt of their own (the request for one is refused):
#   api.congress.gov  the Library of Congress's API (https://api.congress.gov; US government works)
#   cdn.jsdelivr.net  the npm package CDN serving Simple Icons (CC0; https://www.jsdelivr.com/terms)
API_HOSTS = {"export.arxiv.org", "www.wikidata.org", "api.congress.gov", "cdn.jsdelivr.net"}
# and the reverse: sites whose robots.txt allows their pages but whose terms allow only their API. GitHub's policy
# (https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies) allows scraping the
# website only for research or archiving, and says "Scraping does not refer to the collection of information through
# our API": github.com pages are never fetched, api.github.com is (no robots.txt; GITHUB_TOKEN on Actions, so its
# rate limit is the project's own, for the robots.txt check too: without it a shared runner's anonymous limit runs
# out and the 403 would read as "keep out").
API_ONLY = {"github.com"}


class Disallowed(Exception):
    """The site's robots.txt doesn't allow fetching this URL."""


class Robots:
    """A robots.txt read as the standard says (RFC 9309, as Google reads it). Python's urllib.robotparser doesn't:
    it ignores "*" and "$" in paths (The Decoder's "Disallow: */feed/") and applies the first rule that matches,
    not the longest (EIA's "Allow: /" above "Disallow: /rss"). Here the longest matching rule decides, and Allow
    wins a tie; the groups naming our robot apply, or else the "*" groups."""

    def __init__(self) -> None:
        self.groups: list[tuple[list[str], list[tuple[bool, str]]]] = []

    def parse(self, lines) -> None:
        agents: list[str] | None = None
        after_agent = False
        for line in lines:
            key, _, value = line.split("#", 1)[0].partition(":")
            key, value = key.strip().lower(), value.strip()
            if not key:
                continue
            if key == "user-agent":
                if not after_agent or agents is None:  # User-agent lines in a row share one group
                    agents = []
                    self.groups.append((agents, []))
                agents.append(value.lower())
            elif key in ("allow", "disallow") and agents is not None and value:
                self.groups[-1][1].append((key == "allow", value))
            after_agent = key == "user-agent"

    def can_fetch(self, name: str, url: str) -> bool:
        parts = urlsplit(url)
        path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        if path == "/robots.txt":
            return True
        mine = [rules for agents, rules in self.groups if name.lower() in agents]
        mine = mine or [rules for agents, rules in self.groups if "*" in agents]
        best = None  # (length, allow)
        for allow, pattern in (r for rules in mine for r in rules):
            regex = re.escape(pattern.rstrip("$")).replace(r"\*", ".*") + ("$" if pattern.endswith("$") else "")
            if re.match(regex, path) and (best is None or (len(pattern), allow) > best):
                best = (len(pattern), allow)
        return best is None or best[1]


_robots: dict[str, Robots] = {}
_robots_lock = threading.Lock()
_last_unread: dict[str, str] = {}  # host -> why its robots.txt couldn't be read (5xx, rate limit) this time


def _rate_limited(e: urllib.error.HTTPError) -> bool:
    """A 429, or a 403 that says the caller's rate limit is used up (GitHub's API on a shared Actions runner):
    "slow down", not "keep out"."""
    return e.code == 429 or (e.code == 403 and (e.headers.get("X-RateLimit-Remaining") == "0"
                                                 or e.headers.get("Retry-After") is not None))


def _rules(scheme: str, host: str) -> Robots:
    rules = Robots()
    headers = {"User-Agent": USER_AGENT}
    if host == "api.github.com" and config.github_token():  # as fetch does: the project's own rate limit
        headers["Authorization"] = "Bearer " + config.github_token()
    req = urllib.request.Request(f"{scheme}://{host}/robots.txt", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20, context=TLS) as resp:
            body = resp.read()
        body = gzip.decompress(body) if body.startswith(GZIP_MAGIC) else body
        rules.parse(body.decode("utf-8", "replace").splitlines())
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):  # no robots.txt: no rules
            rules.parse([])
        else:  # 401/403 mean "keep out"; 5xx or a rate limit: can't tell, so don't fetch this time
            rules.parse(["User-agent: *", "Disallow: /"])
            if e.code >= 500 or _rate_limited(e):
                _last_unread[host] = f"HTTP {e.code}{', rate limited' if _rate_limited(e) else ''}"
                return rules  # not remembered: asked again on the next run
    _last_unread.pop(host, None)
    _robots[host] = rules
    return rules


def allowed(url: str) -> bool:
    """May Pulse Central fetch this URL? (robots.txt, fetched once per site per run; see API_HOSTS)"""
    parts = urlsplit(url)
    host = parts.netloc.lower()
    if host in API_HOSTS:
        return True
    if host in API_ONLY:
        return False
    with _robots_lock:
        rules = _robots.get(host) or _rules(parts.scheme or "https", host)
    return rules.can_fetch(ROBOT_NAME, url)


INTERMEDIATES = Path(__file__).resolve().parent / "certs" / "intermediates.pem"


def _tls() -> ssl.SSLContext:
    """Certificates are always verified. Mozilla's CA list (certifi) is used when installed: Windows' store
    lacks some roots and intermediates that official sites rely on (e.g. digital.gov.my). certs/ holds public
    intermediate certificates that some servers forget to send (parlimen.gov.my), as browsers fetch them;
    a chain must still end at a trusted root."""
    try:
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        context = ssl.create_default_context()
    if INTERMEDIATES.exists():
        context.load_verify_locations(cafile=str(INTERMEDIATES))
    return context


TLS = _tls()


def fetch(url: str, timeout: int = 20, attempts: int = ATTEMPTS) -> bytes:
    """GET a URL the site allows (see allowed), retrying rate limits (429), 5xx errors and network
    timeouts with backoff."""
    if not allowed(url):
        host = urlsplit(url).netloc.lower()
        unread = "" if host in _robots else _last_unread.get(host, "")
        raise Disallowed(f"robots.txt of {host} couldn't be read ({unread}), so {url} wasn't fetched this run"
                         if unread else f"robots.txt of {host} doesn't allow fetching {url}")
    headers = {"User-Agent": USER_AGENT}
    if urlsplit(url).netloc.lower() == "api.github.com" and config.github_token():
        headers["Authorization"] = "Bearer " + config.github_token()
    if urlsplit(url).netloc.lower() in API_KEYS:
        env, auth = API_KEYS[urlsplit(url).netloc.lower()]
        headers.update(auth(config.secret(env)))
    req = urllib.request.Request(url, headers=headers)
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=TLS) as resp:
                body = resp.read()
            # Some hosts (e.g. deepmind.google) send gzip even when it wasn't requested.
            return gzip.decompress(body) if body.startswith(GZIP_MAGIC) else body
        except urllib.error.HTTPError as err:
            if err.code not in RETRY_STATUS or attempt == attempts - 1:
                raise
            wait = _retry_after(err) or BACKOFF * 3 ** attempt
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == attempts - 1:
                raise
            wait = BACKOFF * 3 ** attempt
        time.sleep(min(wait, MAX_WAIT))
    raise AssertionError("unreachable")


# Mojibake: UTF-8 text decoded as Latin-1 or Windows-1252, once or twice ("People’s" arriving as "Peopleâ€™s"
# or "PeopleÃ¢Â\x80Â\x99s"). Only runs of such characters are touched, so real accents and other scripts stay.
_CONT = "-¿ŒœŠšŸŽžƒˆ˜–—‘-„†-•…‰‹›€™"
_MANGLED = re.compile(f"(?:[Â-ô][{_CONT}]{{1,3}})+")


def _byte(ch: str) -> bytes:
    try:
        return ch.encode("cp1252")
    except UnicodeError:
        return ch.encode("latin-1")  # the five bytes cp1252 leaves undefined (0x81, 0x8d, 0x8f, 0x90, 0x9d)


def _unmangle_run(run: str) -> str:
    for _ in range(3):  # a feed can be double-decoded
        try:
            fixed = b"".join(_byte(ch) for ch in run).decode("utf-8")
        except UnicodeError:
            return run
        if fixed == run:
            return run
        run = fixed
    return run


def unmangle(text: str) -> str:
    """Repair mojibake; text without it comes back unchanged."""
    return _MANGLED.sub(lambda m: _unmangle_run(m.group(0)), text) if text else text


def clean_text(raw: str | None, limit: int = 3000) -> str:
    """Strip HTML, unescape entities, repair mojibake, collapse whitespace, trim to a sentence. (Summaries are
    shortened later, by brief.py; a paper's whole abstract is kept so its contribution sentence can be found.)"""
    if not raw:
        return ""
    text = unmangle(html.unescape(_TAG_RE.sub(" ", raw)))
    text = _WS_RE.sub(" ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[: end + 1] if end > limit * 0.5 else cut.rsplit(" ", 1)[0] + "…").strip()


def parse_date(raw: str | None) -> datetime | None:
    if not raw:
        return None
    raw = raw.strip()
    try:
        dt = parsedate_to_datetime(raw)  # RFC 822 (RSS)
    except (TypeError, ValueError):
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))  # ISO 8601 (Atom)
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _text(el: ET.Element | None) -> str:
    return (el.text or "").strip() if el is not None else ""


def parse(xml_bytes: bytes) -> list[dict]:
    """Return entries as dicts: title, url, summary, published (datetime|None), authors (list)."""
    root = ET.fromstring(xml_bytes)
    entries: list[dict] = []

    if root.tag == f"{ATOM}feed":
        for e in root.findall(f"{ATOM}entry"):
            link = ""
            for l in e.findall(f"{ATOM}link"):
                if l.get("rel", "alternate") == "alternate":
                    link = l.get("href", "")
                    break
            summary = _text(e.find(f"{ATOM}summary")) or _text(e.find(f"{ATOM}content"))
            published = _text(e.find(f"{ATOM}published")) or _text(e.find(f"{ATOM}updated"))
            entries.append({
                "title": clean_text(_text(e.find(f"{ATOM}title")), 200),
                "url": link,
                "summary": clean_text(summary),
                "published": parse_date(published),
                "authors": [n for a in e.findall(f"{ATOM}author") if (n := clean_text(_text(a.find(f"{ATOM}name")), 80))],
            })
        return entries

    if root.tag == f"{RDF}RDF":  # RSS 1.0 (the BIS's): items sit beside the channel, every tag in its namespace
        for it in root.findall(f"{RSS1}item"):
            entries.append({
                "title": clean_text(_text(it.find(f"{RSS1}title")), 200),
                "url": _text(it.find(f"{RSS1}link")) or it.get(f"{RDF}about", ""),
                "summary": clean_text(_text(it.find(f"{RSS1}description"))),
                "published": parse_date(_text(it.find(f"{DC}date"))),
                "authors": [n for a in it.findall(f"{DC}creator") if (n := clean_text(_text(a), 80))],
            })
        return entries

    channel = root.find("channel")
    items = channel.findall("item") if channel is not None else root.findall(".//item")
    for it in items:
        summary = _text(it.find("description")) or _text(it.find(f"{CONTENT}encoded"))
        # some feeds (ESMA's) have no date field and put a <time datetime="..."> in the description instead
        published = (_text(it.find("pubDate")) or _text(it.find(f"{DC}date"))
                     or next(iter(re.findall(r'datetime="([^"]+)"', summary or "")), ""))
        entries.append({
            "title": clean_text(_text(it.find("title")), 200),
            "url": _text(it.find("link")) or _text(it.find("guid")),
            "summary": clean_text(summary),
            "published": parse_date(published),
            "authors": [n for a in it.findall(f"{DC}creator") if (n := clean_text(_text(a), 80))],
            "categories": [_text(c) for c in it.findall("category")],
        })
    return entries


def parse_hf_daily(json_bytes: bytes) -> list[dict]:
    """Hugging Face Daily Papers API: entries like parse(), plus the organizations that claimed each paper."""
    entries = []
    for p in json.loads(json_bytes):
        paper = p.get("paper") or {}
        orgs = [o for o in (p.get("organization"), paper.get("organization")) if isinstance(o, dict)]
        arxiv_id = paper.get("id", "")
        entries.append({
            "title": clean_text(paper.get("title") or p.get("title"), 200),
            "url": f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else "",
            "summary": clean_text(paper.get("summary") or p.get("summary")),
            "published": parse_date(paper.get("publishedAt") or p.get("publishedAt")),
            "authors": [n for a in paper.get("authors", []) if (n := clean_text(a.get("name"), 80))],
            "orgs": list(dict.fromkeys(v for o in orgs for v in (o.get("fullname"), o.get("name")) if v)),
        })
    return entries


ARXIV = "{http://arxiv.org/schemas/atom}"
_ARXIV_PREFIX = re.compile(r"^arXiv:\S+\s+Announce Type:\s*\S+\s*(Abstract:\s*)?", re.I)


def parse_arxiv_rss(xml_bytes: bytes) -> list[dict]:
    """rss.arxiv.org: each day's new papers in some categories. Its author field is one comma-separated
    string, and the abstract starts with "arXiv:<id> Announce Type: new Abstract:". Revised versions of
    older papers ("replace") are left out; new papers and cross-lists are kept."""
    entries = []
    for it in ET.fromstring(xml_bytes).iter("item"):
        if (_text(it.find(f"{ARXIV}announce_type")) or "new").startswith("replace"):
            continue
        authors = re.split(r",\s*|\s+and\s+", html.unescape(_text(it.find(f"{DC}creator")) or ""))
        entries.append({
            "title": clean_text(_text(it.find("title")), 200),
            "url": _text(it.find("link")),
            "summary": clean_text(_ARXIV_PREFIX.sub("", html.unescape(_text(it.find("description")) or "").strip())),
            "published": parse_date(_text(it.find("pubDate"))),
            "authors": [n for a in authors if (n := clean_text(a, 80))],
        })
    return entries


def parse_federal_register(json_bytes: bytes) -> list[dict]:
    """Federal Register API (documents.json): US federal rules, proposed rules, notices and presidential
    documents, each with its official abstract."""
    return [{"title": clean_text(d.get("title"), 200), "url": d.get("html_url") or "",
             "summary": clean_text(d.get("abstract") or ""), "published": parse_date(d.get("publication_date")),
             "authors": []}
            for d in json.loads(json_bytes).get("results") or []]


def parse_govuk(json_bytes: bytes) -> list[dict]:
    """GOV.UK search API: UK government news, policy papers, consultations and guidance."""
    return [{"title": clean_text(r.get("title"), 200),
             "url": r["link"] if r.get("link", "").startswith("http") else "https://www.gov.uk" + r.get("link", ""),
             "summary": clean_text(r.get("description") or ""), "published": parse_date(r.get("public_timestamp")),
             "authors": []}
            for r in json.loads(json_bytes).get("results") or [] if r.get("link")]


# A lab's GitHub organisation: its newest public repositories (api.github.com/orgs/<org>/repos?sort=created). A new
# repository is how labs publish open models and tools (Kimi-K3, GLM-5, Codex Security), but most are demos and
# internal parts: only repositories that 300+ people have starred count, and not forks, mirrors or starter kits. Each
# run reads the list again, so a launch counts on the run its stars pass 300, under the day it was created.
GITHUB_MIN_STARS = 300
_GITHUB_NOISE = re.compile(r"awesome|homebrew|cookbook|demo|sample|example|template|tutorial|playground|hackathon|"
                           r"quickstart|starter|mirror|\.github", re.I)


def parse_github_repos(json_bytes: bytes, lab: str = "") -> list[dict]:
    """GitHub API: a lab's new repositories that people took up, as "<lab> publishes <name> on GitHub"."""
    return [{"title": f"{lab or r['owner']['login']} publishes {r['name']} on GitHub", "url": r["html_url"],
             "summary": clean_text(r.get("description") or ""), "published": parse_date(r.get("created_at")),
             "authors": []}
            for r in json.loads(json_bytes)
            if not r.get("fork") and r.get("stargazers_count", 0) >= GITHUB_MIN_STARS
            and not _GITHUB_NOISE.search(f"{r['name']} {(r.get('description') or '')[:40]}")]


# A lab's models on Hugging Face (huggingface.co/api/models?author=<org>&sort=likes): the open models it publishes
# (Llama, Gemma, Qwen3, DeepSeek-V4, gpt-oss). A release comes as many repositories (sizes, base and instruct, its
# own quantised copies), so they are one story: a family is the name without sizes and variant words, and its
# repositories created within 30 days of the first count as one launch. Compressed copies (FP8, GGUF...) are never a
# launch, and are how NVIDIA republishes other labs' models. Only families one of whose repositories 300+ people
# liked count (as GitHub's 300 stars), under the day the first was created, linked to that one.
HF_MIN_LIKES = 300
HF_GROUP_DAYS = 30
_HF_VARIANT = re.compile(r"^(?:\d+(?:\.\d+)?[bmkt]|a\d+(?:\.\d+)?b|e\d+b|\d+e|\d+x\d+(?:\.\d+)?b|instruct|chat|base|"
                         r"it|pt|hf|bf16|preview|eagle|original)$", re.I)
_HF_COPY = re.compile(r"(?:^|[-_.])(?:gguf|awq|gptq|fp8|fp4|nvfp4|mxfp4|int4|int8|w4a16|w8a8|w4a8|bnb|4bit|8bit|mlx|"
                      r"onnx|qat|q4_0|q8_0|quantized|diffusers)(?=$|[-_.])", re.I)
_HF_TASK = {"text-generation": "text", "image-text-to-text": "vision-language", "text-to-image": "image",
            "text-to-speech": "speech", "automatic-speech-recognition": "speech recognition",
            "text-to-video": "video", "image-to-video": "video", "feature-extraction": "embedding",
            "sentence-similarity": "embedding", "any-to-any": "multimodal"}


def _hf_family(name: str) -> str:
    """"Llama-3.1-8B-Instruct" -> "Llama-3.1" (the name a release goes by)."""
    return "-".join(t for t in re.split(r"[-_ ]", name) if t and not _HF_VARIANT.match(t)) or name


def parse_hf_models(json_bytes: bytes, lab: str = "", min_likes: int = HF_MIN_LIKES) -> list[dict]:
    """Hugging Face API: a lab's model families that people took up, as "<lab> publishes <model> on Hugging Face"."""
    groups: list[list[dict]] = []
    open_groups: dict[str, list[dict]] = {}
    models = sorted((m for m in json.loads(json_bytes) if m.get("createdAt") and "/" in m.get("id", "")
                     and not _HF_COPY.search(m["id"].split("/", 1)[1])), key=lambda m: m["createdAt"])
    for m in models:
        key = _hf_family(m["id"].split("/", 1)[1]).lower()
        group = open_groups.get(key)
        if group and (_hf_date(m) - _hf_date(group[0])).days <= HF_GROUP_DAYS:
            group.append(m)
        else:
            open_groups[key] = [m]
            groups.append(open_groups[key])
    entries = []
    for group in groups:
        top = max(group, key=lambda m: m.get("likes", 0))
        if top.get("likes", 0) < min_likes:
            continue
        first, name = group[0], top["id"].split("/", 1)[1]
        if len(group) > 1 and re.search(r"\d", _hf_family(name)):  # "Llama-3.1"; but not a bare "sarvam"
            name = _hf_family(name)
        task = _HF_TASK.get(top.get("pipeline_tag") or "", "")
        versions = f" in {len(group)} versions" if len(group) > 1 else ""
        entries.append({"title": f"{lab or first['id'].split('/')[0]} publishes {name} on Hugging Face",
                        "url": "https://huggingface.co/" + first["id"],
                        "summary": f"{(task + ' model').capitalize() if task else 'Model'} weights published on Hugging Face{versions}.",
                        "published": _hf_released(first), "authors": []})
    return entries


# Hugging Face's trending models (huggingface.co/api/models?sort=trendingScore): new open models from the labs and
# companies we don't follow by name (hf_models has 47). Only a verified organisation's (Hugging Face's own check of
# companies and labs: a person's upload never counts), created in the last HF_NEW_DAYS days, that HF_TRENDING_LIKES+
# people liked; never a copy: quantised, adapter or merged versions of another model (its tags say so), or names
# copies use (GGUF, "uncensored"...). A company's own fine-tune of another lab's model counts, "built on" that model.
HF_TRENDING_LIKES = 200
HF_NEW_DAYS = 60
HF_ORG_API = "https://huggingface.co/api/organizations/{}/overview"
_HF_REMIX = re.compile(r"uncensored|abliterated|heretic|nsfw|lora|merged?(?:$|[-_])|roleplay", re.I)
_HF_COPY_OF = ("base_model:quantized:", "base_model:adapter:", "base_model:merge:")
_hf_orgs: dict[str, dict | None] = {}  # an organisation's overview, looked up once per run


def _hf_org(name: str, fetcher) -> dict | None:
    """A Hugging Face organisation's overview ({"fullname", "isVerified"...}); None for a person's account."""
    if name not in _hf_orgs:
        try:
            _hf_orgs[name] = json.loads(fetcher(HF_ORG_API.format(urllib.parse.quote(name))))
        except urllib.error.HTTPError as err:
            if err.code != 404:
                raise
            _hf_orgs[name] = None
    return _hf_orgs[name]


def parse_hf_trending(json_bytes: bytes, fetcher=None, now: datetime | None = None) -> list[dict]:
    """Hugging Face's trending models: new releases from verified organisations we don't follow by name, as
    "<organisation> publishes <model> on Hugging Face"."""
    from .sources import SOURCES
    watched = {urllib.parse.parse_qs(urlsplit(s["url"]).query)["author"][0].lower()
               for s in SOURCES if s.get("format") == "hf_models"}
    now = now or datetime.now(timezone.utc)
    by_author: dict[str, list[dict]] = {}
    for m in json.loads(json_bytes):
        if "/" not in m.get("id", "") or not m.get("createdAt"):
            continue
        author, name = m["id"].split("/", 1)
        if (author.lower() in watched or m.get("likes", 0) < HF_TRENDING_LIKES
                or (now - _hf_date(m)).days > HF_NEW_DAYS or _HF_COPY.search(name) or _HF_REMIX.search(name)
                or any(t.startswith(_HF_COPY_OF) for t in m.get("tags") or [])):
            continue
        by_author.setdefault(author, []).append(m)
    entries = []
    for author, models in by_author.items():
        org = _hf_org(author, fetcher or fetch)
        if not org or not org.get("isVerified"):
            continue
        lab = re.sub(r",?\s+(?:Inc|Ltd|LLC|GmbH|Corp|Co)\.?$", "", (org.get("fullname") or author).strip())
        for e in parse_hf_models(json.dumps(models).encode(), lab=lab, min_likes=HF_TRENDING_LIKES):
            model = next(m for m in models if "https://huggingface.co/" + m["id"] == e["url"])
            base = next((t.split(":", 2)[2] for t in model.get("tags") or [] if t.startswith("base_model:finetune:")), "")
            if base and base.split("/")[0].lower() != author.lower():
                e["summary"] = e["summary"].rstrip(".") + f", built on {base.split('/')[-1]}."
            entries.append(e)
    return entries


# Open-source AI projects' releases (api.github.com/repos/<owner>/<repo>/releases): the engines, libraries and apps
# people run models with (vLLM, Ollama, Transformers...). Only major and minor versions (v1.0, 0.12.0, jax-v0.11.0),
# never patches, release candidates, betas, pre-releases or drafts, as "<project> releases version 0.12"; the summary
# is the release notes' first sentence.
_RELEASE_TAG = re.compile(r"^(?:[A-Za-z]+-)?v?(\d+)\.(\d+)(?:\.0)?$")


def _notes_lead(body: str) -> str:
    """The first sentence of a release's notes (Markdown): headings, images, lists of links and thanks skipped."""
    lines: list[str] = []
    for line in (body or "").splitlines():  # a line wrapped in the notes joins the one it continues
        if (lines and lines[-1].strip() and line.strip()
                and not re.match(r"\s*(?:[-*+#|>]|\d+\.)", line) and not lines[-1].lstrip().startswith(("#", "|"))):
            lines[-1] += " " + line.strip()
        else:
            lines.append(line)
    for line in lines:
        line = re.sub(r"!\[[^\]]*\]\([^)]*\)|<[^>]+>", "", line).strip()
        line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)  # [text](link) -> text
        line = re.sub(r"^(?:[-*+]|\d+\.)\s+", "", line).replace("**", "").replace("`", "").strip()
        line = re.sub(r"^[^\w#|>@(\"']+", "", line)  # a leading emoji ("☎️ Realtime voice calls")
        if (len(line) >= 40 and not line.startswith(("#", "|", ">")) and not line.endswith(":")
                and not re.match(r"(?i)(?:full changelog|what's changed|new contributors|thanks|@|during the v)", line)
                and "http" not in line):
            return clean_text(line, 300)
    return ""


def parse_github_releases(json_bytes: bytes, lab: str = "") -> list[dict]:
    """GitHub API: an open-source project's major and minor releases, as "<project> releases version 0.12"."""
    entries = []
    for r in json.loads(json_bytes):
        m = _RELEASE_TAG.match((r.get("tag_name") or "").strip())
        if not m or r.get("draft") or r.get("prerelease") or not r.get("published_at"):
            continue
        version = f"{m[1]}.{m[2]}"
        lead = _notes_lead(r.get("body") or "")
        entries.append({"title": f"{lab} releases version {version}", "url": r["html_url"],
                        "summary": lead or f"Version {version} of {lab}, the open-source project, is out on GitHub.",
                        "published": parse_date(r["published_at"]), "authors": []})
    return entries


# Parsers that look more up as they go (an organisation's details), given the run's fetcher
FETCHING = {"hf_trending"}


_HF_MONTH_TAG = re.compile(r"-(2[3-9])(0[1-9]|1[0-2])$")  # Mistral-Small-4-119B-2603: released March 2026


def _hf_date(model: dict) -> datetime:
    """When a model's repository was created; one with a date that can't be read counts as long ago (left out as
    old) instead of stopping the whole Hugging Face source."""
    return parse_date(model["createdAt"]) or datetime(1970, 1, 1, tzinfo=timezone.utc)


def _hf_released(model: dict) -> datetime:
    """When a model came out: the day its repository was created, which a lab may do privately long before the
    launch; a name that carries its release month (Mistral's "-2603") is dated no earlier than that month."""
    created = _hf_date(model)
    tag = _HF_MONTH_TAG.search(model["id"])
    if tag:
        created = max(created, datetime(2000 + int(tag[1]), int(tag[2]), 1, tzinfo=timezone.utc))
    return created


# The labs' own model lists, read with the project's free API keys (Actions secrets; a source whose key isn't set is
# skipped, collect.collect): each model the API serves, under the day the lab says it was created. Models a lab has
# retired are no longer listed, so their launches aren't there.
API_KEYS = {"api.anthropic.com": ("ANTHROPIC_API_KEY", lambda k: {"x-api-key": k, "anthropic-version": "2023-06-01"}),
            "api.openai.com": ("OPENAI_API_KEY", lambda k: {"Authorization": "Bearer " + k}),
            # congress.gov's gateway (api.data.gov) takes the key as a header, so it is never in an address or a log
            "api.congress.gov": ("CONGRESS_API_KEY", lambda k: {"X-Api-Key": k})}
ANTHROPIC_MODELS_PAGE = "https://docs.claude.com/en/docs/about-claude/models/overview?model="


def parse_anthropic_models(json_bytes: bytes, lab: str = "Anthropic") -> list[dict]:
    """Anthropic API /v1/models: "Anthropic releases Claude Sonnet 4.5 in its API"."""
    return [{"title": f"{lab} releases {m.get('display_name') or m['id']} in its API",
             "url": ANTHROPIC_MODELS_PAGE + m["id"], "summary": f"Model ID {m['id']}.",
             "published": parse_date(m.get("created_at")), "authors": []}
            for m in json.loads(json_bytes).get("data") or [] if m.get("id")]


_SNAPSHOT = re.compile(r"-(?:\d{4}-\d{2}-\d{2}|\d{4})$")  # gpt-4o-2024-08-06, gpt-4-0613


def parse_openai_models(json_bytes: bytes, lab: str = "OpenAI") -> list[dict]:
    """OpenAI API /v1/models: OpenAI's own models (not an account's fine-tunes), as "OpenAI releases gpt-5 in its
    API". A dated snapshot of a model also listed by its plain name is the same launch, so only the name counts."""
    models = [m for m in json.loads(json_bytes).get("data") or []
              if m.get("id") and ":" not in m["id"] and m.get("owned_by", "").startswith(("openai", "system"))
              and not m["id"].endswith("-latest")]
    ids = {m["id"] for m in models}
    return [{"title": f"{lab} releases {m['id']} in its API", "url": "https://platform.openai.com/docs/models/" + m["id"],
             "summary": "", "published": datetime.fromtimestamp(m["created"], timezone.utc) if m.get("created") else None,
             "authors": []}
            for m in models if not (_SNAPSHOT.search(m["id"]) and _SNAPSHOT.sub("", m["id"]) in ids)]


# Korea's Ministry of Science and ICT: its English press releases list writes each row's title and date in
# inline script. A release opens at view.do with the board's number (bbsSeqNo) and the release's (nttSeqNo).
MSIT_VIEW = "https://www.msit.go.kr/eng/bbs/view.do?sCode=eng&mId=4&mPid=2&bbsSeqNo=42&nttSeqNo="
_MSIT_ROW = re.compile(r"""\$\('#td_'\+'NTT_SJ'\+'_(\d+)'\)\.html\('<a href="javascript:;" onclick="fn_detail\("(\d+)"\)"[^>]*><span>(.*?)</span>""")
_MSIT_DATE = re.compile(r"""if\('REG_DT' == 'REG_DT'\)\{\s*\$\('#td_'\+'REG_DT'\+'_(\d+)'\)\.html\('([A-Z][a-z]{2} \d{1,2}, \d{4})'\)""")


def parse_msit(html_bytes: bytes) -> list[dict]:
    """MSIT's English press releases list (see MSIT_VIEW): title, link and date of each release."""
    text = html_bytes.decode("utf-8", "replace")
    dates = dict(_MSIT_DATE.findall(text))
    entries, seen = [], set()
    for row, nid, title in _MSIT_ROW.findall(text):
        if nid in seen:
            continue
        seen.add(nid)
        when = dates.get(row)
        entries.append({"title": clean_text(html.unescape(title), 200), "url": MSIT_VIEW + nid, "summary": "",
                        "published": datetime.strptime(when, "%b %d, %Y").replace(tzinfo=timezone.utc) if when else None,
                        "authors": []})
    return entries


_MSIT_BODY = re.compile(r'class="view_cont"[^>]*>(.*?)<div class="view_file', re.S)
_MSIT_TASK = re.compile(r"^(?:【|\d+(?:-\d+)?\.\s)")  # "【Relevant National Tasks】", "23. Realizing ...", "23-4. ..."


def msit_lead(html_bytes: bytes) -> str:
    """A release's own summary: MSIT opens each with one or two "- ..." lines saying what happened; the first of
    them, else the first paragraph of the text itself (past the "national tasks" it lists)."""
    page = html_bytes.decode("utf-8", "replace")
    body = _MSIT_BODY.search(page)
    lines = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", raw))).replace("﻿", "").strip()
             for raw in _P.findall(body.group(1) if body else page)]
    for line in lines:
        if line.startswith("- ") and len(line.split()) >= 5:
            return line[2:].strip()
    return next((l for l in lines if len(l.split()) >= 12 and not _MSIT_TASK.match(l)), "")


_NOT_FREE = re.compile(rb'"isAccessibleForFree"\s*:\s*"?(false|False)(?![A-Za-z])')


def free_to_read(page: bytes) -> bool:
    """False when the article page marks itself as needing a subscription (schema.org isAccessibleForFree,
    the markup publishers use to tell search engines which articles are paywalled)."""
    return not _NOT_FREE.search(page)


# A source whose posts are read once for their opening ("page_lead"): how, when not as a blog post (article_lead)
LEAD_READERS = {"msit": msit_lead}

DIGITAL_MY = "https://www.digital.gov.my"
_DIGITAL_MY_ITEM = re.compile(r'href="(/en-GB/siaran/[^"#?]+)".*?<p class="line-clamp-2[^"]*">(.*?)</p>.*?'
                              r'<time[^>]*>(\d{1,2} \w{3} \d{4})</time>', re.S)
_DATELINE = re.compile(r"^[A-Z][A-Z .'-]+,\s*(\d{1,2} \w+|\w+ \d{1,2},?) \d{4}\s*[–—-]\s*")


def parse_digital_my(html_bytes: bytes) -> list[dict]:
    """Malaysia's Ministry of Digital: its English list of media releases and speeches (title, link, date).
    The list repeats each title as its description, so the release's first paragraph is read later (see
    `lead` and collect.py), once per new release."""
    entries, seen = [], set()
    for path, title, day in _DIGITAL_MY_ITEM.findall(html_bytes.decode("utf-8", "replace")):
        if path in seen:
            continue
        seen.add(path)
        entries.append({"title": clean_text(html.unescape(title), 200), "url": DIGITAL_MY + html.unescape(path),
                        "summary": "", "published": datetime.strptime(day, "%d %b %Y").replace(tzinfo=timezone.utc),
                        "authors": [], "lead": True})
    return entries


DINUM = "https://www.numerique.gouv.fr"
_DINUM_ITEM = re.compile(r'<h3 class="fr-card__title">\s*<a href="(/actualites/[^"#?]+)">(.*?)</a>.*?'
                         r'<div class="fr-card__desc">(.*?)</div>.*?Publié le \w+ (\d{1,2})(?:er)? (\w+) (\d{4})', re.S)
_MOIS = {m: i for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre "
                                     "décembre".split(), 1)}


def parse_dinum(html_bytes: bytes) -> list[dict]:
    """France's interministerial digital directorate (DINUM): its news list (title, link, summary, French date).
    Its story pages carry no title or date a reader can use, so the list is read instead."""
    entries, seen = [], set()
    for path, title, desc, day, month, year in _DINUM_ITEM.findall(html_bytes.decode("utf-8", "replace")):
        if path in seen or month.lower() not in _MOIS:
            continue
        seen.add(path)
        entries.append({"title": clean_text(html.unescape(title), 200), "url": DINUM + html.unescape(path),
                        "summary": clean_text(html.unescape(desc).rstrip("…")), "authors": [],
                        "published": datetime(int(year), _MOIS[month.lower()], int(day), tzinfo=timezone.utc)})
    return entries


# A speech's opening courtesies say nothing about its subject.
_COURTESY = re.compile(r"^(\d+\.\s*)?(first of all|thank|i would like to (thank|begin)|good (morning|afternoon|evening)|ladies and|"
                       r"salam|assalam|bismillah|yang (amat )?berhormat|distinguished|honourable|dear|it is (a|my) "
                       r"(great )?(pleasure|honour))", re.I)


def lead_paragraph(html_bytes: bytes, title: str = "") -> str:
    """A release's first paragraph ("PUTRAJAYA, 10 July 2026 – The Ministry ..."), without the dateline;
    for a speech (no dateline), the first paragraph after its title."""
    paragraphs = [re.sub(r"^\d+\.\s+", "", re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", raw))).strip())
                  for raw in re.findall(r"<p[^>]*>(.*?)</p>", html_bytes.decode("utf-8", "replace"), re.S)]
    for text in paragraphs:
        if _DATELINE.match(text):
            return _DATELINE.sub("", text)
    after = [i for i, text in enumerate(paragraphs) if title and text.lower() == title.lower()]
    return next((text for text in paragraphs[after[-1] + 1:] if len(text) > 80 and not _COURTESY.match(text)),
                "") if after else ""


# A <p> whose attributes may contain ">" (Tailwind classes like "[&>:last-child]:mb-0").
_P = re.compile(r"""<p\b(?:"[^"]*"|'[^']*'|[^"'>])*>(.*?)</p>""", re.S)
# Menus, tables of contents, bylines in headers, captions: not the article.
_CHROME = re.compile(r"<(nav|header|aside|footer|script|style|figure|button)\b.*?</\1>", re.S | re.I)


def article_lead(html_bytes: bytes) -> str:
    """A blog post's opening paragraph: the first full sentence-ending paragraph (12+ words) after the headline,
    skipping menus, tables of contents and author lines ("Upvote 33 ... Follow")."""
    page = _CHROME.sub(" ", html_bytes.decode("utf-8", "replace"))
    start = page.lower().find("</h1>")
    for raw in _P.findall(page[start:] if start >= 0 else page):
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", raw))).strip()
        if len(text.split()) >= 12 and text[-1:] in ".!?:\"”)" and not re.search(r"\b(Upvote|Follow)\b", text):
            return text
    return ""


ANTHROPIC = "https://www.anthropic.com"
# Each post on anthropic.com/news is a link holding its date (<time>), a category, a title (a heading, or the text
# after the date line) and sometimes a one-line description (<p>). Launches link to their own page
# ("/claude-sonnet-5-5"); other posts to /news/...
_ANTHROPIC_POST = re.compile(r'<a\b[^>]*href="(/(?:news/)?[a-z0-9][a-z0-9-]*)"[^>]*>(.*?)</a>', re.S)
_ANTHROPIC_DATE_LINE = re.compile(r"<div\b[^>]*>(?:\s*<(?:span|time)\b[^>]*>[^<]*</(?:span|time)>\s*)+</div>")
_HEADING = re.compile(r"<h[1-6]\b[^>]*>(.*?)</h[1-6]>", re.S)


def parse_anthropic(html_bytes: bytes) -> list[dict]:
    """Anthropic's news page (it has no feed): title, link, date and one-line description of each dated post."""
    entries, seen = [], set()
    for path, inner in _ANTHROPIC_POST.findall(html_bytes.decode("utf-8", "replace")):
        day = re.search(r"<time\b[^>]*>\s*([A-Z][a-z]{2} \d{1,2}, \d{4})\s*</time>", inner)
        if not day or path in seen:
            continue
        seen.add(path)
        heading = _HEADING.search(inner)
        rest = _P.sub(" ", _ANTHROPIC_DATE_LINE.sub(" ", inner))  # the title, when it isn't a heading
        title = clean_text(html.unescape(re.sub(r"<[^>]+>", " ", heading.group(1) if heading else rest)), 200)
        lead = _P.search(inner)
        if title:
            entries.append({"title": title, "url": ANTHROPIC + path,
                            "summary": clean_text(html.unescape(re.sub(r"<[^>]+>", " ", lead.group(1)))) if lead else "",
                            "published": datetime.strptime(day.group(1), "%b %d, %Y").replace(tzinfo=timezone.utc),
                            "authors": []})
    return entries


# Developer release notes (labs whose own news pages block automated readers): one page of entries grouped by
# month, with no day. Each entry's address is the page plus an anchor, and "?entry=" so each is its own story
# (store.item_id ignores anchors); collect.page_list_entries dates it.
def _plain(fragment: str) -> str:
    return clean_text(html.unescape(re.sub(r"<[^>]+>", " ", fragment)))


def parse_xai_notes(html_bytes: bytes, base: str = "https://docs.x.ai/developers/release-notes") -> list[dict]:
    """docs.x.ai release notes: each entry is an <h3 id=...> title followed by a paragraph."""
    page = html_bytes.decode("utf-8", "replace")
    out: list[dict] = []
    for m in re.finditer(r'<h3\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</h3>', page, re.S):
        para = _P.search(page, m.end())
        nxt = re.search(r"<h[1-3]\b", page[m.end():])
        text = _plain(para.group(1)) if para and (not nxt or para.start() < m.end() + nxt.start()) else ""
        out.append({"title": _plain(m.group(2)), "url": f"{base}?entry={m.group(1)}#{m.group(1)}", "summary": text, "published": None,
                    "authors": []})
    return out


def parse_perplexity_notes(html_bytes: bytes, base: str = "https://docs.perplexity.ai/changelog") -> list[dict]:
    """docs.perplexity.ai changelog: each entry is a bold line followed by a line describing it."""
    page = html_bytes.decode("utf-8", "replace")
    out: list[dict] = []
    seen: set[str] = set()
    for m in re.finditer(r'<span data-as="p"><strong>(.*?)</strong></span>\s*<span data-as="p">(.*?)</span>', page, re.S):
        title = _plain(m.group(1))
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        if len(title) > 80 or ":" in title:  # a bold line inside an entry's list ("Options: ..."), not an entry
            continue
        if title and slug not in seen:
            seen.add(slug)
            out.append({"title": title, "url": f"{base}?entry={slug}#{slug}", "summary": _plain(m.group(2)), "published": None,
                        "authors": []})
    return out


def listed_links(page: bytes, base: str, pattern: str) -> list[str]:
    """The post addresses a news page (or a sitemap) lists, in order: links and <loc> entries matching `pattern`,
    made absolute against `base`."""
    out = []
    for raw in re.findall(r'href="([^"#?]+)"|<loc>\s*([^<\s]+)\s*</loc>', page.decode("utf-8", "replace")):
        url = urllib.parse.urljoin(base, html.unescape(raw[0] or raw[1]))
        if re.search(pattern, url) and url not in out:
            out.append(url)
    return out


def _meta(page: str, *names: str) -> str:
    for name in names:
        for pattern in (rf'<meta[^>]+(?:property|name|itemprop)=["\']{re.escape(name)}["\'][^>]*content=["\']([^"\']*)',
                        rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name|itemprop)=["\']{re.escape(name)}["\']'):
            m = re.search(pattern, page)
            if m and m.group(1).strip():
                return html.unescape(m.group(1)).strip()
    return ""


def page_meta(page_bytes: bytes) -> dict:
    """A post's own page: its title and description as link previews show them (og:title, og:description,
    without a trailing " | Site name"), and its publication time when the page states one."""
    page = page_bytes.decode("utf-8", "replace")
    title = _meta(page, "og:title", "twitter:title")
    if not title:  # the browser tab's title, which often ends " - Site name"
        title = html.unescape(re.sub(r"\s+", " ", (re.search(r"<title[^>]*>(.*?)</title>", page, re.S) or ["", ""])[1]))
        title = re.sub(r"\s+-\s+[^-]{1,25}$", "", title.strip())
    title = re.sub(r"\s+[|–—]\s+[^|–—]{1,40}$", "", title.strip())
    title = re.sub(r"(?<=\S)- [A-Z][^-]{1,30}$", "", title)  # "EmbeddingGemma 2: The Developer Guide- Google Developers Blog"
    when = _meta(page, "article:published_time", "datePublished", "date") or (
        re.search(r'"datePublished"\s*:\s*"([^"]+)"', page) or [None, ""])[1]
    summary = _meta(page, "og:description", "description", "twitter:description") or article_lead(page_bytes)
    return {"title": clean_text(title, 200), "summary": clean_text(summary), "published": parse_date(when) if when else None}


_ABSTRACT = re.compile(r"<h[1-4]\b[^>]*>\s*Abstract\s*</h[1-4]>(.*?)(?=<h[1-4]\b|</section>|$)", re.S | re.I)


def paper_meta(page_bytes: bytes) -> dict:
    """A paper's own page on a lab's publications list (sources.py "abstract"): page_meta, with the text under the
    page's "Abstract" heading as the description, since the link-preview text is the site's slogan on Google's pages
    and the title again on IBM's, and the citation title as the headline (IBM's preview adds " for ICML 2026"; the
    paper's own title also matches its arXiv copy, so it isn't stored twice). Their citation dates are the
    conference's, so the day first seen dates it."""
    meta = page_meta(page_bytes)
    page = page_bytes.decode("utf-8", "replace")
    meta["title"] = clean_text(_meta(page, "citation_title"), 200) or meta["title"]
    m = _ABSTRACT.search(page)
    if m and _plain(m.group(1)):
        meta["summary"] = _plain(m.group(1))
    return meta


PARSERS = {"feed": parse, "anthropic": parse_anthropic, "xai_notes": parse_xai_notes, "perplexity_notes": parse_perplexity_notes, "msit": parse_msit, "digital_my": parse_digital_my, "dinum": parse_dinum, "hf_daily": parse_hf_daily, "arxiv_rss": parse_arxiv_rss,
           "federal_register": parse_federal_register, "govuk": parse_govuk,
           "github_repos": parse_github_repos, "hf_models": parse_hf_models, "hf_trending": parse_hf_trending,
           "github_releases": parse_github_releases,
           "anthropic_models": parse_anthropic_models, "openai_models": parse_openai_models}
