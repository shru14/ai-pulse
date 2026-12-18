"""glossary/learn/: learn the glossary's words on a cloud of them (owner, 18 Dec 2026). Every word in one cloud, sized by
how many stories used it in the last 3 months (the most-used in the middle), a dot before each in its level's shade.
Pick a word and it opens in a pop-up: its meaning, the words to learn before it (picked by hand, LEARN_FIRST) and after
it (the words that list it) gathered round it in a row you can click along, its page and its newest stories.
"""
from __future__ import annotations

import json
import math
import re
from collections import deque
from html import escape

from . import glossary

# New to AI: the words the empty panel offers first (our pick: each makes the next easier to read).
STARTER = ["Machine learning", "LLM", "Token", "Prompt", "AI agent"]
STORIES = 3  # the panel's newest stories with the word, from its own page's list (the last 3 months)
SIZES = (14, 34)  # a word's size in px: no story, the most stories (square-root scale between)
SHOW_NEXT = 6  # learn-next words in the row before a "more" button, easiest first

# Learn first: for each word, the words a reader needs before it and how it builds on them, picked by hand (owner,
# 18 Dec 2026: links by mere mention felt random, e.g. Token -> Rate limit). Read as "<word> <how> <first>", the first
# word at the end or at {}. A word with nothing first is left out. Learn next is the reverse. A product's kind comes before its name.
LEARN_FIRST = {
    # Models
    "activations": [("neural-network", "are the numbers inside a")],
    "attention": [("transformer", "is the key part of a")],
    "autoencoder": [("neural-network", "is a kind of")],
    "autoregressive-model": [("llm", "is the way an {} writes"), ("token", "writes one {} at a time")],
    "checkpoint": [("parameters", "is a saved copy of a model's")],
    "closed-model": [("open-weight-model", "is the opposite of an"), ("api", "is used only through an")],
    "computer-vision": [("machine-learning", "uses")],
    "context-window": [("token", "is counted in")],
    "decision-model": [("llm", "is a faster, cheaper stand-in for an")],
    "deep-learning": [("machine-learning", "is a kind of"), ("neural-network", "uses many-layered")],
    "dense-model": [("parameters", "uses all its"), ("mixture-of-experts", "is the opposite of a")],
    "diffusion-model": [("generative-ai", "is one way to build")],
    "embedding": [("neural-network", "is made by a")],
    "embodied-ai": [("physical-ai", "is a kind of")],
    "flow-matching": [("diffusion-model", "is a newer cousin of the")],
    "foundation-model": [("llm", "is the broad base under many products, like an")],
    "frontier-model": [("foundation-model", "is the most capable kind of")],
    "generative-ai": [("machine-learning", "is a kind of")],
    "gpt": [("llm", "is a family of {}s"), ("transformer", "puts the T in its name from the")],
    "hallucination": [("llm", "is a mistake made by an")],
    "llm": [("machine-learning", "is a kind of")],
    "long-context": [("context-window", "means a very large")],
    "mixture-of-experts": [("parameters", "switches on only some of its")],
    "multilingual-model": [("llm", "is an")],
    "multimodal": [("llm", "goes beyond text, unlike a plain"), ("computer-vision", "adds")],
    "neural-network": [("machine-learning", "is the main tool of")],
    "open-weight-model": [("parameters", "lets anyone download its"), ("open-source", "is not always fully")],
    "parameters": [("neural-network", "are the numbers inside a")],
    "physical-ai": [("self-driving-car", "covers machines like a"), ("humanoid-robot", "covers machines like a")],
    "reasoning-model": [("llm", "is an"), ("chain-of-thought", "is trained to use")],
    "reasoning-trace": [("reasoning-model", "is the working written by a")],
    "small-language-model": [("llm", "is a smaller"), ("parameters", "has fewer")],
    "softmax": [("neural-network", "turns scores into choices inside a")],
    "sparsity": [("parameters", "leaves most {} idle")],
    "state-space-model": [("transformer", "is a rival design to the")],
    "text-to-image-model": [("generative-ai", "is a kind of")],
    "time-series-foundation-model": [("foundation-model", "is a number-forecasting")],
    "token": [("llm", "is the chunk of text read and written by an")],
    "tokenizer": [("token", "cuts text into {}s")],
    "transformer": [("neural-network", "is a design of"), ("llm", "is the design behind almost every")],
    "vla": [("vlm", "adds actions to a"), ("physical-ai", "drives")],
    "vlm": [("multimodal", "is"), ("computer-vision", "joins language to")],
    "world-action-model": [("world-model", "is a"), ("vla", "does in one model the work of a")],
    "world-model": [("physical-ai", "helps {} plan ahead")],
    # Training
    "continual-learning": [("fine-tuning", "is {} that never stops, without forgetting")],
    "contrastive-learning": [("embedding", "trains a model to make good")],
    "dataset": [("machine-learning", "is what feeds")],
    "distillation": [("small-language-model", "is how a big model trains a")],
    "fine-tuning": [("pre-training", "comes after")],
    "frozen-model": [("parameters", "locks its"), ("fine-tuning", "is never changed by")],
    "generalisation": [("dataset", "is doing well beyond the training")],
    "hyperparameter": [("parameters", "is set by people, unlike")],
    "imitation-learning": [("physical-ai", "teaches")],
    "in-context-learning": [("prompt", "learns from the")],
    "kl-divergence": [("reinforcement-learning", "keeps a model steady during {}")],
    "lora": [("fine-tuning", "is a cheap way of")],
    "on-policy-distillation": [("distillation", "is a kind of"), ("reinforcement-learning", "borrows from")],
    "on-policy-learning": [("reinforcement-learning", "is a kind of")],
    "optimizer": [("parameters", "decides how to change the")],
    "post-training": [("pre-training", "comes after")],
    "pre-training": [("llm", "is the first stage of building an"), ("dataset", "reads a vast")],
    "pruning": [("parameters", "cuts the least useful")],
    "quantization": [("parameters", "stores {} with less precision")],
    "reinforcement-learning": [("machine-learning", "is a kind of")],
    "reward-model": [("reinforcement-learning", "gives the scores in")],
    "rlhf": [("reinforcement-learning", "is a kind of"), ("reward-model", "learns people's taste with a")],
    "scaling-laws": [("parameters", "track gains from more"), ("compute", "track gains from more")],
    "self-supervised-learning": [("pre-training", "is how most of the learning is done in")],
    "sim-to-real": [("physical-ai", "is a way to train")],
    "supervised-fine-tuning": [("fine-tuning", "is a kind of")],
    "synthetic-data": [("dataset", "is a computer-made")],
    # Agents & products
    "a2a": [("multi-agent-system", "is a standard for talking in a")],
    "agent-harness": [("ai-agent", "is the software that makes an"), ("tool-use", "sets up the model's {}")],
    "agent-memory": [("ai-agent", "lets an {} remember")],
    "agent-skills": [("ai-agent", "are know-how packs for an"), ("prompt", "are saved, reusable {}s")],
    "ai-agent": [("chatbot", "takes actions, beyond a")],
    "ai-companion": [("chatbot", "is a friendly")],
    "ai-gateway": [("api", "sits in front of each model's")],
    "ai-search": [("chatbot", "answers in writing, like a")],
    "chatbot": [("llm", "runs on an")],
    "coding-agent": [("ai-agent", "is an")],
    "computer-use-agent": [("ai-agent", "is an")],
    "copilot": [("chatbot", "is built into your tools, unlike a stand-alone")],
    "deep-research": [("ai-search", "is a long, thorough"), ("ai-agent", "works like an")],
    "full-duplex-voice-model": [("voice-assistant", "lets you interrupt a")],
    "grounding": [("hallucination", "cuts down on")],
    "human-in-the-loop": [("ai-agent", "puts a person beside an")],
    "inference": [("machine-learning", "is the running, not the training, in")],
    "latency": [("inference", "is the wait during")],
    "long-horizon-task": [("ai-agent", "is a long job for an")],
    "mcp": [("ai-agent", "plugs tools into an"), ("tool-use", "is a standard for")],
    "model-hardware-standard": [("mcp", "is, for devices, what tools have in")],
    "model-routing": [("inference", "picks a model for each request at")],
    "multi-agent-system": [("ai-agent", "is a team of more than one")],
    "multi-turn": [("chatbot", "is a back-and-forth with a")],
    "music-generation": [("generative-ai", "is")],
    "ocr": [("computer-vision", "is the text-reading part of")],
    "on-device-ai": [("small-language-model", "usually runs a")],
    "orchestration": [("multi-agent-system", "directs a")],
    "prompt": [("chatbot", "is what you type to a")],
    "rag": [("llm", "lets an {} look things up"), ("grounding", "is a common way of")],
    "rate-limit": [("api", "caps use of an")],
    "recommender-system": [("machine-learning", "uses")],
    "reranker": [("rag", "sorts the results found in")],
    "sdk": [("api", "is ready-made code for an")],
    "self-improving-agent": [("ai-agent", "is an")],
    "smart-glasses": [("voice-assistant", "carry a")],
    "speech-to-speech-model": [("speech-recognition", "skips the text step of"), ("voice-assistant", "makes a {} reply faster")],
    "tool-use": [("ai-agent", "is the main skill of an")],
    "vector-database": [("embedding", "stores and searches {}s"), ("rag", "is the usual memory behind")],
    "voice-assistant": [("speech-recognition", "is built on")],
    # Safety & security
    "ai-safety-institute": [("frontier-model", "tests each"), ("evals", "runs")],
    "ai-slop": [("generative-ai", "is junk made with")],
    "deepfake": [("generative-ai", "is a fake made with")],
    "evals": [("benchmark", "test behaviour too, beyond a")],
    "existential-risk": [("superintelligence", "is the worst-case worry about")],
    "guardrails": [("prompt", "filter each")],
    "interpretability": [("neural-network", "looks inside a"), ("activations", "reads the")],
    "jailbreak": [("guardrails", "tricks its way past")],
    "malware": [("cyberattack", "is a tool of")],
    "post-quantum-cryptography": [("encryption", "is a new kind of"), ("quantum-computing", "is built to survive")],
    "prompt-injection": [("prompt", "is a hidden, hostile"), ("ai-agent", "hijacks an")],
    "recursive-self-improvement": [("agi", "is one feared route to")],
    "red-teaming": [("evals", "is an attacking kind of")],
    "sandbox": [("ai-agent", "fences in an")],
    "superintelligence": [("agi", "goes far beyond")],
    "synthid": [("watermarking", "is Google DeepMind's")],
    "voice-cloning": [("deepfake", "is the voice kind of")],
    "vulnerability": [("cyberattack", "is the way in for a")],
    "watermarking": [("generative-ai", "labels what is made with")],
    # Chips & compute
    "ai-accelerator": [("gpu", "includes the")],
    "asic": [("ai-accelerator", "is a custom-built")],
    "behind-the-meter": [("data-center", "is on-site power for a")],
    "bf16-and-fp8": [("parameters", "are formats for storing")],
    "compute": [("gpu", "is mostly"), ("data-center", "lives in the")],
    "cpu": [("semiconductor", "is a general-purpose")],
    "cuda": [("gpu", "is the software for programming a")],
    "data-center-water-use": [("data-center", "is the water used by a")],
    "dram": [("semiconductor", "is a memory")],
    "export-controls": [("semiconductor", "limit the sale of {}s")],
    "flash-storage": [("dram", "keeps data when the power is off, unlike")],
    "flops": [("compute", "is how to count")],
    "gpu": [("semiconductor", "is a")],
    "gpu-cluster": [("gpu", "links thousands of {}s"), ("data-center", "fills a")],
    "gpu-kernel": [("gpu", "is a small program on a"), ("cuda", "is often written in")],
    "grid-connection": [("data-center", "brings power to a")],
    "hbm": [("dram", "is a stacked kind of"), ("ai-accelerator", "sits next to each")],
    "interconnect": [("gpu-cluster", "links up the chips of a")],
    "jax": [("gpu", "runs maths fast on a"), ("open-source", "is")],
    "kubernetes": [("open-source", "is")],
    "kv-cache": [("token", "remembers each earlier"), ("context-window", "fills up the")],
    "liquid-cooling": [("data-center", "cools the racks of a")],
    "neocloud": [("gpu", "rents out {}s"), ("hyperscaler", "is a smaller rival to a")],
    "npu": [("ai-accelerator", "is a small"), ("on-device-ai", "powers")],
    "on-premises": [("data-center", "uses your own, not a rented,")],
    "prefill-and-decode": [("token", "reads your prompt's {}s, then writes new ones"), ("inference", "are the two stages of")],
    "qubit": [("quantum-computing", "is the basic unit of")],
    "rack-scale-system": [("gpu-cluster", "is a one-rack")],
    "risc-v": [("cpu", "is an open design for a")],
    "silicon-photonics": [("interconnect", "uses light as the")],
    "sovereign-ai": [("data-center", "builds a country's own")],
    "speculative-decoding": [("inference", "speeds up"), ("token", "drafts several {}s ahead")],
    "supercomputer": [("data-center", "fills a")],
    "throughput": [("latency", "is the other half of speed, with"), ("token", "counts {}s per second")],
    "tpu": [("ai-accelerator", "is Google's")],
    # Law & policy
    "algorithmic-bias": [("dataset", "often comes from a skewed")],
    "chip-smuggling": [("export-controls", "breaks")],
    "code-of-practice": [("general-purpose-ai", "sets voluntary rules for")],
    "copyright-and-fair-use": [("web-crawler", "is the legal fight over what is copied by a")],
    "data-sovereignty": [("personal-data", "keeps {} in its home country")],
    "general-purpose-ai": [("eu-ai-act", "is a term from the"), ("foundation-model", "is the law's name for a")],
    "high-risk-ai": [("eu-ai-act", "is the strictest level of the")],
    "iso-iec-standard": [("ai-governance", "sets out good")],
    "nist": [("ai-governance", "writes US guidance on")],
    "web-crawler": [("dataset", "gathers a training")],
    # Money & business
    "acquihire": [("valuation", "buys a company for its team, at a {}")],
    "ai-bubble": [("valuation", "is the worry that each {} is too high")],
    "arr": [("valuation", "is the revenue behind a")],
    "hyperscaler": [("data-center", "builds most of the world's {}s")],
    "ipo": [("valuation", "sets a public")],
    "valuation": [("funding-rounds", "is the price set in")],
    # Research
    "ai-scientist": [("ai-agent", "is a research")],
    "arxiv": [("preprint", "is where most AI {}s go up first")],
    "chain-of-thought": [("prompt", "can be asked for in a")],
    "closed-loop": [("ai-scientist", "is the lab loop run by an")],
    "cset-and-metr": [("frontier-model", "study each"), ("evals", "run")],
    "jepa": [("world-model", "is an approach to a"), ("embedding", "predicts in")],
    "latent": [("embedding", "is the hidden space where each {} lives")],
    "leaderboard": [("benchmark", "ranks models on a")],
    "llm-as-a-judge": [("llm", "uses an {} as a grader"), ("evals", "is a cheap way to run")],
    "medical-imaging": [("computer-vision", "is read by")],
    "open-ended-task": [("ai-agent", "is a hard test for an")],
    "osworld": [("benchmark", "is a"), ("computer-use-agent", "tests each")],
    "protein-structure-prediction": [("drug-discovery", "speeds up")],
    "state-of-the-art": [("benchmark", "is the best score on a")],
    "swe-bench": [("benchmark", "is a coding"), ("coding-agent", "tests each")],
    "test-time-compute": [("reasoning-model", "is the extra thinking of a"), ("compute", "spends more")],
    "training-free-method": [("prompt", "often just changes the")],
    "zero-shot-few-shot": [("prompt", "puts few or no examples in the"), ("in-context-learning", "is a test of")],
    # Names: a product's kind comes first
    "character-ai": [("ai-companion", "is an")],
    "claude": [("llm", "is Anthropic's"), ("chatbot", "is also a")],
    "cloud-ai-platforms": [("hyperscaler", "are run by each"), ("api", "rent models through an")],
    "cosmos": [("world-model", "is Nvidia's")],
    "deepseek": [("open-weight-model", "makes an"), ("reasoning-model", "makes a")],
    "flux": [("text-to-image-model", "is a")],
    "gemini": [("llm", "is Google's"), ("chatbot", "is also a")],
    "glm": [("open-weight-model", "is Zhipu AI's")],
    "grok": [("chatbot", "is xAI's")],
    "hugging-face": [("open-weight-model", "is where people share each {}"), ("dataset", "also shares each {}")],
    "kimi": [("open-weight-model", "is Moonshot AI's")],
    "llama": [("open-weight-model", "is Meta's")],
    "longcat": [("llm", "is Meituan's")],
    "mistral": [("open-weight-model", "makes {}s")],
    "nemotron": [("open-weight-model", "is Nvidia's")],
    "openclaw": [("ai-agent", "is an"), ("open-source", "is")],
    "qwen": [("open-weight-model", "is Alibaba's")],
    "seedance": [("text-to-image-model", "is ByteDance's video version of a")],
}


