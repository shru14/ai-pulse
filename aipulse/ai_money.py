"""AI money, the sections added to Who owns a piece of whom (owners.py, same page and address): where the big money
in AI went in 2026, month by month, and the deals where it comes back. A lane each for funding rounds, compute
deals and buyouts of $1B or more (a dot per deal along the year, bigger for more money), then the circular deals: a company puts money into an AI lab or cloud that, in the same deal or an
earlier one, agreed to buy from it, or a seller hands its buyer shares. Every row was checked by hand against the story
that reported it: funding rounds are closed (not talks, plans or "is raising"), loans, bonds and venture funds are left
out, and amounts are as each story gives them, marked "reported" when they come from a news report rather than the
companies. Buyouts come from buyouts.DEALS.
"""
from __future__ import annotations

from datetime import date, timedelta
from html import escape

import re

from . import buyouts, money

PATH = "who-owns-a-piece-of-whom/"
SINCE = "2026-01-01"

# Funding rounds of $1B or more, closed: (day, who raised, amount as the story gives it, in billions of US dollars for
#  the dot's size, the valuation or a note as the same story gives it, or "", the story)
ROUNDS = [
    ("2026-01-06", "xAI", "$20B", 20, "Late-stage round",
     "https://siliconangle.com/2026/01/06/xai-raises-20b-funding-round-backed-nvidia-cisco/"),
    ("2026-01-14", "Skild AI", "$1.4B", 1.4, "Robot software",
     "https://siliconangle.com/2026/01/14/robot-software-startup-skild-ai-raises-1-4b-round-backed-nvidia-jeff-bezos/"),
    ("2026-02-12", "Anthropic", "$30B", 30, "At a $380B valuation",
     "https://siliconangle.com/2026/02/12/anthropic-closes-30b-round-annualized-revenue-tops-14b/"),
    ("2026-02-18", "World Labs", "$1B", 1, "Fei-Fei Li's world-model startup",
     "https://the-decoder.com/fei-fei-lis-world-labs-raises-one-billion-dollars-for-spatial-intelligence/"),
    ("2026-02-27", "OpenAI", "$110B", 110, "At $730B before the money; Amazon $50B, Nvidia and SoftBank $30B each",
     "https://techcrunch.com/2026/02/27/openai-raises-110b-in-one-of-the-largest-private-funding-rounds-in-history/"),
    ("2026-03-10", "AMI Labs", "Over $1B", 1, "Yann LeCun's startup; Europe's largest seed round",
     "https://the-decoder.com/investors-bet-1-billion-on-yann-lecuns-vision-for-ai-beyond-llms/"),
    ("2026-04-22", "Vast Data", "About $1B", 1, "At a $30B valuation",
     "https://siliconangle.com/2026/04/22/vast-data-raises-1b-30b-valuation-ai-infrastructure-demand-accelerates/"),
    ("2026-04-27", "Ineffable Intelligence", "$1.1B", 1.1, "At a $5.1B valuation; David Silver's lab",
     "https://techcrunch.com/2026/04/27/deepminds-david-silver-just-raised-1-1b-to-build-an-ai-that-learns-without-human-data/"),
    ("2026-05-07", "Moonshot AI", "$2B", 2, "At over $20B",
     "https://siliconangle.com/2026/05/07/open-source-ai-developer-moonshot-ai-raises-2b-20b-valuation/"),
    ("2026-05-27", "Cognition", "$1B", 1, "At $25B before the money",
     "https://techcrunch.com/2026/05/27/ai-coding-startup-cognition-raises-1b-at-25b-pre-money-valuation/"),
    ("2026-05-28", "Anthropic", "$65B", 65, "At $965B after the money",
     "https://techcrunch.com/2026/05/28/anthropic-raises-65-billion-nears-1t-valuation-ahead-of-ipo/"),
    ("2026-06-11", "Prometheus", "$12B", 12, "At a $41B valuation; Jeff Bezos' AI startup",
     "https://the-decoder.com/jeff-bezos-ai-startup-prometheus-closes-12-billion-round-at-a-41-billion-valuation/"),
    ("2026-06-16", "DeepSeek", "About $7.4B", 7.4, "Its first outside money, at $50B",
     "https://the-decoder.com/deepseek-takes-outside-money-for-the-first-time-at-a-50-billion-valuation/"),
    ("2026-07-03", "Kling", "About $2B", 2, "Kuaishou's AI video unit",
     "https://the-decoder.com/chinese-ai-video-maker-kling-raises-2-billion-as-it-gears-up-for-hong-kong-ipo/"),
    ("2026-07-08", "SambaNova", "$1B", 1, "First close, at $11B",
     "https://techcrunch.com/2026/07/08/sambanova-draws-1b-at-11b-valuation-in-series-f-first-close/"),
    ("2026-07-22", "Atoms", "$1.7B", 1.7, "Travis Kalanick's robotics company",
     "https://techcrunch.com/2026/07/22/travis-kalanicks-robotics-company-raises-1-7b-led-by-a16z/"),
    ("2026-08-11", "River AI", "$1.1B", 1.1, "Early-stage round",
     "https://siliconangle.com/2026/08/11/personalized-ai-startup-river-ai-raises-1-1b-consortium-backed-nvidia-amd/"),
    ("2026-08-12", "Thrive Holdings", "$2B", 2, "At a $12B valuation",
     "https://techcrunch.com/2026/08/12/openai-backed-thrive-holdings-raises-2b-to-bring-ai-to-the-enterprise/"),
    ("2026-08-13", "Databricks", "$5B", 5, "At a $190B valuation",
     "https://techcrunch.com/2026/08/13/databricks-wanted-to-raise-1b-investors-wanted-15b-it-settled-on-5b-at-a-190b-valuation/"),
    ("2026-09-08", "Mistral", "€3B", 3.5, "At €21B; led by Samsung",
     "https://techcrunch.com/2026/09/08/mistral-raises-e3b-as-sovereign-ai-becomes-big-business/"),
    ("2026-09-17", "Crusoe", "$3.9B", 3.9, "At $30.9B",
     "https://techcrunch.com/2026/09/17/crusoe-raises-3-9b-to-build-massive-data-centers-and-small-modular-ai-factories/"),
    ("2026-09-28", "Instinct", "$1B", 1, "Series C at a $10B valuation",
     "https://techcrunch.com/2026/09/28/viral-ai-agent-instinct-raises-1b-series-c-at-a-10b-valuation/"),
    ("2026-10-21", "Flapping Airplanes", "$1B", 1, "Series A; valued at $6B, Bloomberg reported",
     "https://siliconangle.com/2026/10/21/year-old-ai-research-lab-flapping-airplanes-raises-1b-at-a-reported-6b-valuation/"),
    ("2026-11-13", "Mirendil", "$1B", 1, "Series A; led by Kleiner Perkins and Clearlake Capital",
     "https://siliconangle.com/2026/11/13/mirendil-raises-1b-in-funding-to-speed-up-ai-model-development/"),
    ("2026-11-17", "Isomorphic Labs", "$5B", 5, "Series C; valuation not disclosed",
     "https://techcrunch.com/2026/11/17/isomorphic-labs-raises-5b-as-it-looks-to-take-drug-candidates-to-clinical-trials/"),
    ("2026-12-04", "Cognition", "$3B", 3, "At a $78B valuation",
     "https://www.siliconrepublic.com/start-ups/ai-coding-start-up-cognition-valued-at-78bn-after-3bn-raise-devin"),
    ("2026-12-07", "Blue Origin", "More than $10B", 10, "At over $140B; first outside round; OpenAI, Amazon and Nvidia took part",
     "https://www.siliconrepublic.com/business/openai-nvidia-back-blue-origins-10bn-raise-at-140bn-valuation"),
    ("2026-12-16", "Cyera", "$1B", 1, "At a $20B valuation; led by Cyberstarts; security for AI agents",
     "https://techcrunch.com/2026/12/16/cyera-a-cybersecurity-startup-focused-on-agent-safety-raises-1b/"),
]

