"""glossary/learn/: learn the glossary's words along short routes (owner, 21 Dec 2026: routes replaced the topic boxes,
which replaced the cloud on 18 Dec). Each route is a row of words in the order to learn them, each word saying how it
builds on one before it (LEARN_FIRST). Every word, by topic, sits in a fold under the routes: one box per topic, its
words Easy to Hard (the most-used first within a level), a dot before each in its level's shade.
Pick a word and it opens in a pop-up: its meaning, the words to learn before it (picked by hand, LEARN_FIRST) and after
it (the words that list it) gathered round it in a row you can click along, its page and its newest stories.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date
from html import escape

from . import glossary

STORIES = 3  # the panel's newest stories with the word, from its own page's list (the last 3 months)
# where a word shows up: the site's streams, as their tabs name them, and their pages
WHERE = {"news": ("Industry", "/industry/"), "tool": ("Releases", "/releases/"), "research": ("Research", "/research/"),
         "policy": ("Policy", "/policy/"), "regulation": ("Regulation", "/regulation/"), "infra": ("Infra", "/infra/")}
SHOW = 12  # the words a topic box opens on (its easiest); the rest unfold under "N more"
WEEKS = 13  # the story pulse: stories a week, over the last 3 months
WITH = 6  # the words it travels with: the most often in the same stories (glossary_pages.TOGETHER_DAYS)
SHOW_NEXT = 4  # learn-first and learn-next words in a row before a "more" button, easiest first (the pop-up fits a laptop)
RISE = 3, 2  # rising: at least 3 stories in the last 7 days, and at least twice its weekly average in the 12 weeks before
RISING = 6  # the rising words the start line shows, the steepest first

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
    "context-window": [("token", "is counted in {}s")],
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

# Learning routes: a few short rows of words in the order to learn them, picked by hand (owner, 21 Dec 2026). Each word
# after the first has a LEARN_FIRST link to a word earlier in its route, and that link's line is shown under it.
ROUTES = [
    ("How a chatbot works", ["machine-learning", "llm", "token", "context-window", "chatbot", "prompt", "reasoning-model"]),
    ("Inside the model", ["machine-learning", "neural-network", "parameters", "transformer", "attention", "mixture-of-experts"]),
    ("How a model is trained", ["machine-learning", "llm", "pre-training", "fine-tuning", "reinforcement-learning", "rlhf"]),
    ("From chatbot to agent", ["chatbot", "ai-agent", "tool-use", "mcp", "coding-agent", "multi-agent-system"]),
    ("Tricking AI, and the guards", ["chatbot", "prompt", "guardrails", "jailbreak", "prompt-injection"]),
    ("Fakes and labels", ["machine-learning", "generative-ai", "deepfake", "voice-cloning", "watermarking", "synthid"]),
    ("The chips that run AI", ["semiconductor", "gpu", "cuda", "ai-accelerator", "hbm", "gpu-cluster", "export-controls"]),
    ("AI and money", ["funding-rounds", "valuation", "arr", "ipo", "ai-bubble"]),
    ("Rules for AI in Europe", ["eu-ai-act", "high-risk-ai", "general-purpose-ai", "code-of-practice"]),
]


def route_steps(ids: list[str]) -> list[tuple[str, str]]:
    """A route's words, each with how it builds on a word before it in the route ("" for the first): the latest such
    word wins, so the line points back to the step just read where it can."""
    steps = []
    for n, k in enumerate(ids):
        before = [(f, ph) for f, ph in LEARN_FIRST.get(k, ()) if f in ids[:n]]
        f, ph = max(before, key=lambda x: ids.index(x[0])) if before else ("", "")
        steps.append((k, how(k, f, ph) if f else ""))
    return steps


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


def lv(e: dict) -> int:
    return glossary.LEVELS.index(glossary.difficulty(e))


def boxes(counts: dict[str, int]) -> dict[str, list[dict]]:
    """Each topic's words, in the glossary's topic order: Easy to Hard, the most-used first within a level."""
    out: dict[str, list[dict]] = {g: [] for g in glossary.GROUPS}
    for e in sorted(glossary.ENTRIES, key=lambda e: (lv(e), -counts.get(e["id"], 0), e["term"].lower())):
        out[e["group"]].append(e)
    return {g: es for g, es in out.items() if es}


def pulse(cards: list[dict], today: date) -> list[int]:
    """Stories a week over the last WEEKS weeks, oldest first; the last week ends today."""
    weeks = [0] * WEEKS
    for c in cards:
        n = (today - date.fromisoformat(c["date"][:10])).days // 7
        if 0 <= n < WEEKS:
            weeks[WEEKS - 1 - n] += 1
    return weeks


def rise(weeks: list[int]) -> float:
    """How steeply a word is rising: its last 7 days against its weekly average before (at least 1); 0 if not rising."""
    now, before = weeks[-1], max(1.0, sum(weeks[:-1]) / max(1, len(weeks) - 1))
    return now / before if now >= RISE[0] and now >= RISE[1] * before else 0.0


def slug(group: str) -> str:
    return "t-" + re.sub(r"[^a-z0-9]+", "-", group.lower()).strip("-")


def spark(weeks: list[int]) -> str:
    """A rising word's last 6 weeks as a tiny line, for its chip."""
    w, top = weeks[-6:], max(weeks[-6:]) or 1
    pts = " ".join(f"{1 + n * 5.2:.1f},{11 - v / top * 10:.1f}" for n, v in enumerate(w))
    return f'<svg class="gm-tiny" viewBox="0 0 28 12" aria-hidden="true"><polyline points="{pts}"/></svg>'


