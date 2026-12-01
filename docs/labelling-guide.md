# Labelling guide: story categories

This guide explains how to hand-label a sample of stories for the classification audit. The audit checks how well the **whole category pipeline** sorts stories into the six categories. The stored `category` comes from three places: the keyword rules in `aipulse/classify.py`, source defaults, and `apply_regulation`. When the audit finds an error, it records which of the three produced it.

It uses only the six existing category codes. No new codes are added.

## The six codes

| Code | Meaning | In one line |
|---|---|---|
| `news` | Industry and company news | Business, funding, people, partnerships, opinion |
| `tool` | Product and model releases | New software or models that people can use or download |
| `research` | Papers only | The item itself is a paper or preprint |
| `policy` | Governments, courts, politics | What governments, courts and politicians say and do, apart from official rules |
| `regulation` | Official rules and enforcement | Bills, laws, official rules, standards, enforcement, official AI bodies |
| `infra` | Chips, data centres, compute | The physical side of AI: chips, data centres, compute hardware, power, networks |

## The `not_ai` column

Some stories are not about AI at all, for example a sponsored valve product. For these stories:

- Set `not_ai = 1`.
- Still choose a code in `label` using the same steps below, so the class numbers stay comparable.
- Do not invent a new code.

A story counts as AI if AI, machine learning, AI chips or AI compute is a **main subject**, not just a passing mention.

## How to decide: check in this order

Go down the list and stop at the **first** question you can answer "yes" to. Every example and tricky case below follows this order.

1. **Is the item itself a paper or preprint?** If yes, it's `research`.
   This covers arXiv, Hugging Face Daily Papers and lab papers pages.
2. **Is it an official rule document or an action that enforces one?** If yes, it's `regulation`.
   This covers a bill, a law adopted or coming into force, an official rule, a fine or ban, a standard (ISO/IEC), or an official AI body.
3. **Is the main subject chips, data centres, compute hardware, or the power and networks behind them?** If yes, it's `infra`.
   This includes data centre permits, planning appeals and local opposition, data centre deals and funding, and hardware products for data centres.
4. **Is it about governments, courts or politics?** If yes, it's `policy`.
   This covers government strategy and statements, court cases, elections, national security, and non-binding guidance.
5. **Is it a release of software, a model, a feature or an open-source project?** If yes, it's `tool`.
6. **Anything else** (company news, funding, people, partnerships, opinion, events) is `news`.

Why `infra` comes before `policy`: stories about data centre permits, planning appeals and chips usually involve governments, but readers look for them in Infra. Official rules about chips or data centres are still caught earlier, at step 2.

### Rules for tricky cases

Each row follows the step order above.