# Compute deals of $1B or more, signed: (day, buyer, seller, amount as the story gives it, billions for the dot,
#  reported?, the story)
COMPUTE = [
    ("2026-01-14", "OpenAI", "Cerebras", "$10B", 10, True,
     "https://techcrunch.com/2026/01/14/openai-signs-deal-reportedly-worth-10-billion-for-compute-from-cerebras/"),
    ("2026-02-24", "Meta", "AMD", "Up to $100B", 100, False,
     "https://techcrunch.com/2026/02/24/meta-strikes-up-to-100b-amd-chip-deal-as-it-chases-personal-superintelligence/"),
    ("2026-03-16", "Meta", "Nebius", "Up to $27B", 27, False,
     "https://the-decoder.com/meta-signs-27-billion-cloud-deal-with-nebius-in-one-of-the-largest-ai-infrastructure-bets-yet/"),
    ("2026-04-20", "Anthropic", "Amazon", "$100B", 100, False,
     "https://techcrunch.com/2026/04/20/anthropic-takes-5b-from-amazon-and-pledges-100b-in-cloud-spending-in-return/"),
    ("2026-05-06", "Anthropic", "Google Cloud", "About $200B", 200, True,
     "https://the-decoder.com/anthropic-commits-200-billion-to-google-cloud-over-five-years/"),
    ("2026-05-20", "Anthropic", "xAI", "$1.25B a month", 1.25, False,
     "https://techcrunch.com/2026/05/20/anthropic-will-pay-xai-1-25-billion-per-month-for-compute/"),
    ("2026-05-27", "Snowflake", "Amazon", "$6B", 6, False,
     "https://techcrunch.com/2026/05/27/in-more-good-news-for-amazon-snowflake-signs-6b-deal-with-aws-for-ai-cpu-chips/"),
    ("2026-07-14", "Reflection AI", "Nebius", "$1B", 1, False,
     "https://techcrunch.com/2026/07/14/reflection-inks-1b-compute-deal-with-nebius/"),
    ("2026-08-04", "Anthropic", "Volta", "$10B", 10, True,
     "https://techcrunch.com/2026/08/04/anthropic-signs-10-billion-deal-with-ai-cloud-startup-volta/"),
    ("2026-08-11", "Anthropic", "Riot Platforms", "$9.1B", 9.1, True,
     "https://the-decoder.com/anthropic-signs-9-1-billion-data-center-deal-with-bitcoin-miner-riot-platforms/"),
    ("2026-08-26", "Anthropic", "Nscale", "$45B", 45, False,
     "https://techcrunch.com/2026/08/26/anthropic-continues-compute-gobbling-streak-in-45-billion-deal-with-nscale/"),
    ("2026-09-01", "Anthropic", "Lambda", "$35B", 35, False,
     "https://siliconangle.com/2026/09/01/anthropic-launches-claude-fable-5-1-inking-35b-cloud-deal-with-lambda/"),
    ("2026-09-25", "Anthropic", "Akamai", "$11.6B", 11.6, True,
     "https://the-decoder.com/anthropic-signs-11-6-billion-cloud-deal-with-akamai-pushing-its-compute-spending-past-500-billion-in-under-a-year/"),
]

