"""AI money, first built as Who owns a piece of whom (who-owns-a-piece-of-whom/, the address kept): the big money in
AI month by month, the deals where it comes back and every $1B+ deal (ai_money.py), around the stakes grid: the big
companies with money in the AI labs, as a grid of
investors (rows) by labs (columns), a box per deal. Every deal was checked by hand against the story that reported it,
and only done deals are kept: talks, reported plans and rounds where the story says it isn't known whether the money
bought a share are left out. Amounts are as each story gives them, never added up; "up to" marks money promised and
paid in stages. Linked from Industry's strip.
"""
from __future__ import annotations

import re
from datetime import date
from html import escape
from pathlib import Path

from . import ai_money, infra_watch, pages, rss

PATH = "who-owns-a-piece-of-whom/"
# the labs, as columns, in this order
LABS = ["OpenAI", "Anthropic", "xAI", "Mistral", "SSI", "Thinking Machines", "Sarvam", "MiniMax"]
# (investor, lab, what the story says it put in or holds, month, paid in full? (False: "up to", promised in stages),
#  the story's URL)
DEALS = [
    ("Microsoft", "OpenAI", "27% stake", "Oct 2025", True,
     "https://the-decoder.com/openai-restructures-under-new-foundation-microsoft-takes-27-percent-stake/"),
    ("Microsoft", "Anthropic", "Up to $15B, with Nvidia", "Nov 2025", False,
     "https://siliconangle.com/2025/11/18/nvidia-microsoft-invest-15b-anthropic-part-new-cloud-partnership/"),
    ("Amazon", "OpenAI", "Up to $50B", "Feb 2026", False,
     "https://the-decoder.com/openais-up-to-110-billion-raise-lines-up-almost-exactly-with-the-111-billion-it-just-added-to-its-cash-burn-forecast/"),
    ("Amazon", "Anthropic", "Up to $25B", "Apr 2026", False,
     "https://siliconangle.com/2026/04/20/amazon-invest-25b-anthropic-part-expanded-cloud-partnership/"),
    ("Google", "Anthropic", "Up to $40B", "Apr 2026", False,
     "https://techcrunch.com/2026/04/24/google-to-invest-up-to-40b-in-anthropic-in-cash-and-compute/"),
    ("Nvidia", "OpenAI", "$30B", "Feb 2026", True,
     "https://techcrunch.com/2026/02/27/openai-raises-110b-in-one-of-the-largest-private-funding-rounds-in-history/"),
    ("Nvidia", "Anthropic", "Up to $15B, with Microsoft", "Nov 2025", False,
     "https://siliconangle.com/2025/11/18/nvidia-microsoft-invest-15b-anthropic-part-new-cloud-partnership/"),
    ("Nvidia", "SSI", "Undisclosed", "Jul 2026", True,
     "https://the-decoder.com/nvidia-invests-in-ilya-sutskevers-ai-lab-shifting-ssi-away-from-google-chips/"),
    ("Nvidia", "Thinking Machines", "Undisclosed", "Mar 2026", True,
     "https://siliconangle.com/2026/03/10/nvidia-makes-significant-investment-mira-muratis-thinking-machines/"),
    ("SoftBank", "OpenAI", "$30B", "Feb 2026", True,
     "https://techcrunch.com/2026/02/27/openai-raises-110b-in-one-of-the-largest-private-funding-rounds-in-history/"),
    ("SpaceX", "xAI", "Owns it: merged", "Feb 2026", True,
     "https://the-decoder.com/musk-merges-money-losing-xai-into-spacex-before-mega-ipo/"),
    ("Tesla", "xAI", "$2B, agreed", "Jan 2026", True,
     "https://techcrunch.com/2026/01/28/tesla-invested-2b-in-elon-musks-xai/"),
    ("ASML", "Mistral", "€1.3B, largest shareholder", "Sep 2025", True,
     "https://the-decoder.com/asml-becomes-the-largest-shareholder-in-mistral-ai/"),
    ("Samsung", "Mistral", "Co-led €3B round", "Sep 2026", True,
     "https://techcrunch.com/2026/09/08/mistral-raises-e3b-as-sovereign-ai-becomes-big-business/"),
    ("HCLTech", "Sarvam", "$150M", "Jun 2026", True,
     "https://techcrunch.com/2026/06/15/sarvam-becomes-indias-newest-ai-unicorn-with-234-million-funding-round-led-by-hcltech/"),
    ("Alibaba", "MiniMax", "Backer before its IPO", "Dec 2025", True,
     "https://siliconangle.com/2025/12/30/minimax-moves-toward-hong-kong-ipo-chinese-ai-firms-rush-go-public/"),
    ("Samsung", "Anthropic", "Joined $65B Series H", "May 2026", True,
     "https://techcrunch.com/2026/05/28/anthropic-raises-65-billion-nears-1t-valuation-ahead-of-ipo/"),
    ("SK hynix", "Anthropic", "Joined $65B Series H", "May 2026", True,
     "https://techcrunch.com/2026/05/28/anthropic-raises-65-billion-nears-1t-valuation-ahead-of-ipo/"),
    ("Micron", "Anthropic", "Joined $65B Series H", "May 2026", True,
     "https://siliconangle.com/2026/05/28/anthropic-launches-claude-opus-4-8-raises-65b-new-funding/"),
    ("TSMC", "Anthropic", "$500M for a 0.03% stake", "Nov 2026", True,
     "https://focustaiwan.tw/business/202611190023"),
    ("SK Telecom", "Anthropic", "$200M for under 0.5%", "Nov 2026", True,
     "https://www.businesskorea.co.kr/news/articleView.html?idxno=281809"),
]
# stories checked by hand and left out, with why, so they aren't checked again
LEFT_OUT = {
    "https://www.thelec.net/news/articleView.html?idxno=15795":
        "$26B placement among seven companies, no amount per company; Nvidia, Microsoft, Google, Micron, TSMC already in Anthropic; one source",
    "https://siliconangle.com/2026/10/22/report-openai-closing-on-30b-bridge-funding-round-to-tide-it-over-before-ipo/":
        "Report that the round is 'closing'; not closed, no per-investor amount",
    "https://openai.com/index/franklin-templeton":
        "Franklin Templeton using OpenAI's tools; no stake",
    "https://the-decoder.com/openai-lowers-valuation-target-raises-up-to-30-billion/":
        "Round not closed ('closing in on'); no per-investor amount",
    "https://techcrunch.com/2026/10/22/openai-working-on-new-30b-raise-at-1-25t-valuation-ahead-of-ipo/":
        "Round not closed; terms still being negotiated",
    "https://the-decoder.com/openai-acquires-orchestra-bio-to-build-ai-agents-that-speed-up-drug-development/":
        "OpenAI buying a pharma-coordination startup, not an AI lab",
    "https://techcrunch.com/2026/01/06/xai-says-it-raised-20b-in-series-e-funding/":
        "Nvidia among the investors, but xAI didn't say whether it was equity or debt",
    "https://siliconangle.com/2026/04/24/ai-startups-cohere-aleph-alpha-merge-600m-new-funding/":
        "Cohere and Aleph Alpha only intend to merge",
    "https://the-decoder.com/nvidia-in-talks-to-invest-in-perplexity-at-30-billion-plus-valuation/": "Talks only",
    "https://the-decoder.com/catl-and-tencent-back-deepseeks-ballooning-funding-round-as-the-ai-startup-eyes-a-2027-ipo/":
        "Round not closed",
    "https://siliconangle.com/2026/10/11/nvidia-reportedly-in-early-talks-to-buy-acqui-hire-or-invest-more-in-reflection-ai/":
        "Talks only",
    "https://techcrunch.com/2026/04/08/aws-boss-explains-why-investing-billions-in-both-anthropic-and-openai-is-an-ok-conflict/":
        "same as Amazon in Anthropic",
    "https://techcrunch.com/2026/04/06/openai-alums-have-been-quietly-investing-from-a-new-potentially-100m-fund/":
        "venture fund, not a company in a lab",
    "https://siliconangle.com/2026/04/03/spacexs-stratospheric-ipo-hopes-openais-ridiculous-round-agentic-ai-gap/":
        "no new stake named in an AI lab",
    "https://techcrunch.com/2026/04/02/openai-acquires-tbpn-the-buzzy-founder-led-business-talk-show/":
        "OpenAI buying a talk show, not an AI lab",
    "https://openai.com/index/openai-acquires-tbpn":
        "OpenAI buying a talk show, not an AI lab",
    "https://techcrunch.com/2026/03/31/openai-not-yet-public-raises-3b-from-retail-investors-in-monster-122b-fund-raise/":
        "no amounts per company; Amazon, Nvidia, SoftBank, Microsoft already in OpenAI",
    "https://techcrunch.com/2026/03/30/mistral-ai-raises-830m-in-debt-to-set-up-a-data-center-near-paris/":
        "debt, no share",
    "https://the-decoder.com/openai-expands-its-record-funding-round-to-over-120-billion-as-it-eyes-a-potential-ipo-later-this-year/":
        "no amounts per company; same as Microsoft in OpenAI",
    "https://techcrunch.com/2026/03/23/sam-altman-openai-fusion-energy-board-helion/":
        "talks to sell power, no share",
    "https://techcrunch.com/2026/03/09/openai-acquires-promptfoo-to-secure-its-ai-agents/":
        "OpenAI buying a security startup, not an AI lab",
    "https://the-decoder.com/softbank-seeks-record-40-billion-loan-to-fund-openai-stake/":
        "loan still under negotiation; same as SoftBank in OpenAI",
    "https://techcrunch.com/2026/03/04/jensen-huang-says-nvidia-is-pulling-back-from-openai-and-anthropic-but-his-explanation-raises-more-questions-than-it-answers/":
        "same as Nvidia in OpenAI and Nvidia in Anthropic",
    "https://siliconangle.com/2026/02/27/openai-raises-megaround-anthropics-battles-multiply-saaspocalypse-widens/":
        "same as Amazon in OpenAI",
    "https://techcrunch.com/2026/02/27/anthropic-vs-the-pentagon-whats-actually-at-stake/":
        "no investment in an AI lab",
    "https://cset.georgetown.edu/article/pentagon-sets-deadline-for-anthropic-amid-high-stakes-standoff/":
        "no investment in an AI lab",
    "https://techcrunch.com/2026/02/25/anthropic-acquires-vercept-ai-startup-agents-computer-use-founders-investors/":
        "Vercept builds agent tools, not stated to make AI models",
    "https://techcrunch.com/2026/02/20/anthropic-funded-group-backs-candidate-attacked-by-rival-ai-super-pac/":
        "political group, no share",
    "https://techcrunch.com/2026/02/19/openai-reportedly-finalizing-100b-deal-at-more-than-850b-valuation/":
        "reportedly, talks only",
    "https://siliconangle.com/2026/02/13/anthropic-databricks-raise-billions-next-stop-ipos/":
        "no investors named",
    "https://siliconangle.com/2026/02/12/anthropic-closes-30b-round-annualized-revenue-tops-14b/":
        "only funds named, plus Nvidia and Microsoft: same as them in Anthropic",
    "https://techcrunch.com/2026/02/12/anthropic-raises-another-30-billion-in-series-g-with-a-new-value-of-380-billion/":
        "investors are funds; no amounts per company",
    "https://techcrunch.com/2026/02/09/anthropic-closes-in-on-20b-round/":
        "round not closed; participation only expected",
    "https://cset.georgetown.edu/article/musks-mega-merger-of-spacex-and-xai-bets-on-sci-fi-future-of-data-centers-in-space/":
        "same as SpaceX in xAI",
    "https://the-decoder.com/cerebras-closes-1-billion-funding-round-at-23-billion-valuation-after-landing-openai-deal/":
        "Cerebras is a chip company, not an AI lab",
    "https://the-decoder.com/nvidia-is-reportedly-investing-20-billion-in-openai-says-it-will-proceed-one-step-at-a-time/":
        "reportedly, deal not final",
    "https://techcrunch.com/2026/01/31/nvidia-ceo-pushes-back-against-report-that-his-companys-100b-openai-investment-has-stalled/":
        "no amount done; talks and plans only",
    "https://techcrunch.com/2026/01/29/amazon-is-reportedly-in-talks-to-invest-50-billion-in-openai/":
        "Talks only",
    "https://siliconangle.com/2026/01/28/openai-anthropic-reportedly-raising-billions-dollars-new-funding/":
        "reportedly raising, not closed",
    "https://techcrunch.com/2026/01/22/voice-ai-engine-and-openai-partner-livekit-hits-1b-valuation/":
        "LiveKit is not an AI lab",
    "https://the-decoder.com/openai-promises-ai-data-centers-wont-raise-local-electricity-prices/":
        "no investment in an AI lab",
    "https://techcrunch.com/2026/01/20/humans-a-human-centric-ai-startup-founded-by-anthropic-xai-google-alums-raised-480m-seed-round/":
        "no amounts per investor; not stated to make AI models",
    "https://siliconangle.com/2026/01/19/chinas-moonshot-ai-close-another-massive-funding-round-two-biggest-rivals-go-public/":
        "Round not closed",
    "https://the-decoder.com/new-sequoia-leadership-greenlights-first-anthropic-investment-amid-25-billion-raise/":
        "venture fund, still preparing; Microsoft and Nvidia already in Anthropic",
    "https://techcrunch.com/2026/01/18/sequoia-to-invest-in-anthropic-breaking-vc-taboo-on-backing-rivals-ft/":
        "venture fund, plans only",
    "https://techcrunch.com/2026/01/15/openai-invests-in-sam-altmans-brain-computer-interface-startup-merge-labs/":
        "OpenAI investing in a non-AI-lab",
    "https://techcrunch.com/2026/01/13/ai-drug-discovery-startup-converge-bio-pulls-in-25m-from-bessemer-and-execs-from-meta-openai-and-wiz/":
        "venture fund, not an AI lab",
    "https://siliconangle.com/2026/01/08/minimax-raises-619m-hong-kong-ipo-investor-appetite-generative-ai-remains-strong/":
        "IPO; earlier backers only; same as Alibaba in MiniMax",
    "https://techcrunch.com/2026/01/07/anthropic-reportedly-raising-10b-at-350b-valuation/":
        "reportedly raising, not closed",
    "https://siliconangle.com/2026/01/06/xai-raises-20b-funding-round-backed-nvidia-cisco/":
        "Nvidia and Cisco took part but no amounts, equity or debt not said",
    "https://siliconangle.com/2026/01/01/moonshot-ai-one-chinas-leading-ai-tigers-raises-500m-fill-ai-infrastructure-war-chest/":
        "reportedly; only IDG Capital (a fund) has an amount",
    "https://the-decoder.com/openai-merges-internal-teams-to-fix-audio-ai-accuracy-gap-ahead-of-chatgpt-hardware-push/":
        "no investment in an AI lab",
    "https://the-decoder.com/deepseek-needs-more-cash-just-weeks-after-closing-its-first-7-billion-round/":
        "no amounts per company; Tencent, CATL put money in through a limited partnership with no voting rights, new round only in talks",
    "https://the-decoder.com/deepseek-takes-outside-money-for-the-first-time-at-a-50-billion-valuation/":
        "no amounts per company; investors went into a limited partnership, not DeepSeek itself",
    "https://techcrunch.com/2026/05/06/deepseek-could-hit-45b-valuation-from-its-first-investment-round/":
        "reportedly, talks only",
    "https://siliconangle.com/2026/07/10/open-source-ai-model-developer-minimax-raises-2b-funding/":
        "no investors named; raise not closed",
    "https://www.technologyreview.com/2026/07/06/1140176/your-familys-300-stake-in-openai/":
        "no company's stake named; US government stake only in talks",
    "https://siliconangle.com/2026/07/02/openai-reportedly-give-5-stake-us-government/":
        "reportedly floated, talks only",
    "https://the-decoder.com/openai-reportedly-offers-the-trump-administration-a-five-percent-stake-in-the-company/":
        "reportedly floated, talks only",
    "https://arstechnica.com/tech-policy/2026/07/openai-floats-giving-us-5-stake-to-win-over-ai-haters/":
        "can't read to check",
    "https://techcrunch.com/2026/06/13/amazon-ceo-reportedly-raised-anthropic-model-concerns-before-government-crackdown/":
        "no new amount; same as Amazon in Anthropic",
    "https://techcrunch.com/2026/06/12/mistral-is-rumored-to-be-raising-e3b-at-e20-valuation/":
        "rumor, talks only",
    "https://techcrunch.com/2026/06/10/xai-fired-an-engineer-who-raised-alarms-about-grok-safety-new-lawsuit-claims/":
        "no amount; same as SpaceX in xAI",
    "https://the-decoder.com/moonshot-ai-targets-a-30-billion-valuation-more-than-six-times-its-late-2025-worth/":
        "talks only; no investors named",
    "https://techcrunch.com/2026/06/06/the-trump-administration-might-take-an-equity-stake-in-openai/":
        "talks only",
    "https://siliconangle.com/2026/05/27/vibe-coding-startup-cognition-doubles-valuation-new-1b-round/":
        "venture funds only; Cognition not an AI lab",
    "https://techcrunch.com/2026/05/27/ai-coding-startup-cognition-raises-1b-at-25b-pre-money-valuation/":
        "venture funds only; Cognition not an AI lab",
    "https://siliconangle.com/2026/05/21/new-anthropic-blackstone-backed-ai-services-firm-acquires-fractional-ai/":
        "new services firm, not an AI lab",
    "https://the-decoder.com/mistral-ai-acquires-viennese-physical-ai-startup-emmi-ai/":
        "Mistral buying a startup, not a company's stake in a lab",
    "https://techcrunch.com/2026/05/18/anthropic-has-acquired-the-dev-tools-startup-used-by-openai-google-and-cloudflare/":
        "Anthropic buying a dev tools startup, not an AI lab",
    "https://the-decoder.com/anthropics-900-billion-valuation-would-make-it-more-valuable-than-openai-for-the-first-time/":
        "round under negotiation; Amazon and Google same as them in Anthropic",
    "https://the-decoder.com/softbank-reportedly-slashes-openai-backed-loan-from-10-billion-to-6-billion-as-lenders-balk-at-private-ai-valuations/":
        "loan, reported; same as SoftBank in OpenAI",
    "https://the-decoder.com/anthropic-approaches-1-trillion-valuation-as-revenue-grows-fivefold/":
        "new round only in talks; Google and Amazon same as them in Anthropic",
    "https://siliconangle.com/2026/05/07/open-source-ai-developer-moonshot-ai-raises-2b-20b-valuation/":
        "can't confirm closed; venture arms, no amounts per company",
    "https://techcrunch.com/2026/05/07/chinas-moonshot-ai-raises-2b-at-20b-valuation-as-demand-for-open-source-ai-skyrockets/":
        "closing not stated; Meituan's venture arm and funds, no amounts per company",
    "https://arstechnica.com/ai/2026/05/anthropic-raises-claude-code-usage-limits-credits-new-deal-with-spacex/":
        "can't read to check",
    "https://techcrunch.com/2026/04/30/anthropic-potential-900b-valuation-round-could-happen-within-two-weeks/":
        "sources, round not closed",
    "https://siliconangle.com/2026/04/23/cognition-creator-ai-software-engineer-devin-talks-raise-hundreds-millions-25b-valuation/":
        "talks only; Cognition not an AI lab",
    "https://arstechnica.com/ai/2026/04/anthropic-gets-5b-investment-from-amazon-will-use-it-to-buy-amazon-chips/":
        "can't read to check; Amazon in Anthropic is already a row",
    "https://the-decoder.com/anthropics-revenue-surge-reportedly-fuels-talk-of-trillion-dollar-valuation/":
        "reportedly; no investment named",
    "https://the-decoder.com/some-openai-shareholders-reportedly-question-whether-altman-can-steer-the-company-to-a-public-offering/":
        "no new stake named",
    "https://www.xataka.com/robotica-e-ia/china-pone-jaque-a-anthropic-competencia-sus-modelos-amenaza-su-valoracion-antes-salir-a-bolsa":
        "valuation and IPO talk; no investment named",
    "https://olhardigital.com.br/2026/10/22/pro/openai-negocia-rodada-de-r-162-bilhoes-com-investidores-dos-emirados-arabes/":
        "talks only, round not closed",
    "https://techcrunch.com/2026/10/22/deepseek-reportedly-raises-15b-days-after-us-restrictions/":
        "reportedly; investors only potential, not known if equity",
    "https://www.thelec.net/news/articleView.html?idxno=14884":
        "round only nearing completion, terms not final, no amounts per company",
    "https://openai.com/index/openai-to-acquire-orchestra-bio": "can't read to check",
    "https://metr.org/blog/2026-10-20-misalignment-risk-report-august-2026-review/": "a report review, no investment",
    "https://olhardigital.com.br/2026/10/20/pro/resumo-do-od-lula-acusa-meta-japao-lanca-sonda-a-marte-novo-financiamento-da-openai-e-mais/":
        "round not closed; no investor named",
    "https://olhardigital.com.br/2026/10/19/pro/openai-corre-para-levantar-r-163-5-bilhoes-antes-de-ipo-da-anthropic/":
        "talks only, round not closed",
    "https://www.channelnewsasia.com/business/ex-openai-employee-accused-planting-device-appears-have-saudi-backing-us-prosecutors-say-6472471":
        "court story, no investment in a lab",
    "https://the-decoder.com/openai-raises-just-11-billion-of-its-30-billion-target-as-big-investors-lose-their-ai-appetite/":
        "round not closed; no investor named",
    "https://techcrunch.com/2026/10/29/openai-backed-thrive-holdings-acquires-adt/":
        "Thrive Holdings buying ADT, not an AI lab",
    "https://www.xataka.com/robotica-e-ia/anthropic-ha-disenado-peculiar-sistema-poder-para-evitar-que-sus-accionistas-controlen-despues-su-salida-a-bolsa":
        "founders' voting control before IPO, no investment",
    "https://the-decoder.com/openais-upcoming-chat-and-work-merger-in-chatgpt-signals-the-end-of-all-you-can-prompt-pricing/":
        "ChatGPT pricing and usage limits, no investment in a lab",
    "https://siliconangle.com/2026/11/02/marble-cognition-raises-3-75m-for-its-ai-agent-workers-that-watch-and-learn-how-people-work/":
        "no company named as a stakeholder (a Mistral executive is one of the angels); not clearly a lab",
    "https://the-decoder.com/anthropic-pushes-ahead-with-pre-thanksgiving-ipo-despite-tech-selloff-accepts-lower-valuation/":
        "IPO plans reported; no investment",
    "https://the-decoder.com/openai-lands-an-11-billion-funding-round-but-has-to-court-dentists-for-more-capital/":
        "first tranche only, round not closed; no amounts per investor, equity or debt not stated",
    "https://techcrunch.com/2026/11/06/openai-reportedly-raises-an-additional-11-billion-at-a-1-25-trillion-valuation/":
        "reportedly; round not closed, no investor named",
    "https://japantoday.com/category/tech/anthropic-seeks-valuation-of-about-1.3-trillion-when-it-becomes-a-publicly-traded-company":
        "IPO plans only; Anthropic 'seeks' a valuation, no stake",
    "https://nairametrics.com/2026/11/10/anthropic-withdraws-ipo-pricing-details-showing-potential-69-3-billion-raise/":
        "IPO plans only; potential raise, no stake",
    "https://techcrunch.com/2026/11/10/openai-acquires-odessia-travel-startup-created-by-sonder-founder/":
        "OpenAI buying a travel startup, not an AI lab",
    "https://olhardigital.com.br/2026/11/18/pro/voce-pode-investir-no-claude-por-menos-de-r-100-ipo-da-anthropic-e-nesta-quinta/":
        "IPO news only; buying shares in Anthropic's IPO, no company stake",
    "https://olhardigital.com.br/2026/11/18/pro/anthropic-pode-elevar-preco-de-acoes-em-ipo-apos-forte-demanda/":
        "IPO news only; Anthropic 'can' raise its share price, no stake",
    "https://www.xataka.com/empresas-y-economia/amazon-google-accionistas-proveedores-canal-venta-anthropic-todo-a-vez":
        "same as Amazon in Anthropic and Google in Anthropic; post-IPO shares are forecasts, private placement has no per-buyer amounts",
    "https://olhardigital.com.br/2026/11/19/pro/por-r-60-brasileiros-ja-podem-investir-na-anthropic/":
        "Brazilian receipts of Anthropic shares; no company stake",
    "https://yourstory.com/2026/11/meet-the-8-women-powering-indias-deeptech-future-anthropic-ipo":
        "can't read to check",
    "https://the-decoder.com/anthropics-1-5-trillion-ipo-hits-resistance-as-investors-balk-at-valuation/":
        "IPO plans and valuation only; no stake named",
    "https://www.channelnewsasia.com/business/oracle-says-openai-infrastructure-deal-fully-funded-after-final-capital-raise-6570701":
        "can't read to check",
    "https://olhardigital.com.br/2026/11/08/pro/anthropic-investe-bilhoes-em-geradores-a-gas-para-data-centers/":
        "Anthropic buying gas generators for its data centers, no stake in a lab",
    "https://nairametrics.com/2026/11/07/openai-secures-11-billion-in-fresh-funding-at-1-25-trillion-valuation/":
        "round not fully closed (first close), reported by Bloomberg, doesn't say equity or debt; named investors are funds",
    "https://techcrunch.com/2026/11/25/openai-says-heavy-chatgpt-users-may-hit-limits-sooner-as-it-merges-chat-and-work/":
        "ChatGPT usage limits story; no investment or stake",
    "https://the-decoder.com/openai-struggles-to-close-20-billion-funding-round-as-investors-balk-at-its-valuation-and-13-5-billion-loss/":
        "Round not closed; reportedly struggling, no investor named",
    "https://yourstory.com/2026/12/sarvam-ais-rs-340-cr-compute-bill-royal-enfield-maker-backs-bounce":
        "can't read to check",
    "https://techcrunch.com/2026/12/15/goodfire-one-of-openais-safety-auditors-raises-200m-at-2-1b-valuation/":
        "venture funds; Goodfire audits models, not an AI lab",
    "https://techpolicy.press/anthropics-pledge-raises-a-bigger-question-who-defines-the-public-good":
        "no investment in an AI lab",
    "https://www.fayerwayer.com/internet/2026/12/15/accionistas-de-tesla-demandan-a-musk-mientras-spacex-arrienda-su-capacidad-de-computo-a-anthropic-y-google/":
        "same as Tesla in xAI; compute lease, no share",
    "https://www.siliconrepublic.com/start-ups/perplexity-hits-35bn-valuation-in-latest-round-says-ceo-ai":
        "Nvidia took part but no amount, equity or debt not said; not stated to make AI models",
    "https://techcrunch.com/2026/12/14/perplexity-raises-at-35-billion-valuation-with-participation-from-nvidia/":
        "Nvidia took part but no amount, equity or debt not said; not stated to make AI models",
    "https://the-decoder.com/anthropic-raises-automated-ai-research-risk-to-uncertain-after-internal-model-7-crosses-warning-threshold/":
        "no investment in an AI lab",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=283518":
        "IPO plans; no new stake",
    "https://www.siliconrepublic.com/business/reuters-deepseek-china-250bn-ai-us-2027-february":
        "IPO plans, reportedly; no new stake",
    "https://bfl.ai/blog/black-forest-labs-acquires-mimic-robotics":
        "Black Forest Labs buying a robotics company, not an AI lab",
    "https://www.siliconrepublic.com/business/openai-nvidia-back-blue-origins-10bn-raise-at-140bn-valuation":
        "Blue Origin is a rocket company, not an AI lab",
    "https://www.dawn.com/news/2049638/anthropic-boss-backs-global-ai-pause-if-china-included":
        "no investment in an AI lab",
    "https://www.xataka.com/robotica-e-ia/anthropic-openai-aseguran-haber-levantado-pie-acelerador-ia-china-no-quiere-seguirles":
        "no investment in an AI lab",
    "https://www.siliconrepublic.com/start-ups/ai-coding-start-up-cognition-valued-at-78bn-after-3bn-raise-devin":
        "venture funds only; Cognition not an AI lab",
}


