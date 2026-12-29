# Labelling guide: story categories

This guide explains how to hand-label a sample of stories for the classification audit.

**Rules match the pipeline.** The steps below follow what the pipeline does in `aipulse/collect.py` and `aipulse/classify.py`. A hand label shows which category the pipeline's own rules *should* give a story, so any disagreement is a story the pipeline got wrong, not a difference of opinion about definitions. This guide makes **no intentional changes** to any definition. If one is made later, it will be marked here as a deliberate difference.

It uses only the six existing category codes. No new codes are added.

## The stories in the W48 backup

From the W48 backup (23 Nov 2026), `items` table, `category` column:

| Category | Stories | Share |
|---|---:|---:|
| `news` | 29,072 | 47.0% |
| `research` | 10,620 | 17.2% |
| `infra` | 9,139 | 14.8% |
| `tool` | 8,138 | 13.2% |
| `policy` | 4,131 | 6.7% |
| `regulation` | 753 | 1.2% |
| **Total** | **61,853** | 100% |

Every category has at least 70 stories, so the sampling plan below can draw 70 from each.

## The six codes

| Code | Meaning, as the pipeline uses it |
|---|---|
| `news` | Industry and company news: everything that isn't one of the other five, including chip companies and confirmed AI incidents |
| `tool` | A release: a news story or company post that launches something (a product, model, feature or open-source project) |
| `research` | Papers from the research sources |
| `policy` | Governments, courts and politics, including enforcement, fines, investigations and guidance in the news |
| `regulation` | A **proposal** (bill, draft, consultation) or an **adopted law** (passed, signed, in force, executive order) with a named country or state (or the source's own country), plus the official records from bill, law, standards and AI-body sources |
| `infra` | Data centres and other places AI runs (AI factories, compute clusters, supercomputers), AI's footprint (energy, water, emissions), and AI's power supply. Chips on their own are **not** infra |

## The `not_ai` column

Some stories are not about AI at all, for example a sponsored valve product. For these stories:

- Set `not_ai = 1`.
- Still choose a code in `label` using the steps below, so the class numbers stay comparable.
- Do not invent a new code.

A story counts as AI if AI, machine learning, or AI's infrastructure is a main subject. **Following the pipeline, a story about data centres always counts as AI**, because data centres are AI's infrastructure.

## How to decide

### Step 0: Source rules (check these first)

Some sources decide the category by themselves. The labelling sheet shows each story's source, its source group (from `aipulse/sources.py` and `aipulse/bills`), whether it sits at a launch address (`launch_page`), and a `marker` for confirmed incidents and scholars' papers (from `items.action`).

| If the source is… | Label | Pipeline rule |
|---|---|---|
| An official records source: congress.gov, European Parliament, UK Parliament, Câmara dos Deputados, legislation.gov.au, Cyberspace Administration of China, Parliament of India, e-Gov (Japan), National Legal Database (Vietnam), Swiss Parliament, Parliament of Malaysia, Legislative Yuan (Taiwan), National Law Information Center (Korea), Houses of the Oireachtas, Stortinget, OECD.AI, ISO/IEC, IEEE SA | `regulation` | `bills.OFFICIAL_SOURCES` |
| A research source: arXiv, Hugging Face Daily Papers, or a lab's papers page (Google, Amazon, Microsoft, NVIDIA, IBM, Apple) | `research` | research source default |
| Any story with `marker = expert` (an older arXiv paper by a watched scholar, stored with `items.action = expert`) | `research` | a scholar's paper is research (`collect.py` re-sort) |
| Any story with `marker = incident` (a confirmed AI incident: a story the pipeline had filed as `news`, `tool` or `policy`, from any source except the AI Incident Database's own cards and official records), or the AI Incident Database itself | `news` | incidents set to news (`store.mark_incident`) |
| An infrastructure source: DCNN, Data Center POST, Data Center Knowledge, Techerati, W.Media, POWER Magazine, Canary Media, **GOV.UK (data centres)**, **European Commission (Energy)** and the others in the infra group. GOV.UK (data centres) and European Commission (Energy) are infra sources, **not** government ones, so their stories are `infra` | `infra` | infra source default |
| A company source with **launch pages** (`launch_pages` in `sources.py`): anthropic.com, the labs' GitHub and Hugging Face feeds, the open-source release feeds, Hugging Face trending and the labs' API model lists. Whether the story's `url` matches the source's launch address shows in the `launch_page` column | `tool` when `launch_page = 1`, unless the headline names a standard or standards body (then `news`). When `launch_page = 0`, go to Step 1 and judge Step 2 on the **headline only** | `collect.blog_category` |
| A government source: a source marked `government` in `sources.py`, such as GOV.UK, NIST, the Federal Register, the EU bodies and the other ministries and agencies (not GOV.UK (data centres) or European Commission (Energy), which are infra sources) | `policy`, or `regulation` if Step 1b applies | government-source override |
| A policy group's own feed (a policy source not marked `press_clips` or `government`, such as Tech Policy Press, EFF or the EU AI Act Newsletter) | `policy`, or `regulation` if Step 1b applies | `policy_feed_keeps` |

If none of these applies (news outlets, company blogs, and the `press_clips` groups CSET, AI Now and EPIC), go to Step 1.

### Steps 1 to 4: Read the story

Go down the list and stop at the **first** "yes".

1. **a. Is it about governments, courts or politics?** This includes regulators, enforcement, fines, bans, official investigations, courts and lawsuits, copyright and antitrust cases, guidance, frameworks, elections, export controls and national security. Standards are **not** in this list: see the standards rule in step 2. If yes, go to 1b.
   **b. Does the headline report a proposal (bill, draft, consultation) or an adopted law (passed, signed, in force, executive order), with a named country or state acting?** If yes, it's `regulation`. If no, it's `policy`.
   **The action must be in the headline.** `classify.regulatory_action` reads the headline only, so a law that is passed only in the summary does not count: "EU lawmakers debate AI rules" is `policy` even if the summary says the Act passed.
   **The place must be the one acting.** It can be in the headline or the summary, but `apply_regulation` counts only a government that proposes or adopts the rule (`actors_only`), not a place the story is just about. If the headline names no place acting, any place named in the headline counts.
   **A source's own country counts as named.** When the headline names no place, `apply_regulation` falls back to the source's own country (`default_jurisdictions`). Every source marked `government` has one: NIST, Federal Register and Consumer Financial Protection Bureau (US), GOV.UK and UK AI Security Institute (GB), Ministry of Science and ICT (KR), Ministry of Digital (MY), Innovation, Science and Economic Development Canada (CA), the EU bodies (EU), Bundesregierung (DE), DINUM (FR), AESIA (ES) and MCTI (BR). So a proposal from one of these sources is `regulation` even when the headline names no place.
2. **Does it launch something?** A product, model, feature or open-source release. If yes, it's `tool`. Exceptions, each `news` (unless step 3 applies):
   - a post from a `no_releases` source (Epoch AI, Lil'Log, METR, Simon Willison): commentary on a launch is not the launch;
   - a company blog post that launches nothing (a deal, a person, a programme, a guide, a customer story). For a launch-pages source with `launch_page = 0`, judge this on the **headline only**, not the summary;
   - a story whose **headline names a standard or a standards body**. The pipeline's rule (`classify.categorize`): it's `news`, never `tool`, unless the story is clearly about government (one government or policy word in the headline, or two in the summary, which step 1a already catches) or it comes from a `press_clips` policy group, where it's `policy`. Official records from ISO/IEC and IEEE SA are `regulation` by Step 0.
3. **Is the headline about a data centre or other place AI runs, AI's footprint, or AI and power?** If yes, it's `infra`. This is judged on the **headline** (`classify.infra_story`).
4. **Anything else** is `news`.

## Tricky cases

| Situation | Label | Why |
|---|---|---|
| A publication about chips or data centres from a source marked `government` | `policy` (or `regulation` by step 1b) | Step 0: the government-source rule comes before infra |
| A story from GOV.UK (data centres) or European Commission (Energy) | `infra` | Step 0: they're infra sources, not government ones |
| A news story about a government stake or subsidy in a chip company | `policy` | Step 1a comes before step 3, and chips alone aren't infra |
| A chip company's earnings, deal or launch, with no data centre in the headline | `news` or `tool` | Chips on their own are not infra |
| A data centre company's funding round or loan, from a news outlet | `infra` | Step 3: the headline is about a data centre |
| A data centre permit or planning appeal, from a news outlet | `policy` if it's about a government decision, otherwise `infra` | Step 1a comes before step 3 |
| A data centre story from an infra source | `infra` | Step 0 |
| A fine, ban, investigation or new guidance in the news | `policy` | Only proposals and adopted laws are `regulation` |
| A news story or company post about a standard or standards body, with no government angle | `news` | Standards rule in step 2: never `tool` |
| A `press_clips` group's repost about a standard | `policy` | Standards rule in step 2 |
| A consultation on proposed rules, with a named country | `regulation` | Counts as a proposal |
| A request for information from a government agency | `policy` | Not a proposal or law, so `policy` either way. (The pipeline's pattern catches "requests information" but not "request for information"; the label is the same.) |
| A news report of a law passed or coming into force, with a named state or country | `regulation` | Step 1b applies to news stories too |
| A headline about a debate or a vote ahead, where only the summary says the law passed | `policy` | Step 1b: the action must be in the headline |
| An anthropic.com essay (not under /news/) that launches nothing | `tool` | Step 0: a launch-pages address |
| A launch-pages post at a non-launch address whose summary announces a launch but whose headline doesn't | `news` | Step 2: judged on the headline only |
| An older arXiv paper with `marker = expert`, whatever its stored category | `research` | Step 0 |
| A confirmed AI incident (`marker = incident`) | `news` | Step 0 |
| A news article about a study or paper | `news` | Only research sources are `research` |
| A company's own investigation, with no government or court | `news` | Not a government |
| A lawsuit or court case, including one between companies (for example over copyright) | `policy` | Courts are policy; only a public authority's lawsuit also counts as enforcement |
| A software feature with "governance" or "compliance" in its name | `tool` | It launches a feature; the word alone doesn't make it policy |
| A sponsored product post | step result + `not_ai = 1` | Not AI news |

## Examples from the W48 backup

**Current** is the stored category. **Label** is the code this guide gives.

| Headline | Source | Current | Label | Step |
|---|---|---|---|---|
| On the Neural Tangent Kernel of Equilibrium Models | arXiv | research | research | 0 |
| Google AI Researchers Investigate Temporal Distribution Shifts in Deep Learning Models for CTG Analysis | MarkTechPost | policy | **news** | 4: news about a study |
| H.R. 1694: AI Accountability Act | congress.gov | regulation | regulation | 0 |
| ISO/IEC 23053:2022 - Framework for AI systems using machine learning | ISO/IEC | regulation | regulation | 0 |
| California's new law bans companies from relying on AI to fire workers | Engadget | policy | **regulation** | 1b: adopted law, named state |
| Government backs recommendations of NHS doctors-led AI Commission | GOV.UK | policy | policy | 0, then 1b: no |
| Nippon Life v. OpenAI and the Future of AI Legal Work | Tech Policy Press | policy | policy | 0 |
| White House announces chipmaker Intel to give US government 10% stake | CSET | policy | policy | 1a |
| 'There Is One Fight': American Voters Reject Tech Oligarchy | 404 Media | news | **policy** | 1a: elections |
| Meta releases open-weights Muse Glimmer model with 30B parameters | SiliconANGLE AI | tool | tool | 2 |
| Mistral AI Ships Devstral 2 Coding Models And Mistral Vibe CLI… | MarkTechPost | news | **tool** | 2 |
| New AI agent observability and governance across BigQuery and Looker | Google Cloud Blog (AI) | policy | **tool** | 2: launches a feature |
| Reflex Open Sources XY: A Rust-Backed Super-Fast Python Charting Library… | MarkTechPost | news | **tool** + `not_ai = 1` | 2 |
| Nvidia partners with Equinix to deliver ready-made AI factories | SiliconANGLE AI | infra | infra | 3: AI factories |
| Vantage Data Centers appeals rejected data centre application in Dublin | Techerati | infra | infra | 0: infra source |
| Synology enters enterprise market with ActiveProtect | DCNN | infra | infra; `not_ai` from the summary | 0: infra source |
| Softbank leads OpenAI's $40 billion funding round | The Decoder | news | news | 4 |
| Microsoft probing whether DeepSeek improperly used OpenAI APIs | TechCrunch AI | policy | **news** | 4: a company, not a government |
| With new grant program, OpenAI aims to crowdsource AI regulation | TechCrunch AI | policy | **news** | 4: a company programme |

## Earlier open questions, now answered by the pipeline

| Question | Answer | Pipeline rule |
|---|---|---|
| 1. A news article about one specific paper | `news` | Only research sources are `research` |
| 2. A news report of a law passed or in force | `regulation`, when a country or state is named | `apply_regulation` |
| 3. Frameworks, consultations, requests for information | Frameworks and guidance: `policy`. Consultations: `regulation`. Requests for information: `policy` | `regulatory_action` |
| 4. Data centre business with no clear AI angle | Counts as AI (`not_ai = 0`) | A data-centre story counts as AI's infrastructure |

## Labelling sheet

Labelling is done **blind**: the sheet doesn't show the stored category, so the stored answer can't influence the label.

**While labelling**, each story is one row in a CSV kept on the auditor's machine, never committed to the repo:

| Column | What goes in it |
|---|---|
| `id` | Story id from the `items` table |
| `title` | Headline |
| `summary` | Story summary |
| `source` | Source name |
| `source_group` | The source's group, for Step 0: official records, research, infra, government, policy feed, `press_clips`, `no_releases`, launch pages, company blog, news outlet, incident database |
| `url` | Story address, for reference |
| `launch_page` | For a launch-pages source only: `1` if the `url` matches the source's `launch_pages` address, `0` if not; blank for every other source |
| `marker` | `incident` or `expert` when `items.action` is one of those, otherwise blank. Other `action` values (such as `proposal` or `law`) are **not** shown, because they would reveal a `regulation` label |
| `label` | One of the six codes, chosen with this guide |
| `step` | The step that decided it (0, 1b, 2…) |
| `not_ai` | `1` if not AI news, otherwise `0` |
| `sure` | `1` if confident, `0` if unsure |
| `note` | Short reason, required when `sure = 0` or `not_ai = 1` |

To keep the stored category hidden:

- **Drafted summaries are blanked.** When a publisher gives no summary, the pipeline writes one that starts with the category, such as "A proposal in Nigeria." or "Industry news about …". Any summary where `brief.is_draft(summary)` is true is left blank in the sheet.
- **Only two `action` values are shown** (`incident` and `expert`), in the `marker` column (see above).
- **Rows are shuffled** across categories, so the order gives no clue about the stored category.

**After labelling is finished**, the stored `category` is joined back on `id`, and the comparison runs only then. Each disagreement is tagged with the pipeline path that most likely set the wrong category:

- `categorize`: keyword scores in `classify.categorize`
- `blog_category`: a company post's launch check, by address for launch-pages sources and by headline otherwise
- `no_releases`: the downgrade of a commentary source's "release" to news
- `infra_story`: the headline check that moves news to infra
- `source_default`: the source's stream
- `government_override`: a government's own publication set to policy
- `policy_feed_keeps`: a policy group's own story kept in policy
- `press_clips`: the check on a policy group's reposted press coverage
- `apply_regulation`: the move from policy to regulation
- `official_sources`: an official record sorted by `bills/`
- `incident`: an incident set to news
- `expert`: a scholar's paper not yet moved to research by the re-sort
- `other`: any other pipeline rule, named in the note

## Sampling plan

- **Stratified sample:** 70 stories from each stored category (420 in total), drawn with a fixed random seed. A plain random sample would give only about 5 `regulation` stories, since they're 1.2% of the total.
- **What it measures directly:** for each stored category, how often that category is right when the pipeline assigns it (precision).
- **What it doesn't measure directly:** how many stories that truly belong to a category are filed somewhere else (recall). Recall can only be **estimated**, by re-weighting each stratum to its real size from the table above. Those estimates will be uncertain, especially for small categories such as `regulation`, and the report will show them with that caveat.
- **Overall accuracy** will be re-weighted to the real category mix, so it reflects what readers actually see.
- **With and without Step 0 rows:** stories decided by Step 0 (source rules, launch pages and the markers) agree with the pipeline by design. An infra-source story is always `infra`, and an arXiv paper is always `research`. These rows push accuracy up, especially for `research` and `infra`. The report will show every figure **twice**: for all labelled stories, and for the stories decided at Steps 1 to 4 only.
- **Consistency check:** re-label 50 stories a few days later without looking at the first labels, and report how often the two labels match.