# Money that comes back: (who put money in or handed over shares, into whom, what went in, month, what comes back,
#  month, story for the money in, story for what comes back ("" when the same story says both), reported?)
INVEST_SELL = [
    ("Amazon", "Anthropic", "Up to $25B", "Apr 2026", "Anthropic agreed to spend $100B on Amazon's cloud", "Apr 2026",
     "https://siliconangle.com/2026/04/20/amazon-invest-25b-anthropic-part-expanded-cloud-partnership/",
     "https://techcrunch.com/2026/04/20/anthropic-takes-5b-from-amazon-and-pledges-100b-in-cloud-spending-in-return/", False),
    ("Google", "Anthropic", "Up to $40B, in cash and compute", "Apr 2026",
     "Anthropic committed about $200B to Google Cloud over five years", "May 2026",
     "https://techcrunch.com/2026/04/24/google-to-invest-up-to-40b-in-anthropic-in-cash-and-compute/",
     "https://the-decoder.com/anthropic-commits-200-billion-to-google-cloud-over-five-years/", True),
    ("AMD", "Anthropic", "Up to $5B", "Jul 2026", "Anthropic will deploy up to 2 GW of AMD chips", "Jul 2026",
     "https://the-decoder.com/anthropic-will-deploy-2-gigawatts-of-amd-gpus-for-claude-in-a-deal-worth-up-to-5-billion/",
     "", False),
    ("Amazon", "OpenAI", "$50B", "Feb 2026", "OpenAI is buying $38B of Amazon cloud over seven years", "Nov 2025",
     "https://techcrunch.com/2026/02/27/openai-raises-110b-in-one-of-the-largest-private-funding-rounds-in-history/",
     "https://techcrunch.com/2025/11/03/openai-and-amazon-ink-38b-cloud-computing-deal/", False),
    ("Nvidia", "OpenAI", "$30B", "Feb 2026", "OpenAI agreed to deploy 10 GW of Nvidia chips", "Sep 2025",
     "https://techcrunch.com/2026/02/27/openai-raises-110b-in-one-of-the-largest-private-funding-rounds-in-history/",
     "https://techcrunch.com/2025/09/22/nvidia-plans-to-invest-up-to-100b-in-openai/", False),
    ("Nvidia", "CoreWeave", "$2B", "Jan 2026", "CoreWeave builds Nvidia's chips, Rubin among them, into its cloud",
     "Jan 2026", "https://techcrunch.com/2026/01/26/nvidia-invests-2b-to-help-debt-ridden-coreweave-add-5gw-of-ai-compute/",
     "", False),
    ("Nvidia", "SoftBank's data-centre developer", "$1.5B", "Aug 2026",
     "Nvidia's chips will power the OpenAI data centre it builds", "Aug 2026",
     "https://techcrunch.com/2026/08/17/nvidia-investing-1-5b-in-softbank-data-center-developer-behind-openai-project/",
     "", False),
]
# a seller hands its buyer the right to its shares (a warrant) with a deal to buy from it
SHARES_BACK = [
    ("AMD", "OpenAI", "Shares in AMD", "Oct 2025", "OpenAI buys tens of billions of dollars of AMD hardware", "Oct 2025",
     "https://siliconangle.com/2025/10/06/openai-buy-10b-worth-amd-hardware-stock-new-partnership/", "", False),
    ("AMD", "Meta", "A warrant for 160 million AMD shares", "Feb 2026", "Meta buys up to $100B of AMD chips", "Feb 2026",
     "https://techcrunch.com/2026/02/24/meta-strikes-up-to-100b-amd-chip-deal-as-it-chases-personal-superintelligence/",
     "", False),
    ("Akamai", "Anthropic", "A warrant for up to 5% of Akamai", "Sep 2026", "Anthropic signs an $11.6B, seven-year cloud deal",
     "Sep 2026",
     "https://the-decoder.com/anthropic-signs-11-6-billion-cloud-deal-with-akamai-pushing-its-compute-spending-past-500-billion-in-under-a-year/",
     "", True),
]