| Situation | Code | Step |
|---|---|---|
| Company earnings, funding round or valuation (not a chip, data centre or compute company) | `news` | 6 |
| Funding round, loan or acquisition **of a data centre, chip or compute company** | `infra` | 3 (comes before step 6) |
| A data centre permit, planning appeal or local opposition | `infra` | 3 (comes before step 4) |
| Government action about chips or data centres that isn't an official rule, such as a stake or a subsidy | `infra` | 3 |
| An official rule about chips or data centres, such as an export rule in force | `regulation` | 2 |
| A hardware product for data centres, such as storage or networking | `infra` | 3 |
| A software product feature with "governance" or "compliance" in its name | `tool` | 5 (the word alone doesn't make it policy) |
| A company program *about* regulation, such as a grant scheme | `news` | 6 (not a government body) |
| A company's internal investigation, with no court involved | `news` | 6 |
| A lawsuit in court | `policy` | 4 |
| A model release reported by a news outlet | `tool` | 5 |
| A sponsored product post | code from the steps + `not_ai = 1` | — |

## Examples from the database

These are real headlines from the W48 backup (23 Nov 2026). **Current** is the stored category. **Label** is the code this guide gives. Rows marked **pending** depend on an open question and will be updated once it's answered.

### `research`

| Headline | Current | Label |
|---|---|---|
| On the Neural Tangent Kernel of Equilibrium Models [arXiv] | research | research |
| Megalodon: Efficient LLM Pretraining and Inference with Unlimited Context Length [arXiv] | research | research |
| Google AI Researchers Investigate Temporal Distribution Shifts in Deep Learning Models for CTG Analysis [MarkTechPost] | policy | **pending** (open question 1) |

### `regulation`

| Headline | Current | Label |
|---|---|---|
| H.R. 1694: AI Accountability Act [congress.gov] | regulation | regulation |
| ISO/IEC 23053:2022 - Framework for AI systems using machine learning [ISO/IEC] | regulation | regulation |
| Interim Measures for the Administration of generative artificial intelligence services [Cyberspace Administration of China] | regulation | regulation |
| California's new law bans companies from relying on AI to fire workers [Engadget] | policy | **pending** (open question 2) |

### `infra`

| Headline | Current | Label |
|---|---|---|
| Nvidia partners with Equinix to deliver ready-made AI factories [SiliconANGLE AI] | infra | infra (step 3) |
| Vantage Data Centers appeals rejected data centre application in Dublin [Techerati] | infra | infra (step 3: planning appeal) |
| DayOne seeks US$ 240 million loan for Hong Kong data center: Report [W.Media] | infra | infra (step 3: data centre funding) |
| Synology enters enterprise market with ActiveProtect [DCNN] | infra | infra (step 3: data centre hardware); `not_ai` **pending** (open question 4) |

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
| Reflex Open Sources XY: A Rust-Backed Super-Fast Python Charting Library… [MarkTechPost] | news | **tool** (step 5: software release) + `not_ai = 1` |

### `news`

| Headline | Current | Label |
|---|---|---|
| Softbank leads OpenAI's $40 billion funding round [The Decoder] | news | news |
| Dust grabs another $16M for its enterprise AI assistants connected to internal data [TechCrunch AI] | news | news |
| Microsoft probing whether DeepSeek improperly used OpenAI APIs [TechCrunch AI] | policy | **news** |
| With new grant program, OpenAI aims to crowdsource AI regulation [TechCrunch AI] | policy | **news** |

## Open questions for review

Please confirm these before labelling starts.

1. **A news article about one specific paper**, such as a MarkTechPost explainer: `research` (because it's about a paper) or `news` (because the item isn't the paper itself)?
2. **A news report that a law was passed or came into force**, such as Engadget on the California law: `regulation` (an official rule) or `policy` (because it's news coverage)?
3. **Non-binding frameworks, consultations and requests for information**, such as OECD.AI "Model AI Governance Framework" or NIST "CAISI Issues Request for Information": `policy` or `regulation`?
4. **Data centre business with no clear AI angle**, such as subsea cables or general storage products: `not_ai = 1`, or count as AI because it's part of the compute supply chain?

## Labelling sheet

Labelling is done **blind**: the sheet doesn't show the stored category, so the stored answer can't influence the label.

**While labelling**, each story is one row in a CSV kept on the auditor's machine, never committed to the repo:

| Column | What goes in it |
|---|---|
| `id` | Story id from the `items` table |
| `title` | Headline |
| `summary` | Story summary |
| `source` | Source name |
| `label` | One of the six codes, chosen with this guide |
| `not_ai` | `1` if not AI news, otherwise `0` |
| `sure` | `1` if confident, `0` if unsure |
| `note` | Short reason, required when `sure = 0` or `not_ai = 1` |

Rows are shuffled across categories, so the order gives no clue about the stored category.

**After labelling is finished**, the stored `category` is joined back on `id`, and the comparison runs only then. Every disagreement is reviewed and tagged with its likely cause: keyword rule, source default or `apply_regulation`.

## Sampling plan

- **Stratified sample:** 70 stories from each stored category (420 in total), drawn with a fixed random seed. A plain random sample would give only a handful of `regulation` stories, since they're about 1% of the total. The W48 backup has 753 `regulation` stories, so 70 can be drawn from every category.
- **What it measures directly:** for each stored category, how often that category is right when the pipeline assigns it (precision).
- **What it doesn't measure directly:** how many stories that truly belong to a category are filed somewhere else (recall). Recall can only be **estimated**, by re-weighting each stratum to its real size. Those estimates will be uncertain, especially for small categories such as `regulation`, and the report will show them with that caveat.
- **Overall accuracy** will be re-weighted to the real category mix, so it reflects what readers actually see.
- **Consistency check:** re-label 50 stories a few days later without looking at the first labels, and report how often the two labels match.