def body(arrows: list[tuple[str, str, str]], stories: dict[str, list[dict]] | None = None, today: date | None = None,
         together: dict[str, list[str]] | None = None) -> str:
    """The page's section: a search, a start line, a box per topic (each word a link to its page), the pop-up a picked
    word opens in, and the data it reads. `stories`: each word's stories in the last 3 months, newest first (its place
    in its box, the pop-up's list, its pulse and where it shows up). `together`: the words most often in the same
    stories, for each word."""
    stories, together = stories or {}, together or {}
    today = today or max((c["date"][:10] for cs in stories.values() for c in cs), default=None)
    today = date.fromisoformat(today) if isinstance(today, str) else today
    counts = {k: len(cs) for k, cs in stories.items()}
    weeks = {k: pulse(cs, today) for k, cs in stories.items() if cs and today}
    up = {k: r for k, r in ((k, rise(w)) for k, w in weeks.items()) if r}

    def why(k: str) -> str:  # a rising word's numbers, in its chip's tooltip
        before = sum(weeks[k][:-1]) / (WEEKS - 1)
        return f' title="Rising: {weeks[k][-1]} stories in the last 7 days, about {before:.0f} a week before"'
    by_id = {e["id"]: e for e in glossary.ENTRIES}
    routes = "\n".join(
        f'<section class="gr-route" id="r-{re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")}" data-n="{len(ids)}">'
        f'<h3>{escape(t)} <span class="gm-prog">{len(ids)} words</span></h3><i class="gm-bar" aria-hidden="true"><b></b></i>'
        f'<ol class="gr-steps">'
        + "".join(f'<li><a class="gr-w" href="/glossary/{k}/" data-w="{k}"><i class="dot l{lv(by_id[k])}"></i>'
                  f'{escape(by_id[k]["term"])}</a>' + (f'<p class="gr-how">{escape(h)}</p>' if h else '') + '</li>'
                  for k, h in route_steps(ids))
        + '</ol></section>'
        for t, ids in ROUTES)
    words = "\n".join(
        f'<section class="gm-box" id="{slug(g)}" data-n="{len(es)}"><h3>{escape(g)} <span class="gm-prog">{len(es)} '
        f'words</span></h3><i class="gm-bar" aria-hidden="true"><b></b></i><div class="gm-words">'
        + "".join(f'<a class="gw{" extra" if n >= SHOW else ""}{" up" if e["id"] in up else ""}" href="/glossary/{e["id"]}/" '
                  f'data-w="{e["id"]}"{why(e["id"]) if e["id"] in up else ""}>'
                  f'<i class="dot l{lv(e)}"></i>{escape(e["term"])}{"<em>↑</em>" if e["id"] in up else ""}</a>'
                  for n, e in enumerate(es))
        + (f'<button type="button" class="gm-more gm-unfold">{len(es) - SHOW} more</button>' if len(es) > SHOW else '')
        + '</div></section>'
        for g, es in boxes(counts).items())
    data = {"words": [{"id": e["id"], "t": e["term"], "g": e["group"], "l": glossary.LEVELS.index(glossary.difficulty(e)),
                       "d": _first_sentence(e["def"])} for e in glossary.ENTRIES],
            "links": arrows,
            "news": {k: [{"t": c["title"].strip(), "u": c["url"], "s": c.get("source") or "", "d": c["date"]}
                         for c in cs[:STORIES]] for k, cs in stories.items() if cs},
            "pulse": weeks, "up": sorted(up, key=lambda k: -up[k]),
            "where": {k: dict(Counter(c.get("category") for c in cs if c.get("category") in WHERE).most_common())
                      for k, cs in stories.items() if cs},
            "with": {k: v[:WITH] for k, v in together.items() if v},
            "end": today.isoformat() if today else "", "streams": WHERE}
    raw = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    options = "".join(f'<option value="{escape(e["term"])}"></option>'
                      for e in sorted(glossary.ENTRIES, key=lambda e: e["term"].lower()))
    key = "".join(f'<span><i class="dot l{k}"></i>{lv}</span>' for k, lv in enumerate(glossary.LEVELS))
    rising = "".join(f'<button type="button" class="gm-chip gm-rising" data-w="{k}"{why(k)}><i class="dot l{lv(by_id[k])}">'
                     f'</i>{escape(by_id[k]["term"])}{spark(weeks[k])}</button>'
                     for k in sorted(up, key=lambda k: -up[k])[:RISING])
    return (
        '<section class="gm-stage">\n'
        '<form class="gm-find" role="search" id="gm-find"><label for="gm-q">Which AI word do you want to understand?'
        '</label><div><input id="gm-q" list="gm-words" autocomplete="off" placeholder="Type a word, such as Token">'
        f'<button type="submit">Show me</button></div><datalist id="gm-words">{options}</datalist>'
        '<p class="gm-note" id="gm-note" hidden></p></form>\n'
        '<div class="gm-start" id="gm-start"><span>New to AI? Start with the first route, or</span>'
        '<button type="button" class="gm-chip gm-luck" id="gm-luck">Surprise me</button>'
        '<span class="gm-seen" id="gm-seen" hidden></span></div>\n'
        + (f'<div class="gm-start gm-rise"><span>Rising this week</span>{rising}</div>\n' if rising else '')
        + '</section>\n'
        f'<div id="gm-map">\n<div class="gr-routes">\n{routes}\n</div>\n'
        f'<details class="gm-all" id="gm-all"><summary>All {len(glossary.ENTRIES)} words, by topic</summary>\n'
        f'<div class="gm-boxes">\n{words}\n</div>\n</details>\n</div>\n'
        f'<div class="gm-foot"><p class="gm-key">{key}<span>Each route goes from the first word to learn to the last.</span>'
        + ('<span><em class="gm-upk">↑</em>Rising: twice its usual stories in the last 7 days</span>' if up else '')
        + '</p></div>\n'
        '<dialog class="gm-pop" id="gm-pop" aria-labelledby="gm-pop-t"></dialog>\n'
        f'<script type="application/json" id="map-data">{raw}</script>\n{SCRIPT}')