# stories checked by hand for ROUNDS and COMPUTE and left out, with why, so they aren't checked again
SKIPPED: dict[str, str] = {
    "https://www.thelec.net/news/articleView.html?idxno=15795":
        "IPO coverage; the $26B placement is in one source only, left out to be safe",
    "https://www.channelnewsasia.com/business/kuaishous-kling-ai-unit-completes-near-3-billion-funding-round-6507461":
        "can't read to check",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=280033": "market value of a public company",
    "https://techcrunch.com/2026/10/29/wabi-the-ai-agent-that-builds-mini-apps-now-valued-at-1-25b-after-latest-round/":
        "valuation only; the round is far under $1B",
    "https://www.channelnewsasia.com/business/serval-triples-valuation-3-billion-businesses-adopt-ai-workflow-automation-6503416":
        "valuation only, no $1B round",
    "https://olhardigital.com.br/2026/10/27/pro/bancos-e-blackstone-vao-financiar-r-340-bilhoes-em-chips-de-ia-para-a-anthropic/":
        "banks' financing of chips (debt), not a round or a signed purchase",
    "https://techcrunch.com/2026/10/27/disruptive-raises-10b-fund-to-make-big-bets-on-at-least-10-companies/":
        "venture fund raising money",
    "https://w.media/airtrunk-secures-au4-25bn-green-loan-for-sydney-data-centre-campus/": "loan",
    "https://techcrunch.com/2026/10/26/spacex-locks-in-40b-gpu-financing-deal-with-apollo/":
        "lease financing, not closed (expected by year-end)",
    "https://w.media/firebirds-us-5-billion-kazakhstan-ai-factory-gets-green-light-for-45000-nvidia-gpus/":
        "an export licence and the company's own build, no signed purchase",
    "https://techcabal.com/2026/10/26/infragora-1-billion-data-centres/": "can't read to check",
    "https://w.media/softbank-plans-us50-billion-data-center-investment-in-malaysia-report/":
        "plans, from a report; a company's own build",
    "https://olhardigital.com.br/2026/10/22/pro/openai-negocia-rodada-de-r-162-bilhoes-com-investidores-dos-emirados-arabes/":
        "talks only, round not closed",
    "https://techcrunch.com/2026/10/22/deepseek-reportedly-raises-15b-days-after-us-restrictions/":
        "reportedly; investors not named as closed",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=279372":
        "anonymous-source report of an order, not a signed deal; buyers not all named",
    "https://siliconangle.com/2026/10/20/ai-infrastructure-management-software-startup-asi-hits-3b-valuation-after-raising-325m-in-funding/":
        "round far under $1B",
    "https://w.media/singapores-sttgdc-seeks-us-2-4-billion-data-center-loan/": "loan, still in talks with banks",
    "https://w.media/airtrunk-plans-us-20-billion-investment-in-japan-data-center-expansion/":
        "plans; a company's own build",
    "https://www.telesemana.com/blog/2026/12/03/bancos-revisan-prestamo-de-us1-200-millones-para-el-centro-de-datos-de-bytedance-en-brasil/":
        "loan under review",
    "https://techcrunch.com/2026/12/01/spacex-is-planning-to-launch-19-billion-of-chips-into-space-every-year/":
        "plans; a company's own build",
    "https://the-decoder.com/openai-struggles-to-close-20-billion-funding-round-as-investors-balk-at-its-valuation-and-13-5-billion-loss/":
        "round not closed",
    "https://www.channelnewsasia.com/business/nvidia-backed-uk-quantum-start-up-riverlane-valued-12-billion-after-fund-raising-6592356":
        "valuation only, no $1B round",
    "https://techcabal.com/2026/11/30/afridata-lagos-free-zone-1bn-data-centre/":
        "proposed data-centre build",
    "https://w.media/tecto-data-centers-announces-6-mw-recife-facility-under-us-2-billion-expansion-plan/":
        "data-centre build a company announces on its own",
    "https://w.media/esds-details-us1-26bn-sharon-ai-deal-as-8208-gpu-cluster-nears-handover/":
        "update on an earlier deal; no signing date in the story",
    "https://siliconangle.com/2026/11/25/voice-ai-startup-elevenlabs-reportedly-seeking-new-funding-at-33b-valuation/":
        "reportedly seeking; not closed",
    "https://yourstory.com/2026/11/nexent-capital-launches-1-billion-fund-focused-on-ai-data-centres-investments":
        "venture fund raising money",
    "https://yourstory.com/2026/11/india-ai-funding-nearly-doubles-jan-sept-2026-tracxn":
        "market statistics, no round",
    "https://techcrunch.com/2026/11/23/sierra-doubles-valuation-to-30b-within-six-months-as-demand-for-ai-in-cx-takes-off/":
        "valuation only, round amount not $1B+ stated in headline",
    "https://www.telesemana.com/blog/2026/11/19/delloro-proyecta-que-el-mercado-de-energia-de-alta-densidad-para-centros-de-datos-superara-los-us-42-000-millones-en-2030/":
        "market forecast",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=281484":
        "plans and talks; $500B is a target for third-party capital, no closed round or signed purchase",
    "https://techcrunch.com/2026/11/16/cybersecurity-ai-startup-corma-reaches-1b-valuation-in-about-3-months/":
        "valuation only, no $1B round",
    "https://techcrunch.com/2026/11/13/ai-agent-startup-langchain-hits-3b-valuation/":
        "valuation only, no $1B round",
    "https://www.powermag.com/rowan-digital-infrastructure-secures-1-5-billion-in-financing-for-hyperscale-development-platform/":
        "financing for a company's own build, not a share round",
    "https://siliconangle.com/2026/11/10/mercor-raises-750m-at-20b-valuation-to-take-ai-agent-evaluation-to-enterprises/":
        "round under $1B",
    "https://japantoday.com/category/tech/anthropic-seeks-valuation-of-about-1.3-trillion-when-it-becomes-a-publicly-traded-company":
        "IPO plans only",
    "https://www.channelnewsasia.com/business/nvidia-backed-ai-cloud-firm-nscale-considers-delaying-35-billion-listing-telegraph-reports-6540571":
        "IPO plans only",
    "https://w.media/ohio-data-center-power-equipment-writedown-pushes-softbank-to-us-7-billion-loss/":
        "public company's results",
    "https://nairametrics.com/2026/11/10/anthropic-withdraws-ipo-pricing-details-showing-potential-69-3-billion-raise/":
        "IPO plans only",
    "https://the-decoder.com/openai-lands-an-11-billion-funding-round-but-has-to-court-dentists-for-more-capital/":
        "first tranche only, round not closed",
    "https://techcrunch.com/2026/11/06/openai-reportedly-raises-an-additional-11-billion-at-a-1-25-trillion-valuation/":
        "reportedly; round not closed",
    "https://www.channelnewsasia.com/business/google-plans-17-billion-wyoming-data-center-amid-rising-threats-curbs-6529006":
        "plans; a company's own build",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=280558":
        "deal derailed, not signed",
    "https://www.channelnewsasia.com/business/goldman-apollo-seek-buyers-40-billion-spacex-ai-chip-deal-bloomberg-news-reports-6525526":
        "seeking buyers; financing, not a signed purchase",
    "https://w.media/pdg-secures-usd-1-3-billion-green-loan-for-johor-data-center-expansion/":
        "loan",
    "https://www.channelnewsasia.com/business/amds-openai-meta-chip-deals-trigger-1-billion-quarterly-charge-6519501":
        "public company's results",
    "https://techcrunch.com/2026/12/16/ramps-valuation-nearly-doubles-in-six-months-with-3b-raise/":
        "'is raising' a $3B round; not said to be closed",
    "https://the-decoder.com/reports-detail-a-1-2-billion-taiwan-pipeline-funneling-banned-nvidia-blackwell-ultra-chips-to-china/":
        "reported chip smuggling, not a funding round or signed compute deal",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=284008":
        "market value of a public company",
    "https://w.media/coreweave-plans-us-6-1-billion-140-mw-ai-data-center-in-mississippi/":
        "'plans' a data-centre build",
    "https://www.thelec.net/news/articleView.html?idxno=16701":
        "company's revenue target, no round or compute deal",
    "https://www.powermag.com/new-data-center-load-saving-all-customers-rates-centerpoint-energy-sees-5b-possible-in-south-texas/":
        "utility investment, no round or compute deal",
    "https://w.media/khazna-closes-us-1-billion-financing-to-develop-ai-infrastructure-across-uae/":
        "financing for a data-centre build, not a funding round for shares; not clearly equity",
    "https://www.channelnewsasia.com/business/brazils-data-centers-face-15-billion-in-lost-investments-over-tax-incentive-delays-6726071":
        "no round or compute deal",
    "https://w.media/title-formosa-plastics-group-plans-to-invest-us-4-5-billion-in-an-80-mw-ai-data-center/":
        "'plans to invest' in a data-centre build",
    "https://www.channelnewsasia.com/business/nvidia-provided-oracles-157-billion-equipment-financing-semafor-reports-6718741":
        "equipment financing, reported; not a round or compute purchase",
    "https://www.fayerwayer.com/internet/2026/12/15/pampa-y-kaszek-preparan-un-centro-de-datos-de-ia-en-la-patagonia-por-unos-us10000-millones-segun-medios-argentinos/":
        "'prepare' a data-centre build, per media",
    "https://techcrunch.com/2026/12/15/goodfire-one-of-openais-safety-auditors-raises-200m-at-2-1b-valuation/":
        "round of $200M, under $1B",
    "https://www.siliconrepublic.com/start-ups/perplexity-hits-35bn-valuation-in-latest-round-says-ceo-ai":
        "valuation only; round amount not given",
    "https://techcrunch.com/2026/12/14/perplexity-raises-at-35-billion-valuation-with-participation-from-nvidia/":
        "valuation only; round amount not given",
    "https://www.404media.co/arizona-county-approved-elon-musks-50-billion-data-center-after-9-hour-meeting/":
        "data-centre build a company announces on its own",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=283518":
        "IPO plans",
    "https://www.siliconrepublic.com/business/reuters-deepseek-china-250bn-ai-us-2027-february":
        "IPO plans, reportedly",
    "https://techcrunch.com/2026/12/10/palantir-alums-hit-1-35b-valuation-betting-on-what-ai-coding-tools-miss/":
        "valuation, round under $1B",
    "https://techcrunch.com/2026/12/09/ai-drug-discovery-startup-valkai-hits-1-5b-valuation-after-checks-from-sequoia-index-a16z/":
        "valuation with no $1B round",
    "https://w.media/reech-corporations-group-signs-heads-of-terms-for-us-2-8-billion-260-mw-ai-data-center-in-vietnam/":
        "heads of terms for a data-centre build, not a signed compute deal",
    "https://w.media/dayone-enters-portugal-with-us-5-42-billion-pego-data-center-campus/":
        "data-centre build a company announces on its own",
    "https://siliconangle.com/2026/12/07/datologyai-raises-100m-at-1b-valuation-to-help-enterprises-train-their-own-ai-models/":
        "round of $100M, under $1B",
}
# the newest day every story was read for the lists above; the daily candidates start after it
CHECKED_TO = "2026-10-20"
_MONEY = re.compile(r"\b(rais\w*|round|funding|financing|series [a-h]|seed|valu\w*|compute|cloud|data cent(?:er|re)s?|GPUs?|"
                    r"chips?|gigawatts?|capacity)\b", re.I)