def _in_sentence(e: dict) -> str:
    """A word as it reads inside a sentence: "machine learning", but "LLM", "AI agent", "EU AI Act" and names as they are."""
    t = e["term"]
    return t if e["group"] == "Names" or len(t) < 2 or not t[1].islower() else t[0].lower() + t[1:]


def how(word: str, first: str, phrase: str) -> str:
    """The line on the arrow: "LLM is a kind of machine learning", "Tokenizer cuts text into tokens"."""
    by_id = {e["id"]: e for e in glossary.ENTRIES}
    named = _in_sentence(by_id[first])
    return f'{by_id[word]["term"]} ' + (phrase.replace("{}", named) if "{}" in phrase else f"{phrase} {named}")


def links() -> list[tuple[str, str, str]]:
    """Every "learn first" from LEARN_FIRST: (word, the word to learn before it, how it builds on it)."""
    return [(e["id"], key, how(e["id"], key, phrase)) for e in glossary.ENTRIES for key, phrase in LEARN_FIRST.get(e["id"], ())]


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
    """The cloud's section: a search, a start line, the cloud (each word a link to its page), the pop-up a picked word
    opens in, and the data it reads. `stories`: each word's stories in the last 3 months, newest first (its size, the
    pop-up's list)."""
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
                         for c in cs[:STORIES]] for k, cs in stories.items() if cs}}
    raw = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    options = "".join(f'<option value="{escape(e["term"])}"></option>'
                      for e in sorted(glossary.ENTRIES, key=lambda e: e["term"].lower()))
    key = "".join(f'<span><i class="dot l{k}"></i>{lv}</span>' for k, lv in enumerate(glossary.LEVELS))
    by_term = {e["term"]: e for e in glossary.ENTRIES}
    start = "".join(f'<button type="button" class="gm-chip" data-w="{by_term[t]["id"]}"><i class="dot '
                    f'l{glossary.LEVELS.index(glossary.difficulty(by_term[t]))}"></i>{escape(t)}</button>' for t in STARTER)
    return (
        '<form class="gm-find" role="search" id="gm-find"><label for="gm-q">Which AI word do you want to understand?'
        '</label><div><input id="gm-q" list="gm-words" autocomplete="off" placeholder="Type a word, such as Token">'
        f'<button type="submit">Show me</button></div><datalist id="gm-words">{options}</datalist>'
        '<p class="gm-note" id="gm-note" hidden></p></form>\n'
        f'<p class="gm-key">{key}<span>The bigger the word, the more stories used it in the last 3 months.</span></p>\n'
        f'<div class="gm-start" id="gm-start"><span>New to AI? Start with</span>{start}'
        '<button type="button" class="gm-chip gm-luck" id="gm-luck">Surprise me</button>'
        '<span class="gm-seen" id="gm-seen" hidden></span></div>\n'
        f'<div class="gm-cloud" id="gm-map">\n{words}\n</div>\n'
        '<dialog class="gm-pop" id="gm-pop" aria-labelledby="gm-pop-t"></dialog>\n'
        f'<script type="application/json" id="map-data">{raw}</script>\n{SCRIPT}')


