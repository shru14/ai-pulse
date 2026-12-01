# Labelling guide: story categories

This guide explains how to hand-label a sample of stories for the classification audit. The aim is to check how well the current keyword rules in `aipulse/classify.py` sort stories into the six categories.

It uses only the six existing category codes. No new codes are added.

## The six codes

| Code | Meaning | In one line |
|---|---|---|
| `news` | Industry and company news | Business, funding, people, partnerships, opinion |
| `tool` | Product and model releases | Something new that people can use or download |
| `research` | Papers only | The item itself is a paper or preprint |
| `policy` | Governments, courts, politics | What governments, courts and politicians say and do, apart from official rules |
| `regulation` | Official rules and enforcement | Bills, laws, official rules, standards, enforcement, official AI bodies |
| `infra` | Chips, data centres, compute | The physical side of AI: chips, data centres, power, networks |

## The `not_ai` column

Some stories are not about AI at all, for example a sponsored valve product. For these stories:

- Set `not_ai = 1`.
- Still choose the **closest** of the six codes in `my_category`, so the class numbers stay comparable.
- Do not invent a new code.

A story counts as AI if AI, machine learning, AI chips or AI compute is a **main subject**, not just a passing mention.

## How to decide: check in this order

Go down the list and stop at the **first** question you can answer "yes" to.

1. **Is the item itself a paper or preprint?** If yes, it's `research`.
   This covers arXiv, Hugging Face Daily Papers and lab papers pages.
2. **Is it an official rule document or an action that enforces one?** If yes, it's `regulation`.
   This covers a bill, a law adopted or coming into force, an official rule, a fine or ban, a standard (ISO/IEC), or an official AI body.
3. **Is it about governments, courts or politics?** If yes, it's `policy`.
   This covers government strategy and statements, court cases, elections, national security, and non-binding guidance.
4. **Is it a release of a product, model, feature or open-source project?** If yes, it's `tool`.
5. **Is it about chips, data centres, compute, or the power and networks behind them?** If yes, it's `infra`.
6. **Anything else** (company news, funding, people, partnerships, opinion, events) is `news`.

### Rules for tricky cases

| Situation | Code | Why |
|---|---|---|
| Company earnings, funding round or valuation | `news` | Business, not a release |
| A company program *about* regulation, such as a grant scheme | `news` | Not a government body |
| A product feature with "governance" or "compliance" in its name | `tool` | The word alone doesn't make it policy |
| A company's internal investigation, with no court involved | `news` | No government or court |
| A lawsuit in court | `policy` | Courts |
| A model release reported by a news outlet | `tool` | It's still a release |
| A data centre deal, loan or acquisition | `infra` | Physical compute |
| A data centre story about local opposition or permits | `infra` | Physical compute; the permit isn't an AI rule |
| A sponsored product post | closest code + `not_ai = 1` | Not AI news |

## Examples from the database

These are real headlines from the 29 Nov 2026 backup (W48). **Current** is the database's category. **Label** is the code this guide gives.

### `research`

| Headline | Current | Label |
|---|---|---|
| On the Neural Tangent Kernel of Equilibrium Models [arXiv] | research | research |
| Megalodon: Efficient LLM Pretraining and Inference with Unlimited Context Length [arXiv] | research | research |
| Google AI Researchers Investigate Temporal Distribution Shifts in Deep Learning Models for CTG Analysis [MarkTechPost] | policy | **research?** See open question 1 |

### `regulation`

| Headline | Current | Label |
|---|---|---|
| H.R. 1694: AI Accountability Act [congress.gov] | regulation | regulation |
| ISO/IEC 23053:2022 - Framework for AI systems using machine learning [ISO/IEC] | regulation | regulation |
| Interim Measures for the Administration of generative artificial intelligence services [Cyberspace Administration of China] | regulation | regulation |
| California's new law bans companies from relying on AI to fire workers [Engadget] | policy | **regulation?** See open question 2 |

### `policy`

| Headline | Current | Label |
|---|---|---|
| Government backs recommendations of NHS doctors-led AI Commission [GOV.UK] | policy | policy |
| Nippon Life v. OpenAI and the Future of AI Legal Work [Tech Policy Press] | policy | policy |
| Anthropic's Fable 5 could return within days as Trump administration prepares to lift restrictions [The Decoder] | policy | policy |
| 'There Is One Fight': American Voters Reject Tech Oligarchy [404 Media] | news | **policy** |

### `tool`

| Headline | Current | Label |
|---|---|---|
| Meta releases open-weights Muse Glimmer model with 30B parameters [SiliconANGLE AI] | tool | tool |
| Apple MLX releases version 0.3 [Apple MLX releases] | tool | tool |
| Mistral AI Ships Devstral 2 Coding Models And Mistral Vibe CLI… [MarkTechPost] | news | **tool** |
| New AI agent observability and governance across BigQuery and Looker [Google Cloud Blog (AI)] | policy | **tool** |
| Rewind AI wants to be your AI memory with a no-snoop promise [The Decoder] | policy | **tool** |

### `infra`

| Headline | Current | Label |
|---|---|---|
| Nvidia partners with Equinix to deliver ready-made AI factories [SiliconANGLE AI] | infra | infra |
| Vantage Data Centers appeals rejected data centre application in Dublin [Techerati] | infra | infra |
| Synology enters enterprise market with ActiveProtect [DCNN] | infra | infra + **not_ai = 1** |

### `news`

| Headline | Current | Label |
|---|---|---|
| Softbank leads OpenAI's $40 billion funding round [The Decoder] | news | news |
| Dust grabs another $16M for its enterprise AI assistants connected to internal data [TechCrunch AI] | news | news |
| Microsoft probing whether DeepSeek improperly used OpenAI APIs [TechCrunch AI] | policy | **news** |
| With new grant program, OpenAI aims to crowdsource AI regulation [TechCrunch AI] | policy | **news** |
| Reflex Open Sources XY: A Rust-Backed Super-Fast Python Charting Library… [MarkTechPost] | news | tool + **not_ai = 1** |

## Open questions for review

Please confirm these before labelling starts.

1. **A news article about one specific paper**, such as a MarkTechPost explainer: `research` (because it's about a paper) or `news` (because the item isn't the paper itself)?
2. **A news report that a law was passed or came into force**, such as Engadget on the California law: `regulation` (an official rule) or `policy` (because it's news coverage)?
3. **Non-binding frameworks, consultations and requests for information**, such as OECD.AI "Model AI Governance Framework" or NIST "CAISI Issues Request for Information": `policy` or `regulation`?
4. **Data centre business with no clear AI angle**, such as subsea cables or general backup products: `infra` with `not_ai = 1`, or just `infra`?

## Labelling sheet

Each labelled story is one row in a CSV kept on the auditor's machine, never committed to the repo:

| Column | What goes in it |
|---|---|
| `id` | Story id from the `items` table |
| `title` | Headline |
| `source` | Source name |
| `current` | Value of the `category` column |
| `label` | One of the six codes, chosen with this guide |
| `not_ai` | `1` if not AI news, otherwise `0` |
| `sure` | `1` if confident, `0` if unsure |
| `note` | Short reason, required when `label` differs from `current` or `sure = 0` |

## Sampling plan

- **Stratified sample:** an equal number of stories from each of the six categories, about 70 each (420 in total), using a fixed random seed. A plain random sample would give only a handful of `regulation` stories, since they're about 1% of all stories.
- Report results **per category**, and also re-weighted to the real category mix, so the overall number reflects what readers actually see.
- **Consistency check:** re-label 50 stories a few days later without looking at the first labels, and report how often the two labels match.