def candidates(cards: list[dict], since: str = "") -> list[dict]:
    """Stories after CHECKED_TO (or `since`, if later) whose headline names $1B or more next to a funding or compute
    word, that no list here uses and SKIPPED doesn't hold, newest first. Buyouts are AI buyouts' own candidates."""
    since = max(since, CHECKED_TO + "~")
    used = ({r[-1] for r in ROUNDS + COMPUTE} | {u for r in INVEST_SELL + SHARES_BACK for u in r[6:8] if u}
            | set(SKIPPED))
    return [c for c in sorted(cards, key=lambda c: c["date"], reverse=True)
            if c["date"] >= since and c.get("category") != "research"
            and not any(s["url"] in used for s in [c, *(c.get("also") or [])])
            and max((x for _, x in money.amounts(c["title"])), default=0) >= 1e9
            and _MONEY.search(c["title"]) and not money.ACQUIRE.search(c["title"])]


def note_rows(base: str) -> tuple[list[tuple[str, ...]], list[str]]:
    """The rows a branch adds to this file against `base` (main's copy, "" when main has none), as (who, with, what,
    when, story), and the stories it left out."""
    from . import approve
    had = approve.lists_in(base, ("ROUNDS", "COMPUTE", "INVEST_SELL", "SHARES_BACK", "SKIPPED")) if base else {}
    seen = set().union(*had.values()) if had else set()
    rows: list[tuple[str, ...]] = [(f"Round: {w}", n, s, d, u) for d, w, s, b, n, u in ROUNDS if u not in seen]
    rows += [(f"Compute: {w}", o, s + " (reported)" * r, d, u) for d, w, o, s, b, r, u in COMPUTE if u not in seen]
    rows += [(f"Comes back: {x}", y, f"{put}; {back}", m1, u1)
             for x, y, put, m1, back, m2, u1, u2, rep in INVEST_SELL + SHARES_BACK if u1 not in seen]
    return rows, [u for u in SKIPPED if u not in seen]