# the newest day every story was read for DEALS and LEFT_OUT; the candidates start after it
CHECKED_TO = "2026-10-16"
# a headline that may be a stake in an AI lab: money words, and a lab (a column, or one that may become one)
_MONEY = re.compile(r"\b(stakes?|invest(s|ed|ing|ment)?|backs|backed|backing|raises?|raised|funding|round|shareholders?|"
                    r"acquir(es|ed)|merg(es|ed|er)|pours|valuation)\b", re.I)
_LAB = re.compile(r"\b(OpenAI|Anthropic|xAI|Mistral|SSI|Safe Superintelligence|Thinking Machines|Sarvam|MiniMax|"
                  r"DeepSeek|Moonshot|Zhipu|Z\.ai|StepFun|Perplexity|Cohere|Aleph Alpha|Reflection AI|Inflection|"
                  r"Character\.AI|Black Forest Labs|Ai2|AI21|Sakana|Liquid AI|Poolside|Cognition)\b")


def candidates(cards: list[dict], since: str = "") -> list[dict]:
    """Stories from after CHECKED_TO (or `since`, if later) that no deal uses and LEFT_OUT doesn't hold and whose
    headline names an AI lab next to money words: one per event, newest first."""
    since = max(since, CHECKED_TO + "~")  # '~' sorts after any time of day, so CHECKED_TO itself is done
    used = {d[-1] for d in DEALS} | set(LEFT_OUT)
    return [c for c in sorted(cards, key=lambda c: c["date"], reverse=True)
            if c["date"] >= since and c.get("category") != "research"
            and not any(s["url"] in used for s in [c, *(c.get("also") or [])])
            and _MONEY.search(c["title"]) and _LAB.search(c["title"])]


