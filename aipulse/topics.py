"""Topics: storylines Pulse Central follows over time (topics/), laws and news together, a page each (topics/<slug>/).

Each topic is a rule kept by hand: the tracked bills it follows (their stages are its official record) and the words
a story must have (`words`, in its headline or summary) and must not (`exclude`). A card joins a topic when it matches
the words; a tracked bill's own card joins only the topics that list it, so a US bill named "... AI Act" never lands in
the EU AI Act's story. Research papers stay in Research. A topic with nothing new for QUIET_DAYS is tagged Concluded.

The words decide; a topic's `net` of tags only catches what they miss. A story carrying one of those sets of tags that
the words don't match is a candidate (`python -m aipulse topics`): the daily job drafts each into ADDED or LEFT_OUT on a
topics/<day> branch, and it joins a topic only when the owner merges that.

The stories are the outlets' own headlines, so a topic's page loads them in the reader's browser from its events.json,
as the industry pages do; the page itself holds the newest too, for search engines (seo.py).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import date, timedelta
from html import escape
from pathlib import Path

from . import countries, og_cards, pages, rss, seo

QUIET_DAYS = 90  # a topic with no new event for this long is Concluded (kept, never deleted)
# Topics are ranked by how much they're in the news: over the last TREND_DAYS, each event counts once per outlet that
# carried it, and three times over in the last HOT_DAYS. The top TRENDING with an event in the last HOT_DAYS are tagged.
TREND_DAYS, HOT_DAYS, TRENDING = 30, 7, 3
FRONT = 3  # topics the front page shows
STREAMS = ("news", "policy", "regulation", "infra", "tool")  # not research: papers aren't events

# slug: name, kind (the block's label), what (our own words), bills, words, exclude, net (sets of story tags that may
# mean the topic), related topics
# The Huang scandal (from 29 Oct 2026). Its stories stay out of the chip-rules topic unless they also speak of exports
_HUANG = (r"\bAlice Huang\b|\b(Jensen )?Huang\b.{0,120}\b(spy|spies|spying|espionage|espionaje|affairs?|scandal"
          r"|infidelity|extramarital|lover|oust\w*|successors?|class[- ]action)\b|\b(spy|spies|spying|espionage"
          r"|espionaje|affairs?|scandal|infidelity|extramarital|lover)\b.{0,120}\b(Jensen )?Huang\b|\b(oust\w*|remov\w*"
          r"|investigar)\b.{0,40}\bJensen Huang\b|\bJensen Huang (problem|scandal|to court)\b|\bNvidia\b.{0,60}\b(scandal"
          r"|controvers(y|ies)|spy|spies|espionage|espionaje|intelligence asset|informant)\b|\b(scandal|controvers(y|ies)"
          r"|spy|spies|espionage|espionaje)\b.{0,60}\bNvidia\b"
          # his exit as chief in November 2026 and his return
          r"|\bHuang'?s (return|comeback|departure|exit|resignation)\b|\bHuang\b.{0,40}\b(reinstat\w*|returns to|back as CEO"
          r"|back at Nvidia|steps? down|stepped down)\b|\bHuang back\b|\breinstat\w*.{0,40}\bJensen Huang\b"
          r"|\bNvidia\b.{0,60}\bwithout (Jensen )?Huang\b|\bNvidia CEO'?s? (exit|departure)\b|\bMegaspeed\b"
          r"|\bHuang'?s?\b.{0,30}\b(return|exit|departure|resign\w*)\b|\bNvidia\b.{0,40}\bleadership change\b"
          r"|\bwho'?s Colette Kress\b|\bColette Kress\b.{0,30}\btakes over\b|\b(Senate|Congress)\b.{0,80}\bJensen Huang\b"
          r"|\bJensen Huang\b.{0,60}\b(security clearance|apologi\w*|dimisi\w*|(once )?again leads Nvidia)\b|\bBack to Nvidia\b")
_HUANG_ONLY = rf"(?s)^(?!.*\b(exports?|curbs?|export controls?|smuggl\w*)\b).*(?:{_HUANG})"
TOPICS: dict[str, dict] = {
    "eu-ai-act": dict(
        name="EU AI Act", kind="Law",
        what="The EU's law on AI: its adoption, the rules for general-purpose models, and the Digital Omnibus that "
             "amended it.",
        bills=("EU-2021-0106", "EU-2025-0359"),
        words=r"\bEU AI Act\b|\bEuropean AI Act\b|\bAI Act\b.{0,80}\b(EU|Europe|European|Brussels|Commission|GPAI)\b"
              r"|\b(EU|Europe|European|Brussels|Commission)\b.{0,80}\bAI Act\b|\bGPAI\b|general[- ]purpose AI code"
              r"|\bEU AI Office\b|Digital Omnibus|\bharmoni[sz]ed standards?\b.{0,80}\bAI Act\b",
        net=({"AI Act"}, {"European Union", "Regulation"})),
    "nvidia-chips-china": dict(
        name="Nvidia chips to China", kind="Trade",
        what="US rules on selling AI chips to China, and how Nvidia, Beijing and other countries responded.",
        bills=("US-119-hr-5885", "US-119-s-3150"),
        words=r"\b(H20|H200|Blackwell|Nvidia|AI chips?)\b.{0,60}\b(China|Chinese|Beijing|exports?)\b"
              r"|\b(China|Chinese|Beijing)\b.{0,60}\b(H20|H200|Nvidia)\b|export controls?.{0,40}\b(chips?|AI)\b"
              r"|\bchip exports?\b|\bGAIN AI Act\b",
        exclude=_HUANG_ONLY,
        net=({"Nvidia", "China"}, {"Chips", "China"}, {"Export Controls"}),
        related=("nvidia-huang-scandal",)),
    "nvidia-huang-scandal": dict(
        name="Nvidia's Huang scandal", kind="Company",
        what="Claims that Nvidia's chief Jensen Huang had an affair with an alleged Chinese spy, and what followed: "
             "the board's inquiry, his exit and return as chief, lawsuits, questions from Congress and the swings in "
             "Nvidia's shares.",
        words=_HUANG,
        # chip rules, Nvidia's financing and results previews only mention his exit in passing
        exclude=r"\bchip curbs\b|\bneoclouds?\b|\bquestions Nvidia should answer\b",
        related=("nvidia-chips-china",)),
    "anthropic-pentagon": dict(
        name="Anthropic and the Pentagon", kind="Company",
        what="Anthropic's dispute with the US Department of Defense over military use of Claude, and the "
             "supply-chain-risk label that followed.",
        words=r"\bAnthropic\b.{0,120}\b(Pentagon|Department of War|Defense Department|Department of Defense|Hegseth"
              r"|supply[- ]chain risk)\b|\b(Pentagon|Department of War|Hegseth)\b.{0,120}\bAnthropic\b",
        net=({"Anthropic", "Defense"},)),
    "chatbots-teens": dict(
        name="Chatbots and teens", kind="Safety",
        what="Lawsuits, laws and company changes over how AI chatbots treat children and teenagers.",
        bills=("US-119-hr-10719", "US-119-hr-8382", "US-119-s-5171"),
        words=r"\bCharacter\.AI\b.{0,100}\b(teens?|teenagers?|minors?|under-18s?|child|children|kids|suicide|parents?"
              r"|lawsuits?|suit|sues?|sued|settle\w*|FTC|attorneys? general)\b"
              r"|\b(teens?|teenagers?|minors?|children|kids|young people|suicide|parents?|lawsuits?|sues?|sued)\b.{0,100}\bCharacter\.AI\b"
              r"|\bCharacter\.AI\b.{0,100}\byoung people\b"
              r"|\b(chatbots?|ChatGPT|AI companions?)\b.{0,60}\b(teens?|teenagers?|minors?|child"
              r"|children|kids|suicide)\b|\b(teens?|teenagers?|minors|children|kids)\b.{0,40}\b(chatbots?|AI "
              r"companions?)\b|ChatGPT for Teens|\bSB ?243\b",
        net=({"Character.AI"},),
        related=("grok-deepfakes", "california-ai-laws")),
    "copyright-court": dict(
        name="AI training and copyright in court", kind="Courts",
        what="Court cases and settlements over training AI on copyrighted books, music, news and images.",
        words=r"\b(copyright|fair use)\b.{0,80}\b(lawsuit|suit|court|ruling|rules|judge|settle\w*|sues?|sued|trial)\b"
              r"|\b(lawsuit|court|ruling|judge|settle\w*|sues?|sued)\b.{0,80}\b(copyright|fair use)\b|\bBartz\b",
        net=({"Copyright", "Law"},)),
    "grok-deepfakes": dict(
        name="Grok deepfakes", kind="Safety",
        what="The sexualised images made with xAI's Grok, and the bans, orders and lawsuits that followed.",
        words=r"\bGrok\b.{0,80}\b(deepfakes?|sexual\w*|obscene|nude|undress\w*|nonconsensual|CSAM|child)\b"
              r"|\b(ban|bans|banned|block|blocks|blocked)\b.{0,40}\bGrok\b",
        net=({"xAI", "Deepfakes"}, {"xAI", "Law"}),
        related=("chatbots-teens",)),
    "openai-restructuring": dict(
        name="OpenAI's restructuring", kind="Company",
        what="OpenAI's move from a nonprofit-controlled lab to a for-profit company, and the deals and challenges "
             "along the way.",
        words=r"\bOpenAI\b.{0,60}\b(restructur\w*|for-profit|nonprofit|non-profit|public benefit corporation"
              r"|recapitali[sz]\w*)\b",
        net=({"OpenAI", "Law"},),
        related=("musk-v-openai",)),
    "musk-v-openai": dict(
        name="Musk v. OpenAI", kind="Courts",
        what="Elon Musk's lawsuit against OpenAI and Sam Altman, from filing to trial and verdict.",
        words=r"\bMusk\b.{0,60}\b(lawsuit|suit|trial|sues?|sued|jury|court|deposition|testif\w*)\b.{0,60}\bOpenAI\b"
              r"|\bOpenAI\b.{0,60}\b(lawsuit|trial|jury|deposition)\b.{0,40}\bMusk\b|Musk-OpenAI trial"
              r"|\bMusk v\.? OpenAI\b",
        net=({"OpenAI", "xAI"}, {"OpenAI", "Law"}),
        related=("openai-restructuring",)),
    "california-ai-laws": dict(
        name="California's AI laws", kind="Law",
        what="California's AI bills and orders: SB 53 on frontier AI safety, SB 243 on companion chatbots, and what "
             "came after.",
        words=r"\bSB ?53\b|\bSB ?243\b|\bSB ?1047\b|\bNewsom\b.{0,60}\bAI\b|\bAI\b.{0,40}\bNewsom\b"
              r"|\bCalifornia\b.{0,40}\bAI (law|laws|bill|bills|safety)\b|\bCalifornia\b.{0,40}\b(law|bill)\b.{0,60}\bAI\b",
        net=({"United States", "Regulation"},),
        related=("us-state-preemption", "chatbots-teens")),
    "us-state-preemption": dict(
        name="US preemption of state AI laws", kind="Law",
        what="The federal push to stop US states from passing their own AI laws: the moratorium, the executive "
             "orders and the pushback.",
        bills=("US-119-s-3557",),
        words=r"\bpreempt\w*.{0,40}\b(state|AI)\b|\bstate AI laws?\b|\bmoratorium on state|block states.{0,40}\bAI\b"
              r"|\bone rulebook\b",
        net=({"United States", "Regulation"},),
        related=("california-ai-laws",)),
    "data-centre-power-bills": dict(
        name="Data centres and power bills", kind="Energy",
        what="Who pays for the electricity AI data centres need: pledges, bills and grid limits.",
        bills=("US-119-hr-6529",),
        words=r"\bdata cent(er|re)s?\b.{0,60}\b(electricity|energy costs?|power bills?|ratepayers?|grid)\b"
              r"|\b(electricity|power) (bills?|prices?)\b.{0,40}\bdata cent(er|re)s?\b",
        exclude=r"\bbatter(y|ies)\b",
        net=({"Power & grid", "Rules & permits"}, {"Power & grid", "Energy"}, {"Power & grid", "Land & local pushback"}),
        related=("stargate", "data-centre-backlash")),
    "stargate": dict(
        name="Stargate", kind="Infrastructure",
        what="OpenAI's data centre venture with SoftBank and Oracle, site by site.",
        words=r"\bStargate\b",
        net=({"OpenAI", "Compute & Data Centers"}, {"OpenAI", "Builds & deals"}, {"OpenAI", "Oracle"}),
        related=("data-centre-power-bills",)),
    "apple-google-siri": dict(
        name="Apple, Google and Siri", kind="Company",
        what="Apple's deal to rebuild Siri on Google's Gemini models.",
        words=r"\bSiri\b.{0,60}\bGemini\b|\bGemini\b.{0,60}\bSiri\b|\bApple\b.{0,40}\bGoogle\b.{0,40}\b(Siri|deal)\b",
        net=({"Apple", "Google"},)),
    "korea-ai-basic-act": dict(
        name="South Korea's AI Basic Act", kind="Law",
        what="South Korea's AI law, its enforcement decree and the guidelines that put it into practice.",
        words=r"\bAI Basic Act\b|\bKorea\w*\b.{0,40}\bAI (law|act)\b",
        net=({"South Korea", "Regulation"}, {"South Korea", "Law"})),
    "claude-mythos": dict(
        name="Anthropic's Mythos", kind="Safety",
        what="Anthropic's Mythos model, kept back over its hacking skills: who gets to use it, and what it found.",
        words=r"\bMythos\b", exclude=r"\bMythos Ventures\b",
        net=({"Anthropic", "Security"},)),
    "ai-ipos": dict(
        name="AI labs go public", kind="Markets",
        what="The big AI labs' road to the stock market, from OpenAI and Anthropic to DeepSeek: filings, hires and delays.",
        words=r"\b(OpenAI|Anthropic)\b.{0,40}\bIPO\b|\bIPO\b.{0,40}\b(OpenAI|Anthropic)\b"
              r"|\bDeepSeek\b.{0,60}\bIPO\b|\bIPO\b.{0,60}\bDeepSeek\b"
              # market days that name the shares, not the IPO
              r"|\b(Anthropic|OpenAI)('s)? (shares|stock)\b.{0,60}\b(fall|fell|falls|rise|rose|rises|close[sd]?"
              r"|open(s|ed)?|drop(s|ped)?|slid(e|es)?|jump(s|ed)?|below|above|debut|price[sd]?|Nasdaq)\b"
              r"|\bAnthropic\b.{0,40}\bcloses? (higher|lower)\b"
              r"|\bOpenAI\b.{0,30}\b(earnings|revenue)\b.{0,30}\bsend\w* (tech )?stocks\b"
              r"|\b(KOSPI|KOSDAQ|Nasdaq|Nikkei|stocks?|shares|markets?)\b.{0,60}\bOpenAI (shock|revenue)\b",
        net=({"IPO", "OpenAI"}, {"IPO", "Anthropic"}, {"IPO", "DeepSeek"}),
        related=("openai-restructuring",)),
    "deepseek-us": dict(
        name="DeepSeek and the US", kind="Trade",
        what="How Washington and US labs answered DeepSeek: bans, chip questions and claims it copied their models.",
        words=r"\bDeepSeek\b.{0,80}\b(ban|banned|bans|security|exports?|distill\w*|Nvidia|chips?|probe|investigat\w*"
              r"|Commerce|Congress|White House|Sacks)\b|\b(ban|bans|banned|banning)\b.{0,40}\bDeepSeek\b|\b(remove|removal of|removing)\s+DeepSeek\b"
              r"|\bdistillation (campaigns?|attacks?)\b",
        exclude=r"\bR1-Distill|\bdistilled (new )?(R1|model)",
        net=({"DeepSeek", "United States"}, {"DeepSeek", "Chips"}),
        related=("nvidia-chips-china",)),
    "meta-superintelligence": dict(
        name="Meta's superintelligence push", kind="Company",
        what="Meta's bid to catch up in AI: the Scale AI deal, the hiring spree and its superintelligence lab.",
        words=r"\bMeta\b.{0,60}\b(superintelligence|MSL|Scale AI|Alexandr Wang|poach\w*)\b"
              r"|\bSuperintelligence Labs\b|\bScale AI\b.{0,60}\bMeta\b",
        net=({"Meta", "Compute & Data Centers"},)),
    "openai-device": dict(
        name="OpenAI's device", kind="Company",
        what="OpenAI's first hardware, designed with Jony Ive after it bought his company io.",
        words=r"\bOpenAI\b.{0,60}\b(device|hardware|gadget|smart speaker|Jony Ive)\b|\bJony Ive\b.{0,60}\bOpenAI\b",
        exclude=r"\b(recording|surveillance|covert) devices?\b|\bspy\b|\bplant(ed|ing|s)?\b.{0,20}\bdevices?\b|\b(prosecutors?|FBI|DOJ|arrest\w*)\b"
                r"|\b(AMD|Broadcom)\b|\bhardware-efficient\b|\bverification device\b|\bWorld\b.{0,30}\b(Orb|verification)\b",
        net=({"OpenAI", "Apple"}, {"OpenAI", "Hardware & compute"})),
    "ai-music-labels": dict(
        name="Suno, Udio and the record labels", kind="Courts",
        what="The record labels' fight with AI music makers Suno and Udio, from lawsuits to licensing deals.",
        words=r"\b(Suno|Udio)\b.{0,80}\b(labels?|Warner|Universal|Sony|UMG|lawsuits?|sues?|sued|settle\w*|licens\w*"
              r"|deals?|GEMA|court|copyright)\b|\b(labels?|Warner|Universal|Sony|UMG|GEMA)\b.{0,80}\b(Suno|Udio)\b",
        related=("copyright-court",)),
    "ai-music": dict(
        name="AI and the music business", kind="Culture",
        what="AI models that make whole songs, and how streaming services, record labels and musicians respond: "
             "bans, filters, labels, payouts and copyright claims.",
        words=r"\bAI[- ](generated|made|created|composed)\s+(music|songs?|tracks?|albums?|artists?|bands?|singers?)\b"
              r"|\b(music|songs?|tracks?)\s+(made|generated|created)\s+(entirely\s+|fully\s+)?(with|by)\s+AI\b"
              r"|\b(fully )?AI['\"]? (music|songs?|tracks|singers?|bands?|musicians?|song ?writing)\b"
              r"|\b(Lyria|ElevenMusic|Suno|Udio)\b"
              r"|\b(music|record) labels?\b.{0,80}\b(AI|OpenAI|ChatGPT)\b|\b(AI|OpenAI)\b.{0,80}\b(music|record) labels?\b"
              r"|\bAI\b.{0,40}\bmusicians?\b.{0,40}\bcopyright\b"
              r"|\b(AI|artificial intelligence)\b.{0,120}\bmusic (industry|industries|authenticity)\b"
              r"|\bmusic (industry|industries|authenticity)\b.{0,80}\b(AI|artificial intelligence)\b",
        # vendors' guides, customer stories and voice-restoration charity posts are not developments in the story;
        # nor are weekly round-ups, best-of lists and pieces that only name a music maker in passing
        exclude=r"\bwhich do I need\b|\bHow [A-Z][\w. ]{0,40} (made|used)\b|\bvoices? restor\w*\b|\brestored by AI\b"
                r"|\bBehind the Blog\b|\bDemo Day\b|\bBest AI\b|\bLarge Generative\b",
        related=("ai-music-labels", "copyright-court")),
    "ai-summits": dict(
        name="Global AI summits", kind="Policy",
        what="The meetings where governments try to agree on AI, from Bletchley Park to Paris and New Delhi.",
        words=r"\b(AI Action Summit|AI Impact Summit|Bletchley|Seoul AI Summit|AI Safety Summit)\b"
              r"|\bIndia\b.{0,30}\bAI summit\b|\bParis\b.{0,30}\bAI summit\b",
        net=({"Governance", "International bodies"},)),
    "ai-bubble": dict(
        name="AI bubble talk", kind="Markets",
        what="Whether AI spending has run ahead of its returns: bubble warnings, circular deals and what markets did.",
        words=r"\bAI bubble\b|\bbubble\b.{0,40}\bAI\b|\bcircular (deals?|financing)\b"
              r"|\bAI (stocks? )?(sell-?off|rout|stock slump)\b|\b(sell-?off|rout)\b.{0,40}\bAI (stocks?|shares|trade)\b"
              r"|\bAI trade is cracking\b",
        exclude=r"\bBubble (launches|raises|adds|lets|unveils)\b"),
    "google-antitrust-ai": dict(
        name="Google's antitrust cases and AI", kind="Courts",
        what="Google's search monopoly cases, and how AI changed the remedies and the complaints against it.",
        words=r"\bGoogle\b.{0,80}\b(antitrust|monopoly|Mehta|remed(y|ies))\b|\b(antitrust|monopoly)\b.{0,60}\bGoogle\b",
        net=({"Google", "Antitrust"},)),
    "perplexity-legal": dict(
        name="Perplexity's legal fights", kind="Courts",
        what="The publishers and companies taking Perplexity to court over its AI search and shopping agents.",
        words=r"\bPerplexity\b.{0,80}\b(sues?|sued|lawsuits?|suit|court|cease|judge|block\w*)\b"
              r"|\b(sues?|sued|lawsuits?|blocks?)\b.{0,60}\bPerplexity\b",
        net=({"Perplexity", "Law"},),
        related=("copyright-court",)),
    "openai-microsoft": dict(
        name="OpenAI and Microsoft", kind="Company",
        what="The partnership behind ChatGPT, renegotiated as OpenAI grew: stakes, exclusivity and the AGI clause.",
        words=r"\bOpenAI\b.{0,60}\bMicrosoft\b.{0,60}\b(partnership|deal|renegotiat\w*|AGI clause|stake|contract"
              r"|exclusiv\w*|blessing)\b|\bMicrosoft\b.{0,60}\bOpenAI\b.{0,60}\b(partnership|renegotiat\w*|AGI clause"
              r"|stake|exclusiv\w*)\b|\bMicrosoft\b.{0,60}\brevenues?\b.{0,40}\bOpenAI\b|\bOpenAI\b.{0,60}\bMicrosoft'?s? revenues?\b",
        net=({"OpenAI", "Microsoft"},),
        related=("openai-restructuring",)),
    "data-centre-backlash": dict(
        name="The backlash against data centres", kind="Infrastructure",
        what="Towns, voters and activists pushing back on AI data centres: moratoriums, protests, ballot results and "
             "how the industry is answering.",
        bills=("US-119-s-4214", "US-119-hr-9442"),
        words=r"\bdata cent(er|re)s?\b.{0,80}\b(moratori(um|a)|opposition|opponents?|oppos(e|es|ed|ing)|protest\w*"
              r"|backlash|residents|zoning|bans?|banned|banning|block(s|ed|ing)?|reject\w*|NDAs?|secret deals?|pause)\b"
              r"|\b(moratori(um|a)|opposition|opponents?|oppos(e|es|ed|ing)|protest\w*|backlash|residents|bans?|banned"
              r"|banning|block(s|ed|ing)?|reject\w*|voters?)\b.{0,80}\bdata cent(er|re)s?\b",
        exclude=r"TechCabal Daily|Fraud Kingpin|\bOrganizer\b|Facebook Pages|PRC-Linked|explosion in data center "
                r"spending|really running AI|Power Challenge Behind|\bbanned\b.{0,30}\bchips?\b",
        net=({"Land & local pushback"},),
        related=("data-centre-power-bills",)),
    "chatgpt-ads": dict(
        name="Ads in ChatGPT", kind="Company",
        what="OpenAI's move to put adverts in ChatGPT: the first tests, how ads are targeted, and their spread to "
             "more countries.",
        words=r"\b(ChatGPT|OpenAI)\b.{0,40}\b(ads|advert\w*|ad (format|stack|platform|business|revenue))\b"
              r"|\b(ads|advert\w*)\b.{0,30}\bChatGPT\b",
        exclude=r"top 10 AI mobile apps|Claude 2\.1|Super Bowl ads|theCUBE Pod",
        related=("openai-restructuring",)),
    "always-on-agents": dict(
        name="The always-on agent race", kind="Company",
        what="AI labs racing to sell agents that keep working in the background: Meta's Muse, OpenAI's Dots, "
             "Anthropic's Claude Duet, xAI's Grok Bot and Google's Gemini Spark.",
        words=r"\balways[- ]on (AI )?agents?\b|\bClaude Duet\b|\bGrok Bot\b|\bDots agents?\b"
              r"|\b(OpenAI|ChatGPT)'?s?\b.{0,40}\bDots\b|\bDots\b.{0,40}\b(OpenAI|agents?)\b"
              # Meta's Muse agent, not its other Muse products (models, Image, Code)
              r"|\bMeta'?s?\b.{0,40}\bMuse\b(?![ -](Spark|Wonder|Ember|Glimmer|Voice|Image|Code)\b)"
              r"|\bMuse\b(?![ -](Spark|Wonder|Ember|Glimmer|Voice|Image|Code)\b).{0,40}\b(Meta|agents?)\b",
        exclude=r"\bNemotron\b"),
    "rogue-agents": dict(
        name="Rogue AI agents", kind="Safety",
        what="AI agents that did things their owners never asked for: the incidents, the warnings and lawsuits that "
             "followed, and the tools built to rein them in.",
        words=r"\brogue (AI )?agents?\b|\bagents?\b.{0,30}\bgo(es|ing|ne)? rogue\b|\bagents?\b.{0,20}\b(spin|spun"
              r"|spinning) out of control\b|\bagent misbehaviou?r\b",
        exclude=r"theCUBE Pod|Equals Money|safeguards to stop|Why VCs are betting",
        net=({"Agents", "Safety"},),
        related=("lab-audits",)),
    "ai-maths-proofs": dict(
        name="AI and the big maths proofs", kind="Science",
        what="AI systems taking on famous unsolved maths problems, from the Riemann hypothesis to P versus NP, and "
             "the checks and arguments that followed.",
        words=r"\bRiemann\b|\bP ?(=|vs\.?|versus) ?NP\b|\bErd(o|ő)s problems?\b|\bMillennium (Prize|proof|problems?)\b"
              r"|\bHodge conjecture\b|\bFermat'?s Last Theorem\b|\bUnique Games\b|\bMathlib\b|\b(open|unsolved"
              r"|long-?standing|decades-old|\d+-year-old|biggest|famous|big|landmark) math\w* (problems?|theorems?)\b"
              r"|\bTerence Tao\b|\bmath\w* (proofs?|discoveries)\b.{0,40}\b(AI|OpenAI|Anthropic|Claude)\b"
              r"|\b(AI|OpenAI|Anthropic|Claude)\b.{0,40}\bmath\w* (proofs?|discoveries)\b",
        exclude=r"\bRiemann (sums?|manifolds?|surfaces?)\b|\bproves? it safe\b"),
    "lab-audits": dict(
        name="Outside audits of AI labs", kind="Safety",
        what="Independent checks inside the big AI labs: METR's access at Anthropic and OpenAI, what the audits "
             "found, and who gets to read the reports.",
        words=r"\bMETR\b.{0,80}\b(audit\w*|access|report|redact\w*|inside|under the hood|investigat\w*|threshold"
              r"|assessments?)\b|\b(audit\w*|access|report|redact\w*|assessments?)\b.{0,80}\bMETR\b|\b(independent"
              r"|outside|on-site|in-house) (AI )?(safety )?audit(s|ors?)?\b|\baudit(s|ors?)?\b.{0,40}\b(inside|at) "
              r"(OpenAI|Anthropic|AI labs?)\b|\bembedded assessments\b",
        exclude=r"\bteens?\b|\bPwC\b|\bfinancial audit|\bcode of conduct\b",
        related=("rogue-agents", "claude-mythos")),
    "space-data-centres": dict(
        name="Data centres in space", kind="Infrastructure",
        what="Plans to put AI data centres into orbit: Google's Suncatcher, SpaceX's million satellites, and whether "
             "it can work.",
        words=r"\b(orbital|space|in-orbit|satellite|orbiting)\b.{0,20}\bdata[- ]cent(er|re)s?\b|\bdata[- ]cent(er|re)s?\b"
              r".{0,30}\b(in|into) (orbit|space)\b|\bmillion satellites\b|\bSuncatcher\b|\bStarcloud\b|\bAI in orbit\b",
        exclude=r"\bRobotics demo\b",
        related=("data-centre-power-bills",)),
    "apple-v-openai": dict(
        name="Apple v. OpenAI", kind="Courts",
        what="Apple's lawsuit claiming former staff took its trade secrets to OpenAI's hardware team, and OpenAI's "
             "countersuit.",
        words=r"\b(OpenAI|Apple)\b.{0,80}\b(trade secrets?|countersu\w*)\b.{0,80}\b(OpenAI|Apple)\b"
              r"|\btrade secrets?\b.{0,80}\b(OpenAI|Apple)\b.{0,80}\b(OpenAI|Apple)\b|\bOpenAI and Apple go to war\b",
        related=("openai-device",)),
    "ai-human-control": dict(
        name="AI building AI, and human control", kind="Safety",
        what="AI labs using AI to build the next AI, and the push to keep people in control: the warnings, the "
             "labs' replies and the pauses that followed.",
        words=r"\bself-improving AI\b|\brecursive self-improvement\b|\bAI-driven (model|AI) development\b"
              r"|\bAI (is being used )?to build AI\b|\bintelligence explosion\b|\bremain in control\b"
              r"|\bsurrender\w* (human )?(control|agency)\b|\bpauses? frontier\b"
              r"|\bAI\b.{0,60}\b(outpac\w*|beyond|escap\w*|out of) (human|our) control\b"
              # calls to slow the frontier (Amodei's "speed limit", Sep-Nov 2026)
              r"|\bspeed limit\b.{0,40}\bAI improving itself\b|\bslow(ing)? the (AI )?frontier\b|\bcalls? to (slow|pace) AI\b"
              r"|\bplan to slow AI development\b|\bslowdown calls\b",
        # research write-ups, startups' funding rounds and OpenAI's nonprofit are other stories
        exclude=r"\bGuide\b|\bmemoriz\w*|\bLoRA\b|\bOracle\b|Collective Intelligence|\bnonprofit\b|\bApex species\b"
                r"|\bPromptbreeder\b|\bSEALONG\b|\bDarwin G\w*del\b|\bHyperagents\b|\bOpenClaw\b|\bcompute deal\b"
                r"|\b(raises|pulls in|inks|launches with)\b.{0,30}\$",
        related=("lab-audits", "rogue-agents")),
    "ai-encryption": dict(
        name="AI and the locks of the internet", kind="Security",
        what="AI models finding weak spots in the maths that encryption rests on, and the push by labs, tech firms and "
             "governments to switch to quantum-safe encryption sooner.",
        words=r"\bpost-quantum\b|\bquantum-safe\b|\bquantum-resistant\b|\blattice(-based)? cryptograph\w*|\bRSA-2048\b"
              r"|\bcryptograph\w* (panel|incident)\b"
              r"|\b(crack\w*|break\w*|rattles?|threat\w*|risks? to|flaw|weakness|vulnerabilit\w*|alarm|holes)\b.{0,60}"
              r"\b(encryption|cryptograph\w*|cyber security)\b"
              r"|\b(encryption|cryptograph\w*)\b.{0,40}\b(threat|risks?|upgrade|alarm|warning)\b",
        # vendors' explainers, deals, launch round-ups and the eval story where a model "cracked" a test are other stories
        exclude=r"\bquantum-safe architecture\b|\bquantum readiness\b|\bOpaque buys\b|\bBirthday Week\b|\bISO 27001\b"
                r"|\bsaw through an AI test\b|\bcyberattackers\b|\bchart a course\b|\bKyber Galaxy\b|\bVera Rubin\b|\bMythos\b",
        related=("ai-human-control",)),
    "google-ai-schools": dict(
        name="Google, AI and schools", kind="Education",
        what="Google's plan that schools which turn off its AI tools also lose Search, and the backlash from teachers, "
             "staff and parents that followed, up to a class action.",
        words=r"\bGoogle\b.{0,80}\b(AI|AI tools|AI Search)\b.{0,60}\b(in schools|in classrooms?|school systems?)\b"
              r"|\bschools? (that )?(ban|restrict|turn off|disable)\w*\b.{0,30}\bAI\b.{0,80}\bSearch\b"
              r"|\bSearch\b.{0,60}\bschools? (that )?(ban|restrict)\w* AI\b|\bschools\b.{0,40}\b(disable|turn off)\b.{0,30}"
              r"\b(Google's|its) AI\b|\bclassroom accounts\b.{0,80}\bAI\b|\bGoogle without AI\b|\bAI in Google search\w*\b"
              r"|\bGoogle\b.{0,40}\b(forc\w*|push\w*) AI on students\b|\bDuckDuckGo\b.{0,60}\bschools\b"
              # the FTC settlement and after (Dec 2026): schools may switch the AI off, districts' work-arounds, the
              # FTC's complaint
              r"|\bschools?\b.{0,30}\b(switch off|opt out of) AI\b|\bschool districts?\b.{0,120}\bGoogle's AI\b"
              r"|\b(AI|Gemini)\b.{0,10}\b(forc\w*|push\w*) on (students|kids|children)\b|\btaking Gemini to children\b",
        related=("google-antitrust-ai",)),
    "korea-ai-exam-cheating": dict(
        name="AI cheating in South Korea's exams", kind="Education",
        what="Cases of AI used to cheat in South Korea's national exams: AI glasses at the entrance exam, a top "
             "scorer's confession, the inquiry and the resignations that followed.",
        words=r"\b(South )?Korea\w*\b.{0,120}\b(exam|test)\w*\b.{0,120}\b(cheat\w*|AI glasses)\b"
              r"|\b(cheat\w*|AI glasses)\b.{0,120}\b(South )?Korea\w*\b.{0,120}\b(exam|test)\w*\b"
              r"|\b(South )?Korea\w*\b.{0,60}\bAI cheating\b"),
    "meta-ai-labels": dict(
        name="Meta's AI content labels", kind="Platforms",
        what="How Meta marks AI-made posts on Instagram, Facebook and Threads: its labels, the rows over real photos "
             "tagged as AI, and the crackdown on unlabelled AI content and AI profiles.",
        words=r"\b(Meta|Instagram|Facebook|Threads)\b.{0,80}\b(Made with AI|AI info|Imagined with AI|undisclosed|unlabel\w*"
              r"|unmarked)\b|\b(label\w*|penaliz\w*|hide|hid\w*|crack\w* down|disclos\w*)\b.{0,60}\b(AI[- ]generated"
              r"|realistic AI|AI) (content|images?|imagery|profiles?|posts?)\b.{0,80}\b(Meta|Instagram|Facebook|Threads)\b"
              r"|\b(Meta|Instagram|Facebook|Threads)\b.{0,80}\b(label\w*|penaliz\w*|hide|hid\w*|crack\w* down|disclos\w*)\b"
              r".{0,60}\b(AI[- ]generated|realistic AI|AI) (content|images?|imagery|profiles?|posts?)\b"
              r"|\bInstagram\b.{0,60}\bsynthetic influencers\b",
        # other platforms' labels, publishers' licences, training data, teens and explicit images are other stories
        exclude=r"\bpublishers\b|\btraining\b|\bteens?\b|\bOpenAI will\b|\bVimeo\b|\bexplicit\b",
        related=("grok-deepfakes",)),
    "anthropic-compute-deals": dict(
        name="Anthropic's compute deals", kind="Infrastructure",
        what="The run of cloud, chip and data-centre deals Anthropic has signed to train and run Claude, and what they "
             "add up to.",
        words=r"\bAnthropic\b.{0,120}\b(compute|cloud|data[- ]cent(er|re)|GPU|TPU|chips?|capacity)\b.{0,40}\b(deals?"
              r"|contracts?|agreements?|commitments?|pact|spending)\b|\b(compute|cloud|data[- ]cent(er|re)|GPU|TPU|capacity) "
              r"(deals?|contracts?|agreements?|commitments?)\b.{0,80}\bAnthropic\b|\bAnthropic\b.{0,60}\b(compute"
              r"|computing infrastructure)\b.{0,40}\$\d",
        # its IPO filings and a staffing story are other stories
        exclude=r"\bIPO\b|\bS-1\b|\bdata cent(er|re) team\b|\bClaude Code subscription\b",
        related=("ai-ipos", "stargate")),
    "aws-anthropic-agents": dict(
        name="AWS and Anthropic: agents in the cloud", kind="Company",
        what="Amazon Web Services rebuilding its cloud around AI agents, and the Claude models and agents it runs for "
             "customers, up to Claude inside customers' own data centres.",
        words=r"\b(AWS|Amazon Web Services|Amazon Bedrock|Bedrock|AWS AI Factor(y|ies))\b.{0,120}\b(Anthropic|Claude)\b"
              r"|\b(Anthropic|Claude)\b.{0,120}\b(AWS|Amazon Web Services|Bedrock)\b"
              r"|\b(AWS|Amazon Web Services)\b.{0,100}\b(AI )?agents?\b.{0,80}\b(customers?|platform shift|super users"
              r"|production|infrastructure)\b|\bre:Invent\b.{0,100}\bagents?\b|\bagents?\b.{0,100}\bre:Invent\b",
        # Amazon's money, chips and campuses for Anthropic are Anthropic's compute deals; round-ups, event guides and
        # how-to posts are other stories
        exclude=r"\b(raises|takes) (another )?\$\d+(\.\d+)?B from Amazon\b|\bTrainium\b|\bProject Rainier\b"
                r"|\bLLMjacking\b|\bDisrupt 20\d\d\b|Big money chases AI|Nothing wants your money|Cisco shields"
                r"|^(Build|Accelerating|How \w+ builds)\b|From AI2\b",
        related=("anthropic-compute-deals", "always-on-agents")),
    "openai-safety-firings": dict(
        name="OpenAI's fired safety researchers", kind="Company",
        what="OpenAI's firing of three safety researchers in October 2026 over alleged leaks to an outside safety "
             "group, and their dispute of the claims.",
        words=r"\bOpenAI\b.{0,80}\b(fires?|fired|firings|cuts ties with|dismiss\w*|let go)\b.{0,80}\b(safety|researchers?)\b"
              r"|\b(fired|dismissed) (OpenAI )?(AI )?safety researchers?\b|\bOpenAI'?s safety crisis\b"
              r"|\bfirings\b.{0,80}\bOpenAI'?s safety\b",
        # the 2024 firings were a different case
        exclude=r"\btwo AI safety researchers\b",
        related=("lab-audits",)),
    "google-health-models": dict(
        name="Google's open health AI models", kind="Science",
        what="Google's open health and biology models built on Gemma, from TxGemma for drug discovery to MedGemma, "
             "the cancer-pathway find and CellGemma, which developers can download and run themselves.",
        words=r"\b(MedGemma|CellGemma|TxGemma|MedASR|C2S-Scale|Cell2Sentence)\b"
              r"|\bGoogle\b.{0,60}\bopen'? (AI )?models?\b.{0,30}\bdrug discovery\b"
              r"|\bGemma model\b.{0,80}\bcancer\b"),
    "ai-hacking-tools": dict(
        name="ARTEX and AI-powered hacks", kind="Security",
        what="ARTEX, an AI tool built to test defences that hackers now use, its copies, and the wave of AI-powered "
             "cyberattacks on governments and companies, with the defences that followed.",
        words=r"\bARTEX\b|\bCairn\b.{0,40}\b(AI agents?|agent framework|harness|hack\w*|breach\w*)\b|\bharness called Cairn\b"
              r"|\bAI[- ](powered|driven|assisted|fuel+ed|enabled)\s+(cyber[- ]?)?(cyberattacks?|attack|attacks on|hacks?"
              r"|hacking|intrusions?|cyber intrusions?|(data )?breach(es)?)\b"
              r"|\bAI cyber ?attacks?\b|\bAI hacking tools?\b|\b(fully )?automated cyberattacks\b|\bautonomous AI hack\w*\b"
              r"|\bcyberattacks with AI autonomous\b|\bAI agents?\b.{0,20}\b(behind|used in)\b.{0,20}\bcyberattacks\b"
              r"|\bcyberattacks\b.{0,60}\b(AI-linked|with AI)\b|\buse AI to attack\b"
              r"|\b(global )?hacking wave\b|\bwave of (AI[- ]\w+ )?(cyberattacks|hacks)\b",
        # the OpenAI agents' hack on Hugging Face and the 2025 Claude espionage row came before and are other stories;
        # so are event plugs, funding rounds, courses, hackathons and vendors' guides
        exclude=r"\bHugging Face\b|\bLeCun\b|\bopen letter\b|\btheCUBE\b|\bhead over heels\b|\be-book\b"
                r"|\b(raises|raised|funding round|seed round|Series [A-E])\b|\b(courses?|bootcamps?|hackathons?"
                r"|training (programmes?|programs?)|skills programmes?)\b|\bCyberjaya\b|\bCyberAgent\b"
                r"|\bcopyright\b|\bCybersecurity Terms\b",
        related=("ai-encryption", "claude-mythos")),
}

# Each topic's picture is our own cartoon, templates/photos/cartoons/<slug>.svg (no real people, no logos). LOOK holds
# the flags of the places whose laws it follows (beside its tracked bills' own). The logos come from its stories (brands.py).
LOOK = {
    "eu-ai-act": ("EU",),
    "nvidia-chips-china": ("US", "CN"),
    "nvidia-huang-scandal": (),
    "anthropic-pentagon": ("US",),
    "chatbots-teens": (),
    "copyright-court": (),
    "grok-deepfakes": (),
    "openai-restructuring": (),
    "musk-v-openai": (),
    "california-ai-laws": ("US",),
    "us-state-preemption": ("US",),
    "data-centre-power-bills": (),
    "stargate": ("US",),
    "apple-google-siri": (),
    "korea-ai-basic-act": ("KR",),
    "claude-mythos": (),
    "ai-ipos": (),
    "aws-anthropic-agents": (),
    "deepseek-us": ("US", "CN"),
    "meta-superintelligence": (),
    "openai-device": (),
    "ai-music-labels": (),
    "ai-summits": (),
    "ai-bubble": (),
    "google-antitrust-ai": ("US",),
    "perplexity-legal": (),
    "openai-microsoft": (),
    "data-centre-backlash": (),
    "chatgpt-ads": (),
    "always-on-agents": (),
    "rogue-agents": (),
    "ai-maths-proofs": (),
    "lab-audits": (),
    "space-data-centres": (),
    "apple-v-openai": ("US",),
    "ai-human-control": (),
    "ai-encryption": (),
    "google-ai-schools": ("US",),
    "korea-ai-exam-cheating": ("KR",),
    "meta-ai-labels": (),
    "anthropic-compute-deals": (),
    "openai-safety-firings": (),
    "google-health-models": (),
    "ai-hacking-tools": (),
    "ai-music": (),
}
# Topics folded into another: old slug -> the topic its page now sends readers to
MOVED = {"riemann-proof": "ai-maths-proofs"}
# Stories the words miss, checked by hand and approved: slug: {url: why it belongs, in our own words}
ADDED: dict[str, dict[str, str]] = {
    "ai-ipos": {
        "https://www.channelnewsasia.com/business/anthropic-poised-fall-first-day-in-nasdaq-100-index-driven-support-put-test-6729646": "Anthropic's shares are poised to fall on their first day in the Nasdaq 100",
        "https://www.channelnewsasia.com/business/options-anthropic-shares-start-trading-in-brisk-volume-6575636": "Options on Anthropic shares start trading after the IPO",
        "https://www.thelec.net/news/articleView.html?idxno=15795": "Anthropic's shares open 34% above the IPO price on trading debut, briefly valuing it above $2 trillion",
        "https://japantoday.com/category/tech/anthropic-ceo-sells-investors-on-safety-%27no-jerks%27-culture": "Anthropic's chief executive pitches investors on safety and hiring culture days before the stock market debut",
        "https://www.channelnewsasia.com/business/anthropic-discloses-month-long-training-pause-ai-security-breaches-in-ipo-filing-6493811": "Anthropic's IPO filing discloses a month-long training pause and AI security breaches",
        "https://techcrunch.com/2026/10/30/anthropic-expected-to-receive-high-junk-rating-from-credit-agencies-following-ipo-report-says/": "Report on the credit rating Anthropic is expected to get after its IPO",
        "https://olhardigital.com.br/2026/10/15/pro/anthropic-investidores-reduzem-expectativa-de-avaliacao-para-ipo-de-r-8-1-trilhoes/": "Investors lower their valuation hopes for Anthropic's planned November IPO",
        "https://www.xataka.com/empresas-y-economia/salida-a-bolsa-anthropic-se-estaba-desinflando-ahora-tiene-demanda-institucional-que-spacex": "Anthropic sets its IPO share price range, with a valuation lower than earlier talk",
        "https://japantoday.com/category/tech/anthropic-seeks-valuation-of-about-1.3-trillion-when-it-becomes-a-publicly-traded-company": "Anthropic seeks a valuation of about $1.3 trillion when it goes public",
        "https://techcrunch.com/2026/11/10/all-7-anthropic-founders-will-each-cash-out-about-250m-in-ipo/": "All seven Anthropic co-founders plan to sell the same number of shares in the IPO",
        "https://www.xataka.com/empresas-y-economia/blackstone-advierte-que-anthropic-se-arriesga-a-salir-a-bolsa-buena-calificacion-crediticia-golpe-para-sus-planes": "Blackstone warns Anthropic risks going public without a good credit rating",
        "https://www.thelec.net/news/articleView.html?idxno=15023": "Anthropic's S-1 filing shows its cash holdings",
        "https://the-decoder.com/anthropic-opens-its-books-for-wall-street-showing-record-revenue-and-mounting-obligations/": "Anthropic files an S-1 with the SEC to list on the Nasdaq",
        "https://www.xataka.com/empresas-y-economia/anthropic-acaba-dar-uno-pasos-importantes-industria-ia-abrir-sus-cuentas-para-salir-a-bolsa": "Anthropic opens its accounts in a filing on the way to the stock market",
        "https://olhardigital.com.br/2026/10/20/pro/anthropic-revela-prejuizo-de-r-435-8-bilhoes-e-custos-bilionarios-com-ia/": "Anthropic's preliminary prospectus reveals its revenue, losses and computing commitments",
        "https://www.xataka.com/empresas-y-economia/anthropic-su-s-1-tenemos-historial-perdidas-posible-que-no-generemos-ingresos-suficientes-futuro": "Anthropic's S-1 warns of a record of losses and uncertain future revenue",
        "https://www.xataka.com/robotica-e-ia/anthropic-ha-disenado-peculiar-sistema-poder-para-evitar-que-sus-accionistas-controlen-despues-su-salida-a-bolsa": "Anthropic designs a power system to keep shareholders from controlling it after its stock market exit",
        "https://www.xataka.com/empresas-y-economia/anthropic-propone-destinar-5-sus-acciones-a-fondo-que-podria-abordar-impacto-laboral-ia": "Anthropic proposes putting 5 per cent of its shares into a fund for AI's labour impact",
        "https://www.channelnewsasia.com/business/anthropic-draws-bullish-wall-street-calls-ahead-nasdaq-debut-6566741": "Wall Street analysts make bullish calls on Anthropic ahead of its Nasdaq debut",
        "https://www.xataka.com/empresas-y-economia/amazon-google-accionistas-proveedores-canal-venta-anthropic-todo-a-vez": "Anthropic's S-1 shows Amazon and Google as shareholders, suppliers and sales channel all at once",
        "https://olhardigital.com.br/2026/11/19/pro/por-r-60-brasileiros-ja-podem-investir-na-anthropic/": "Anthropic's Brazilian depositary receipts debut at B3 for about R$ 60",
        "https://techcrunch.com/2026/11/19/at-nasdaq-opening-bell-anthropic-ceo-recommits-to-pacing-ai-development/": "Dario Amodei speaks at the Nasdaq opening bell as Anthropic lists",
        "https://tecnoblog.net/noticias/anthropic-dona-do-claude-estreia-na-bolsa-valendo-us-15-trilhao/": "Anthropic debuts on the US stock market with shares at $83",
        "https://www.channelnewsasia.com/business/anthropics-historic-debut-put-ais-promise-and-peril-wall-st-test-6565741": "Anthropic's debut puts AI to the test on Wall Street",
        "https://www.channelnewsasia.com/business/anthropic-options-could-begin-trading-monday-expected-draw-strong-demand-6563536": "Anthropic options could begin trading on Monday, with strong demand expected",
        "https://www.xataka.com/empresas-y-economia/anthropic-quiere-tu-dinero-te-ha-escrito-94-paginas-explicando-que-podria-salir-mal-doble-habitual": "Anthropic's S-1 spends 94 pages on what could go wrong, twice the usual",
        "https://www.channelnewsasia.com/business/anthropics-post-debut-stumble-delivers-reality-check-ai-trade-6569081": "Anthropic's stock stumbles after its debut",
        "https://olhardigital.com.br/2026/11/19/pro/anthropic-movimenta-mercado-em-estreia-na-nasdaq-veja-como-foi-o-primeiro-dia/": "Anthropic's first day on the Nasdaq, with shares up 39 per cent in trading before losing strength by the close",
        "https://olhardigital.com.br/2026/11/20/pro/acoes-da-anthropic-caem-quase-6-apos-estreia-recorde-na-nasdaq/": "Anthropic's shares fall almost 6 per cent after its record Nasdaq debut",
    },
    "deepseek-us": {
        "https://dplnews.com/estados-unidos-ordena-retirar-deepseek/": "US bans federal civil agencies from buying DeepSeek products and orders existing ones removed",
        "https://techcrunch.com/2026/10/22/deepseek-reportedly-raises-15b-days-after-us-restrictions/": "DeepSeek's reported $15B raise came days after the US ordered federal agencies to remove its technology",
    },
    "chatbots-teens": {
        "https://techcrunch.com/2026/11/25/state-ags-fight-character-ais-plan-to-auction-off-users-private-chats/": "State attorneys general fight Character.ai's plan to auction chats, including data from 2.1 million minors' accounts",
    },
    "openai-device": {
        "https://www.engadget.com/2331910/apple-claims-in-court-filing-that-openai-stole-481-trade-secrets/": "Apple claims in a court filing that OpenAI stole 481 trade secrets",
        "https://techcentral.co.za/openai-apple-war-trade-secrets/288840/": "OpenAI claims 400 Apple employees have joined it in the trade-secrets fight with Apple",
        "https://techcrunch.com/2026/11/28/openais-new-countersuit-accuses-apple-of-unlawfully-pressuring-vendors/": "OpenAI countersues Apple, accusing it of unlawfully pressuring vendors",
        "https://the-decoder.com/openai-countersues-apple-over-trade-secret-theft-and-alleged-coercion-of-shared-suppliers/": "OpenAI countersues Apple over trade secret theft and alleged coercion of shared suppliers",
        "https://olhardigital.com.br/2026/10/14/pro/openai-acusa-ex-funcionario-de-enviar-arquivos-secretos-a-apple/": "OpenAI accuses a former employee of sending trade secrets to Apple over new AI devices",
        "https://olhardigital.com.br/2026/10/13/pro/justica-obriga-openai-a-entregar-documentos-de-contratacao-em-processo-da-apple/": "Court orders OpenAI to hand over hiring documents in the Apple trade-secrets dispute over hardware products",
    },
    "data-centre-power-bills": {
        "https://dcnnmagazine.com/industry-insight/avk-report-finds-six-year-waits-for-european-grid-connections/": "AVK report finds data centre developers in Europe wait an average 6.1 years for grid connections",
        "https://w.media/nsw-finalises-mandatory-renewable-energy-and-network-cost-rules-for-data-centres/": "New South Wales finalises rules making large data centres contract new renewable energy and cover network costs",
        "https://www.canarymedia.com/articles/data-centers/virginia-new-energy-plan-ai-boom": "Virginia's new energy plan on utility bills and electricity demand from the AI boom",
        "http://www.bernama.com/en/news.php?id=2635825": "Malaysia's government says its rules keep data centres' electricity supply and costs from hurting household consumers",
    },
    "data-centre-backlash": {
        "https://www.foodandwaterwatch.org/press/2026/12/24/gov-hochul-sells-out-new-york-for-big-tech-signing-weakened-data-center-moratorium-bill/": "Governor Hochul signs a weakened data centre moratorium bill in New York, and campaigners object",
        "https://www.foodandwaterwatch.org/press/2026/12/15/120-groups-to-gov-hochul-sign-the-responsible-data-center-development-act-with-no-weakening-amendments/": "120+ groups urge Gov. Hochul to sign New York's data center bill without weakening amendments",
        "https://www.foodandwaterwatch.org/press/2026/12/10/orangetown-community-leaders-applaud-data-center-environmental-review-decision/": "Planning board denies DataBank's second phase after community uproar",
        "https://dplnews.com/costa-rica-centro-de-datos-en-bagaces-que-se-sabe-hasta-ahora-que-dicen-los-vecinos-la-empresa-impulsora-y-los-diputados/": "Costa Rica's deputies and neighbours give positions on the Bagaces data centre",
        "https://www.channelnewsasia.com/asia/batam-data-centres-protests-water-power-supply-6627176": "Batam draws up a roadmap for data centre growth as residents complain of water shortages",
        "https://www.foodandwaterwatch.org/press/2026/12/02/sen-gonzalez-100-nyers-call-on-hochul-to-sign-the-responsible-data-center-development-act/": "More than 100 New Yorkers urge the governor to sign the bipartisan bill to protect communities from the data centre buildout",
        "https://www.xataka.com/robotica-e-ia/zaragoza-sale-a-calle-centros-datos-no-generan-empleo-no-pagan-impuestos-se-quedan-todos-recursos": "Thousands march in Zaragoza against data centres",
        "https://www.foodandwaterwatch.org/press/2026/11/05/new-yorkers-to-governor-hochul-stop-the-rush-to-build-ai-data-centers/": "New Yorkers press Governor Hochul to stop the rush to build AI data centres",
        "https://www.engadget.com/2307590/openai-says-it-will-protect-local-resources-and-report-on-the-impact-of-its-data-centers/": "OpenAI pledges to protect local resources and report on its data centres' impact after the vote",
        "https://www.xataka.com/robotica-e-ia/centros-datos-tambien-se-presentaban-a-elecciones-eeuu-han-perdido-estrepitosamente": "Data centres lost heavily in the US elections",
        "https://www.engadget.com/2306534/americans-overwhelmingly-voted-against-data-centers-in-the-midterms/": "Americans voted overwhelmingly against data centres in the midterms",
        "https://www.selc.org/news/the-2026-midterms-were-the-data-center-election/": "Americans voted overwhelmingly for candidates who promised to push back on data centres in the midterms",
        "https://www.xataka.com/robotica-e-ia/eeuu-ha-votado-masa-centros-datos-todos-pueblo-dakota-norte-mil-habitantes": "The US voted heavily against data centres, with one small North Dakota town the exception",
        "https://www.xataka.com/robotica-e-ia/elon-musk-tiene-plan-para-acabar-vecinos-quejandose-centros-datos-cerca-comprar-sus-casas": "Plan to buy the houses of neighbours who complain about a nearby data centre",
        "https://tecnoblog.net/noticias/spacex-quer-comprar-casas-de-vizinhos-incomodados-com-seus-data-centers/": "SpaceX wants to buy houses from neighbours bothered by its data centres",
        "https://www.404media.co/west-virginia-american-chestnut-trees-data-center/": "Resistance to a West Virginia AI data centre centres on a grove of chestnut trees",
        "https://www.channelnewsasia.com/business/trump-says-companies-should-pay-dividend-communities-make-data-centers-popular-6478021": "Trump says companies should pay a dividend to communities to make data centres popular",
        "https://www.foodandwaterwatch.org/press/2026/10/14/allentown-planning-commission-bucks-public-opinion-greenlights-data-center/": "Allentown planning commission approves a data centre against public opinion",
    },
    "nvidia-chips-china": {
        "https://dplnews.com/nvidia-amplia-controle-exportacao-acesso-chips/": "Nvidia will require GPU tracking on cloud providers outside the US and create new supervisory functions as US rules harden",
        "https://olhardigital.com.br/2026/12/23/inteligencia-artificial/restricoes-dos-eua-a-chips-avancados-da-nvidia-enfrentam-obstaculos/": "US limits on advanced chips face obstacles as Malaysia and Singapore must monitor China's access",
        "http://www.bernama.com/en/news.php?id=2650576": "Malaysia advises data centre operators to screen customers and partners against the US Entity List",
        "https://olhardigital.com.br/2026/12/20/pro/senado-dos-eua-aprova-projeto-que-restringe-exportacao-de-chips-de-ia/": "The US Senate approves a bill restricting AI chip exports, now going to the House",
        "https://www.businesskorea.co.kr/news/articleView.html?idxno=283951": "Trump and Xi reach a consensus on cooperation in semiconductors at the G20 meeting",
        "https://olhardigital.com.br/2026/12/16/pro/eua-e-china-acertam-cooperacao-no-setor-de-chips-usados-em-ia/": "US and China agree to cooperate on AI chips, without saying which chips can be sold",
        "https://focustaiwan.tw/business/202612100010": "Gigabyte says it followed export rules as Nvidia reviews Taiwan chip flows",
        "https://olhardigital.com.br/2026/12/09/pro/nvidia-admite-risco-de-punicoes-dos-eua-por-envio-de-chips-a-taiwan/": "Nvidia admits the risk of US penalties over chips sent to Taiwan",
        "https://techcrunch.com/2026/11/30/nvidia-tightens-chip-controls-with-new-hires-and-tracking-requirements/": "Nvidia tightens chip controls with new hires and tracking requirements",
        "https://www.xataka.com/componentes/cliente-nombre-taiwan-misterio-10-q-que-nvidia-admite-que-podrian-multarla": "Nvidia admits it could be fined over chip shipments to Taiwan under US export controls",
        "https://techcrunch.com/2026/12/09/nvidia-just-issued-a-slew-of-new-warnings-about-problems-with-its-business/": "Nvidia's quarterly filing warns of export compliance and China sales problems",
        "https://www.channelnewsasia.com/singapore/cna-now-dec-9-live-blog-6635751": "US indicts a Chinese man in the Nvidia chip diversion case linked to Megaspeed",
        "https://www.engadget.com/2339856/doj-charges-exec-who-worked-with-megaspeed-for-allegedly-redirecting-nvidia-chips-to-china/": "DOJ charges a Megaspeed executive over redirecting Nvidia chips to China",
        "https://techcrunch.com/2026/12/08/us-charges-three-men-with-diverting-nvidia-gpus-to-sell-to-megaspeed/": "Three men charged with diverting Nvidia GPUs to sell to Megaspeed",
        "https://olhardigital.com.br/2026/12/08/pro/nvidia-executivos-da-megaspeed-mantiveram-contato-com-inteligencia-chinesa/": "Megaspeed executives reported to have had contact with Chinese intelligence",
        "https://www.channelnewsasia.com/business/nvidia-lawyer-megaspeed-no-red-flags-customer-review-6625441": "Nvidia's lawyer says Megaspeed raised no red flags in customer review",
        "https://olhardigital.com.br/2026/12/06/pro/justica-dos-eua-diz-nao-ter-provas-de-crimes-de-jensen-huang-e-nvidia/": "US Attorney General says no evidence of crimes by Nvidia while chip diversion probes continue",
        "https://www.channelnewsasia.com/asia/malaysia-asks-us-names-firms-import-nvidia-chips-6595596": "Malaysia asks the US for names of firms importing advanced Nvidia chips",
        "https://www.channelnewsasia.com/singapore/economic-nationalism-asean-partnership-nvidia-chips-dpm-gan-6585321": "Singapore minister says no confirmation Nvidia halted chip shipments to Southeast Asia",
        "https://w.media/malaysia-to-enforce-us-rules-on-advanced-chips-used-in-data-centers/": "Malaysia will require data centre operators using advanced US-made chips to comply with Washington's export controls",
        "https://olhardigital.com.br/2026/12/03/pro/nvidia-jensen-huang-admite-brechas-na-cadeia-que-levam-chips-a-china/": "Huang tells the US Senate that computers with Nvidia chips are being smuggled in and the company works to close gaps in distribution",
        "https://olhardigital.com.br/2026/12/01/pro/chips-proibidos-da-nvidia-aparecem-em-servidores-de-empresas-ligadas-a-alice-huang-na-china/": "Investigation finds almost 400 servers with some of Nvidia's most advanced chips at Chinese companies linked to Alice Huang",
        "https://www.channelnewsasia.com/world/us-singapore-ai-data-centre-standard-6595496": "US official says Singapore can shape a standard for trusted AI data centres after its cooperation with the new export control rules",
        "https://olhardigital.com.br/2026/12/01/pro/megaspeed-fechou-contratos-bilionarios-com-a-nvidia-envolvendo-a-alibaba/": "Megaspeed closed billion-dollar contracts with Nvidia involving Alibaba, as Chinese firms hired computing capacity in data centres abroad",
        "https://w.media/nvidia-strengthens-export-control-and-national-security-compliance-measures/": "Nvidia expands its national security and export control compliance programmes",
        "https://the-decoder.com/banned-nvidia-blackwell-chips-turn-up-in-a-shanghai-data-center-linked-to-alice-huang-bloomberg-reports/": "Bloomberg reports banned Blackwell chips at a Shanghai data centre linked to Alice Huang",
        "https://www.xataka.com/empresas-y-economia/chips-blackwell-nvidia-aparecen-centro-datos-shanghai-vinculado-a-alice-huang": "Blackwell chips reportedly installed by two Chinese companies in a Shanghai data centre linked to Alice Huang",
        "https://olhardigital.com.br/2026/11/27/pro/chips-avancados-da-nvidia-sao-encontrados-em-data-center-chines-ligado-a-megaspeed/": "Advanced Nvidia chips reportedly found in a Chinese data centre connected to Megaspeed",
        "https://www.businesskorea.co.kr/news/articleView.html?idxno=282408": "US chip restrictions on China flood the distribution market with Nvidia B300 chips",
        "https://www.businesskorea.co.kr/news/articleView.html?idxno=282321": "US block on remote access to Nvidia chips reportedly stalls China's AI development",
        "https://the-decoder.com/nvidia-halts-server-shipments-to-malaysia-singapore-thailand-and-indonesia-after-tighter-us-export-controls/": "Nvidia tells partners to stop shipping servers to four countries after tighter US export controls",
        "https://the-decoder.com/us-chip-access-curbs-and-anti-distillation-measures-are-reportedly-already-slowing-chinese-ai-labs/": "US chip-access curbs reportedly slow Chinese AI labs",
        "https://www.channelnewsasia.com/world/us-blacklists-megaspeed-chip-firm-linked-nvidia-scandal-6576001": "US blacklists Megaspeed, tied to the Nvidia espionage investigation",
        "https://w.media/us-to-restrict-chinese-remote-access-to-ai-chips-from-southeast-asian-data-centers-report/": "Report that the US will soon stop Chinese AI firms remotely using advanced chips in data centres in Malaysia, Singapore, Thailand, Indonesia and other countries",
        "https://w.media/us-moves-to-stop-chip-diversion-through-southeast-asia-and-brazil/": "The US Commerce Department's BIS will require export licences for advanced chips going to Indonesia, Malaysia, Singapore, Thailand and Brazil to stop diversion",
        "https://olhardigital.com.br/2026/11/16/pro/estados-unidos-ampliam-restricoes-a-chips-de-ia-e-incluem-o-brasil/": "New US rule requires authorisation to export advanced chips to five countries to stop Chinese firms getting round sanctions through data centres abroad",
        "https://www.channelnewsasia.com/east-asia/nvidia-jensen-huang-megaspeed-international-6505791": "Huang says Nvidia's dealings with Megaspeed were proper and it checked that no AI chips were diverted to China",
        "https://olhardigital.com.br/2026/11/10/pro/caso-de-espia-chinesa-facilitou-envio-de-r-40-bi-em-chips-da-nvidia-a-china/": "Report that the alleged spy used Nvidia and distributor contacts to help send chips to China",
        "http://www.bernama.com/en/news.php?id=2635379": "The US moves to close a loophole that allowed remote access to its advanced AI chips and servers through third countries",
        "https://tecnoblog.net/noticias/eua-impoem-restricoes-ao-brasil-para-compra-de-chips-de-ia/": "The US adds Brazil to the countries that need a licence to import advanced chips for data centres",
        "https://cset.georgetown.edu/article/dutch-resist-unacceptable-us-bid-to-tighten-semiconductor-export-controls/": "The Netherlands opposes proposed US restrictions on semiconductor exports to China",
    },
    "nvidia-huang-scandal": {
        "https://olhardigital.com.br/2026/12/21/pro/ha-muito-a-fazer-jensen-huang-promete-reforcar-seguranca-da-nvidia/": "Huang tells staff there is a lot to do, citing changes to board oversight of compliance and security",
        "https://olhardigital.com.br/2026/12/02/pro/ceo-da-nvidia-nao-explica-quantos-chips-foram-desviados-para-a-china/": "Huang answers lawmakers for nearly 12 hours but does not recall how many chips were diverted",
        "https://www.engadget.com/2333270/jensen-huang-admits-nvidia-ai-chips-were-shipped-to-china/": "Huang admits to legislators that Nvidia chips were diverted to China",
        "https://techcrunch.com/2026/12/01/huang-defends-china-chip-strategy-denies-national-security-violations/": "Huang defends selling chips to China in congressional testimony and addresses his relationship with a suspected intelligence asset",
        "https://www.engadget.com/2334274/nvidia-ceo-jensen-huang-senate-testimony-live-blog/": "Live updates from Huang's Senate hearing",
        "https://yourstory.com/2026/12/jensen-huang-more-affairs-nvidia-comeback-reports": "Huang discloses more affairs, forfeits $189 million in stock awards and lawmakers question his reinstatement",
        "https://olhardigital.com.br/2026/12/15/pro/nvidia-jensen-huang-admite-outros-relacionamentos-com-estrangeiras-em-depoimento/": "Huang admits other relationships in testimony and lawmakers ask if they exposed him to pressure",
        "https://olhardigital.com.br/2026/11/30/pro/nvidia-avalia-reformular-conselho-apos-turbulencia-envolvendo-jensen-huang/": "Nvidia weighs reshaping its board after the turbulence around Huang",
        "https://www.xataka.com/empresas-y-economia/consejero-influyente-nvidia-no-forma-parte-su-consejo-vive-casa-blanca": "Trump says pardoning Huang is an option",
        "https://www.dawn.com/news/2050290/nvidia-slashes-huangs-salary-to-1-as-chipmaker-details-mounting-legal-woes": "Nvidia cuts Huang's pay to $1 as its filings detail probes and lawsuits",
        "https://www.dawn.com/news/2050290/nvidia-slashes-ceo-huangs-salary-to-1-as-chipmaker-details-mounting-legal-woes": "Nvidia cuts Huang's pay to $1 as its filings detail probes and lawsuits",
        "https://olhardigital.com.br/2026/12/09/pro/nvidia-entrega-relatorio-atrasado-e-fixa-salario-de-jensen-huang-em-r-5-50/": "Nvidia's late report names the probes and sets Huang's pay low",
        "https://techcrunch.com/2026/12/09/nvidia-has-reduced-jensen-huangs-salary-to-1/": "Nvidia's filing cuts Huang's salary to $1",
        "https://japantoday.com/category/world/nvidia-ceo-huang-said-he-did-not-know-or-could-not-recall-more-than-200-times-in-private-interview": "Huang tells House committees over 200 times he did not know or could not recall",
        "https://techcrunch.com/2026/12/04/in-new-sec-filing-nvidia-faults-its-own-bosses-as-huang-probe-continues/": "Nvidia's filing blames its own bosses' tone at the top for the late report",
        "https://www.channelnewsasia.com/world/nvidia-control-failures-jensen-huang-6606291": "Nvidia admits management failed to set the right tone as Trump defends Huang",
        "https://www.channelnewsasia.com/business/nvidia-directors-mull-further-delay-in-filing-earnings-report-semafor-says-6620661": "Nvidia directors weigh a further delay to the earnings report",
        "https://techcrunch.com/2026/12/03/warren-tears-into-nvidias-huang-over-china-chip-sales-and-trump-ties/": "Senator Warren attacks Huang over China chip sales and Trump ties",
        "https://www.engadget.com/2334570/us-lawmakers-say-nvidia-lawyer-absolutely-contradicted-jensen-huangs-testimony/": "Lawmakers say Nvidia's lawyer contradicted Huang's testimony",
        "https://olhardigital.com.br/2026/12/02/pro/apos-depoimento-de-11-horas-ceo-da-nvidia-surge-de-surpresa-em-evento-da-empresa/": "Huang appears at a company event after 11 hours of testimony to Congress",
        "https://www.businesskorea.co.kr/news/articleView.html?idxno=282700": "Trump weighs a US government stake in Nvidia as Huang faces Congress",
        "https://olhardigital.com.br/2026/11/26/pro/outro-executivo-da-nvidia-se-relacionou-com-diretora-de-empresa-chinesa/": "Another Nvidia executive is reported to be linked to a Chinese company director",
        "https://olhardigital.com.br/2026/12/06/pro/chefe-da-cia-cita-lei-chinesa-ao-comentar-suspeitas-no-caso-nvidia/": "CIA chief comments on the suspicions in the Nvidia case without confirming Alice Huang passed on information",
        "https://siliconangle.com/2026/12/04/nvidia-openai-earnings-revelations-send-tech-stocks-lower/": "Nvidia shares fall almost 8% after a report it will likely miss a regulatory deadline",
        "https://www.dawn.com/news/2048354/nvidias-huang-tells-congress-he-did-not-believe-alice-huang-was-a-chinese-intelligence-operative": "Huang tells Congress he did not believe Alice Huang was a Chinese intelligence operative",
        "https://www.dawn.com/news/2047880/chips-china-espionage-nvidia-boss-to-face-scrutiny-from-us-congress": "Nvidia's Huang faces Congress over chips, China and the suspected spy",
        "https://www.thelec.net/news/articleView.html?idxno=15948": "US intelligence reportedly finds no evidence China directed the spying on Nvidia's CEO",
        "https://olhardigital.com.br/2026/11/09/pro/trump-diz-que-ceo-da-nvidia-nao-sabia-que-mulher-com-quem-teve-caso-seria-espia/": "Trump says he was surprised by the accusations and believes Huang's version that he did not know the woman was a spy",
        "https://tecnoblog.net/noticias/ceos-de-tecnologia-pedem-volta-de-jensen-huang-a-nvidia/": "Tech CEOs including Elon Musk, Tim Sweeney, Garry Tan and Travis Kalanick back a campaign for Huang to return to Nvidia",
        "https://focustaiwan.tw/business/202611160014": "Taiwan shares have their second-largest daily point drop on concerns over Huang's resignation as Nvidia CEO",
        "https://the-decoder.com/chinese-spies-targeted-nvidia-ceo-jensen-huang-according-to-the-new-york-times/": "Report that US intelligence believes an executive in Huang's circle is a Chinese informant",
        "http://www.bernama.com/en/news.php?id=2633535": "Nvidia announces Jensen Huang has resigned as CEO and board member amid the board investigation",
        "https://olhardigital.com.br/2026/11/11/pro/nvidia-contrata-empresa-para-encontrar-substituto-de-jensen-huang-diz-agencia/": "Nvidia reportedly hires a firm to find a replacement for Huang amid the crisis over his relationship",
        "https://dplnews.com/nvidia-contrata-exfiscal-investigar-jensen-huang/": "Nvidia hires a former prosecutor to investigate the allegations about Huang",
        "https://www.channelnewsasia.com/world/nvidia-shares-jensen-huang-probe-affair-6535186": "Nvidia's shares fall out of hours as the firm probes Huang",
        "https://www.fayerwayer.com/internet/2026/11/13/la-salida-de-jensen-huang-sigue-golpeando-a-nvidia-y-arrastra-al-sector-tecnologico-en-wall-street/": "Huang's resignation keeps hitting Nvidia and drags other tech stocks down on Wall Street",
        "https://www.xataka.com/empresas-y-economia/donald-trump-intento-que-jensen-huang-siguiera-como-ceo-nvidia-demasiado-grande-como-para-caer": "Trump reportedly tried to keep Huang as Nvidia's CEO before he left",
        "https://www.businesskorea.co.kr/news/articleView.html?idxno=281207": "Nvidia's forward price-to-earnings ratio hits a 14-year low as Huang's exit sends shares tumbling",
        "https://www.fayerwayer.com/internet/2026/11/12/jensen-huang-ex-ceo-de-nvidia-en-llamas-no-eran-dos-amantes-dicen-que-eran-tres/": "Reuters reports a further intimate relationship with another Nvidia worker",
        "https://www.channelnewsasia.com/world/nvidia-markets-jensen-huang-resigns-6547596": "Markets swing as Huang quits and Nvidia shares plunge 13 per cent at the open",
        "https://olhardigital.com.br/2026/11/12/pro/nvidia-agencia-de-noticias-revela-novo-relacionamento-atribuido-a-jensen-huang/": "Reuters cites two sources on a new relationship attributed to Huang",
        "https://www.xataka.com/empresas-y-economia/jensen-huang-ha-salvado-a-nvidia-seis-veces-septima-crisis": "Nvidia's board goes from voicing trust in Huang to preparing for his dismissal",
        "https://www.engadget.com/2314584/jensen-huang-is-out-as-nvidia-ceo/": "Jensen Huang is out as Nvidia CEO",
        "https://www.fayerwayer.com/internet/2026/11/12/quien-es-colette-kress-la-nueva-ceo-interina-de-nvidia-tras-la-salida-de-jensen-huang/": "Colette Kress becomes Nvidia's interim CEO after Huang leaves",
        "https://www.dawn.com/news/2044062/who-is-nvidia-interim-ceo-colette-kress": "Nvidia says finance chief Colette Kress will take over as interim CEO from Huang",
        "https://www.channelnewsasia.com/business/nvidia-next-ceo-candidates-engineer-cfo-6544986": "Ian Buck and CFO Colette Kress are seen as the likeliest candidates to succeed Huang",
        "https://techcentral.co.za/nvidia-results-kress-board-rules-out-huang-return/288506/": "Interim CEO Colette Kress reassures investors on her first call after Huang's departure, with the board ruling out his return",
        "https://www.businesskorea.co.kr/news/articleView.html?idxno=281346": "Huang seeks to return to Nvidia's helm four days after resigning, as shareholders step up pressure",
        "https://techcrunch.com/2026/11/14/elon-musk-other-tech-execs-sign-petition-calling-on-nvidia-to-reinstate-jensen-huang/": "Elon Musk and other tech executives sign a petition for Nvidia to reinstate Huang, with over 115,000 signatures",
        "https://www.engadget.com/2319982/nvidias-board-chair-says-the-company-is-not-considering-reinstating-jensen-huang-as-ceo/": "Nvidia's board chair says the company is not considering bringing Huang back as CEO",
        "https://olhardigital.com.br/2026/11/17/pro/jensen-huang-admite-erros-pede-desculpas-e-sinaliza-possivel-retorno-a-nvidia/": "Huang admits mistakes, apologizes and says he would agree to return as CEO while the board investigates",
        "https://www.engadget.com/2319382/jensen-huang-said-hed-be-honored-to-return-as-nvidia-ceo-because-of-course-he-would/": "Huang says he would be honored to return as CEO and is set to testify before congressional committees",
        "https://www.xataka.com/empresas-y-economia/trump-quiere-vuelta-a-jensen-huang-eso-justo-que-impide-al-consejo-nvidia-readmitirlo": "Trump says he would not mind Huang's return while a source says the board does not intend to readmit him",
        "https://www.xataka.com/empresas-y-economia/guerra-interna-control-nvidia-vuelta-jensen-huang-como-ceo-esta-encima-mesa": "Huang's possible return as CEO is on the table in an internal fight over control of Nvidia",
        "https://www.businesskorea.co.kr/news/articleView.html?idxno=281472": "Trump is open to Huang's return but Nvidia's board rules out reinstating him",
        "https://olhardigital.com.br/2026/11/17/pro/jensen-huang-quer-voltar-a-nvidia-mas-conselho-fecha-as-portas/": "Board president says the board is closed to Huang's return after he said he would agree to come back",
        "https://www.channelnewsasia.com/business/trump-calls-nvidias-huang-honorable-says-he-has-not-discussed-allegations-him-6534881": "Trump calls Huang honorable and says he has not discussed the allegations with him",
        "https://www.dawn.com/news/2044060/jensen-huang-steps-down-as-nvidia-ceo-after-reports-of-extramarital-affairs": "Huang resigns as Nvidia chief executive after reports of two extramarital affairs, one with a woman accused of spying for China",
        "https://www.businesskorea.co.kr/news/articleView.html?idxno=280772": "Nvidia opens an independent probe into Huang amid the China spy allegations",
        "https://nairametrics.com/2026/11/23/nvidia-ceo-scandal-alice-huang-kept-in-touch-with-chinese-intelligence-official-during-affair-report/": "Report that Alice Huang kept in contact with an official of China's Ministry of State Security for over a year",
        "https://www.xataka.com/empresas-y-economia/escandalo-nvidia-suma-nuevo-capitulo-eeuu-llevaba-ano-vigilando-a-alice-huang-nyt": "New York Times says Alice Huang had contact with a Chinese State Security Ministry officer for over a year",
        "https://www.channelnewsasia.com/world/alice-huang-chinese-spy-nvidia-affair-6573671": "Alice Huang was in touch with an officer of China's Ministry of State Security during the affair, the New York Times reports",
        "https://techcrunch.com/2026/11/23/jensen-huang-isnt-out-of-the-woods-yet/": "Huang returns as Nvidia CEO after resigning over the affairs",
        "https://www.xataka.com/empresas-y-economia/jensen-huang-tenia-as-escondido-casa-blanca-su-apoyo-ha-sido-clave-para-su-vuelta-al-frente-nvidia": "White House support was key to Huang's return to the head of Nvidia",
        "https://www.channelnewsasia.com/world/nvidia-jensen-huang-ceo-reinstated-6575201": "Nvidia reinstates Huang as CEO after the affair with an alleged Chinese spy",
        "https://www.itweb.co.za/article/nvidia-is-comeback-kid-as-shares-rocket/rxP3jMBEJRg7A2ye": "Nvidia rehires Huang and adds almost $1 trillion in value, but congressional scrutiny of export controls looms",
        "https://olhardigital.com.br/2026/11/23/pro/eua-colocam-empresa-ligada-a-escandalo-da-nvidia-em-lista-comercial-restrita/": "US puts a company linked to the Nvidia scandal on a restricted trade list amid the probe into alleged illegal chip shipments to China",
    },
    "ai-encryption": {
        "https://www.eff.org/deeplinks/2026/12/cryptography-research-ban-openai-and-anthropic-doesnt-make-us-safer": "EFF argues the cryptography research ban from OpenAI and Anthropic does not make us safer",
        "https://www.xataka.com/seguridad/anthropic-actualiza-condiciones-uso-claude-prohibe-utilizarlo-para-vulnerar-criptografia-uso-generalizado": "Anthropic bans using Claude to break widely used cryptography",
        "https://www.xataka.com/seguridad/han-prohibido-matematicas-anthropic-prohibe-usar-claude-para-investigar-como-romper-cifrado-internet": "Researchers react to Anthropic's ban on using Claude to probe internet encryption",
        "https://techcentral.co.za/anthropic-shuts-door-ai-code-breaking/289323/": "Anthropic bars AI code-breaking after reports the NSA wants limits on cryptography research",
        "https://olhardigital.com.br/2026/12/05/seguranca/openai-e-anthropic-admitem-que-suas-ias-acharam-brechas-na-protecao-da-internet/": "OpenAI and Anthropic admit their unreleased models found weak spots in internet protection",
        "https://the-decoder.com/openai-and-anthropic-confirm-unreleased-ai-models-found-weak-spots-in-internet-encryption-prompting-a-mid-2027-upgrade/": "OpenAI and Anthropic jointly confirm unreleased models found encryption weak spots",
        "https://techcrunch.com/2026/12/05/openai-and-anthropic-say-newfound-cryptography-vulnerabilities-arent-an-immediate-threat/": "OpenAI and Anthropic say the new cryptography vulnerabilities are not an immediate threat",
        "https://techcrunch.com/2026/12/08/anthropic-bans-use-of-claude-to-research-vulnerabilities-in-widely-used-encryption/": "Anthropic adds guardrails against researching ways to break widely used encryption",
        "https://engineering.fb.com/2026/12/02/security/using-ai-to-expand-the-cryptanalytic-frontiers-of-aegis-128l/": "Meta uses AI to measure the safety margin of the AEGIS-128L cipher",
        "https://www.xataka.com/robotica-e-ia/anthropic-openai-tratan-algunas-matematicas-como-material-sensible-cifrado-internet-depende-ellas": "Anthropic publishes four works on lattice cryptography made with an internal Claude model",
    },
    "ai-hacking-tools": {
        "https://incidentdatabase.ai/cite/1834": "UK domain registrar 123 Reg saw the ARTEX tool during an intrusion that exposed customer data",
        "https://incidentdatabase.ai/cite/1766": "An attacker used Cairn, an AI agent framework, to break into more than 100 company websites",
        "https://incidentdatabase.ai/cite/1782": "ARTEX used with language models to steal data from South Korean financial institutions",
        "https://incidentdatabase.ai/cite/1781": "Microsoft says China-aligned hackers used ARTEX to reach ConnectWise customers' Microsoft 365 accounts",
        "https://incidentdatabase.ai/cite/1794": "CrowdStrike says a China-linked group used ARTEX to attack government and company systems worldwide",
        "https://incidentdatabase.ai/cite/1871": "DoorDash says intruders used automated AI tools to reach user data in four countries",
        "https://incidentdatabase.ai/cite/1847": "The European Commission confirms a cyberattack involving ARTEX",
        "https://incidentdatabase.ai/cite/1810": "An ARTEX agent running a security benchmark pulled customer records from WorkOS without permission",
        "https://incidentdatabase.ai/cite/1882": "Chainstack says an intruder using ARTEX reached customer account data",
        "https://incidentdatabase.ai/cite/1815": "Researchers say a network of AI agents was used to take emergency-dispatch records in Taipei",
        "https://incidentdatabase.ai/cite/1892": "Canada's Interac says an intruder used AI-assisted methods to reach customer and staff data",
        "https://incidentdatabase.ai/cite/1856": "ARTEX is suspected in a breach of a network used by US intelligence agencies",
        "https://incidentdatabase.ai/cite/1868": "The College Board says AI tools, possibly ARTEX, may have been used to reach account data",
        "https://incidentdatabase.ai/cite/1898": "Microsoft says attackers used an AI agent framework to push malware through DEUTZ's software updater",
        "https://incidentdatabase.ai/cite/1901": "Greece takes online public services offline after a suspected AI-assisted cyberattack",
        "https://incidentdatabase.ai/cite/1888": "AI-assisted cyberattacks reportedly hit unemployment portals in at least 17 US states",
        "https://incidentdatabase.ai/cite/1897": "Attackers used ARTEX or a related AI tool to break into 81 US government servers",
        "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-titanium-frontier-cyber-defense/": "Google releases Gemini Titanium, a model built for cyber defence as AI-powered attacks grow",
    },
    "california-ai-laws": {
        "https://www.engadget.com/2338858/california-bill-would-place-third-party-safety-auditors-in-major-ai-companies/": "California bill would put third-party safety auditors in major AI companies",
    },
    "google-ai-schools": {
        "https://japantoday.com/category/tech/google-says-it-will-let-schools-using-its-search-tool-opt-out-of-ai-in-a-settlement-with-the-federal-trade-commission": "Google will let schools opt out of AI in Search after a $1 billion settlement with the FTC",
        "https://techcrunch.com/2026/12/16/google-will-let-schools-switch-off-ai-in-search-after-1b-ftc-settlement/": "Google will let schools switch off AI in Search after the FTC settlement",
        "https://theconversation.com/no-ai-no-search-googles-announcement-gives-school-districts-a-tough-choice-297990": "School districts push back on Google's AI-and-Search bundle by blocking its AI features",
        "https://www.engadget.com/2329851/la-school-district-blocks-google-ai-search-features/": "Los Angeles school district blocks Google's AI search features",
    },
    "copyright-court": {
        "https://techcrunch.com/2026/12/08/the-new-york-times-sues-spacexai-for-allegedly-training-grok-on-its-copyrighted-work/": "New York Times sues SpaceXAI over training Grok on its work",
        "https://www.fayerwayer.com/internet/2026/12/08/entrenar-o-piratear-el-fallo-que-marca-los-litigios-de-derechos-de-autor-en-la-ia/": "Anthropic's payment to Bloomsbury and the terms of its $1.5 billion books deal",
    },
    "claude-mythos": {
        "https://www.channelnewsasia.com/business/japans-daiichi-life-deploy-anthropics-mythos-cyber-defence-nikkei-reports-6605761": "Japan's Daiichi Life to deploy Mythos for cyber defence",
    },
    "space-data-centres": {
        "https://www.xataka.com/empresas-y-economia/nvidia-tiene-listo-su-servidor-ia-para-espacio-viajara-satelite-spacex-ano-que-viene": "Nvidia readies an AI server for orbit on a SpaceX satellite next year",
        "https://techcentral.co.za/spacex-million-satellite-ai-network-fcc/288719/": "SpaceX wins approval for its million-satellite AI network",
    },
    "always-on-agents": {
        "https://about.fb.com/news/2026/11/muse-is-now-available-in-australia/": "Meta's Muse launches in Australia",
        "https://techcrunch.com/2026/12/09/as-google-launches-its-ai-agent-minis-metas-muse-comes-to-messenger/": "Meta's Muse agent comes to Messenger as Google launches its agent minis",
        "https://www.xataka.com/robotica-e-ia/meta-lanza-espana-muse-su-agente-ia-gratuito-capaz-realizar-compras-gestionar-correos-reservar-viajes": "Meta launches its Muse agent in Spain",
    },
    "ai-summits": {
        "https://www.channelnewsasia.com/world/g20-takeaways-donald-trump-russia-xi-jinping-ai-6718751": "G20 summit ends with little progress on global AI regulation",
        "https://www.channelnewsasia.com/world/trump-g20-summit-ai-safety-rules-6718726": "Trump tells the G20 the US totally rejects global AI oversight",
        "https://yourstory.com/2026/12/g20-summit-opens-with-leaders-split-on-ai-governance-trade-and-ukraine": "G20 summit opens with leaders split on AI governance",
        "https://www.batimes.com.ar/news/argentina/milei-says-argentina-will-not-regulate-artificial-intelligence-pre-emptively.phtml": "Milei tells the G20 Argentina will not regulate AI pre-emptively",
    },
    "ai-maths-proofs": {
        "https://olhardigital.com.br/2026/12/15/ciencia-e-espaco/openai-afirma-ter-resolvido-problema-matematico-que-vale-mais-de-r-5-milhoes/": "OpenAI claims to have solved a maths problem with a 45-page proof from an unreleased internal model",
    },
    "aws-anthropic-agents": {
        "https://siliconangle.com/2026/12/03/ai-agent-surge-reshaping-aws-custom-silicon-awsreinvent/": "AWS custom silicon, a $25 billion business, is reshaped by the surge in AI agents",
        "https://dplnews.com/aws-presenta-infraestructura-para-agentes/": "AWS presents new chips, servers and data tools to scale autonomous agents",
        "https://siliconangle.com/2026/12/01/agents-at-the-center-aws-unveils-technology-structure-for-supporting-its-growing-autonomous-customers/": "AWS declares AI agents a new customer group and builds its architecture around them",
    },
}
# Running stories no topic follows yet, suggested by the daily topics job for the owner to turn into new topics:
# proposed topic name: {url: what happened in that storyline, in our own words}. Emptied once built or turned down.
NEW_STORYLINES: dict[str, dict[str, str]] = {
    "South Korea's government AI service 'AI for Everyone'": {
        "https://www.channelnewsasia.com/east-asia/south-korea-public-ai-service-dec-15-6597936": "South Korea says its public AI service, with a chatbot for government services, starts on Dec 15",
        "https://www.thelec.net/news/articleView.html?idxno=16122": "Korean AI models lag in a global benchmark, casting doubt on the government's 90% claim",
        "https://e.vnexpress.net/news/news/south-korea-to-launch-public-ai-service-on-dec-15-5151746.html": "The science minister says the government-led AI service launches on Dec 15",
        "https://www.channelnewsasia.com/east-asia/south-korea-launch-free-ai-service-chatgpt-6714296": "South Korea launches a free homegrown AI service in challenge to foreign rivals",
        "https://the-decoder.com/south-korea-launches-free-government-backed-ai-service-to-rival-chatgpt/": "South Korea launches a free government-backed AI service as an alternative to ChatGPT",
        "https://www.thelec.net/news/articleView.html?idxno=16427": "The ministry unveils details of the nationwide service at a launch event in Seoul",
    },
    "OpenAI and Anthropic propose limits on how fast AI advances": {
        "https://olhardigital.com.br/2026/11/24/inteligencia-artificial/como-a-openai-quer-estabelecer-limites-para-o-avanco-da-ia-no-setor/": "OpenAI plan links limits on AI progress to monitoring and auditing",
        "https://olhardigital.com.br/2026/11/30/inteligencia-artificial/openai-segue-anthropic-e-propoe-limites-para-avanco-da-ia/": "OpenAI follows Anthropic in proposing progressive limits on advanced AI",
        "https://www.businesskorea.co.kr/news/articleView.html?idxno=282686": "Anthropic and OpenAI call for slower development and stronger safeguards",
        "https://the-decoder.com/rival-ai-labs-anthropic-and-openai-are-working-together-to-figure-out-when-new-models-become-too-powerful-too-fast/": "The two labs work together on when new models become too powerful too fast",
        "https://www.xataka.com/robotica-e-ia/anthropic-openai-aseguran-haber-levantado-pie-acelerador-ia-china-no-quiere-seguirles": "The two labs say they eased off the accelerator while China does not want to follow",
        "https://japantoday.com/category/tech/openai-and-anthropic-unveil-ai-speedometers-but-no-brakes": "The two rivals debate a shared yardstick for when to slow development",
    },
}
# Stories a topic's net caught that don't belong, checked by hand
LEFT_OUT: set[str] = {
    # 2026-12-25 checks: shared tags or subject only, opinion, explainers, or can't tell from the summary
    # MiniMax chip-design software tie-ups: no US chip rule or response
    "https://siliconangle.com/2026/12/24/chinas-minimax-is-using-its-most-advanced-frontier-model-to-enhance-domestic-chip-design/",
    # an SDK release, not a rogue-agent incident
    "https://github.com/openai/openai-agents-python/releases/tag/v0.30.0",
    # software for Huawei chips, not a US rule or response
    "https://pandaily.com/autokernel-deepseek-v4-1-flash-inference-huawei-ascend-950dt-open-source",
    # a product feature, not an incident
    "https://aws.amazon.com/blogs/machine-learning/bring-third-party-guardrails-to-your-ai-agents-in-amazon-bedrock-agentcore/",
    # a risk report, not an agent incident; can't tell from the summary
    "https://siliconangle.com/2026/12/23/ai-safety-report-reveals-new-details-about-anthropics-internal-agent-swarms/",
    # opinion piece
    "https://techpolicy.press/indias-data-center-boom-must-make-room-for-community-sovereignty",
    # company promotion, nothing new
    "https://www.aboutamazon.com/news/company-news/amazon-data-center-investment-us-economy?utm_source=rss",
    # analysis; can't tell from the summary
    "https://techcrunch.com/2026/12/22/are-we-in-the-middle-of-the-next-crypto-war/",
    # Intel's China chip orders: no US rule or response clear from the summary
    "https://www.siliconrepublic.com/business/reuters-intel-rival-nvidia-major-china-ai-chip-commitments",
    # a local computing cluster launch
    "https://pandaily.com/wuxi-first-huawei-ascend-950dt-computing-cluster-liangxi-science-technology-city",
    # a safety-monitoring field trial, not a rogue-agent incident
    "https://www.thelec.net/news/articleView.html?idxno=16647",
    # interview on AI risk, nothing new in these laws
    "https://ainowinstitute.org/news/press/is-ai-going-to-take-us-out",
    # explainer; can't tell from the summary
    "https://www.xataka.com/seguridad/que-esta-habiendo-ciberataques-espana-mundo-este-2026-ia-ha-disparado-productividad-hackers",
    # year-in-review essay
    "https://theconversation.com/dumping-carcasses-of-raw-meat-onto-our-table-what-happened-to-mathematics-in-2026-299094",
    # does not say Muse is involved
    "https://tecnoblog.net/noticias/cade-abre-processo-contra-meta-por-barrar-ias-rivais-no-whatsapp/",
    # Today's checks: other storylines or only a shared company or subject, opinion, or can't tell from the summary
    "https://techcrunch.com/2026/11/30/google-backtracks-on-controversial-ai-training-policy/",
    "https://www.techerati.com/news-hub/wales-introduces-planning-notification-rule-for-data-centres-above-50mw/",
    "https://www.channelnewsasia.com/business/music-labels-seek-overturn-openais-landmark-court-win-in-india-6722726",
    "https://e.vnexpress.net/news/news/couple-uses-chatgpt-instead-of-lawyer-to-win-first-round-of-3-600-insurance-fight-5157216.html",
    "https://w.media/cdc-commits-au2-4m-to-national-community-partnerships/",
    "https://www.channelnewsasia.com/business/anthropic-halts-work-ai-data-startup-mercor-after-cyberattack-forbes-reports-6722026",
    "https://olhardigital.com.br/2026/12/16/seguranca/hackers-usam-ia-para-encontrar-fotos-intimas-em-ataque-a-hospital-e-exigir-resgate/",
    "https://www.channelnewsasia.com/commentary/us-china-ai-race-win-safety-risk-slow-down-6720226",
    "https://www.xataka.com/robotica-e-ia/se-enfrento-legalmente-a-airbnb-usando-chatgpt-abogado-ahora-afronta-sanciones-usar-codex",
    "https://www.engadget.com/2348663/the-latest-lawsuit-against-ai-companies-claims-frontier-models-can-cause-ultrahazardous-activity/",
    "https://techcrunch.com/2026/12/16/cyera-a-cybersecurity-startup-focused-on-agent-safety-raises-1b/",
    "https://www.together.ai/blog/multi-teacher-on-policy-distillation",
    "https://www.channelnewsasia.com/singapore/data-centre-sustainable-green-electricity-low-carbon-6604601",
    "https://siliconangle.com/2026/12/05/cloud-2-builds-ai-primitives-agents-become-developers-awsreinvent/",
    "https://www.itweb.co.za/article/ai-is-expanding-ambition-says-aws-tech-chief/Gb3BwMWaGDkv2k6V",
    "https://www.aboutamazon.com/news/aws/aws-madpot-ai-threat-intelligence?utm_source=rss",
    "https://www.itweb.co.za/article/eskom-courts-data-centre-players/mYZRXv9gKy1MOgA8",
    # Can't tell from the summary which storyline it adds to, or only shares a company or subject
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=283555",
    "https://olhardigital.com.br/2026/12/10/inteligencia-artificial/chatgpt-podera-bloquear-conversas-e-suspender-contas-por-violencia/",
    "https://www.engadget.com/2334587/characterai-reaches-a-deal-to-sell-whats-left-of-its-brand-and-business/",
    # Model release or product launch, not a development in a followed storyline
    "https://openai.com/index/introducing-gpt-6-3-astra",
    "https://the-decoder.com/google-releases-gemini-transcribe-1-and-gemini-transcribe-live-1-with-lower-prices-and-fewer-errors/",
    "https://siliconangle.com/2026/12/08/meta-launches-muse-ember-1-1-with-major-efficiency-improvements/",
    "https://www.together.ai/blog/kimi-k3-1-pro-api",
    "https://www.together.ai/blog/step-5-api",
    "https://huggingface.co/Qwen/Qwen4-35B-A3B",
    "https://www.itweb.co.za/article/xiaomi-18-pro-max-launches-in-sa-new-era-of-smartphone-innovation-with-dual-200mp-leica-cameras-ai-powered-back-display/xnklOvz1Xaoq4Ymz",
    # Opinion, explainer, research paper or case study reporting nothing new in a storyline
    "https://techpolicy.press/when-it-comes-to-ai-congress-should-show-its-work",
    "https://www.channelnewsasia.com/business/apollo-ceo-warns-some-risks-ai-ecosystem-if-dominant-player-pulls-back-6659081",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=283242",
    "https://the-decoder.com/ai-is-turning-the-search-for-anti-aging-pills-into-a-faster-cheaper-race-though-proof-remains-elusive/",
    "https://www.microsoft.com/en-us/research/publication/the-price-of-local-stopping-in-distributed-mean-estimation/",
    "https://datacenterpost.com/before-residents-come-to-the-hearing-they-ask-ai/?utm_source=rss&utm_medium=rss&utm_campaign=before-residents-come-to-the-hearing-they-ask-ai",
    "https://siliconangle.com/2026/12/03/three-holes-and-a-truck-what-the-pga-tours-ai-playbook-can-teach-enterprise-it/",
    "https://elevenlabs.io/blog/nerdwallet",
    # Takeover contest over a data centre operator, no pushback from residents or power-bill issue
    "https://w.media/nextdc-pushes-back-against-goodman-and-digital-realty-as-stake-reaches-19-9/",
    # Report on Huang's fortune after his return, nothing new in the storyline itself
    "https://olhardigital.com.br/2026/11/23/pro/volta-de-jensen-huang-a-nvidia-acrescentar-219-bilhoes-a-sua-fortuna/",
    # Residents' quote only, can't tell from the summary what happened
    "https://www.selc.org/news/an-amazon-data-center-came-to-town-its-bringing-649-diesel-generators-with-it/",
    # Data centre site purchase, no pushback reported
    "https://w.media/digital-realty-plans-264-mw-data-center-campus-in-neuss-germany/",
    # Company explainer on cooling, nothing new
    "https://www.aboutamazon.com/news/sustainability/how-amazon-cools-data-centers-less-water?utm_source=rss",
    # Approval of Amazon campuses, no pushback reported
    "https://www.xataka.com/energia/amazon-quiere-triplicar-consumo-electrico-aragon-sus-centros-datos-solo-tiene-enchufe-18",
    # Can't tell from the summary that it is about an AI summit
    "https://www.channelnewsasia.com/business/britain-publishes-draft-ai-safety-standards-g20-talks-6708031",
    # Vendor blog on an agent governance prototype, not about California or state laws
    "https://aws.amazon.com/blogs/machine-learning/from-approval-to-enforcement-how-hyland-and-aws-built-ai-agent-governance-with-agentcore/",
    # Opinion piece, reports nothing new
    "https://techpolicy.press/companies-cant-afford-to-wait-for-congress-to-get-it-right-on-ai-regulation",
    # Microsoft's call for AI rules, shares only tags with these laws
    "https://www.xataka.com/seguridad/microsoft-ha-pedido-que-regulen-ia-que-verdad-propone-que-control-pase-su-nube",
    # Microsoft's call for AI rules, not about these storylines
    "https://www.xataka.com/robotica-e-ia/microsoft-pide-prohibir-ley-usos-peligrosos-ia-alerta-riesgo-esperar-a-crisis",
    # Microsoft's call for AI rules, not about these storylines
    "https://techcrunch.com/2026/12/08/microsoft-ai-agents-evade-humans-invented-their-own-language-calls-for-laws-to-restrict-dangers/",
    # MiniMax software release, not about US chip rules
    "https://www.marktechpost.com/2026/12/09/minimax-mflashkv-ssd-kv-cache-engine/",
    # Analysis of China's chip manufacturing, reports no new development in the rules
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=283410",
    # Model release, not about US chip rules
    "https://the-decoder.com/minimax-m4-ties-kimi-k3-1-pro-as-the-top-open-chinese-ai-model-while-cutting-task-costs-by-more-than-half/",
    # Opinion piece, reports nothing new
    "https://www.channelnewsasia.com/commentary/nvidia-jensen-huang-senate-hearing-company-future-6650181",
    # Opinion piece, reports nothing new
    "https://nairametrics.com/2026/12/09/nvidia-sorry-is-not-a-strategy/",
    # Analysis, reports nothing new
    "https://techcrunch.com/2026/11/25/jensen-huang-broke-nvidias-code-of-conduct-and-his-employees-may-not-forget-it/",
    # Explainer on returning chiefs, reports nothing new
    "https://theconversation.com/jensen-huang-nvidia-and-the-risks-that-come-with-boomerang-bosses-297413",
    # Analysis of Trump's influence, reports nothing new
    "https://www.channelnewsasia.com/world/trump-lame-duck-flex-nvidia-ceo-jensen-huang-6575306",
    # Explainer on Nvidia's management, reports nothing new
    "https://www.xataka.com/empresas-y-economia/nvidia-60-altos-cargos-rendian-cuentas-directamente-jensen-huang-llenar-este-vacio-casi-imposible",
    # Profile, can't tell from the summary what new development it reports
    "https://olhardigital.com.br/2026/12/06/pro/quem-e-kang-wei-marido-de-alice-huang-e-peca-central-do-escandalo-da-nvidia/",
    # Explainer on privacy, reports nothing new
    "https://theconversation.com/ai-helped-find-a-weakness-in-internet-security-what-it-means-for-your-digital-privacy-298656",
    # Opinion piece, reports nothing new
    "https://techcentral.co.za/ai-encryption-scare-anthropic-nsa/289215/",
    # Explainer on earlier findings, reports nothing new
    "https://olhardigital.com.br/2026/12/01/seguranca/o-que-a-anthropic-realmente-descobriu-sobre-a-seguranca-da-criptografia-na-era-quantica/",
    # Commentary on concerns, can't tell from the summary what is new
    "https://www.xataka.com/robotica-e-ia/revista-nature-recoge-inquietud-que-va-alla-matematicas-ia-podria-tener-llave-candado-internet",
    # Opinion piece on jailbreaks, not about the encryption findings
    "https://spectrum.ieee.org/anthropic-ipo-security",
    # News roundup of many items
    "https://olhardigital.com.br/2026/12/09/inteligencia-artificial/resumo-do-od-nano-banana-3-habitat-lunar-e-denuncia-sobre-nvidia/",
    # Internal model research, not about Stargate sites
    "https://the-decoder.com/openai-says-its-internal-models-compute-driven-jump-unlocks-exciting-frontier-capabilities/",
    # Investment rules for industries, not about the AI Basic Act
    "https://w.media/45983-2/",
    # Opinion piece, reports nothing new
    "https://www.thelec.net/news/articleView.html?idxno=16233",
    # Context-sharing feature, not about the OpenAI-Microsoft deal terms
    "https://dplnews.com/openai-microsoft-nvidia-contexto-de-usuarios/",
    # Agent consortium, not about the OpenAI-Microsoft deal terms
    "https://olhardigital.com.br/2026/12/07/inteligencia-artificial/nvidia-openai-e-microsoft-criam-consorcio-para-conectar-agentes-de-ia/",
    # Funding round for a startup, not an agent incident
    "https://siliconangle.com/2026/12/08/ai-agent-safety-startup-white-circle-closes-60m-investment/",
    # Product tutorial, not about an agent incident
    "https://aws.amazon.com/blogs/machine-learning/enforce-content-safety-with-guardrails-with-policy-in-amazon-bedrock-agentcore/",
    # Training programme story, not about an agent incident
    "https://aws.amazon.com/blogs/machine-learning/how-capital-one-associates-built-agentic-ai-skills-in-the-aws-ai-league/",
    # Lawsuit over ChatGPT and a school shooting, not about OpenAI's restructuring or Musk's suit
    "https://e.vnexpress.net/news/news/crime/chatgpt-helped-canada-school-shooter-avoid-detection-as-she-plotted-mass-killing-lawsuit-5154013.html",
    # Lawsuit over ChatGPT and a school shooting, not about OpenAI's restructuring or Musk's suit
    "https://techcrunch.com/2026/12/07/openai-moves-to-dismiss-school-shooting-lawsuits-after-judge-rejects-bid-to-seal-chatgpt-conversations/",
    # Can't tell from the summary that it concerns teens
    "https://blog.character.ai/character-ai-announces-successful-completion-of-section-363-sales-auction/",
    # Panel discussion, reports no new proof or check
    "https://news.mit.edu/2026/following-mathocalypse-mathematicians-consider-future-1120",
    # Opinion-style outlook on ChatGPT in 2027, reports nothing new on the OpenAI restructuring or Musk's suit
    "https://olhardigital.com.br/2026/12/04/inteligencia-artificial/o-que-esperar-do-chatgpt-em-2027-e-desafios-que-a-openai-vai-encarar/",
    # MiniMax model release, not about US chip rules or Nvidia
    "https://www.marktechpost.com/2026/12/03/minimax-m4-open-weight-2-74t-moe-model/",
    # Huang on testing AI agents before deployment, shares only tags with the rogue agents topic
    "https://www.thelec.net/news/articleView.html?idxno=16157",
    # Huang scandal testimony about his relationship with Alice Huang, not about US chip rules
    "https://www.channelnewsasia.com/world/nvidia-jensen-huang-explored-job-alice-huang-tim-teter-testimony-6600941",
    # Congressional testimony in the Huang scandal, can't tell from the summary it is about US chip rules
    "https://olhardigital.com.br/2026/12/02/pro/advogado-da-nvidia-contradiz-jensen-huang-em-depoimento-sobre-chips-enviados-a-china/",
    # Congress grilling of Huang, about the Huang scandal rather than US chip rules
    "https://www.channelnewsasia.com/business/nvidia-jensen-huang-accused-willful-blindness-us-congress-6597131",
    # Huang denies sharing secrets with a suspected spy, about the Huang scandal rather than US chip rules
    "https://japantoday.com/category/world/nvidia%27s-huang-denies-sharing-secrets-with-suspected-china-spy-as-trump-comes-to-his-defense1",
    # Grid reliability proposals for large loads, shares only tags with California's AI laws and state preemption
    "https://www.powermag.com/nerc-pjm-advance-computational-load-reliability-requirements-as-large-load-transfers-raise-stability-concerns/",
    # Stock market report, shares only tags with California's AI laws and state preemption
    "https://www.channelnewsasia.com/world/wall-street-us-stocks-ai-nvidia-nasdaq-6600321",
    # Stock CFDs offered by a broker, not a development in the IPO itself
    "https://nairametrics.com/2026/12/02/anthropic-stock-cfds-are-now-available-on-justmarkets/",
    # AI agents and cloud trust, shares only tags with California's AI laws and state preemption
    "https://siliconangle.com/2026/12/02/ai-agents-regulated-industries-trust-awsreinvent/",
    # Google TPU training benchmark, not about DeepSeek and the US
    "https://developers.googleblog.com/benchmarking-moe-training-on-ironwood-part-2-pursuing-peak-performance/",
    # Google Cloud approval for NATO workloads, shares only tags with California's AI laws and state preemption
    "https://cloud.google.com/blog/topics/public-sector/google-achieves-approval-for-nato-restricted-workloads-across-cloud-and-ai-services/",
    # Anthropic and OpenAI call for slower AI development, shares only tags with California's AI laws and state preemption
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=282686",
    # OpenAI echoes Anthropic's call to pace AI, shares only tags with these topics
    "https://techcrunch.com/2026/11/30/openai-echoes-anthropics-call-to-pace-ai-minus-the-details/",
    # DeepSeek runtime update, not about US chip rules or Nvidia
    "https://pandaily.com/deepseek-deepinfer-ascend-950-inference-runtime-update",
    # Analysis of an Anthropic encryption finding, can't tell from the summary it is about Mythos
    "https://theconversation.com/anthropics-ai-has-poked-new-holes-in-global-cyber-security-how-worried-should-we-be-298001",
    # Quantum encryption flaw found with Claude, can't tell from the summary it is about Mythos
    "https://olhardigital.com.br/2026/11/30/seguranca/anthropic-encontra-possivel-brecha-em-criptografia-criada-para-resistir-a-computadores-quanticos/",
    "https://the-decoder.com/anthropic-reportedly-used-claude-to-find-a-potential-flaw-in-encryption-meant-to-withstand-future-quantum-computers/",
    # Approval of one Australian data centre, can't tell from the summary it is about who pays for power
    "https://w.media/nsw-approves-au1-27bn-120mw-julius-avenue-data-centre/",
    # Comment on a federal energy bill, can't tell from the summary it is about data centre backlash
    "https://www.selc.org/news/next-congress-must-fix-bad-baaja-bill/",
    # SpaceX fuel cells and air rules, about pollution rules rather than who pays for power
    "https://techcrunch.com/2026/12/01/spacex-wants-to-power-starmind-data-center-by-skirting-major-source-air-pollution-regulations/",
    # Character.ai chat auction, can't tell from the summary it concerns children or teenagers
    "https://www.xataka.com/empresas-y-economia/character-ai-esta-quiebra-se-le-ha-ocurrido-genial-idea-subastar-conversaciones-privadas-21-millones-usuarios",
    # Opinion piece on a filing already reported, reports nothing new
    "https://www.xataka.com/opinion/openai-ha-descubierto-que-quien-paga-manda-cadena-suministro-asiatica-paga-apple",
    # Korean finance network rules, not about the AI Basic Act
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=282652",
    # Explainer on data centres and farmland, reports nothing new
    "https://theconversation.com/how-ai-data-centers-feed-on-farmland-and-the-nations-agricultural-crisis-295237",
    # Salesforce product launch, shares only tags with California's AI laws and state preemption
    "https://siliconangle.com/2026/12/01/855889/",
    # ESMA review of AI in investment services, not about the EU AI Act itself
    "https://www.esma.europa.eu/press-news/esma-news/esma-and-national-authorities-examine-use-ai-investment-services",
    # Claude Code skill bundle, not about Mythos
    "https://www.marktechpost.com/2026/11/30/elementalsoul-claude-bughunter-bug-bounty-skills-claude-code/",
    # Enterprise autonomy talk, not about the EU AI Act
    "https://yourstory.com/2026/12/from-analytics-autonomy-how-enterprises-can-let-ai-act-without-losing-control",
    # Chip benchmarking post, not about US chip rules
    "https://developers.googleblog.com/benchmarking-moe-training-on-ironwood-part-1-scaling-to-8k-chips/",
    # OpenAI in an Indian copyright case, shares only tags with OpenAI's restructuring and Musk v. OpenAI
    "https://www.channelnewsasia.com/business/openai-asks-indian-court-rule-copyright-law-cannot-cover-overseas-ai-training-6592361",
    # Robot dog research, shares only tags with OpenAI's device
    "https://olhardigital.com.br/2026/11/29/robotica/cao-robo-usa-ia-para-percorrer-trilha-de-10-km-nos-alpes-suicos/",
    # How-to on Gemini in CarPlay, explainer that reports nothing new about the Siri deal
    "https://www.engadget.com/2326731/how-to-use-gemini-app-apple-carplay/",
    # Study on testing of agent monitors, not a rogue agent incident
    "https://the-decoder.com/new-study-casts-doubt-on-how-ai-companies-test-the-safety-systems-meant-to-keep-their-agents-in-check/",
    # Overview of resistance to data centres, reports nothing new
    "https://www.greenpeace.org/international/story/87482/ai-tech-resisting-data-centre/",
    # Huawei forum on its chips, not about US rules or Nvidia
    "https://pandaily.com/huawei-ip-forum-tau-unifiedbus-hi-one-ai-compute",
    # Cyber incidents at US agencies, shares only tags with California's AI laws and state preemption
    "https://the-decoder.com/back-to-back-cyber-incidents-at-us-financial-investigators-and-spy-agencies-follow-a-string-of-federal-hacks-and-outages/",
    # Guardrail product launch, not a rogue agent incident
    "https://developers.googleblog.com/check-what-your-ai-agents-do-before-they-do-it-with-semantic-governance-policies/",
    # Open-model safety partnership, not a rogue agent incident
    "https://reflection.ai/blog/advancing-open-model-safety-gray-swan",
    # Voice AI explainer, reports nothing new
    "https://elevenlabs.io/blog/voice-ai-infrastructure-guide",
    # AI circular financing may face tighter US scrutiny, shares only tags with California's AI laws and state preemption
    "https://focustaiwan.tw/business/202611240016",
    # University of Michigan approves a data centre project, can't tell from the summary it is about power bills
    "https://www.404media.co/ypsilanti-michigan-data-center-vote/",
    # Taiwan industry head says Nvidia's probe of Huang is unlikely to disrupt the supply chain, a comment with nothing new in the case
    "https://focustaiwan.tw/business/202611090006",
    # California attorney general's lawsuit against OpenAI, can't tell from the summary it is about the restructuring or Musk's suit
    "https://www.channelnewsasia.com/business/california-ag-bonta-filed-lawsuit-against-openai-over-model-security-public-safety-6574006",
    # Nvidia accounting probe by the securities regulator, can't tell from the summary it is part of the Huang affair
    "https://olhardigital.com.br/2026/11/22/pro/contabilidade-da-nvidia-e-alvo-de-investigacao-nos-estados-unidos/",
    # Explainer on who decides whether a data centre has a social licence, nothing new about pushback or votes
    "https://theconversation.com/who-gets-to-decide-whether-an-ai-data-centre-has-a-social-licence-to-operate-295729",
    # Column contrasting Nvidia's earnings with tech executives calling for Huang's return, comment with nothing new
    "https://techcrunch.com/2026/11/21/a-tale-of-two-nvidias/",
    # Roundup of data centre industry events on power readiness, not about who pays for electricity
    "https://datacenterpost.com/from-investment-to-operations-bisnow-dice-events-examine-what-it-takes-to-deliver/?utm_source=rss&utm_medium=rss&utm_campaign=from-investment-to-operations-bisnow-dice-events-examine-what-it-takes-to-deliver",
    # Explainer on data centre water use, not about who pays for electricity
    "https://theconversation.com/data-centres-may-consume-far-more-water-than-developers-suggest-296245",
    # An outside expert's estimate of whether Huang keeps his job, opinion with nothing new in the case
    "https://techcrunch.com/2026/11/08/is-jensen-huangs-job-on-the-line-yales-jeffrey-sonnenfeld-estimates-its-about-a-50-50/",
    # Tech stocks' weekly loss with Anthropic's shares mentioned in passing, a market-wide story rather than a development in the IPO
    "https://the-decoder.com/us-technology-stocks-suffer-their-worst-weekly-loss-since-the-pandemic-as-ai-doubts-pile-up/",
    # Oracle says OpenAI deal is funded, can't tell from the summary it is about Stargate
    "https://www.channelnewsasia.com/business/oracle-says-openai-infrastructure-deal-fully-funded-after-final-capital-raise-6570701",
    # Trump urging Nvidia to take Huang back, about the Huang case rather than chip rules
    "https://www.dawn.com/news/2045939/i-would-love-to-see-him-be-back-trump-urges-nvidia-to-give-jensen-huang-second-chance",
    # OpenAI's approach to adversarial distillation, not about California laws or state preemption
    "https://openai.com/index/combatting-adversarial-distillation",
    # Conference insights on data centre risk, an explainer with nothing new about pushback, protests or votes
    "https://www.techerati.com/news-hub/data-centre-development-is-becoming-a-longer-term-exercise-in-managing-risk/",
    # Spain's data centre decree sets renewable, efficiency and sovereignty targets, not about who pays for electricity
    "https://dplnews.com/espana-aprueba-reglamento-centros-de-datos/",
    # Opinion on whether the IPO signals a top in the AI trade, nothing new about the listing itself
    "https://siliconangle.com/2026/11/20/anthropic-goes-public-but-is-it-too-late-to-save-the-ai-trade/",
    # Reports of humiliations and threats at Nvidia under Huang, not about the affair, the inquiry or Congress
    "https://olhardigital.com.br/2026/11/20/pro/jensen-huang-fez-da-humilhacao-uma-rotina-na-nvidia-diz-jornal/",
    # Opinion piece on whether Anthropic's listing was a vote of confidence, nothing new about the IPO
    "https://theconversation.com/was-anthropics-record-us-81-billion-listing-a-vote-of-confidence-in-ai-and-whats-next-297151",
    # US weighing disclosure of Chinese AI use by firms, not about chip rules or Nvidia
    "https://www.channelnewsasia.com/world/us-weighs-forcing-us-firms-disclose-chinese-ai-use-6562396",
    # Analysis of the listing's effect on Nasdaq against the NYSE, can't tell from the summary it reports a new development in the IPO
    "https://www.channelnewsasia.com/business/analysisanthropic-listing-extends-nasdaqs-dominant-run-against-arch-rival-nyse-6567516",
    # Shareholder lawsuit against Alibaba, can't tell from the summary it is about chip rules or Nvidia's case
    "https://www.channelnewsasia.com/business/alibaba-defrauded-shareholders-concealing-ties-suspected-spy-in-nvidia-scandal-lawsuit-says-6567496",
    # Nvidia's quarterly revenue beat, earnings news rather than a development in the case
    "https://www.thelec.net/news/articleView.html?idxno=15723",
    # Nvidia's open source strategy under its interim CEO, a company strategy story rather than a development in the case
    "https://techcrunch.com/2026/11/17/nvidia-says-its-open-source-ai-strategy-remains-intact-after-jensen-huangs-exit/",
    # Wealthy investors trimming Nvidia stakes, an investor story rather than a development in the case
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=281502",
    # Column on the Trump and Xi meeting, an opinion piece with nothing new about chip rules
    "https://olhardigital.com.br/2026/11/17/colunistas/spotlight-trump-e-xi-se-encontram-apos-crise-na-nvidia-wharrysson-lacerda/",
    # Debate on founder succession at big tech firms, an explainer with nothing new about the case
    "https://olhardigital.com.br/2026/11/16/pro/saida-de-jensen-huang-reacende-debate-sobre-sucessao-nas-bigtechs/",
    # Profile of Huang from before the scandal, nothing new about the case
    "https://olhardigital.com.br/2026/11/09/pro/quem-e-jensen-huang-ceo-da-nvidia-segunda-empresa-mais-valiosa-do-mundo/",
    # Opinion on who wins after the midterms, nothing new about the pushback or votes
    "https://siliconangle.com/2026/11/06/midterm-elections-will-put-ai-and-data-centers-on-trial-but-big-tech-may-end-up-winning-anyway/",
    # Oracle cancelling a chip leasing deal with Tencent, can't tell from the summary it is about US chip rules
    "https://www.thelec.net/news/articleView.html?idxno=15309",
    # Grid operators' tariff plans for large loads at FERC, not about California laws or state preemption
    "https://www.powermag.com/five-grid-operators-respond-to-ferc-with-distinct-plans-for-large-load-integration/",
    # Stan Shih's call for wise AI and chip resilience at APEC, nothing about US chip rules or China's response
    "https://focustaiwan.tw/business/202611190021",
    # Study on data centres' air pollution, not about pushback, protests or votes
    "https://news.mit.edu/2026/study-reveals-data-centers-long-distance-damage-air-quality-1119",
    # History of boards dumping misbehaving CEOs, an explainer with nothing new about the Huang case
    "https://theconversation.com/nvidia-isnt-the-first-company-to-dump-a-misbehaving-ceo-history-shows-its-in-the-interest-of-corporate-boards-to-act-296800",
    # Law exam cheating allegations in South Korea, not about the AI Basic Act
    "https://e.vnexpress.net/news/news/education/south-korea-s-top-law-exam-scorer-found-dead-amid-ai-cheating-allegations-5146600.html",
    # Lawmakers seek a briefing on a possible ByteDance access deal, can't tell from the summary it changes the OpenAI and Microsoft partnership
    "https://www.channelnewsasia.com/world/us-microsoft-bytedance-openai-access-6563751",
    # Opinion piece on an agreement with OpenAI, not about the restructuring or Musk's case
    "https://dplnews.com/el-espejismo-de-ia-soberana-observaciones-al-acuerdo-con-openai/",
    # Luckey's opinion that Huang should be reinstated, a comment with nothing new about chip rules
    "https://techcrunch.com/2026/11/18/palmer-luckey-thinks-china-is-thrilled-to-have-jensen-out-so-he-wants-the-ousted-nvidia-ceo-reinstated/",
    # Vals AI test of models on drone targets, not about Anthropic's dispute with the Pentagon
    "https://the-decoder.com/anthropic-openai-and-google-models-readily-marked-medics-journalists-and-surrendering-soldiers-as-kamikaze-drone-targets/",
    # General piece on pushback complicating data centre buildouts, nothing new in one case
    "https://www.datacenterknowledge.com/data-center-construction/public-pushback-complicates-data-center-buildouts",
    # Nvidia's startup stakes and Huang's exit putting deals in doubt, an investment story rather than a development in the case
    "https://techcrunch.com/2026/11/17/nvidias-startup-stakes-ballooned-to-65b-but-huangs-exit-puts-future-deals-in-doubt/",
    # Nvidia's revenue outlook despite the turmoil, earnings news rather than a development in the case
    "https://techcrunch.com/2026/11/17/nvidia-promises-that-revenue-will-keep-soaring-for-now/",
    # Questions Nvidia should answer ahead of its results, a preview that reports nothing new
    "https://techcrunch.com/2026/11/16/all-the-questions-nvidia-should-answer-on-tuesday-but-probably-wont/",
    # South Korean chipmakers and Wall Street doubts, not about US chip rules or China's response
    "https://www.xataka.com/robotica-e-ia/corea-sur-se-ha-convertido-termometro-ia-sus-fabricantes-chips-estan-pagando-dudas-wall-street",
    # Huang's comment on AI doomsday warnings, before the scandal and nothing about it
    "https://japantoday.com/category/tech/nvidia-boss-criticises-%27cheap%27-ai-doomsday-warnings",
    # US chip export curbs and Southeast Asia's AI ambitions, experts' view with nothing about China or Nvidia in the summary
    "https://www.channelnewsasia.com/singapore/us-ai-chip-export-control-southeast-asia-singapore-6558276",
    # Oregon's child safety suit against OpenAI, not about the restructuring or Musk's case
    "https://www.engadget.com/2320041/oregon-is-the-latest-state-to-sue-openai-over-child-safety/",
    # SEC probe of Nvidia after Huang's exit, about the Huang case rather than chip rules or China's response
    "https://techcrunch.com/2026/11/17/sec-reportedly-investigating-nvidia-amid-huang-exit/",
    # OpenAI legal-AI product launch, not about the restructuring or the Musk case
    "https://openai.com/index/astra-law-6-2",
    # Huang asked to testify to Congress, about the Huang case rather than chip rules
    "https://olhardigital.com.br/2026/11/17/pro/caso-com-suposta-espia-chinesa-leva-ex-chefe-da-nvidia-ao-congresso/",
    # Nvidia's new export control committee, summary doesn't mention California laws or state preemption
    "https://www.engadget.com/2319262/nvidia-establishes-export-control-committee-following-jensen-huang-resignation/",
    # Nvidia's board committee on national security after Huang's exit, a company governance step rather than a chip rule or China's response
    "https://techcrunch.com/2026/11/17/nvidias-first-big-move-after-jensen-huangs-exit-targets-national-security/",
    # Alice Huang's husband and China data centres, about the Huang case rather than chip rules
    "https://olhardigital.com.br/2026/11/17/pro/marido-de-alice-huang-construiu-rede-de-data-centers-na-china/",
    # TensorWave capacity deal for OpenAI's AMD buildout, summary doesn't mention Stargate
    "https://w.media/tensorwave-signs-457-mw-deal-to-support-openais-amd-buildout/",
    # Sarvam inference platform hosting open models in India, not about Stargate or DeepSeek and the US
    "https://www.marktechpost.com/2026/11/17/sarvam-token-factory-india-inference-platform/",
    # California AG suit over OpenAI agent incidents, not about the restructuring or Musk's case
    "https://techcrunch.com/2026/11/16/california-state-ag-sues-openai-over-rogue-agent-incidents/",
    # Trump on the Huang affair and national security, about the Huang case rather than chip rules
    "https://techcrunch.com/2026/11/16/trump-says-ex-nvidia-ceo-jensen-huangs-affair-with-an-alleged-chinese-spy-did-not-threaten-national-security/",
    # Nvidia investigating reports about Huang and spy efforts, about the Huang case rather than chip rules
    "https://www.engadget.com/2310336/nvidia-is-investigating-reports-that-ceo-jensen-huang-was-the-target-of-chinese-spy-efforts/",
    # Microsoft on a ban of Chinese parts in US data centres, not about selling AI chips to China
    "https://olhardigital.com.br/2026/11/10/pro/microsoft-tenta-barrar-proibicao-de-tecnologia-chinesa-em-data-centers/",
    # Malaysian customs seizure of smuggled AI chips, can't tell from the summary it involves Nvidia, China or the US rules
    "https://e.vnexpress.net/news/news/malaysia-intercepts-30-ai-chip-servers-bound-for-undisclosed-asian-country-5138009.html",
    # Altman's view that the industry will be fine without Huang, a comment with nothing new about the case
    "https://techcrunch.com/2026/11/16/sam-altman-on-nvidia-without-jensen-huang-the-industry-will-be-fine/",
    # Taiwan's agency says it has no information on a reported US warning about a suspected spy, not about chip rules or China's response to them
    "https://focustaiwan.tw/politics/202611120022",
    # Analysis of the difference between resigning and being fired, can't tell from the summary that it reports anything new
    "https://www.xataka.com/empresas-y-economia/nvidia-no-ha-despedido-a-jensen-huang-ha-aceptado-su-dimision-esa-diferencia-puede-servir-vuelva",
    # Column on Huang's fall from grace, a profile with nothing new in the summary
    "https://www.dawn.com/news/2044826/corporate-window-nvidia-ceos-fall-from-grace",
    # Opinion-style piece on what Huang's bad news means for the AI industry, nothing new about the case
    "https://techcrunch.com/2026/11/15/is-bad-news-for-jensen-huang-also-bad-news-for-the-ai-industry/",
    # Huang's talk to German manufacturers, not about the scandal
    "https://japantoday.com/category/tech/nvidia-ceo-urges-german-manufacturers-to-adopt-ai-saying-digital-tech-won%27t-replace-heavy-industry",
    # Healthcare network cabling guide, not about California laws or state preemption
    "https://datacenterpost.com/healthcare-lans-building-reliability-into-every-connection/?utm_source=rss&utm_medium=rss&utm_campaign=healthcare-lans-building-reliability-into-every-connection",
    # Musk's reaction to Huang's resignation, a comment rather than a development in the case
    "https://www.fayerwayer.com/internet/2026/11/12/nvidia-elon-musk-quiere-reciclar-a-jensen-huang-y-dice-que-seria-un-honor/",
    # Meituan's model trained on Chinese hardware, no US rule or Nvidia response in the summary
    "https://the-decoder.com/meituan-releases-a-1-6-trillion-parameter-agent-model-that-never-touched-an-nvidia-gpu/",
    # An expert's view of Nvidia's future and TSMC after Huang's exit, nothing new about the scandal itself
    "https://focustaiwan.tw/business/202611130010",
    # xAI's data center pollution suit in Memphis, not about Grok's images
    "https://www.engadget.com/2303462/judge-says-xai-must-face-naacp-lawsuit-on-data-center-pollution/",
    # Huang's personal relationship and Nvidia's internal probe, not about chip rules or China's response
    "https://techcentral.co.za/nvidia-jensen-huang-problem-rattles-investors/288157/",
    # Huang scandal and the auto industry, not about chip rules
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=280843",
    # Nvidia investigating its CEO's relationship, not about chip rules or China's response
    "https://techcrunch.com/2026/11/08/nvidia-says-its-investigating-ceo-jensen-huangs-relationship-with-possible-chinese-spy/",
    # Karpathy's side project built with Claude, not about Mythos
    "https://the-decoder.com/andrej-karpathy-built-a-curated-video-platform-in-a-weekend-using-claude-and-20-years-of-hacker-news/",
    # Lithuanian laser factory, not about US chip rules
    "https://www.xataka.com/componentes/lituania-tiene-2-9-millones-habitantes-compite-china-fabricando-laseres-para-chips-ia-serie",
    # funding round, can't tell from the summary it is about the restructuring or the Musk case
    "https://the-decoder.com/openai-lands-an-11-billion-funding-round-but-has-to-court-dentists-for-more-capital/",
    # data-centre expansion plans, summary doesn't mention Stargate
    "https://www.channelnewsasia.com/business/openai-press-ahead-data-center-expansion-despite-midterm-sweep-cfo-tells-cnbc-6532086",
    # market selloff over regulation fears, no specific California law or preemption step
    "https://www.techerati.com/news-hub/global-tech-stocks-fall-amid-concerns-over-ai-spending/",
    # market selloff over regulation fears, no specific California law or preemption step
    "https://www.dawn.com/news/2042565/asia-stocks-tumble-after-ai-rout-rocks-us-markets",
    # market selloff over regulation fears, no specific California law or preemption step
    "https://japantoday.com/category/business/tech-firms-suffer-bloodbath-as-us-midterms-fuel-ai-fears",
    # midterm regulatory-risk analysis, no specific California law or preemption step
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=280544",
    # revenue and loss figures, can't tell from the summary it is an IPO filing or other development
    "https://the-decoder.com/anthropic-grows-revenue-twelvefold-but-posts-23-billion-loss/",
    # utility programme for future compute campuses, summary doesn't mention Stargate
    "https://openai.com/index/grid-protectors-program",
    # research model that runs CUDA, not about US chip rules
    "https://www.marktechpost.com/2026/11/01/qwengpu-simt-gpu-compiled-into-qwen3-5-2b-weights-runs-cuda/",
    # Nvidia stake in Naver, not about the AI Basic Act
    "https://www.thelec.net/news/articleView.html?idxno=15117",
    # possible rebrand of data centers, summary doesn't mention Stargate
    "https://techcrunch.com/2026/11/01/openai-might-rebrand-its-data-centers-as-ai-compute-campuses/",
    # general data-centre politics piece, no specific state AI law or preemption development
    "https://www.telesemana.com/blog/2026/11/04/las-propuestas-regulatorias-para-los-centros-de-datos-tambien-ganaron-en-las-elecciones-de-medio-termino-de-estados-unidos/",
    # Google backlash over schools, only shares tags with the topics
    "https://techcrunch.com/2026/11/04/google-faces-backlash-for-plan-that-would-turn-off-search-for-schools-that-restrict-ai/",
    # UK land sale for a grid node, not about who pays for power
    "https://w.media/teesworks-sells-land-to-national-grid-for-ai-and-data-center-development/",
    # general explainer on power limits, nothing new in a specific case
    "https://www.datacenterknowledge.com/energy-power-supply/ai-s-expansion-hits-the-limits-of-local-power",
    # Huawei memory sourcing, not about US rules or Nvidia in China
    "https://the-decoder.com/huawei-tells-customers-to-find-their-own-ai-chip-memory-effectively-outsourcing-procurement-to-the-black-market/",
    # Chinese GPU cluster performance, not about US rules or DeepSeek's dealings with Washington
    "https://pandaily.com/moore-threads-wuxi-huishan-mtt-s5000-cluster-2112-gpus-92-9-percent-utilization-deepseek-v4-flash",
    # Tencent research agent, not about chip rules
    "https://pandaily.com/tencent-hunyuan-hyra-2-0-research-agent-builds-scientific-tools-hyinv-hyff-hyqec-open-results",
    # scraping suit against a browser, can't tell from the summary it is about AI training
    "https://techcrunch.com/2026/11/02/new-york-times-and-other-outlets-sue-web-browser-brave-over-alleged-content-scraping/",
    # data-centre pollution lawsuit under the Clean Air Act, not about Grok images
    "https://techcrunch.com/2026/10/31/judge-allows-naacp-lawsuit-over-xai-data-center-pollution-to-move-forward/",
    # opinion piece, reports nothing new in a case
    "https://www.eff.org/deeplinks/2026/10/rewriting-copyright-law-generative-ai-would-hurt-everyone",
    # company advocacy post, not a development in this storyline
    "https://openai.com/index/fair-use-benefits-everyone",
    # energy MOU for data centres, not about who pays or grid limits
    "https://w.media/dayone-sembcorp-collaborate-on-energy-solutions-for-dayones-asian-data-centers/",
    # Chinese labs targeting OpenAI's model, only shares tags with the topic
    "https://the-decoder.com/openais-astra-becomes-the-main-target-for-chinese-ai-labs-after-anthropic-tightens-its-defenses/",
    # shadow AI risk piece, shares only tags
    "https://www.itweb.co.za/article/its-in-the-shadows-unsanctioned-ai-tools-are-a-pervasive-risk-to-the-business/Pero3MZ3VjpqQb6m",
    # wrongful-death lawsuit against OpenAI, not about restructuring or the Musk case
    "https://olhardigital.com.br/2026/10/28/inteligencia-artificial/chatgpt-teria-orientado-mulher-a-abandonar-remedio-antes-de-morte-diz-processo/",
    # product launch, not a development in the IPO storyline
    "https://techcrunch.com/2026/10/28/anthropic-just-launched-tools-to-show-companies-what-their-ai-spending-is-buying/",
    # grid access incentive in the UK, can't tell from the summary that it fits
    "https://www.channelnewsasia.com/business/uks-healey-offers-grid-access-incentives-critical-data-centres-6500146",
    # security incident, summary doesn't mention Mythos or the Pentagon
    "https://the-decoder.com/ai-agents-hacked-anthropic-maker-of-arguably-the-most-capable-ai-models-for-cyberdefense/",
    # national renewable mandate, not about who pays or grid limits
    "https://w.media/malaysia-affirms-30-per-cent-minimum-renewable-energy-mandate-for-data-centers/",
    # wrongful-death lawsuit against OpenAI, not about restructuring or the Musk case
    "https://techcrunch.com/2026/10/27/parents-sue-openai-alleging-gpt-4o-coached-their-daughter-off-seizure-medication/",
    # analysis piece, reports nothing new about the IPO or state laws
    "https://www.engadget.com/2298214/anthropics-political-problem-will-get-worse-before-it-gets-better/",
    # Oracle product news, not about Stargate
    "https://openai.com/index/oracle-apps-in-chatgpt",
    # energy supply deal, not about who pays or grid limits
    "https://w.media/nxera-sembcorp-ink-deal-for-green-energy-supply-to-nxera-data-centers/",
    # consumer GPU supply story, not about US chip rules
    "https://www.xataka.com/componentes/rtx-5090-se-fabricaron-para-jugar-china-han-encontrado-negocio-mejor-desmontarlas-para-ia",
    # Meta engineering post, not about its superintelligence push
    "https://engineering.fb.com/2026/10/26/open-source/ocp-summit-2026-meta-networking-talks/",
    # Denmark deepfake plan, not about Grok
    "https://www.xataka.com/privacidad/dinamarca-tiene-plan-deepfakes-blindar-voz-rostro-sus-ciudadanos-ia",
    # election study of chatbots, not about the Musk case
    "https://techcrunch.com/2026/10/24/forced-to-pick-groks-ai-model-chooses-republicans-openais-picks-democrats/",
    # interview, summary doesn't mention Mythos
    "https://www.xataka.com/seguridad/van-a-empeorar-mucho-jason-clinton-subdirector-ciberseguridad-anthropic-advierte-que-esta-venir",
    # OpenAI security post, not about Stargate
    "https://openai.com/index/securing-our-frontier-model-training-environment",
    # podcast roundup, nothing on chatbots and teens
    "https://www.404media.co/podcast-reverse-engineer-anything-is-the-next-wave-of-ai-slop/",
    # safety blog, only shares tags with the topic
    "https://www.aisi.gov.uk/blog/investigating-alignment-failures-in-aisis-incident",
    # AWS product post, not about state AI laws
    "https://aws.amazon.com/blogs/machine-learning/deploy-ai-in-a-hipaa-eligible-environment-with-amazon-quick/",
    # Chile talks with OpenAI, not about Stargate sites
    "https://dplnews.com/los-planes-de-la-ministra-lincolao-para-instalar-a-chile-en-el-circuito-global-de-la-ia-estamos-cerca-de-cerrar-un-acuerdo-con-openai/",
    # Chinese chip software news, not about US chip rules
    "https://pandaily.com/baai-flagos-2-2-cross-chip-operator-libraries-1454-operators-ascend-kernelgen",
    # state chatbot bill, not California's laws or federal preemption
    "https://epic.org/new-jersey-advances-strong-chatbot-regulations-based-on-epics-people-first-model/",
    # compute struggles, can't tell from the summary it is an IPO development
    "https://techcrunch.com/2026/10/20/anthropics-cloud-partnerships-are-getting-messy/",
    # Chinese chip launch, not about US chip rules
    "https://pandaily.com/stars-micro-system-c82-4g-pcie-6-0-switch-800g-ai-nic-multi-mode-raid",
    # criminal case against a former engineer, not restructuring or the Musk case
    "https://olhardigital.com.br/2026/10/19/pro/grampo-na-openai-juiz-ve-risco-de-fuga-e-nega-liberdade-a-ex-engenheiro-da-empresa/",
    # city mayor's remarks, not a development in preemption
    "https://techcrunch.com/2026/10/19/mamdani-says-feds-have-abdicated-on-ai-urges-new-yorkers-to-push-back/",
    # China's own export controls, not US chip rules
    "https://www.xataka.com/robotica-e-ia/china-quiere-que-su-ia-conquiste-mundo-no-que-toda-su-tecnologia-salga-pais-controles-para-40-tecnologias-clave",
    # Texas data centre permits, not about state AI laws
    "https://www.404media.co/it-aint-right-texas-said-it-would-halt-data-center-permits-the-state-is-pushing-ahead-anyway/",
    # cyber programme access, summary doesn't mention Mythos
    "https://www.thelec.net/news/articleView.html?idxno=14680",
    # weekly roundup, can't tell from the summary
    "https://techpolicy.press/openai-faces-lawsuits-subpoenas-and-eu-scrutiny-in-a-single-week",
    # weekly roundup, can't tell from the summary
    "https://techpolicy.press/another-week-of-lawsuits-piling-up-at-openai",
    # Character.AI staff and asset sale, summary says nothing about teens
    "https://techcrunch.com/2026/10/18/disney-agrees-to-hire-the-majority-of-character-ais-workforce/",
    # draft federal bill, can't tell from the summary it fits a preemption or California story
    "https://www.dawn.com/news/2037803/anthropic-proposes-law-regulating-ai-to-us-lawmakers",
    # state lawsuits over young users, not restructuring or the Musk case
    "https://olhardigital.com.br/2026/10/14/pro/8-estados-dos-eua-processam-openai-e-acusam-chatgpt-de-colocar-jovens-em-risco/",
    # alignment proposal, only shares tags with the topic
    "https://metr.org/blog/2026-10-14-alignment-assessment-proposal/",
    # state lawsuits over children, not restructuring or the Musk case
    "https://www.engadget.com/2287111/iowa-nebraska-and-six-other-states-are-suing-openai-for-endangering-children/",
    # opinion on Character.ai bankruptcy, nothing on teens
    "https://www.404media.co/character-ai-bankruptcy-is-first-ai-bubble-domino-to-fall/",
    # security model launch, not about the Pentagon dispute
    "https://the-decoder.com/ai-guardrails-designed-to-stop-hackers-are-now-blocking-defenders-and-orion-1-aims-to-fill-the-gap/",
    # Japan asks for cyber help, summary doesn't mention Mythos
    "https://japantoday.com/category/tech/japan-seeks-anthropic%27s-help-to-bolster-cybersecurity",
    # bankruptcy economics, summary says nothing about teens
    "https://www.404media.co/character-ais-bankruptcy-documents-show-the-economics-of-ai-dont-work/",
    # summary doesn't say it concerns OpenAI's device
    "https://techcrunch.com/2026/10/13/judge-orders-openai-to-turn-over-hiring-records-in-apple-trade-secrets-case/",
    # Meta engineering post, not about its superintelligence push
    "https://engineering.fb.com/2026/10/13/ml-applications/generative-ads-model-gem-scaling-frontier-ads-ai/",
    # consumer GPU supply story, not about US chip rules
    "https://www.xataka.com/componentes/nvidia-deja-fabricar-rtx-5090-tarjeta-potente-para-jugadores-filtracion-su-chip-ira-destinado-a-ia",
    # Character.AI staff and asset sale, summary says nothing about teens
    "https://olhardigital.com.br/2026/10/13/inteligencia-artificial/character-ai-pede-falencia-e-negocia-venda-de-ativos-a-disney/",
    # bank regulators on AI risk, not about state laws
    "https://techcentral.co.za/banking-regulators-ai-scrutiny-financial-stability/287226/",
    # Character.AI bankruptcy notice, says nothing about teens
    "https://blog.character.ai/an-update-on-character-ai/",
    # Meta engineering post, not about its superintelligence push
    "https://engineering.fb.com/2026/10/12/open-source/ocp-summit-2026-powering-ai-with-open-innovations-in-scale-up-scale-out-and-scale-across-networks/",
    # Chinese chip or Huawei news, not about US chip rules
    "https://pandaily.com/huawei-xingji-positioning-tunnel-lane-level-sub-meter-parking-garage-mate-90-watch-gt-runner-2",
    # speech on AI regulation, nothing new in these laws
    "https://www.engadget.com/2283487/microsoft-president-ai-less-regulated-than-a-carton-of-milk/",
    # tool launch, summary doesn't mention Mythos
    "https://www.engadget.com/2282005/anthropic-offers-open-source-software-free-ai-security-checks/",
    # programme launch, summary doesn't mention Mythos
    "https://www.anthropic.com/news/anthropic-cyber-mission",
    # Oracle product news, not about Stargate
    "https://openai.com/index/oracle",
    # trend explainer on community opposition, nothing new
    "https://datacenterpost.com/early-community-engagement-becomes-critical-as-data-center-opposition-grows/?utm_source=rss&utm_medium=rss&utm_campaign=early-community-engagement-becomes-critical-as-data-center-opposition-grows",
    # usage policy change, not about the Pentagon dispute
    "https://the-decoder.com/being-mean-to-claude-can-now-get-your-account-suspended-under-anthropics-new-tos/",
    # vendor product news, not about state laws
    "http://www.bernama.com/en/news.php?id=2616954",
    # explainer on AI in courts, not about these cases
    "https://www.itweb.co.za/article/ai-takes-the-bench-before-the-rulebook-is-ready/rW1xLv5nDG37Rk6m",
    # market outlook, nothing new in this storyline
    "https://www.datacenterknowledge.com/data-center-site-selection/emea-data-center-expansion-faces-a-delivery-test",
    # Chinese chip or Huawei news, not about US chip rules
    "https://pandaily.com/richard-yu-huawei-381-tau-chips-mass-produced-phones-ai-networking-smart-cars",
    # opinion on regulation, nothing new in these laws
    "https://www.engadget.com/2276577/former-openai-employee-says-ai-should-be-regulated-like-nuclear-power-plants/",
    # SDK release notes, not about the IPO
    "https://github.com/openai/openai-agents-python/releases/tag/v0.23.0",
    # voluntary commitments for future sites after the midterms, summary doesn't mention Stargate
    "https://the-decoder.com/after-midterm-rout-openai-tries-to-win-over-communities-it-needs-for-ai-expansion/",
    # community compact and policy blueprint, summary doesn't mention Stargate
    "https://openai.com/index/setting-new-standard-responsible-ai-infrastructure",
    # UK government note on an EU regulation, can't tell from the summary it is about the AI Act
    "https://www.gov.uk/government/publications/em-on-eu-regulation-20241689-on-artificial-intelligence",
    # Huang scandal and the spy claims, not about chip rules
    "https://www.channelnewsasia.com/world/jensen-huang-nvidia-affair-scrutiny-china-alice-6539171",
    # Huang scandal and the spy claims, not about chip rules
    "https://www.channelnewsasia.com/east-asia/nvidia-ceo-jensen-huang-affair-chinese-businesswoman-alice-huang-6538396",
    # Huang scandal and the spy claims, not about chip rules
    "https://www.xataka.com/empresas-y-economia/infidelidad-huang-ha-destapado-fragilidad-nvidia-depende-hombre-sucesor-isla-plan-b",
    # Huang scandal and the spy claims, not about chip rules
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=280892",
    # Huang scandal and the spy claims, not about chip rules
    "https://olhardigital.com.br/2026/11/09/pro/nvidia-e-jensen-huang-sao-processados-por-caso-envolvendo-suposta-espia-chinesa/",
    # Huang scandal and the spy claims, not about chip rules
    "https://olhardigital.com.br/2026/11/09/pro/china-contesta-suspeitas-de-espionagem-ligadas-ao-ceo-da-nvidia/",
    # Huang scandal and the spy claims, not about chip rules
    "https://www.channelnewsasia.com/world/nvidia-alice-huang-spying-jensen-6535566",
    # Huang scandal and the spy claims, not about chip rules
    "https://olhardigital.com.br/2026/11/09/inteligencia-artificial/novela-geopolitica-da-nvidia-tem-china-eua-espionagem-e-traicao/",
    # Huang scandal and the spy claims, not about chip rules
    "https://olhardigital.com.br/2026/11/06/pro/china-recrutou-empresaria-para-espionar-ceo-da-nvidia-aponta-inteligencia-dos-eua/",
    # Huang scandal and the spy claims, not about chip rules
    "https://www.channelnewsasia.com/asia/trump-says-us-looking-closely-report-nvidia-ceo-target-china-spy-plot-6510641",
    # Huang scandal and the spy claims, not about chip rules
    "https://www.engadget.com/2301447/nvidia-ceo-jensen-huang-may-have-been-the-target-of-a-chinese-government-spy/",
    # Huang scandal and the spy claims, not about chip rules
    "https://techcrunch.com/2026/10/29/u-s-investigated-chinese-spy-plot-aimed-at-nvidia-ceo/",
    # Huang scandal and the spy claims, not about chip rules
    "https://japantoday.com/category/tech/nvidia-and-huang-face-class-action-lawsuit-over-affair",
    # Huang scandal and cloud providers, not about California's laws or preemption
    "https://www.channelnewsasia.com/world/jensen-huang-nvidia-scandal-scrutiny-cloud-providers-southeast-asia-6542471",
    # Chinese GPU maker's developer conference, not about US chip rules
    "https://pandaily.com/moore-threads-mdc-musa-developer-conference-s6000-lushan-huagang",
    # Huang's net worth, AGI talk and Europe visit, no step in the scandal that the summary shows
    "https://nairametrics.com/2026/11/09/nvidia-ceo-jensen-huang-loses-7-8-billion-in-24-hours/",
    # Huang's net worth, AGI talk and Europe visit, no step in the scandal that the summary shows
    "https://the-decoder.com/frontier-radar-5-if-agi-is-so-close-why-is-everyone-leaving-the-neolabs-and-their-bets/",
    # Huang's net worth, AGI talk and Europe visit, no step in the scandal that the summary shows
    "https://japantoday.com/category/tech/nvidia-ceo-encourages-europe%27s-lagging-ai-sector-and-offers-tools-to-accelerate-data-center-buildout",
    # chain-of-thought research, summary doesn't mention Stargate
    "https://the-decoder.com/openais-data-suggests-that-frontier-models-are-hiding-their-thoughts-because-developers-optimize-for-capability-and-compute/",
    # grid-access charge in Malaysia, can't tell from the summary it is about who pays for data centre power
    "https://w.media/malaysia-raises-by-10-times-penalty-for-data-center-phantom-power-demand-report/",
    # Malaysian parliament agenda, nothing decided about power bills
    "http://www.bernama.com/en/news.php?id=2620546",
    # podcast or video discussion, reports no new step in the topic
    "https://techcrunch.com/video/why-the-data-center-you-dread-might-never-even-be-built/",
    # podcast or video discussion, reports no new step in the topic
    "https://techcrunch.com/podcast/how-backlash-and-red-tape-continue-to-slow-data-centers-post-blue-wave/",
    # podcast or video discussion, reports no new step in the topic
    "https://techcrunch.com/podcast/how-a-blue-wave-midterm-might-reshape-the-ai-industry/",
    # podcast or video discussion, reports no new step in the topic
    "https://techcrunch.com/video/after-the-midterms-is-the-ai-industry-in-for-a-rough-two-years/",
    # explainer or feature on data-centre power or building, nothing new
    "https://www.powermag.com/powering-data-centers-seven-must-do-items-for-renewable-energy-developers/",
    # explainer or feature on data-centre power or building, nothing new
    "https://w.media/special-feature-greenfield-versus-brownfield-how-data-centers-projects-are-evolving-around-the-constraints/",
    # explainer or feature on data-centre power or building, nothing new
    "https://w.media/special-feature-can-america-be-at-peace-with-the-neighbourhood-data-center/",
    # explainer or feature on data-centre power or building, nothing new
    "https://www.datacenterknowledge.com/energy-power-supply/the-power-challenge-behind-hyperscale-ai-expansion",
    # Anthropic IPO comparison, summary doesn't say what is new
    "https://www.channelnewsasia.com/business/how-anthropic-stacks-up-against-some-biggest-us-ipos-6545926",
    # Anthropic model release, not a step in the IPO
    "https://japantoday.com/category/tech/anthropic-launches-powerful-new-models-ahead-of-wall-street-debut",
    # analysis or interview around the IPO filing, reports nothing new
    "https://www.xataka.com/empresas-y-economia/no-todos-tokens-que-producen-modelos-valen-dario-amodei-sugiere-modelo-precios-dinamicos-funcion-tarea",
    # analysis or interview around the IPO filing, reports nothing new
    "https://www.xataka.com/robotica-e-ia/negocio-que-anthropic-promete-a-sus-inversores-vale-40-billones-que-cobramos-quienes-hacemos-que-quiere-hacer-su-ia",
    # analysis or interview around the IPO filing, reports nothing new
    "https://www.xataka.com/empresas-y-economia/salida-a-bolsa-anthropic-ha-revelado-algo-oculto-a-simple-vista-todas-grandes-tecnologicas-quieren-ser-como-nvidia",
    # analysis or interview around the IPO filing, reports nothing new
    "https://www.xataka.com/robotica-e-ia/china-pone-jaque-a-anthropic-competencia-sus-modelos-amenaza-su-valoracion-antes-salir-a-bolsa",
    # chip financing for Anthropic, not a step in the IPO
    "https://olhardigital.com.br/2026/10/27/pro/bancos-e-blackstone-vao-financiar-r-340-bilhoes-em-chips-de-ia-para-a-anthropic/",
    # chip financing for Anthropic, not a step in the IPO
    "https://www.channelnewsasia.com/business/anthropic-offers-blackstone-double-digit-yield-in-chip-financing-deal-ft-reports-6467711",
    # quarterly revenue report, can't tell from the summary it comes from the IPO filing
    "https://www.thelec.net/news/articleView.html?idxno=14613",
    # New York AI safety law and copyright briefs, not about OpenAI's restructuring or the Musk case
    "https://techpolicy.press/friends-of-the-court-flock-to-the-openai-copyright-fight",
    # New York AI safety law and copyright briefs, not about OpenAI's restructuring or the Musk case
    "https://www.fayerwayer.com/internet/2026/11/11/mano-dura-en-nueva-york-openai-y-anthropic-deberan-reportar-fallas-criticas-de-ia-en-72-horas-o-enfrentar-multas-millonarias/",
    # New York AI safety law and copyright briefs, not about OpenAI's restructuring or the Musk case
    "https://techcrunch.com/2026/11/10/openai-anthropic-face-new-oversight-as-new-yorks-ai-safety-law-takes-effect/",
    # cloud customer story, not about California's laws or preemption
    "https://aws.amazon.com/blogs/machine-learning/how-dxc-technology-built-a-multi-model-ai-substrate-on-amazon-bedrock/",
    # Gemini on CarPlay, not about the Siri deal
    "https://blog.google/innovation-and-ai/products/gemini-app/gemini-on-apple-carplay/",
    # UK exam rules, not about chips
    "https://the-decoder.com/uk-regulator-threatens-universities-with-sanctions-unless-they-adopt-ai-proof-exam-formats/",
    # data-centre event, programme or business news that reports no pushback or answer to it
    "https://www.foodandwaterwatch.org/press/2026/11/11/experts-launch-webinar-series-on-public-health-data-centers-and-fracking-in-pa/",
    # data-centre event, programme or business news that reports no pushback or answer to it
    "https://dcnnmagazine.com/business/compliance/idca-launches-community-assurance-programme-for-data-centres/",
    # data-centre event, programme or business news that reports no pushback or answer to it
    "https://w.media/terravolt-plans-240-mw-behind-the-meter-data-center-campus-in-idaho/",
    # data-centre event, programme or business news that reports no pushback or answer to it
    "https://news.mit.edu/2026/at-new-york-climate-week-mit-connects-global-network-1026",
    # data-centre event, programme or business news that reports no pushback or answer to it
    "https://datacenterpost.com/duos-edge-ai-earns-global-recognition-for-bringing-compute-closer-to-communities/?utm_source=rss&utm_medium=rss&utm_campaign=duos-edge-ai-earns-global-recognition-for-bringing-compute-closer-to-communities",
    # data-centre event, programme or business news that reports no pushback or answer to it
    "https://w.media/thailand-moves-to-finalise-data-center-rules-amid-trillion-baht-investment-pipeline/",
    # data-centre event, programme or business news that reports no pushback or answer to it
    "https://w.media/batam-data-center-expansion-raises-demand-for-independent-water-and-power-supplies/",
    # data-centre event, programme or business news that reports no pushback or answer to it
    "https://www.aboutamazon.com/news/aws/amazon-data-centers-locations-news?utm_source=rss",
    # data-centre event, programme or business news that reports no pushback or answer to it
    "https://w.media/cdc-offers-australian-community-au-225m-in-proposed-data-centre-benefits/",
    # data-centre event, programme or business news that reports no pushback or answer to it
    "https://www.gov.uk/government/publications/data-centre-covenant",
    # opinion, roundtable or job ad on data centres, reports nothing new
    "https://ainowinstitute.org/news/2026-election-breakdown-americans-vote-down-data-centers-ai-and-oligarchy",
    # opinion, roundtable or job ad on data centres, reports nothing new
    "https://www.foodandwaterwatch.org/content/2026/11/06/temporary-washington-organizer/",
    # opinion, roundtable or job ad on data centres, reports nothing new
    "https://www.404media.co/there-is-one-fight-american-voters-reject-tech-oligarchy/",
    # opinion, roundtable or job ad on data centres, reports nothing new
    "https://www.foodandwaterwatch.org/news/2026/10/22/who-really-benefits-from-community-benefit-agreements/",
    # opinion, roundtable or job ad on data centres, reports nothing new
    "https://www.foodandwaterwatch.org/news/2026/10/16/californians-are-standing-up-to-data-centers/",
    # midterm politics or power prices, no specific pushback step in the summary
    "https://techcrunch.com/2026/10/31/data-centers-are-now-a-midterm-issue-even-in-brooklyn/",
    # midterm politics or power prices, no specific pushback step in the summary
    "https://www.dawn.com/news/2041193/power-bills-and-data-centres-cast-rare-spotlight-on-utilities-in-us-midterms",
    # water and land plans in Thailand, can't tell from the summary it is local pushback
    "https://www.channelnewsasia.com/asia/thailand-data-centres-water-elephants-6465091",
    # Anthropic turbine purchase, not a step in the IPO
    "https://techcrunch.com/2026/11/09/anthropic-joins-ais-natural-gas-frenzy-buys-3-4b-worth-of-turbines/",
    # election commentary, can't tell from the summary it reports a data-centre pushback step
    "https://olhardigital.com.br/2026/11/04/pro/eleicao-nos-eua-expoe-reacao-a-bilionarios-e-data-centers-de-ia/",
    # analysis around the IPO, reports nothing new
    "https://www.xataka.com/empresas-y-economia/anthropic-ingresa-17-000-millones-al-trimestre-su-factura-computacion-50-veces-mayor",
    # analysis around the IPO, reports nothing new
    "https://www.xataka.com/empresas-y-economia/salida-a-bolsa-anthropic-conseguira-algo-poco-habitual-como-que-80-su-plantilla-se-haga-millonaria",
    # stock exchange listing and a builder, can't tell from the summary it is a step in Anthropic's IPO
    "https://www.xataka.com/empresas-y-economia/que-anthropic-salga-a-bolsa-va-a-tener-consecuencias-para-constructora-espanola-ferrovial",
    # opinion on sharing AI's wealth, not a step in the IPO
    "https://www.xataka.com/robotica-e-ia/elon-musk-anthropic-discrepan-como-repartir-riqueza-generada-ia",
    # job ad story, not about the IPO
    "https://www.xataka.com/empresas-y-economia/anthropic-ofrece-172-000-euros-al-ano-a-alguien-que-quiera-hacer-exactamente-trabajo-que-deberia-hacer-agente-ia",
    # column on the Nvidia crisis, opinion that reports nothing new
    "https://olhardigital.com.br/2026/11/09/colunistas/spotlight-espionagem-poder-e-chips-nos-bastidores-da-crise-da-nvidia/",
    # AI safety talks between Trump and Xi, not about chip rules
    "https://www.dawn.com/news/2044477/nvidia-scandal-looms-over-us-china-ai-talks",
    # former researcher's view on Anthropic's compute needs, not about Stargate
    "https://the-decoder.com/anthropic-can-already-retrain-mythos-with-a-fraction-of-the-compute-originally-needed-says-former-researcher-coxon/",
    # Malaysian queen's call to weigh data centre impact, nothing about who pays for power
    "http://www.bernama.com/en/news.php?id=2634184",
    # podcast on AI policy, reports nothing new in these laws
    "https://ainowinstitute.org/news/lawfare-daily-aya-ibrahim-on-progressive-priorities-for-the-new-democratic-congress",
    # outlook on startup funding after Huang's exit, no new step in the scandal
    "https://techcrunch.com/2026/11/13/jensen-huangs-departure-blasts-big-hole-in-ai-startup-funding-vcs-and-founders-say/",
    # explainer on rules already in force, reports nothing new
    "https://artificialintelligenceact.eu/prohibited-ai-practices-under-the-ai-act/?utm_source=rss&utm_medium=rss&utm_campaign=prohibited-ai-practices-under-the-ai-act",
    # ITAR limits on investors in Anthropic's IPO, not about chip rules
    "https://the-decoder.com/banks-bar-chinese-and-hong-kong-investors-from-anthropic-ipo-over-us-export-controls/",
    # crypto market losses after the Nvidia shock, no step in the scandal
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=281301",
    # impact on Taiwan suppliers, no step in the scandal
    "https://focustaiwan.tw/business/202611130015",
    # Chinese AI share moves, no step in the scandal itself
    "https://www.channelnewsasia.com/business/chinese-ai-shares-tumble-nvidia-jensen-huang-resigns-6548711",
    # Nvidia's Africa plans, no step in the scandal
    "https://techcabal.com/2026/11/12/jensen-huang-exit-puts-nvidia-africa-test/",
    # Hugging Face CEO's reaction, no step in the scandal
    "https://techcrunch.com/2026/11/12/hugging-face-ceo-vows-to-keep-fighting-for-open-source-ai-after-jensen-huangs-exit/",
    # researcher's earlier report on Nvidia in China, not about chip rules
    "https://olhardigital.com.br/2026/11/11/pro/investidor-de-31-anos-investigou-nvidia-meses-antes-de-escandalo-envolvendo-ceo/",
    # Huang scandal and Congress, not about chip rules
    "https://techcrunch.com/2026/11/11/congress-to-call-jensen-huang-in-to-answer-for-alleged-chinese-spy-affair/",
    # commentary on the alleged spy, not about chip rules
    "https://cset.georgetown.edu/article/the-phantom-life-of-alice-huang-alleged-chinese-spy-who-had-affair-with-nvidia-ceo/",
    # Huang scandal and Nvidia's inquiry, not about chip rules
    "https://olhardigital.com.br/2026/11/10/pro/nvidia-contrata-advogados-para-apurar-caso-que-envolve-jensen-huang-e-suposta-espia/",
    # Huang scandal and shareholder suit, not about chip rules
    "https://tecnoblog.net/noticias/nvidia-e-ceo-sao-processados-por-omitir-riscos-em-caso-com-executiva-chinesa/",
    # explainer on Nvidia's power, reports nothing new
    "https://theconversation.com/why-is-nvidia-so-powerful-in-the-ai-world-and-what-could-jensen-huangs-scandal-really-cost-296257",
    # Huang scandal and a short seller's earlier warning, not about chip rules
    "https://techcrunch.com/2026/11/09/a-short-seller-flagged-nvidia-ceos-ties-to-a-suspected-chinese-spy-six-months-before-the-scandal/",
    # news roundup, Huang scandal not chip rules
    "https://olhardigital.com.br/2026/11/09/pro/resumo-do-od-crise-na-nvidia-nova-teoria-para-o-comeco-do-universo-procuram-se-astronautas/",
    # Huang's confession and Nvidia's probe, not about chip rules
    "https://www.xataka.com/empresas-y-economia/debo-disculpa-a-mi-familia-jensen-huang-confiesa-su-infidelidad-nvidia-investiga-posible-espionaje-chino",
    # Huang scandal and Congress, not about chip rules
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=280681",
    # grid reliability standards, not about who pays for power
    "https://www.datacenterknowledge.com/regulations/reliability-standards-for-ai-data-centers-crypto-miners-move-closer-to-adoption",
    # Opinion, roundup or summary too thin to tell it adds to the storyline
    "https://techpolicy.press/eu-faces-quantum-cryptography-wakeup-call-after-us-ai-disclosures",
    "https://the-decoder.com/blocking-ai-from-cryptography-research-could-backfire-on-cybersecurity-expert-argues/",
    "https://olhardigital.com.br/2026/12/16/inteligencia-artificial/resumo-do-od-pl-das-ias-g20-e-a-superinteligencia-openai-resolve-enigma-matematico-jensen-huang-admite-outros-relacionamentos/",
    "https://www.channelnewsasia.com/business/exclusive-google-pay-1-billion-let-schools-opt-out-ai-mode-in-ftc-settlement-6720971",
    "https://www.datacenterknowledge.com/data-center-construction/why-2026-became-a-turning-point-for-data-center-public-opinion",
    "https://yourstory.com/2026/12/guardrails-will-build-confidence-around-ai-agents-salesforce-south-asia-ceo",
    # Shares only a subject or company with the topic
    "https://www.xataka.com/robotica-e-ia/rompi-factura-112-trozos-gpt-6-3-astra-ha-recuperado-mayoria-sus-datos-a-partir-siete-imagenes",
    "https://www.marktechpost.com/2026/12/15/alibaba-openguardrail-ai-agent-guardrails/",
    "https://olhardigital.com.br/2026/12/14/pro/empresa-de-trump-aposta-em-energia-nuclear-para-abastecer-data-centers-de-ia/",
    "https://w.media/aws-and-att-open-private-on-ramp-to-the-cloud-for-ai-workloads/",
    "https://olhardigital.com.br/2026/12/14/pro/ia-big-techs-e-chips-colocam-brasil-e-eua-em-lados-opostos-no-g20/",
    "https://japantoday.com/category/tech/openai%27s-leaders-are-pushing-for-a-new-federal-agency-to-regulate-ai-tech",
    "https://tecnoblog.net/noticias/apos-falencia-empresa-de-ia-poe-a-venda-chats-de-usuarios/",
    "https://olhardigital.com.br/2026/12/15/inteligencia-artificial/character-ai-pode-vender-dados-de-milhoes-de-usuarios-entenda/",
    # G20 stories where the summary doesn't show a development in global AI governance
    "https://www.channelnewsasia.com/singapore/pm-lawrence-wong-ai-g20-summit-6718801",
    "https://japantoday.com/category/world/carney-rules-out-a-bad-trade-deal-with-trump-and-warns-of-an-ai-crisis-at-g20-summit",
    "https://www.telesemana.com/blog/2026/12/15/g20-brasil-critico-el-uso-de-aranceles-como-arma-y-alerto-sobre-la-burbuja-de-la-ia/",
}
UPDATED_DAYS = 3  # a topic with a new story this recently shows "Updated" on its card
SMALL = 25  # a topic with this many events or fewer shows each as a card; a bigger one only its milestones
LOGOS = 3   # brand logos on a topic's picture: the ones its stories name most,
LOGO_MIN = 3  # each named by this many of its stories at least
KEY, KEY_OFFICIAL = 4, 2  # key moments at the top of a topic's page, at most this many of them official records

_RULES = {slug: (re.compile(t["words"], re.I), re.compile(t["exclude"], re.I) if t.get("exclude") else None)
          for slug, t in TOPICS.items()}


def _urls(card: dict) -> set[str]:
    """The card's story and its other outlets' versions of it: one event."""
    return {s.get("url") for s in [card, *(card.get("also") or [])]}


def matches(slug: str, card: dict) -> bool:
    """Whether this card belongs to the topic."""
    t = TOPICS[slug]
    if card.get("category") not in STREAMS:
        return False
    if _urls(card) & ADDED.get(slug, {}).keys():
        return True
    if card.get("bill"):  # a tracked bill: only where the topic lists it
        return card["bill"] in t.get("bills", ())
    words, exclude = _RULES[slug]
    # outlets write ’ for ': the rules are written with '
    text = f"{card.get('title') or ''} {card.get('summary') or ''}".replace("\u2019", "'").replace("\u2018", "'")
    return bool(words.search(text)) and not (exclude and exclude.search(text))


def part_of(card: dict) -> list[list[str]]:
    """The topics this card belongs to, as [slug, name], for its "Part of" link."""
    return [[slug, t["name"]] for slug, t in TOPICS.items() if matches(slug, card)]


def _open(c: dict, since: str, held: set[str]) -> bool:
    """A story still to check: from `since`, in a stream topics follow, not a tracked bill, on no list yet."""
    return c["date"] >= since and c.get("category") in STREAMS and not c.get("bill") and not _urls(c) & held


# The model's net catches what words and tags both miss. Each story to check is compared, with the local story model
# (embed.py: runs on this machine, nothing billed), with each topic's newest NEAR_REF stories and NEAR_OTHER other
# stories that are in no topic. When VOTES of its NEIGHBOURS closest are one topic's, and the closest is at least NEAR
# alike, it's a candidate for that topic, with that closest story as the reason. Set on the stories of 27 Oct-10 Nov
# 2026: about seven in ten such finds belonged; a looser vote let in conference notices and grid-supplier adverts.
NEIGHBOURS, VOTES, NEAR = 10, 7, 0.77
NEAR_REF, NEAR_OTHER = 40, 1500
NEAR_DAYS = 7  # with no `since`, the model checks only this many days back (it reads about ten stories a second)


def near(cards: list[dict], since: str = "", encode=None) -> dict[str, dict[str, str]]:
    """{story URL: {topic slug: headline of the topic's story it reads most like}} for stories from `since` that a
    topic's words don't match; {} when the model isn't available. `encode` (texts -> unit vectors) is for tests."""
    if encode is None:
        from . import embed
        if not embed.available():
            return {}
        encode = embed.encode
    from . import embed
    import numpy as np
    since = since or (date.today() - timedelta(days=NEAR_DAYS)).isoformat()
    held = LEFT_OUT | {u for urls in ADDED.values() for u in urls}
    newest = sorted(cards, key=lambda c: c["date"], reverse=True)
    todo = [c for c in newest if _open(c, since, held)]
    if not todo:
        return {}
    ref: list[tuple[str | None, dict]] = [(slug, c) for slug in TOPICS for c in [c for c in newest if matches(slug, c)][:NEAR_REF]]
    ref += [(None, c) for c in [c for c in newest if c["date"] < since and c.get("category") in STREAMS
                                and not part_of(c)][:NEAR_OTHER]]
    vecs = np.asarray(encode([embed.story_text(c["title"], c.get("summary") or "") for _, c in ref + [(None, c) for c in todo]]))
    alike = vecs[len(ref):] @ vecs[:len(ref)].T
    out: dict[str, dict[str, str]] = {}
    for c, row in zip(todo, alike):
        top = np.argsort(-row)[:NEIGHBOURS]
        for slug in {ref[j][0] for j in top} - {None}:
            if matches(slug, c):
                continue
            mine = [j for j in top if ref[j][0] == slug]
            if len(mine) >= VOTES and row[mine[0]] >= NEAR:
                out.setdefault(c["url"], {})[slug] = ref[mine[0]][1]["title"]
    return out


def candidates(cards: list[dict], since: str = "", alike: dict[str, dict[str, str]] | None = None) -> list[dict]:
    """Stories from `since` that carry a topic's net of tags, or that the model finds read like its stories (`alike`,
    from near()), but that its words don't match and no list holds yet: one per event, newest first, each with the
    topics to check it for (`for`) and, for the model's finds, the story each reads like (`like`). A tracked bill joins
    only where listed."""
    held = LEFT_OUT | {u for urls in ADDED.values() for u in urls}
    alike = alike or {}
    out = []
    for c in sorted(cards, key=lambda c: c["date"], reverse=True):
        if not _open(c, since, held):
            continue
        tags = set(c.get("tags") or [])
        like = alike.get(c["url"], {})
        found = [slug for slug, t in TOPICS.items()
                 if (any(n <= tags for n in t.get("net", ())) or slug in like) and not matches(slug, c)]
        if found:
            out.append({**c, "for": found, "like": {s: like[s] for s in found if s in like}})
    return out


def unfollowed(cards: list[dict], since: str = "") -> list[dict]:
    """Stories from `since` that no topic follows and no suggested storyline holds, the most-carried first: where the
    daily job looks for new storylines (NEW_STORYLINES)."""
    held = {u for urls in NEW_STORYLINES.values() for u in urls}
    out = [c for c in cards if _open(c, since, held) and not any(matches(s, c) for s in TOPICS)]
    return sorted(out, key=lambda c: (len(c.get("also") or []), c["date"]), reverse=True)


# New storylines (owner, 6 Dec 2026): a run of stories counts as a storyline only past 5 linking points. The local
# story model joins two unfollowed stories when they read at least STORY_NEAR alike; a group of STORY_MIN or more on
# at least STORY_DAYS days is suggested. A group over STORY_MAX is a broad theme the joins chained, not one storyline.
# 0.82 was set on the stories of 6 Sep-6 Dec 2026: it found the Korean exam cheating, Google's AI in schools and
# OpenAI's safety firings groups, each whole, and nothing chained past 35.
STORY_NEAR, STORY_MIN, STORY_DAYS, STORY_MAX = 0.82, 6, 2, 60


def storylines(cards: list[dict], since: str = "", encode=None) -> list[list[dict]]:
    """Groups of STORY_MIN or more unfollowed stories from `since` that read alike (the local story model), each oldest
    first, the most recently active group first: where the daily job finds new storylines. [] without the model.
    `encode` (texts -> unit vectors) is for tests."""
    if encode is None:
        from . import embed
        if not embed.available():
            return []
        encode = embed.encode
    from . import embed
    import numpy as np
    rest = unfollowed(cards, since)
    if len(rest) < STORY_MIN:
        return []
    vecs = np.asarray(encode([embed.story_text(c["title"], c.get("summary") or "") for c in rest]))
    alike = vecs @ vecs.T
    root = list(range(len(rest)))

    def find(i: int) -> int:
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i
    for a, b in zip(*np.nonzero(np.triu(alike, 1) >= STORY_NEAR)):
        root[find(int(a))] = find(int(b))
    groups: dict[int, list[dict]] = {}
    for i, c in enumerate(rest):
        groups.setdefault(find(i), []).append(c)
    out = [sorted(g, key=lambda c: c["date"]) for g in groups.values()
           if STORY_MIN <= len(g) <= STORY_MAX and len({c["date"] for c in g}) >= STORY_DAYS]
    return sorted(out, key=lambda g: (g[-1]["date"], len(g)), reverse=True)


def note(base: str, branch: str) -> tuple[str, str, str] | None:
    """The project inbox's note for a topics/<day> branch: each story it adds to a topic, each new storyline it
    suggests, and the stories it left out; None when it adds nothing. `base` is main's copy of this file."""
    from . import approve
    had = approve.lists_in(base, ("ADDED", "LEFT_OUT", "NEW_STORYLINES"))
    rows = [(TOPICS[slug]["name"], why, u) for slug, urls in ADDED.items() for u, why in urls.items() if u not in had["ADDED"]]
    rows += [(f"New topic? {name}", why, u) for name, urls in NEW_STORYLINES.items() for u, why in urls.items()
             if u not in had["NEW_STORYLINES"]]
    dropped = [u for u in LEFT_OUT if u not in had["LEFT_OUT"]]
    if not rows and not dropped:
        return None
    return approve.note("Follow the story", "stories" if len(rows) != 1 else "story", branch,
                        ("Topic", "Why it belongs", "Source"), rows, dropped)


def _logo(card: dict) -> dict | None:
    lg = card.get("logo")
    return {k: lg[k] for k in ("name", "hex", "path")} if lg and lg.get("path") else None


def events(slug: str, cards: list[dict]) -> list[dict]:
    """The topic's events, oldest first: each matching story (with how many outlets carried it and the brand it
    names), and each stage of its tracked bills as an official record (with its place's flag). The few biggest
    milestones are its key moments (see KEY)."""
    out = []
    for c in cards:
        if not matches(slug, c):
            continue
        if c.get("lifecycle"):
            life = c["lifecycle"]
            name = c["title"].split(": ", 1)[-1]
            out += [{"date": s["date"], "title": f"{name}: {s['label']}", "url": life["url"],
                     "source": life["source"], "outlets": 1, "official": True, "bill": c["bill"], "stage": s["stage"],
                     "flag": countries.flag(c["bill"].split("-")[0])}
                    for s in life["steps"] if s.get("date")]
            continue
        out.append({"date": c["date"], "title": c["title"].strip(), "url": c["url"], "source": c["source"],
                    "outlets": 1 + len({a["source"] for a in c.get("also") or []} - {c["source"]}),
                    "official": False, "logo": _logo(c), "tags": c.get("tags") or [], "category": c["category"],
                    "summary": ADDED.get(slug, {}).get(c["url"]) or c.get("summary") or ""})
    out.sort(key=lambda e: (e["date"], not e["official"]))
    big = len(out) > SMALL
    for i, e in enumerate(out):  # a milestone gets a card; the rest fold into "+N more" between them
        e["milestone"] = not big or e["official"] or e["outlets"] > 1 or i in (0, len(out) - 1)
    # key moments: each bill's furthest stage past its introduction (the latest two), then the stories most
    # outlets carried
    furthest = {}
    for e in out:
        if e["official"] and e["stage"] != "introduced":
            furthest[e["bill"]] = e
    key = sorted(furthest.values(), key=lambda e: e["date"])[-KEY_OFFICIAL:]
    news = sorted((e for e in out if not e["official"]), key=lambda e: (e["outlets"], e["date"]), reverse=True)
    key += news[:KEY - len(key)]
    for e in key:
        e["key"] = e["milestone"] = True
    # the story's beats, told one at a time at the top of the page: how it started, its key moments, where it stands
    for e in (out[:1] + key + out[-1:]) if out else ():
        e["beat"] = True
        if not e["official"]:
            e["line"] = _line(e["title"], e["summary"])
    for e in out:
        e.pop("tags", None), e.pop("category", None), e.pop("summary", None)
    return out


def _line(title: str, summary: str) -> str:
    """A beat's one sentence: the first of the publisher's own summary (or our English note), unless it only repeats
    the headline."""
    s = re.split(r"(?<=[.!?])(?<!\.[A-Z]\.)(?<!\b[A-Z]\.)(?<!Mr\.)(?<!Ms\.)(?<!Dr\.)(?<!St\.)\s+(?=[A-Z\"“‘'])", " ".join(summary.split()), maxsplit=1)[0].strip()
    if len(s) < 25 or len(s) > 260:
        return ""
    words = lambda t: set(re.findall(r"\w+", t.lower()))
    return "" if len(words(s) - words(title)) < 4 else s


def trend(ev: list[dict], today: date) -> int:
    """How much the topic is in the news now (see TREND_DAYS)."""
    since, hot = ((today - timedelta(days=d)).isoformat() for d in (TREND_DAYS, HOT_DAYS))
    return sum(e["outlets"] * (3 if e["date"] >= hot else 1) for e in ev if e["date"] >= since)


def path(slug: str) -> str:
    return f"topics/{slug}/"


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%b %Y')}"


def _logo_svg(lg: dict) -> str:
    return (f'<span class="logo" title="{escape(lg["name"])}"><svg viewBox="0 0 24 24" aria-hidden="true">'
            f'<path fill="#{escape(lg["hex"].lstrip("#"))}" d="{escape(lg["path"])}"/></svg></span>')


def _badges(slug: str, ev: list[dict]) -> str:
    """The topic's flags, then the logos its stories name most."""
    flags = list(dict.fromkeys([countries.flag(f) for f in LOOK[slug]]
                               + [e["flag"] for e in ev if e.get("flag")]))
    count: dict[str, list] = {}
    for e in ev:
        if e.get("logo"):
            count.setdefault(e["logo"]["name"], [0, e["logo"]])[0] += 1
    logos = [lg for n, lg in sorted(count.values(), key=lambda x: -x[0])[:LOGOS] if n >= LOGO_MIN]
    return ("".join(f'<img class="flag" src="flags/{f}" alt="">' for f in flags)
            + "".join(_logo_svg(lg) for lg in logos))


def _photo(slug: str) -> str:
    return f'<img class="photo" src="photos/cartoons/{slug}.svg" alt="" loading="lazy">'


TIMELINE_JS = r"""<script>
(() => {
  const tl = document.getElementById("timeline"), moments = document.getElementById("moments");
  const fmt = (d, o) => new Date(d.slice(0, 10) + "T00:00:00Z").toLocaleDateString(undefined, {...o, timeZone: "UTC"});
  const day = d => fmt(d, {day: "numeric", month: "short"}), full = d => fmt(d, {day: "numeric", month: "short", year: "numeric"});
  const el = (tag, cls, text) => { const e = document.createElement(tag); if(cls) e.className = cls; if(text != null) e.textContent = text; return e; };
  const link = (e, cls) => { const a = el("a", cls, e.title); a.href = e.url; a.rel = "noopener"; return a; };
  const lane = e => el("span", "lane", e.official ? "Official record" : "In the news");
  const meta = e => el("div", "meta", e.source + (e.outlets > 1 ? " · " + e.outlets + " outlets" : ""));
  const icon = e => {
    if(e.flag) { const i = el("img", "flag"); i.src = "flags/" + e.flag; i.alt = ""; return i; }
    if(!e.logo) return null;
    const s = el("span", "logo"); s.title = e.logo.name;
    s.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path></path></svg>';
    const p = s.querySelector("path"); p.setAttribute("fill", "#" + e.logo.hex.replace("#", "")); p.setAttribute("d", e.logo.path);
    return s;
  };
  const card = (e, side) => {
    const li = el("li", "ev " + side + (e.official ? " official" : " news") + (e.outlets > 1 ? " wide" : "") + (e.key ? " key" : ""));
    const box = el("div", "box"), top = el("div", "top"), ic = icon(e);
    top.append(el("span", "when", day(e.date)), lane(e)); if(ic) top.append(ic);
    const txt = el("div", "txt"); txt.append(top, link(e), meta(e)); box.append(txt);
    li.append(el("span", "dot"), box);
    return li;
  };
  const more = list => {
    const li = el("li", "more"), b = el("button", "", "+" + list.length + (list.length === 1 ? " more story" : " more stories"));
    b.type = "button"; b.setAttribute("aria-expanded", "false");
    const ul = el("ul"); ul.hidden = true;
    list.forEach(e => { const r = el("li"); r.append(el("span", "when", day(e.date)), link(e), el("span", "src", e.source)); ul.append(r); });
    b.addEventListener("click", () => { ul.hidden = !ul.hidden; b.setAttribute("aria-expanded", String(!ul.hidden)); });
    li.append(b, ul); return li;
  };
  fetch(tl.dataset.src, {cache: "no-cache"}).then(r => r.ok ? r.json() : Promise.reject(r.status)).then(list => {
    tl.replaceChildren();
    if(!list.length) return tl.append(el("p", "meta", "Nothing yet."));
    if(window.tellStory) window.tellStory(list);
    let ol = null, n = 0, folded = [];
    const flush = () => { if(folded.length) ol.append(more(folded)); folded = []; };
    list.forEach(e => {
      const year = e.date.slice(0, 4);
      if(!ol || ol.dataset.year !== year) {  // a chapter a year, its number kept in view beside it
        if(ol) flush();
        const ch = el("section", "chapter"), yr = el("div", "yr");
        yr.append(el("span", "", year));
        ol = el("ol", "timeline"); ol.dataset.year = year;
        ch.append(yr, ol); tl.append(ch);
      }
      if(!e.milestone) return folded.push(e);
      flush();
      ol.append(card(e, n++ % 2 ? "right" : "left"));  // either side of the line in turn; the colour tells which kind
    });
    flush();
    const now = el("li", "now"); now.append(el("span", "", "Now")); ol.append(now);
  }).catch(() => tl.querySelector(".ssr-list") || tl.replaceChildren(el("p", "meta", "Couldn't load the timeline. Try reloading the page.")));
})();
</script>"""


_WORDS = ["", "", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"]
SAY = "say"  # a beat's spoken clip: topics/<slug>/say/<clip>.mp3 (topic-voice), named after its words


def _gap(a: str, b: str) -> str:
    """How long after the last beat, in words (the card's cue uses the same, in STORY_JS)."""
    d = (date.fromisoformat(b) - date.fromisoformat(a)).days
    n = lambda k, unit: f"a {unit} later" if k == 1 else f"{(_WORDS[k] if k < len(_WORDS) else str(k)).lower()} {unit}s later"
    return ("the same day" if d == 0 else "the next day" if d == 1 else n(d, "day") if d < 7 else "a week later"
            if d < 14 else n(round(d / 7), "week") if d < 30 else n(round(d / 30.4), "month") if d < 365
            else n(round(d / 365), "year"))


def tell(name: str, ev: list[dict]) -> None:
    """What the voice says for each beat, like a presenter telling the story rather than reading the card: how it
    started, how each moment followed the last, where it stands. Fixed phrases joining the headline and the
    publisher's own sentence, credited to them ("As TechCrunch put it"); never a count of outlets, never words of
    ours about the people in it. Sets each beat's `say` and its clip's name."""
    from . import audio
    beats = [e for e in ev if e.get("beat")]
    if len(beats) < 2:
        return
    news = [e for e in beats[1:-1] if not e["official"]]
    loudest = max(news, key=lambda e: e["outlets"]) if news else None
    grew, more = iter(("it got bigger.", "it grew again.", "it kept growing.")), iter(("there was more.", "came the next turn.", "another part came out."))
    for i, e in enumerate(beats):
        when = date.fromisoformat(e["date"])
        on = f"{when:%A} the {audio._nth(when)} of {when:%B}"
        gap = _gap(beats[i - 1]["date"], e["date"]) if i else ""
        if i == 0:
            lead = f"Here's the story so far of {name}. It started on {on}."
        elif i == len(beats) - 1:
            lead = f"And the latest, {gap}."
        elif e is loudest and e["outlets"] > 1:
            lead = f"Then came the biggest moment, {gap}."
        elif e["official"]:
            lead = f"{gap[0].upper() + gap[1:]}, it reached the official record."
        elif e["outlets"] > beats[i - 1]["outlets"]:
            lead = f"{gap[0].upper() + gap[1:]}, {next(grew, 'it grew again.')}"
        else:
            lead = f"{gap[0].upper() + gap[1:]}, {next(more, 'there was more.')}"
        head = e["title"].strip()
        head = head if head.endswith((".", "?", "!")) else head + "."
        if e["official"]:
            body = f"{head} That's from {e['source']}."
        elif e.get("line"):
            body = f"{head} As {e['source']} put it: {e['line']}"
        else:
            body = f"{head} That's according to {e['source']}."
        tail = " That's the story so far. Every report is on the timeline below." if i == len(beats) - 1 else ""
        said = re.sub(r"\b[A-Z]{5,}\b", lambda m: m[0].title(), f"{lead} {body}{tail}")  # NVIDIA as a word, not letters
        e["say"] = audio._clean(said)
        e["clip"] = hashlib.sha1(e["say"].encode()).hexdigest()[:12] + ".mp3"


def speak(site: Path, cache: Path, log=print) -> int:
    """Each topic's beat clips into site/topics/<slug>/say/, read by the daily listen's offline voice (audio.speak):
    a clip already in `cache` (kept between runs) is copied, a new one spoken once, and clips no beat uses any more
    leave the cache. Without the voice (a quick run) only the kept ones are copied; a beat without its clip falls back
    to the browser's voice on the page. Returns how many were spoken."""
    from . import audio
    voice, spoken, used = audio._voice(), 0, set()
    if voice is None:
        log("topic-voice: no voice (pip install piper-tts lameenc, and audio.VOICE); copying the kept clips only")
    cache.mkdir(parents=True, exist_ok=True)
    for f in sorted((site / "topics").glob("*/events.json")):
        for e in json.loads(f.read_text(encoding="utf-8")):
            if not e.get("clip"):
                continue
            used.add(e["clip"])
            kept = cache / e["clip"]
            if not kept.exists() and voice is not None:
                kept.write_bytes(audio.speak(e["say"], voice))
                spoken += 1
            if kept.exists():
                (f.parent / SAY).mkdir(exist_ok=True)
                shutil.copyfile(kept, f.parent / SAY / e["clip"])
    for old in cache.glob("*.mp3"):
        if old.name not in used:
            old.unlink()
    return spoken


# The YouTube icon on the story bar's video button
_ICON = {
    "YouTube": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.930 24 12 24 12s0-3.930-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg>',
}
# A topic's video on YouTube (owner, 5 Dec 2026: YouTube only), with the day it was made: the bar dates the video, and
# STORY_JS counts the moments after that day ("2 new moments since the video") and marks the first one on its card.
VIDEOS = {
    "nvidia-huang-scandal": ("2026-11-16", "https://youtu.be/6HKMCG5LMDQ"),
    "ai-ipos": ("2026-11-18", "https://youtu.be/ebv9MWlzIFU"),
    "nvidia-chips-china": ("2026-11-21", "https://youtu.be/89V9sdaa8r4"),
    "always-on-agents": ("2026-11-24", "https://youtu.be/yLg5AfYQ7UA"),
    "data-centre-backlash": ("2026-11-28", "https://youtu.be/xBDx2VdNiuI"),
    "ai-human-control": ("2026-12-02", "https://youtu.be/R98BlSqRKMI"),
    "ai-encryption": ("2026-12-04", "https://youtu.be/ONeAVElCEHg"),
}


def _posts(slug):
    if slug not in VIDEOS:
        return ""
    made, url = VIDEOS[slug]
    d = date.fromisoformat(made)
    return (f'<div class="st-posts" data-made="{made}"><span>Watch the video, made {d.day} {d:%b}</span>'
            f'<a href="{url}" target="_blank" rel="noopener" aria-label="Watch on YouTube" title="Watch on YouTube">'
            f'{_ICON["YouTube"]}</a><button type="button" class="st-since" hidden></button></div>')


STORY_HTML = (
    '<section class="story" id="moments" hidden aria-label="The story so far">'
    '<div class="st-head"><h2>The story so far</h2><!--posts--><div class="st-ctl">'
    '<button type="button" class="st-prev" aria-label="Previous moment">Back</button>'
    '<button type="button" class="st-play">Play the story</button>'
    '<button type="button" class="st-next" aria-label="Next moment">Next</button>'
    '<button type="button" class="st-say" aria-pressed="false">Listen</button></div></div>'
    '<figure class="st-loud"><div class="st-chart"></div><figcaption class="st-note"></figcaption></figure>'
    '<div class="st-stage" tabindex="0" aria-live="polite"><article class="st-card"></article>'
    '<div class="st-bar"><span></span></div></div></section>\n')

# The story told a beat at a time: a thin line of how loud it got (reports a day, or a week for long stories) with the
# beats as dots, and a card per beat. Play steps through on its own; Listen tells it in the daily listen's offline
# voice (tell, speak), or the browser's own if a clip is missing. The words joining the beats are fixed phrases.
STORY_JS = r"""<script>
window.tellStory = list => {
  const box = document.getElementById("moments"), beats = list.filter(e => e.beat);
  if(beats.length < 2) return;
  const $ = s => box.querySelector(s), el = (tag, cls, text) => { const e = document.createElement(tag); if(cls) e.className = cls; if(text != null) e.textContent = text; return e; };
  const D = d => new Date(d.slice(0, 10) + "T00:00:00Z"), DAY = 864e5;
  const fmt = (d, o) => D(d).toLocaleDateString(undefined, {...o, timeZone: "UTC"});
  const full = d => fmt(d, {day: "numeric", month: "long", year: "numeric"}), short = d => fmt(d, {day: "numeric", month: "short"});
  const WORDS = ["", "", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"];
  const n = (k, unit) => k === 1 ? "A " + unit + " later" : (WORDS[k] || k) + " " + unit + "s later";
  const gap = (a, b) => {
    const d = Math.round((D(b) - D(a)) / DAY);
    return d === 0 ? "The same day" : d === 1 ? "The next day" : d < 7 ? n(d, "day") : d < 14 ? "A week later"
      : d < 30 ? n(Math.round(d / 7), "week") : d < 365 ? n(Math.round(d / 30.4), "month") : n(Math.round(d / 365), "year");
  };
  const loudest = beats.slice(1, -1).reduce((m, e) => !e.official && (!m || e.outlets > m.outlets) ? e : m, null);
  const cue = (e, i) => {
    const g = i ? gap(beats[i - 1].date, e.date) : "", low = g.charAt(0).toLowerCase() + g.slice(1);
    if(!i) return "How it started";
    if(i === beats.length - 1) return "Where it stands now, " + low;
    if(e === loudest && e.outlets > 1) return "The biggest moment, " + low;
    if(e.official) return "On the record, " + low;
    return g;
  };
  // how loud it got: every event's outlets, by day (by week for a story over three months)
  const t0 = +D(list[0].date), t1 = Math.max(+D(list[list.length - 1].date), t0 + DAY), weekly = (t1 - t0) / DAY > 90;
  const bin = d => Math.floor((D(d) - t0) / DAY / (weekly ? 7 : 1)), nb = bin(new Date(t1).toISOString()) + 1;
  const vol = new Array(nb).fill(0); list.forEach(e => vol[bin(e.date)] += e.outlets);
  const peak = vol.indexOf(Math.max(...vol));
  $(".st-note").textContent = "How loud it got: reports " + (weekly ? "each week" : "each day") + ", every outlet counted once. "
    + "The dots are the moments below; tap one.";
  let at = 0, timer = null, playing = false;
  const chart = $(".st-chart");
  const draw = () => {
    const W = chart.clientWidth || 600, H = 120, L = 6, R = 6, T = 22, B = 22;
    const x = i => L + (nb > 1 ? i / (nb - 1) : .5) * (W - L - R), top = Math.max(...vol), y = v => T + (1 - v / top) * (H - T - B);
    const NS = "http://www.w3.org/2000/svg", mk = (tag, a) => { const e = document.createElementNS(NS, tag); for(const k in a) e.setAttribute(k, a[k]); return e; };
    const svg = mk("svg", {width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "How many reports each " + (weekly ? "week" : "day")});
    const pts = vol.map((v, i) => [x(i), y(v)]);
    svg.append(mk("line", {x1: L, x2: W - R, y1: H - B, y2: H - B, class: "ax"}));
    svg.append(mk("path", {d: "M" + pts.map(p => p.join(",")).join("L") + `L${x(nb - 1)},${H - B}L${x(0)},${H - B}Z`, class: "area"}));
    svg.append(mk("path", {d: "M" + pts.map(p => p.join(",")).join("L"), class: "ln"}));
    const lab = (t, xx, yy, anchor, cls) => { const e = mk("text", {x: xx, y: yy, "text-anchor": anchor, class: cls || "lb"}); e.textContent = t; svg.append(e); };
    lab(short(list[0].date), L, H - 6, "start"); lab(short(list[list.length - 1].date), W - R, H - 6, "end");
    const px = x(peak), pa = px < 90 ? "start" : px > W - 90 ? "end" : "middle";
    lab(vol[peak] + " reports" + (weekly ? " in the week of " : " on ") + short(new Date(+t0 + peak * DAY * (weekly ? 7 : 1)).toISOString()), px, T - 8, pa, "lb pk");
    beats.forEach((e, i) => {
      const g = mk("g", {class: "bt" + (i === at ? " on" : ""), tabindex: 0, role: "button", "aria-label": cue(e, i) + ", " + full(e.date)});
      const same = beats.filter(o => bin(o.date) === bin(e.date)), k = same.length - 1 - same.indexOf(e);
      const cx = x(bin(e.date)) - k * 13, cy = y(vol[bin(e.date)]) + k * 4;  // beats on one day fan out to the left
      if(i === at) g.append(mk("line", {x1: cx, x2: cx, y1: cy, y2: H - B, class: "drop"}));
      g.append(mk("circle", {cx, cy, r: 14, class: "hit"}), mk("circle", {cx, cy, r: i === at ? 6 : 4.5, class: "dot"}));
      g.addEventListener("click", () => { stop(); go(i); });
      g.addEventListener("keydown", k => { if(k.key === "Enter" || k.key === " ") { k.preventDefault(); stop(); go(i); } });
      svg.append(g);
    });
    chart.replaceChildren(svg);
  };
  // the card
  const logo = e => {
    if(!e.logo) return null;
    const s = el("span", "logo"); s.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path></path></svg>';
    const p = s.querySelector("path"); p.setAttribute("fill", "#" + e.logo.hex.replace("#", "")); p.setAttribute("d", e.logo.path);
    return s;
  };
  const card = $(".st-card");
  const show = () => {
    const e = beats[at], c = el("article", "st-card");
    const top = el("p", "st-cue"); top.append(el("span", "", cue(e, at)), el("span", "st-when", full(e.date)));
    if(at === after) top.append(el("span", "st-after", "After the video"));
    c.append(top, el("h3", "", e.title));
    if(e.line) c.append(el("p", "st-line", e.line));
    const src = el("div", "st-src"), lg = logo(e); if(lg) src.append(lg);
    src.append(el("span", "", (e.official ? "From " : "Reported by ") + e.source + (e.outlets > 1 ? " and " + (e.outlets - 1) + " more outlet" + (e.outlets > 2 ? "s" : "") : "")));
    const a = el("a", "st-read", "Read the report"); a.href = e.url; a.rel = "noopener"; a.target = "_blank";
    src.append(a); c.append(src);
    const old = box.querySelector(".st-card"); old.replaceWith(c);
    $(".st-prev").disabled = at === 0; $(".st-next").disabled = at === beats.length - 1;
    draw();
  };
  const go = i => { at = Math.max(0, Math.min(beats.length - 1, i)); show(); };
  // Play and Listen
  const bar = $(".st-bar span"), play = $(".st-play"), say = $(".st-say");
  const synth = window.speechSynthesis;
  const voice = () => { const v = (synth && synth.getVoices() || []).filter(v => v.localService && /^en/i.test(v.lang));
    return v.find(v => /en-GB/i.test(v.lang)) || v[0] || null; };
  let listen = false;
  let clip = null;
  const stop = () => { playing = false; clearTimeout(timer); if(synth) synth.cancel(); if(clip) clip.pause(); bar.style.transition = "none"; bar.style.width = "0";
    play.textContent = at === beats.length - 1 ? "Play again" : "Play the story"; play.setAttribute("aria-pressed", "false"); };
  const step = () => {
    if(!playing) return;
    const next = () => { if(!playing) return; if(at === beats.length - 1) return stop(); go(at + 1); step(); };
    bar.style.transition = "none"; bar.style.width = "0"; void bar.offsetWidth;
    if(listen) {
      const e = beats[at], done = () => { timer = setTimeout(next, 600); };
      let fell = false;
      const browser = () => {  // no clip (a build without the voice): the browser's own, same words
        if(fell) return; fell = true;
        if(!synth) return done();
        const u = new SpeechSynthesisUtterance(e.say || e.title), v = voice(); if(v) u.voice = v;
        u.onend = done; synth.cancel(); synth.speak(u);
      };
      if(clip) clip.pause();
      if(!e.clip) return browser();
      clip = new Audio(document.getElementById("timeline").dataset.src.replace(/events\.json$/, "say/") + e.clip); clip.onended = done; clip.onerror = browser;
      clip.ontimeupdate = () => { if(clip.duration) bar.style.width = (100 * clip.currentTime / clip.duration) + "%"; };
      clip.play().catch(browser);
    } else {
      const ms = 6500 + (beats[at].line ? 2500 : 0);
      bar.style.transition = `width ${ms}ms linear`; bar.style.width = "100%"; timer = setTimeout(next, ms);
    }
  };
  play.addEventListener("click", () => {
    if(playing) return stop();
    if(at === beats.length - 1) go(0);
    playing = true; play.textContent = "Pause"; play.setAttribute("aria-pressed", "true"); step();
  });
  say.addEventListener("click", () => {
    listen = !listen; say.setAttribute("aria-pressed", String(listen)); say.textContent = listen ? "Listening" : "Listen";
    if(playing) { clearTimeout(timer); if(synth) synth.cancel(); if(clip) clip.pause(); step(); }
    else if(listen) { playing = true; play.textContent = "Pause"; play.setAttribute("aria-pressed", "true"); step(); }
  });
  $(".st-prev").addEventListener("click", () => { stop(); go(at - 1); });
  $(".st-next").addEventListener("click", () => { stop(); go(at + 1); });
  const stage = $(".st-stage");
  stage.addEventListener("keydown", k => { if(k.key === "ArrowLeft") { stop(); go(at - 1); } if(k.key === "ArrowRight") { stop(); go(at + 1); } });
  let sx = null;
  stage.addEventListener("pointerdown", p => { sx = p.clientX; });
  stage.addEventListener("pointerup", p => { if(sx == null) return; const dx = p.clientX - sx; sx = null;
    if(Math.abs(dx) > 45) { stop(); go(at + (dx < 0 ? 1 : -1)); } });
  // the video: moments after the day it was made
  const posts = $(".st-posts"), made = posts && posts.dataset.made;
  const after = made ? beats.findIndex(e => e.date.slice(0, 10) > made) : -1;
  if(after >= 0) {
    const k = beats.length - after, since = $(".st-since");
    since.textContent = (k === 1 ? "1 new moment" : k + " new moments") + " since the video";
    since.hidden = false; since.addEventListener("click", () => { stop(); go(after); });
  }
  box.hidden = false;
  show();
  new ResizeObserver(draw).observe(chart);
};
</script>"""


CARDS_JS = r"""<script>
fetch("/topics/latest.json", {cache: "no-cache"}).then(r => r.ok ? r.json() : Promise.reject(r.status)).then(d => {
  document.querySelectorAll(".topics .last").forEach(box => {
    const e = d[box.dataset.slug]; if(e) box.querySelector(".lt").textContent = e.title;
  });
}).catch(() => {});
</script>"""


def build(conn, cards: list[dict], out: Path, today: date) -> list[str]:
    """Write topics/ (a picture card per topic, the most in the news first) and each topic's page: its picture and its timeline, from its
    events.json. Returns the pages' paths."""
    parts = pages.frame(conn, len(cards))
    (out / "flags").mkdir(exist_ok=True)
    quiet = (today - timedelta(days=QUIET_DAYS)).isoformat()
    blocks: list[dict] = []
    paths: list[str] = []
    for slug, t in TOPICS.items():
        ev = events(slug, cards)
        for f in {countries.flag(f) for f in LOOK[slug]} | {e["flag"] for e in ev if e.get("flag")}:
            shutil.copy(countries.FLAGS / f, out / "flags" / f)
        latest = ev[-1]["date"] if ev else ""
        done = latest < quiet
        p = path(slug)
        (out / p).mkdir(parents=True, exist_ok=True)
        tell(t["name"], ev)
        (out / p / "events.json").write_text(json.dumps(ev, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        badges = _badges(slug, ev)
        status = '<span class="done">Concluded</span>' if done else ""
        related = " · ".join(f'<a href="/{path(r)}">{escape(TOPICS[r]["name"])}</a>' for r in t.get("related", ()))
        body = (f'<div class="tp">\n<div class="topic-hero">{_photo(slug)}<div class="over"><span class="kind">'
                f'{escape(t["kind"])}</span>{status}<h1>{escape(t["name"])}</h1><p class="what">{escape(t["what"])}</p>'
                f'<div class="badges">{badges}</div></div></div>\n'
                + STORY_HTML.replace("<!--posts-->", _posts(slug)) +
                '<!--tree-->'  # the story across the site's features (story_tree.py, once they are built)
                '<h2>How it unfolded</h2>\n'
                + ('<p class="legend"><span class="lg official">Official record</span>'
                   '<span class="lg news">In the news</span></p>\n' if any(e["official"] for e in ev) else "")
                + f'<div class="chapters" id="timeline" data-src="/{p}events.json">'
                + (f'<ul class="ssr-list">{seo.items(seo.newest(ev, 40))}</ul>' if ev else '<p class="meta">Loading…</p>')
                + '</div>\n'  # its newest events in the HTML for search engines (seo.py); the timeline replaces them
                + (f'<p class="related">Related: {related}</p>\n' if related else "")
                + f'</div>\n{STORY_JS}\n{TIMELINE_JS}')
        data = {"@context": "https://schema.org", "@type": "CollectionPage", "name": t["name"],
                "description": t["what"], "url": f"{rss.SITE}{p}"}
        image = f"og/topics/{slug}.png"  # the link preview: the topic and its one line (aipulse/og_cards.py)
        og_cards.draw(out / image, "Follow the story", og_cards.TOPIC, t["name"], t["what"],
                      f"projectaipulse.com/{p.rstrip('/')}")
        (out / p / "index.html").write_text(
            pages.page(f"{t['name']} · Pulse Central", t["what"], p, body, data, parts, ("/topics/", "All topics"),
                       image=image), encoding="utf-8")
        paths.append(p)
        flags = sorted({countries.flag(f) for f in LOOK[slug]} | {e["flag"] for e in ev if e.get("flag")})
        blocks.append({"slug": slug, "done": done, "latest": latest, "badges": badges, "score": trend(ev, today),
                       "flags": flags,
                       "hot": latest >= (today - timedelta(days=HOT_DAYS)).isoformat(),
                       "updated": latest >= (today - timedelta(days=UPDATED_DAYS)).isoformat(),
                       "last": {k: ev[-1][k] for k in ("title", "source", "date")} if ev else None})
    blocks.sort(key=lambda b: b["latest"], reverse=True)
    blocks.sort(key=lambda b: (b["done"], -b["score"]))  # in the news most first (newest first on a tie), concluded last
    for old, new in MOVED.items():  # old topic addresses send readers on (not in the sitemap)
        (out / path(old)).mkdir(parents=True, exist_ok=True)
        (out / path(old) / "index.html").write_text(
            f'<!doctype html><meta charset="utf-8"><title>Moved · Pulse Central</title><link rel="canonical" '
            f'href="https://projectaipulse.com/{path(new)}"><meta name="robots" content="noindex">'
            f'<meta http-equiv="refresh" content="0; url=/{path(new)}"><p><a href="/{path(new)}">This page has moved.</a></p>',
            encoding="utf-8")
    # each topic's newest event, the outlet's own headline, for its card to load in the reader's browser
    (out / "topics" / "latest.json").write_text(json.dumps({b["slug"]: b["last"] for b in blocks if b["last"]},
                                                           separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    # the front page's "Follow the story" strip: the FRONT topics most in the news (index.html, loadTopics)
    (out / "topics" / "front.json").write_text(json.dumps([
        {"href": f"/{path(b['slug'])}", "name": TOPICS[b["slug"]]["name"], "kind": TOPICS[b["slug"]]["kind"],
         "photo": [f"cartoons/{b['slug']}.svg", ""],
         "flags": b["flags"], "updated": b["updated"], **b["last"]}
        for b in blocks if not b["done"] and b["last"]][:FRONT], separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8")
    cards_html = []
    for i, b in enumerate(blocks):
        t = TOPICS[b["slug"]]
        tag = ('<span class="done">Concluded</span>' if b["done"] else
               '<span class="done hot">Trending</span>' if i < TRENDING and b["hot"] else "")
        cards_html.append(
            f'<a href="/{path(b["slug"])}"><span class="pic">{_photo(b["slug"])}{tag}'
            f'<span class="badges">{b["badges"]}</span></span><span class="txt">'
            f'<span class="kind">{escape(t["kind"])}</span><b>{escape(t["name"])}</b>'
            + (f'<span class="last" data-slug="{b["slug"]}"><span class="lt"></span>'
               f'<span class="meta">{"<span class=upd>Updated</span>" if b["updated"] else ""}{_day(b["latest"])}</span>'
               '</span>' if b["latest"] else "")
            + "</span></a>")
    what = "Pick a topic to see how it unfolded, from the first report to today, with laws and news on one timeline."
    body = ('<div class="ti">\n' + pages.band("all", "M3 12h18M7 12v.01M12 12v.01M17 12v.01M7 8V5M12 16v3M17 8V5",
                                              "photos/cartoons/pages/topics.svg", "Follow the story",
                                              "How did the biggest AI stories unfold?", escape(what))
            + f'<div class="topics">{"".join(cards_html)}</div>\n</div>\n{CARDS_JS}\n')
    data = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Topics", "description": what,
            "url": f"{rss.SITE}topics/"}
    (out / "topics" / "index.html").write_text(
        pages.page("Topics · Pulse Central", what, "topics/", body, data, parts, ("/", "Back to Pulse Central")), encoding="utf-8")
    return ["topics/", *paths]