LANES = [("round", "Funding rounds"), ("compute", "Compute deals"), ("buyout", "Buyouts")]
REP = '<span class="am-rep" title="The figure comes from a news report, not the companies">reported</span>'


def deals() -> list[dict]:
    """Every $1B+ move this year as {day, kind, who, other, shown, b, reported, url, note}, oldest first."""
    out = [dict(day=d, kind="round", who=w, other="", shown=s, b=b, reported=False, url=u, note=n)
           for d, w, s, b, n, u in ROUNDS]
    out += [dict(day=d, kind="compute", who=w, other=o, shown=s, b=b, reported=r, url=u, note="")
            for d, w, o, s, b, r, u in COMPUTE]
    out += [dict(day=d if len(d) == 10 else d + "-15", kind="buyout", who=buyer, other=bought, shown=price.replace(", reported", ""),
                 b=b, reported="reported" in price, url=url, note=what)
            for d, buyer, bought, what, price, b, st, url, *_ in buyouts.DEALS if b and b >= 1 and st != "blocked"]
    return sorted(out, key=lambda r: r["day"])


def _size(b: float) -> int:
    """A dot's width in pixels: its area grows with the money, so $200B is the largest."""
    return round(9 + 2.6 * b ** 0.5)


def _name(r: dict) -> str:
    return f'{r["who"]} → {r["other"]}' if r["kind"] == "buyout" else f'{r["who"]} ↔ {r["other"]}' if r["other"] else r["who"]