def note(base: str, branch: str, money_base: str | None = None) -> tuple[str, str, str] | None:
    """The project inbox's note for an owners/<day> branch: each deal it adds (stakes here, $1B+ deals in ai_money.py),
    and the stories it left out; None when it adds nothing. `base` is main's copy of this file, `money_base` of
    ai_money.py ("" when main has none; None leaves those out)."""
    from . import approve
    had = approve.lists_in(base, ("DEALS", "LEFT_OUT"))
    rows: list[tuple[str, ...]] = [(i, lab, w, m, u) for i, lab, w, m, _, u in DEALS if u not in had["DEALS"]]
    dropped = [u for u in LEFT_OUT if u not in had["LEFT_OUT"]]
    more, skipped = ai_money.note_rows(money_base) if money_base is not None else ([], [])
    rows, dropped = rows + more, dropped + skipped
    if not rows and not dropped:
        return None
    return approve.note("AI money", f"deal{'s' * (len(rows) != 1)}", branch,
                        ("Who", "With", "What", "When", "Source"), rows, dropped)


def deals(cards: list[dict]) -> list[dict]:
    """Each deal with its story's outlet and headline; a deal whose story isn't in the site's cards is left out."""
    by_url = {s["url"]: s for c in cards for s in [c, *(c.get("also") or [])]}
    return [{"investor": i, "lab": lab, "what": w, "when": m, "paid": p, "url": u, "source": by_url[u]["source"],
             "title": by_url[u]["title"]} for i, lab, w, m, p, u in DEALS if u in by_url]