# The boxes at work: pick a word (click, search, Surprise me, ?w= in the address) and it opens in a pop-up: the words to
# learn first point in to it and it points on to the words to learn next, each arrow saying how; those words glide out
# of the boxes into place, and a click moves along. A trail keeps the words visited this time; the boxes mark every word
# explored (kept in this browser) and count them. Esc, Close or a click outside shuts the pop-up.
SCRIPT = r"""<script>
(() => {
  const D = JSON.parse(document.getElementById("map-data").textContent), LV = ["Easy", "Medium", "Hard"], MORE = %d;
  const W = {}, byTerm = {}, uses = {}, usedBy = {};
  D.words.forEach(w => { W[w.id] = w; byTerm[w.t.toLowerCase()] = w.id; uses[w.id] = []; usedBy[w.id] = []; });
  D.links.forEach(([a, b, how]) => { uses[a].push({id: b, how}); usedBy[b].push({id: a, how}); });
  const map = document.getElementById("gm-map"), pop = document.getElementById("gm-pop"), seenNote = document.getElementById("gm-seen");
  const q = document.getElementById("gm-q"), note = document.getElementById("gm-note");
  const pills = {}; map.querySelectorAll("a[data-w]").forEach(a => (pills[a.dataset.w] ||= []).push(a));  // a word sits in routes and in its topic
  const all = [...map.querySelectorAll("a[data-w]")], spot = k => (pills[k] || []).find(a => a.offsetParent) || (pills[k] || [])[0];
  const make = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text) x.textContent = text; return x; };
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches, KEEP = "gm-explored";
  let seen = new Set(), trail = [];
  try { seen = new Set(JSON.parse(localStorage.getItem(KEEP) || "[]").filter(k => W[k])); } catch (e) {}
  function mark() {  // the words explored so far, marked in the boxes and counted
    all.forEach(a => a.classList.toggle("seen", seen.has(a.dataset.w)));
    seenNote.hidden = !seen.size;
    seenNote.textContent = `You have explored ${seen.size} of ${D.words.length} words`;
    map.querySelectorAll(".gm-box, .gr-route").forEach(box => {  // each route's and topic's progress: a count, a bar that fills, a stamp when done
      const n = +box.dataset.n, k = [...box.querySelectorAll("a[data-w]")].filter(a => seen.has(a.dataset.w)).length;
      box.querySelector(".gm-prog").textContent = k ? `${k} of ${n} explored` : `${n} words`;
      box.querySelector(".gm-bar b").style.width = (100 * k / n).toFixed(1) + "%%";
      box.classList.toggle("gm-done", k === n);
    });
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
  function glide(from) {  // each word starts where it was (its box or the pop-up) and moves to its place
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
  // what the site has on the word, drawn small: its story pulse, where it shows up, the words it travels with
  const NS = "http://www.w3.org/2000/svg", svgEl = (tag, at) => { const x = document.createElementNS(NS, tag); Object.entries(at).forEach(([k, v]) => x.setAttribute(k, v)); return x; };
  const day = d => d.toLocaleDateString("en-GB", {day: "numeric", month: "short", timeZone: "UTC"});
  function panel(head, note) { const b = make("div", "gm-panel"); b.append(make("h3", "", head)); if (note) b.append(make("p", "gm-none", note)); return b; }
  function pulseBox(id) {  // stories a week over 3 months, a thin line; the busiest week marked and named
    const p = D.pulse[id], total = p ? p.reduce((a, b) => a + b, 0) : 0;
    if (!total) return panel("Story pulse", "No story has used it in the last 3 months.");
    const b = panel("Story pulse"), w = 280, h = 70, top = Math.max(...p), k = p.indexOf(top);
    const x = n => 5 + n * (w - 10) / (p.length - 1), y = v => h - 5 - v / top * (h - 16);
    const end = new Date(D.end + "T12:00:00Z"), start = new Date(end - ((p.length - 1 - k) * 7 + 6) * 864e5);
    const svg = svgEl("svg", {viewBox: `0 0 ${w} ${h}`, class: "gm-spark", role: "img",
      "aria-label": `Stories a week over the last 3 months: ${p.join(", ")}`});
    svg.append(svgEl("line", {x1: 0, x2: w, y1: h - 5, y2: h - 5, class: "base"}),
               svgEl("polyline", {points: p.map((v, n) => `${x(n)},${y(v)}`).join(" "), class: "ln"}),
               svgEl("circle", {cx: x(k), cy: y(top), r: 3.5, class: "pk"}));
    const ax = make("p", "gm-axis"); ax.append(make("span", "", "13 weeks ago"), make("span", "", "This week"));
    const busiest = k === p.length - 1 ? `This week is its busiest yet, with ${top}.` : `Busiest: the week of ${day(start)}, with ${top}.`;
    b.append(svg, ax, make("p", "gm-cap", `${total} ${total === 1 ? "story" : "stories"} in 3 months. ${busiest}`));
    return b;
  }
  function whereBox(id) {  // the site's streams that used it: one thin split bar, each part a link to that stream
    const m = D.where[id] || {}, ks = Object.keys(m), total = ks.reduce((a, k) => a + m[k], 0);
    if (!total) return panel("Where it shows up", "Not in any stream in the last 3 months.");
    const b = panel("Where it shows up"), bar = make("div", "gm-split"), ul = make("ul", "gm-legend");
    ks.forEach(k => {
      const s = make("span", `s-${k}`); s.style.flexGrow = m[k]; s.title = `${D.streams[k][0]}: ${m[k]}`; bar.append(s);
      const li = make("li"), a = make("a", ""); a.href = D.streams[k][1];
      a.append(make("i", `s-${k}`), `${D.streams[k][0]} `, make("b", "", String(m[k]))); li.append(a); ul.append(li);
    });
    b.append(bar, ul, make("p", "gm-cap", "Stories in each part of the site in the last 3 months."));
    return b;
  }
  function withBox(id) {  // the words most often in the same stories, round it: half above, half below; a click moves to one
    const ks = (D.with[id] || []).filter(k => W[k]);
    if (!ks.length) return panel("Words it travels with", "No other word in its stories this month.");
    const b = panel("Words it travels with"), ring = make("div", "gm-ring"), half = Math.ceil(ks.length / 2);
    const row = list => { const r = make("div", "gm-orb"); list.forEach(k => r.append(chip(k))); return r; };
    ring.append(row(ks.slice(0, half)), make("span", "gm-core", W[id].t), row(ks.slice(half)));
    b.append(ring, make("p", "gm-cap", "Most often in the same stories, last 30 days."));
    return b;
  }
  function pick(id) {
    const w = W[id]; if (!w) return;
    note.hidden = true;
    const first = uses[id].slice().sort(order), next = usedBy[id].slice().sort(order);
    const from = {};  // where each word is now: in the pop-up already, or in its box
    [id, ...first.map(x => x.id), ...next.map(x => x.id), ...(D.with[id] || [])].forEach(k => {
      const old = pop.open && pop.querySelector(`.gm-chip[data-w="${k}"]`), r = (old || spot(k)).getBoundingClientRect();
      if (r.width) from[k] = r;  // a word folded away has no place to glide from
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
    const viz = make("div", "gm-viz"); viz.append(pulseBox(id), whereBox(id), withBox(id));
    const parts = [head, make("p", "gm-def", w.d), viz, flow];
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
    const a = ev.target.closest("#gm-map a[data-w], .gm-start button[data-w]"); if (!a) return;
    ev.preventDefault(); pick(a.dataset.w);
  });
  // The routes in motion: they rise in one after another when first seen; pointing at a word lights up the words it
  // connects to, in any box, and fades the rest; "N more" unfolds a box's harder words; Surprise me runs a quick spin
  // over the words before it lands. None of it with reduced motion.
  const near = {}; Object.keys(W).forEach(k => near[k] = new Set([...uses[k], ...usedBy[k]].map(x => x.id)));
  function light(id) {
    map.classList.toggle("focus", !!id);
    all.forEach(a => { const k = a.dataset.w; a.classList.toggle("near", !!id && near[id].has(k)); a.classList.toggle("on", k === id); });
  }
  map.addEventListener("pointerover", ev => { const a = ev.target.closest("a[data-w]"); light(a ? a.dataset.w : null); });
  map.addEventListener("pointerleave", () => light(null));
  map.addEventListener("focusin", ev => { const a = ev.target.closest("a[data-w]"); if (a) light(a.dataset.w); });
  map.addEventListener("focusout", () => light(null));
  const shown = () => all.filter(a => a.offsetParent);
  map.querySelectorAll(".gm-unfold").forEach(b => b.addEventListener("click", () => {
    const box = b.closest(".gm-box"); box.classList.add("open"); b.remove();
    if (!still) box.querySelectorAll("a.extra").forEach((a, n) =>
      a.animate([{transform: "translateY(8px)", opacity: 0}, {transform: "none", opacity: 1}],
                {duration: 420, delay: n * 18, easing: "ease-out", fill: "backwards"}));
  }));
  if (!still) {
    const io = new IntersectionObserver(es => { if (!es.some(e => e.isIntersecting)) return; io.disconnect();
      map.querySelectorAll(".gr-route").forEach((b, n) => b.animate([{transform: "translateY(14px)", opacity: 0}, {transform: "none", opacity: 1}],
        {duration: 520, delay: n * 70, easing: "cubic-bezier(.2,.7,.2,1)", fill: "backwards"})); }, {threshold: .05});
    io.observe(map);
  }
  let spinning = false;
  document.getElementById("gm-luck").addEventListener("click", () => {  // a word not explored yet, if any is left
    if (spinning) return;
    const left = D.words.filter(w => !seen.has(w.id)), pool = left.length ? left : D.words;
    const id = pool[Math.floor(Math.random() * pool.length)].id, keys = shown();
    if (still) return pick(id);
    spinning = true;
    let n = 0, lit = null;
    const tick = () => {
      if (lit) lit.classList.remove("spin");
      if (n++ < 14) { lit = keys[Math.floor(Math.random() * keys.length)]; lit.classList.add("spin"); setTimeout(tick, 45 + n * 9); }
      else { lit = spot(id); if (lit.offsetParent) lit.classList.add("spin"); setTimeout(() => { lit.classList.remove("spin"); spinning = false; pick(id); }, 420); }
    };
    tick();
  });
  document.getElementById("gm-find").addEventListener("submit", ev => {
    ev.preventDefault();
    const v = q.value.trim().toLowerCase(); if (!v) return;
    const id = byTerm[v] || D.words.find(w => w.t.toLowerCase().includes(v))?.id;
    if (id) pick(id);
    else { note.textContent = "That word isn't in the glossary yet. Try another, or pick one from a route."; note.hidden = false; }
  });
  q.addEventListener("change", () => { const id = byTerm[q.value.trim().toLowerCase()]; if (id) pick(id); });
  mark();
  const w0 = new URLSearchParams(location.search).get("w"); if (W[w0]) pick(w0);
  const t0 = location.hash && document.getElementById(location.hash.slice(1));  // a topic asked for (#t-models): open it, flash it
  if (t0 && t0.classList.contains("gm-box")) {
    document.getElementById("gm-all").open = true; t0.classList.add("open"); t0.querySelector(".gm-unfold")?.remove();
    t0.scrollIntoView({block: "start"}); if (!still) t0.animate([{boxShadow: "0 0 0 4px #F0E442"}, {boxShadow: "0 0 0 0 transparent"}], {duration: 1600, delay: 400});
  }
})();
</script>""" % SHOW_NEXT