def _lanes(rows: list[dict], today: date) -> str:
    """A lane per kind: a dot per deal along the year, the biggest named above its dot."""
    lo = date.fromisoformat(SINCE)
    hi = date(today.year, today.month, 1) + timedelta(days=32)
    hi = date(hi.year, hi.month, 1)
    x = lambda d: round((date.fromisoformat(d) - lo).days / (hi - lo).days * 100, 2)
    months, m = [], lo
    while m < hi:
        months.append(f'<i class="by-gl" style="left:{x(m.isoformat())}%"></i>'
                      f'<span class="by-mo" style="left:{x(m.isoformat())}%">{m:%b}</span>')
        m = date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    out = []
    for kind, label in LANES:
        mine = [(n, r) for n, r in enumerate(rows) if r["kind"] == kind]
        top = {n for n, _ in sorted(mine, key=lambda t: -t[1]["b"])[:1]}
        dots = []
        for n, r in sorted(mine, key=lambda t: -t[1]["b"]):
            left, s = x(r["day"]), _size(r["b"])
            tip = f'{_day(r["day"])} · {_name(r)} · {r["shown"]}{" · reported" * r["reported"]}'
            dots.append(f'<a class="by-dot am-{kind}{" am-r" * r["reported"]}{" by-l" * (left > 60)}" href="{PATH}#am-{n}" '
                        f'style="left:{left}%;--s:{s}px" aria-label="{escape(tip)}" data-tip="{escape(tip)}"></a>')
            if n in top:  # named above its dot, so the name never covers another dot
                side = "r" if left > 75 else "l" if left < 15 else ""
                dots.append(f'<span class="am-lb{" am-lb-" + side if side else ""}" style="left:{left}%">'
                            f'{escape(_name(r))} {escape(r["shown"])}</span>')
        out.append(f'<div class="by-r am-lane"><span class="by-n">{label} <b>{len(mine)}</b></span>'
                   f'<div class="by-tr">{"".join(dots)}</div></div>')
    key = ('<p class="by-key"><span><i class="by-k am-k-round"></i>Funding round</span><span><i class="by-k am-k-compute">'
           '</i>Compute deal</span><span><i class="by-k am-k-buyout"></i>Buyout</span><span><i class="by-k am-k-r"></i>'
           'Figure from a news report</span><span>A bigger dot is more money. Point at a dot to see the deal, click to '
           'jump to its row.</span></p>')
    return (f'<section class="by-ls am-ls am-box"><h2>The big money, month by month</h2>{key}<div class="by-g">'
            f'<div class="by-ax">{"".join(months)}</div>{"".join(out)}</div></section>')


def _day(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.day} {x:%b}"