# The cloud at work: pick a word (click, search, Surprise me, ?w= in the address) and it opens in a pop-up: the words to
# learn first point in to it and it points on to the words to learn next, each arrow saying how; those words glide out
# of the cloud into place, and a click moves along. A trail keeps the words visited this time; the cloud marks every word
# explored (kept in this browser) and counts them. Esc, Close or a click outside shuts the pop-up.
SCRIPT = r"""<script>
(() => {
  const D = JSON.parse(document.getElementById("map-data").textContent), LV = ["Easy", "Medium", "Hard"], MORE = %d;
  const W = {}, byTerm = {}, uses = {}, usedBy = {};
  D.words.forEach(w => { W[w.id] = w; byTerm[w.t.toLowerCase()] = w.id; uses[w.id] = []; usedBy[w.id] = []; });
  D.links.forEach(([a, b, how]) => { uses[a].push({id: b, how}); usedBy[b].push({id: a, how}); });
  const map = document.getElementById("gm-map"), pop = document.getElementById("gm-pop"), seenNote = document.getElementById("gm-seen");
  const q = document.getElementById("gm-q"), note = document.getElementById("gm-note");
  const pill = {}; map.querySelectorAll("a[data-w]").forEach(a => pill[a.dataset.w] = a);
  const make = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text) x.textContent = text; return x; };
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches, KEEP = "gm-explored";
  let seen = new Set(), trail = [];
  try { seen = new Set(JSON.parse(localStorage.getItem(KEEP) || "[]").filter(k => W[k])); } catch (e) {}
  function mark() {  // the words explored so far, marked in the cloud and counted
    Object.entries(pill).forEach(([k, a]) => a.classList.toggle("seen", seen.has(k)));
    seenNote.hidden = !seen.size;
    seenNote.textContent = `You have explored ${seen.size} of ${D.words.length} words`;
  }
  // learn next: ideas before product names, easiest first
  const order = (a, b) => (W[a.id].g === "Names") - (W[b.id].g === "Names") || W[a.id].l - W[b.id].l || W[a.id].t.localeCompare(W[b.id].t);
  function chip(id, main) {  // a word: its level dot and name; a click moves along to it
    const b = make("button", "gm-chip" + (main ? " here" : "") + (seen.has(id) && !main ? " seen" : "")); b.type = "button"; b.dataset.w = id;
    b.append(make("i", `dot l${W[id].l}`), W[id].t);
    if (main) b.disabled = true; else b.addEventListener("click", () => pick(id));
    return b;
  }
  function arrow(how, side) {  // a thin arrow towards the next word to learn, with how the two connect on it
    const a = make("span", "gm-arr " + side); a.append(make("em", "", how)); return a;
  }
  function side(cls, head, items, none, all) {
    const g = make("div", "gm-side " + cls); g.append(make("p", "gm-gh", head));
    if (!items.length) g.append(make("p", "gm-none", none));
    (all ? items : items.slice(0, MORE)).forEach(x => {
      const row = make("div", "gm-link");
      cls === "gm-first" ? row.append(chip(x.id), arrow(x.how, "in")) : row.append(arrow(x.how, "out"), chip(x.id));
      g.append(row);
    });
    if (!all && items.length > MORE) {
      const more = make("button", "gm-more", `${items.length - MORE} more`); more.type = "button";
      more.addEventListener("click", () => g.replaceWith(side(cls, head, items, none, true)));
      g.append(more);
    }
    return g;
  }
  function glide(from) {  // each word starts where it was (cloud or pop-up) and moves to its place
    if (still) return;
    pop.querySelectorAll(".gm-chip[data-w]").forEach(c => {
      const a = from[c.dataset.w]; if (!a) return;
      const b = c.getBoundingClientRect();
      c.animate([{transform: `translate(${a.left - b.left}px, ${a.top - b.top}px)`, opacity: .3}, {transform: "none", opacity: 1}],
                {duration: 480, easing: "cubic-bezier(.2,.7,.2,1)"});
    });
    pop.querySelectorAll(".gm-arr").forEach(a => a.animate([{opacity: 0}, {opacity: 0, offset: .5}, {opacity: 1}], {duration: 600}));
  }
  function story(c) {  // a story that uses the word: its headline (to the story), its outlet and day
    const li = make("li", "gm-story"), a = make("a", "", c.t); a.href = c.u; a.rel = "noopener";
    const d = new Date(c.d + "T12:00:00Z").toLocaleDateString("en-GB", {day: "numeric", month: "short", timeZone: "UTC"});
    li.append(a, make("p", "", [c.s, d].filter(Boolean).join(" · "))); return li;
  }
  function pick(id) {
    const w = W[id]; if (!w) return;
    note.hidden = true;
    const first = uses[id].slice().sort(order), next = usedBy[id].slice().sort(order);
    const from = {};  // where each word is now: in the pop-up already, or in the cloud
    [id, ...first.map(x => x.id), ...next.map(x => x.id)].forEach(k => {
      const old = pop.open && pop.querySelector(`.gm-chip[data-w="${k}"]`); from[k] = (old || pill[k]).getBoundingClientRect();
    });
    if (!pop.open) trail = [];
    trail = trail.filter(k => k !== id).concat(id).slice(-8);
    seen.add(id); try { localStorage.setItem(KEEP, JSON.stringify([...seen])); } catch (e) {}
    mark();
    const head = make("div", "gm-head"), close = make("button", "gm-x", "Close"); close.type = "button";
    close.addEventListener("click", () => pop.close());
    const h = make("h2", "", w.t); h.id = "gm-pop-t";
    const tags = make("span", "gm-tags"); tags.append(make("span", `lv l${w.l}`, LV[w.l]), make("span", "gm-grp", w.g));
    const title = make("div"); title.append(h, tags); head.append(title, close);
    const mid = make("div", "gm-mid"); mid.append(chip(id, true));
    const flow = make("div", "gm-flow");
    flow.append(side("gm-first", "Learn first", first, "Nothing first: a good place to start."), mid,
                side("gm-next", "Then learn", next, "No word builds on it yet."));
    const parts = [head, make("p", "gm-def", w.d), flow];
    if (trail.length > 1) {
      const t = make("p", "gm-trail"); t.append(make("span", "", "Your trail"));
      trail.forEach((k, n) => { if (n) t.append(make("span", "gm-sep", "→")); t.append(k === id ? make("span", "gm-now", W[k].t) : chip(k)); });
      parts.push(t);
    }
    const page = make("a", "gm-go", `Read the full ${w.t} page`); page.href = `/glossary/${id}/`;
    const news = make("div", "gm-part"); news.append(make("h3", "", "In the news"));
    const stories = D.news[id] || [];
    if (stories.length) { const ul = make("ul"); stories.forEach(c => ul.append(story(c))); news.append(ul); }
    else news.append(make("p", "gm-none", "No story has used it in the last 3 months."));
    pop.replaceChildren(...parts, page, news);
    if (!pop.open) pop.showModal();
    pop.scrollTop = 0;
    glide(from);
    history.replaceState(null, "", `${location.pathname}?w=${id}`);
  }
  pop.addEventListener("close", () => history.replaceState(null, "", location.pathname));
  pop.addEventListener("click", ev => { if (ev.target === pop) pop.close(); });  // a click outside the box shuts it
  document.addEventListener("click", ev => {
    const a = ev.target.closest("#gm-map a[data-w], #gm-start button[data-w]"); if (!a) return;
    ev.preventDefault(); pick(a.dataset.w);
  });
  document.getElementById("gm-luck").addEventListener("click", () => {  // a word not explored yet, if any is left
    const left = D.words.filter(w => !seen.has(w.id)), pool = left.length ? left : D.words;
    pick(pool[Math.floor(Math.random() * pool.length)].id);
  });
  document.getElementById("gm-find").addEventListener("submit", ev => {
    ev.preventDefault();
    const v = q.value.trim().toLowerCase(); if (!v) return;
    const id = byTerm[v] || D.words.find(w => w.t.toLowerCase().includes(v))?.id;
    if (id) pick(id);
    else { note.textContent = "That word isn't in the glossary yet. Try another, or pick one in the cloud."; note.hidden = false; }
  });
  q.addEventListener("change", () => { const id = byTerm[q.value.trim().toLowerCase()]; if (id) pick(id); });
  mark();
  const w0 = new URLSearchParams(location.search).get("w"); if (W[w0]) pick(w0);
})();
</script>""" % SHOW_NEXT