def _sentence(rows: list[dict]) -> str:
    """Who is in more than one lab, from the rows: 'Amazon and Microsoft have money in both OpenAI and Anthropic;
    Nvidia is in 4 labs.'"""
    labs: dict[str, list[str]] = {}
    for r in rows:
        labs.setdefault(r["investor"], []).append(r["lab"])
    most = max(labs, key=lambda i: len(labs[i]), default="")
    both = sorted(i for i, ls in labs.items() if {"OpenAI", "Anthropic"} <= set(ls) and i != most)
    said = []
    if both:
        said.append(f"{' and '.join(both)} {'has' if len(both) == 1 else 'have'} money in both OpenAI and Anthropic")
    if most and len(labs[most]) > 2:
        said.append(f"{most} is in {len(labs[most])} labs")
    return ("; ".join(said) + ".") if said else ""


def body(rows: list[dict], today: date | None = None) -> str:
    investors = list(dict.fromkeys(r["investor"] for r in rows))
    labs = [lab for lab in LABS if any(r["lab"] == lab for r in rows)]
    cell = {(r["investor"], r["lab"]): r for r in rows}

    def box(r: dict) -> str:
        return (f'<a class="ow-deal{"" if r["paid"] else " ow-up"}" href="{escape(r["url"])}" rel="noopener" '
                f'title="{escape(r["source"])}: {escape(r["title"])}">{escape(r["what"])}<small>{r["when"]}</small></a>')

    # a plain tile per lab, its backers as rows (investor, then the amount linking to its story)
    by_lab = "".join(f'<div class="ow-lab"><h3>{escape(lab)}</h3><ul>'
                     + "".join(f'<li><span>{escape(i)}</span>{box(cell[i, lab])}</li>' for i in investors if (i, lab) in cell)
                     + "</ul></div>" for lab in labs)
    limits = [
        ("What counts", "Money put into a lab for a share of it, or a stake it holds. Talks, plans and rounds where "
         "the share isn't known are left out."),
        ("Amounts", "As each story gives them, never added up. Some include computing power; \"up to\" is paid in "
         "stages."),
        ("Each amount", "Links to the story that reported it, with the month it was reported."),
    ]
    lanes, circles, table = ai_money.sections(today or date.today())
    return ('<div class="ft jb ow pc fx by am">\n'
            + pages.feature_head(PATH, "AI money", "Where is the big money in AI going?",
                                 "Every funding round, compute deal and buyout of $1B or more since 1 Jan 2026, the big "
                                 "companies' stakes in the AI labs, and the deals where the money comes back, each "
                                 "checked by hand against its story.", "Who owns a piece of whom")
            + lanes
            + '<section class="ow-st am-box"><h2>Who owns a piece of whom</h2>'
            f'<p class="ins-say">{len(rows)} stakes in {len(labs)} AI labs, from the news we read, each checked by hand '
            f'against its story. {escape(_sentence(rows))}</p>'
            f'<div class="ow-labs">{by_lab}</div>'
            '<p class="ow-key">"Up to" is money promised and paid in stages. Each amount links to its story.</p>'
            '</section>\n'
            + circles + table
            + '<section class="jb-lim am-box am-about"><h2>About these deals</h2>\n'
            + "".join(f"<details><summary>{escape(a)}</summary><p>{escape(b)}</p></details>"
                      for a, b in limits + ai_money.LIMITS)
            + "</section></div>\n" + infra_watch.SCRIPT + "\n")


def build(conn, cards: list[dict], out: Path, today: date) -> list[str]:
    rows = deals(cards)
    if not rows:
        return []
    what = ("Where is the big money in AI going? Every $1B+ funding round, compute deal and buyout in 2026, the big "
            "companies' stakes in the AI labs, and the deals where the money comes back, each checked by hand.")
    data = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "AI money",
            "description": what, "url": f"{rss.SITE}{PATH}"}
    (out / PATH).mkdir(parents=True, exist_ok=True)
    (out / PATH / "index.html").write_text(
        pages.page("AI money · Pulse Central", what, PATH, body(rows, today), data, pages.frame(conn, len(cards)),
                   ("/industry/", "Back to Industry"),
                   "Amounts are the outlets' own, each box linking to its story. New deals are added once checked "
                   "by hand."),
        encoding="utf-8")
    return [PATH]