def _lead(rows: list[dict]) -> str:
    """Two plain findings, from the rows: the biggest round, and who buys the compute since April."""
    big = max((r for r in rows if r["kind"] == "round"), key=lambda r: r["b"])
    late = [r for r in rows if r["kind"] == "compute" and r["day"] >= "2026-04-01"]
    buyers: dict[str, int] = {}
    for r in late:
        buyers[r["who"]] = buyers.get(r["who"], 0) + 1
    who, n = max(buyers.items(), key=lambda t: t[1])
    # two plain sentences, no bold; the feature head above already says what the page counts
    return (f'<p class="by-lead">{escape(who)} was the buyer in {n} of the {len(late)} compute deals of $1B or more '
            f'since April. The biggest funding round on our list: {escape(big["who"])}’s {escape(big["shown"])}, in '
            f'{date.fromisoformat(big["day"]):%B}.</p>')


def _table(rows: list[dict]) -> str:
    kinds = dict(LANES)
    body = "".join(
        f'<tr id="am-{n}"><td class="pc-d" data-f="{date.fromisoformat(r["day"]):%b}">{_day(r["day"])}</td>'
        f'<td data-f="{kinds[r["kind"]]}"><span class="pc-k am-t-{r["kind"]}">{kinds[r["kind"]][:-1]}</span></td>'
        f'<td data-f="{escape(r["who"])}"><b>{escape(_name(r))}</b>'
        + (f'<span class="fx-c">{escape(r["note"])}</span>' if r["note"] else "") + "</td>"
        f'<td class="by-p" data-f="{"Reported" if r["reported"] else "Stated"}">{escape(r["shown"])}{REP if r["reported"] else ""}'
        f' <a class="am-st" href="{escape(r["url"])}" rel="noopener">story</a></td></tr>'
        for n, r in sorted(enumerate(rows), key=lambda t: t[1]["day"], reverse=True))
    return (f'<section class="iw by-all am-box"><h2>Every deal, newest first</h2>'
            f'<div class="iw-fbar"></div><p class="iw-count" aria-live="polite">Showing <b>{len(rows)}</b> of {len(rows)} '
            'deals. Pick a ▾ to filter. <button type="button" class="iw-clear" hidden>Clear filters</button></p>'
            '<table class="pc-rows fx-t xf-t"><thead><tr><th data-seen>Date</th><th>Kind</th><th data-nof>Who</th>'
            f'<th>Amount</th></tr></thead><tbody>{body}</tbody></table></section>\n')


def _circle(rows: list) -> str:
    """A tile per loop: the two companies, what went in (→) and what comes back (←), each linking to its story."""
    def link(u, words):
        return f'<a href="{escape(u)}" rel="noopener">{escape(words)}</a>'
    return "".join(
        f'<li><p class="am-ab">{escape(a)} <span aria-hidden="true">⇄</span> {escape(b)}</p>'
        f'<p class="am-go"><i title="What went in">→</i><span>{link(u1, put)} <small>{m1}</small></span></p>'
        f'<p class="am-back"><i title="What comes back">←</i><span>{link(u2 or u1, back)}{REP if rep else ""} '
        f'<small>{m2}</small></span></p></li>'
        for a, b, put, m1, back, m2, u1, u2, rep in rows)


def _circles() -> str:
    makers = sorted({r[0] for r in INVEST_SELL})
    return ('<section class="am-cc am-box"><h2>Money that comes back</h2>'
            f'<p class="ins-say">{escape(", ".join(makers[:-1]))} and {escape(makers[-1])} each put money into a company '
            'that, in the same deal or an earlier one, agreed to buy their chips or cloud.</p>'
            '<p class="am-key"><span><i class="am-go-k">→</i>What went in</span>'
            '<span><i class="am-back-k">←</i>What comes back</span></p>'
            '<h3>They invest, and the company buys from them</h3>'
            f'<ul class="am-pairs">{_circle(INVEST_SELL)}</ul>'
            '<h3>They sell, and hand the buyer a share of themselves</h3>'
            f'<ul class="am-pairs">{_circle(SHARES_BACK)}</ul></section>\n')


# "About these deals" rows for the added sections, after the stakes' own
LIMITS = [
    ("Big money", "Funding rounds, compute deals (chips, cloud or data-centre space bought ahead) and buyouts of $1B "
     "or more since 1 Jan 2026. Only closed rounds; loans, bonds and fund raises are left out."),
    ("Reported", "The figure came from a news report, not the companies."),
    ("Money that comes back", "Only pairs where our stories show both the money in and the buying back."),
]


def sections(today: date) -> tuple[str, str, str]:
    """The added parts of the page: (the lead line and the month-by-month lanes, money that comes back, every deal)."""
    rows = deals()
    return _lead(rows) + _lanes(rows, today), _circles(), _table(rows)
