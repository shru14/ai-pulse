"""Lab timelines (lab-timelines/): what each AI lab released, repriced, took to new places and switched off, month by
month since July 2026, with the next three months' scheduled shutdowns in a grey column. Releases come from Release
cards and shutdowns from Models being retired, so nothing is entered twice; price changes and new places are checked
by hand here. Labs with a single release are collapsed under the grid. Linked from Releases' strip.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from html import escape
from pathlib import Path

from . import pages, release_cards, retired, rss

PATH = "lab-timelines/"
SINCE = release_cards.SINCE
AHEAD = 92  # days of scheduled shutdowns in the grey column
# an existing model's API price changing: (day it took effect, lab as release_cards.COUNTRY writes it, model, "cut" or
#  "rise", what changed in a few words (shown in the grid), the prices (shown in the lab's table), the story or lab page)
PRICES = [
    ("2026-07-30", "OpenAI", "GPT-5.6 Luna", "cut", "80% cheaper", "Now $0.20 / $1.20 per 1M tokens in / out",
     "https://the-decoder.com/openai-goes-full-china-pricing-mode-with-an-80-percent-cut-to-its-most-affordable-gpt-5-6-model/"),
    ("2026-07-30", "OpenAI", "GPT-5.6 Terra", "cut", "20% cheaper", "Now $2 / $12 per 1M tokens in / out",
     "https://the-decoder.com/openai-goes-full-china-pricing-mode-with-an-80-percent-cut-to-its-most-affordable-gpt-5-6-model/"),
    ("2026-08-16", "DeepSeek", "V4-Pro", "rise", "dearer",
     "Off-peak $0.435 / $0.87 → $0.66 / $1.98 per 1M tokens in / out; a new peak rate of $1.32 / $3.96",
     "https://the-decoder.com/deepseek-launches-an-improved-v4-pro-model-raises-api-prices-and-makes-its-agent-software-open-source/"),
    ("2026-10-07", "Anthropic", "Sonnet 5.5 cache reads", "cut", "half price", "$0.20 → $0.10 per 1M tokens",
     "https://siliconangle.com/2026/10/07/anthropic-releases-claude-haiku-5-5-small-model-and-halves-sonnet-5-5-cache-read-prices/"),
]
# a model reaching places after its launch: (day, lab, model, where, in a few words, the story or lab page)
PLACES = [
    ("2026-07-17", "xAI", "Grok 4.5", "now in the EU", "https://docs.x.ai/developers/release-notes"),
    ("2026-10-13", "Google", "Gemini 4 Argon", "now worldwide",
     "https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-argon/"),
]
# a model the lab took away from its users after launch (not one cancelled before it, nor a feature or app): (day,
#  lab, model, why in a few words as the lab or story gives it, the story or lab page)
PULLED: list[tuple[str, str, str, str, str]] = []
# stories checked and left out, with why
LEFT_OUT = {
    "https://techcentral.co.za/honeylog-ai-licensing-first-party-data/288450/":
        "Opinion on AI content licensing, not a model price or place change",
    "https://pandaily.com/huawei-cloud-maas-openpangu-2-1-pro-api-agents-arkts-ascend-operators":
        "Looks like a new model's launch price, and the page text couldn't be read to show a change",
    "https://pandaily.com/deepseek-model-triggered-search-fetch-fee-change-client-api-pricing":
        "A search and fetch tool fee, not a change to a model's token price",
    "https://the-decoder.com/googles-latest-ai-model-is-faster-cheaper-and-smarter-than-its-flagship-predecessor-from-just-weeks-ago/":
        "A new model's launch price, not a change",
    "https://deepmind.google/blog/genie-4-is-now-available/":
        "Which countries or regions it covers isn't stated (opened to Ultra subscribers, no places named)",
    "https://tecnoblog.net/noticias/microsoft-amplia-linha-propria-de-ia-com-sete-novos-modelos/":
        "New models' launch, not a price or place change",
    "https://tecnoblog.net/noticias/desativou-o-historico-do-gemini-o-google-salva-mesmo-assim/":
        "A consumer app's privacy setting, not a model price or place change",
    "https://energyinnovation.org/expert-voice/a-gas-customer-protection-pledge-can-fix-data-center-gas-price-hikes/":
        "Gas prices for data centres, not an AI model price change",
    "https://olhardigital.com.br/2026/11/18/pro/anthropic-chega-a-bolsa-com-acoes-mais-caras-que-o-previsto/":
        "A company's IPO share price, not a model price change",
    "https://techcrunch.com/2026/11/18/anthropic-reportedly-prices-ipo-at-83-a-share-above-projected-range/":
        "A company's IPO share price, not a model price change",
    "https://olhardigital.com.br/2026/11/18/pro/anthropic-pode-elevar-preco-de-acoes-em-ipo-apos-forte-demanda/":
        "A company's IPO share price, not a model price change",
    "https://www.xataka.com/componentes/disparatado-precio-memoria-almacenamiento-ia-esta-reviviendo-tecnologia-hace-50-anos-cinta-magnetica":
        "Storage hardware prices, not an AI model price change",
    "https://developers.googleblog.com/build-full-stack-android-apps-with-gemini-in-google-ai-studio/":
        "A developer tool feature, not a model price or place change",
    "https://huggingface.co/blog/openrouter":
        "A platform partnership, not a model price or place change",
    "https://www.marktechpost.com/2026/11/14/cmpnd-dspy-wsp-weight-space-programming/":
        "A software library release, not a model price or place change",
    "https://pandaily.com/openjiuwen-rsi-native-agentos-extension-packages-workswarm-system-plugins":
        "Agent plugins rolled back by an agent system, not a model pulled",
    "https://www.marktechpost.com/2026/11/13/best-ai-video-generation-models-2026/":
        "A buyer's comparison of models, not a price change",
    "https://aws.amazon.com/blogs/machine-learning/introducing-usage-based-pricing-for-amazon-sagemaker-ai-bidirectional-streaming/":
        "A cloud service's pricing, not a lab's model API price",
    "https://focustaiwan.tw/business/202611090013":
        "Market and company news, not a model price or place change",
    "https://www.engadget.com/2311855/gemini-4-carbon-now-available-worldwide/":
        "Which countries or regions it covers isn't stated (opened to more users and products, no places named)",
    "https://nairametrics.com/2026/11/10/anthropic-withdraws-ipo-pricing-details-showing-potential-69-3-billion-raise/":
        "A company's IPO filing, not a model price change",
    "https://olhardigital.com.br/2026/11/10/pro/resumo-do-od-novela-nvidia-starship-starlink-no-celular-e-uma-duvida-preco-dinamico-e-legal/":
        "A news roundup, not a model price or place change",
    "https://techcrunch.com/2026/11/09/jensen-huang-pulls-out-of-elevenlabs-summit-amid-nvidia-controversy/":
        "A person leaving an event, not a model pulled",
    "https://aws.amazon.com/blogs/machine-learning/nvidia-nemotron-3-5-super-vl-is-now-available-in-amazon-sagemaker-jumpstart/":
        "Availability on a cloud platform, not countries or regions",
    "https://openai.com/index/chatgpt-enterprise-aws-marketplace":
        "A product on a cloud marketplace, not a model place change",
    "https://www.xataka.com/robotica-e-ia/queria-quitar-aplicaciones-que-android-no-me-deja-borrar-asi-que-le-pedi-a-ia-mi-propio-desinstalador-media-hora-tenia":
        "A how-to about removing apps, not a model pulled",
    "https://cset.georgetown.edu/article/the-u-s-china-ai-competition-two-paths-to-artificial-general-intelligence/":
        "Policy analysis, not a model price or place change",
    "https://www.channelnewsasia.com/business/ubs-ceo-says-ai-investors-had-been-pricing-perfection-until-sectors-sharp-correction-6535121":
        "Investor sentiment, not a model price change",
    "https://www.xataka.com/seleccion/17-000-euros-rtx-5090-espana-comprobamos-locura-precios-disponibilidad-plazos-mejor-gpu-nvidia":
        "GPU hardware prices, not an AI model price change",
    "https://dplnews.com/siri-ai-espanol/":
        "A consumer assistant in a language, not an AI model reaching regions",
    "https://blog.google/innovation-and-ai/technology/developers-tools/introducing-gemini-omni-1-2-flash/":
        "A new model's launch price, not a change",
    "https://pandaily.com/deepseek-harness-1-54-million-daily-active-users-official-plugin-marketplace":
        "A usage statistic for a product, not a model price or place change",
    "https://www.xataka.com/empresas-y-economia/qualcomm-busca-fuera-movil-que-le-quita-crisis-memoria-coches-ia-antenas-para-spacex":
        "A chip company's business, not an AI model price or place change",
    "https://siliconangle.com/2026/11/05/ai-architecture-gaps-keep-agents-demo-mode-oracleaiworld/":
        "An event story about agents, not a model price or place change",
    "https://techcrunch.com/2026/11/04/apple-is-reportedly-cutting-budgets-for-its-internal-ai-usage/":
        "A company's internal AI budget, not a model price change",
    "https://www.thelec.net/news/articleView.html?idxno=15296":
        "A chip comparison, not an AI model price or place change",
    "https://elevenlabs.io/blog/ai-voice-agent-pricing-guide":
        "A pricing guide for a product, not a change to a model's API price",
    "https://openai.com/index/daybreak-red-aws-govcloud":
        "Availability on a cloud platform, not countries or regions",
    "https://olhardigital.com.br/2026/11/03/inteligencia-artificial/chatgpt-ja-alcanca-20-do-volume-de-buscas-do-google-diz-openai/":
        "A usage statistic for an app, not a model price or place change",
    "https://cohere.com/blog/open-source-model-vault":
        "Open models added to a hosting product, not countries or regions",
    "https://techcrunch.com/2026/11/03/google-will-let-schools-disable-its-ai-tools-but-not-without-sacrificing-search/":
        "A school admin setting for products, not a model being pulled",
    "https://research.google/pubs/stakes-adaptive-verification-and-origin-traced-rollback-in-autonomous-agent-workflows/":
        "A research paper about agent rollback, not a model being pulled",
    "https://www.channelnewsasia.com/business/exclusive-australian-outback-data-centre-pulls-timeline-after-regulator-stalls-6511551":
        "A data centre project's timeline, not an AI model",
    "https://openai.com/index/chatgpt-ads-expands-26-new-countries":
        "An ads product in ChatGPT reaching countries, not an AI model",
    "https://cloud.google.com/blog/products/ai-machine-learning/claude-opus-55-and-claude-sonnet-55-available-in-antigravity/":
        "Models added to another company's product, not reaching countries or regions",
    "https://techcrunch.com/2026/10/20/us-orders-federal-agencies-to-remove-chinas-deepseek-ai-from-their-systems/":
        "A government order to remove it, not the lab taking the model away",
    "https://aws.amazon.com/blogs/machine-learning/pegasus-1-5-from-twelvelabs-is-now-available-in-amazon-bedrock/":
        "A model added to a cloud platform, not countries or regions",
    "https://the-decoder.com/deepseek-makes-its-75-percent-discount-permanent-pricing-output-tokens-at-least-34x-below-gpt-5-5/":
        "A promotion made permanent: the old price and the date it took effect aren't stated",
    "https://the-decoder.com/metas-muse-spark-1-1-api-pricing-squeezes-openai-and-anthropic-as-the-ai-price-war-heats-up/":
        "A new model's launch price, not a change",
    "https://the-decoder.com/xai-drops-grok-4-3-with-steep-price-cuts-and-an-imagine-agent-mode-for-creative-projects/":
        "A new model's launch price, not a change",
    "https://the-decoder.com/claude-sonnet-5-continues-anthropics-pattern-of-hiding-price-increases-behind-unchanged-token-rates/":
        "A new model at unchanged token prices, not a change",
    "https://techcrunch.com/2026/06/29/anthropic-and-gov-newsom-forge-deal-allowing-california-government-to-use-claude-at-half-price/":
        "A deal for California agencies, not a public API price; the models and discount aren't stated",
    "https://the-decoder.com/openai-vs-anthropic-a-price-war-over-api-tokens-is-brewing/":
        "Price cuts weighed, none made",
    "https://techcrunch.com/2026/07/13/anthropic-starts-localizing-claude-pricing-for-india-its-biggest-market-after-the-us/":
        "Subscription prices in India, not the API",
    "https://www.marktechpost.com/2026/09/01/anthropic-releases-claude-fable-5-1-and-claude-mythos-5-1-52-6-on-terminal-bench-science-and-75-cheaper-cache-reads/":
        "75% cheaper cache reads: which models it covers isn't stated",
    "https://techcrunch.com/2026/09/01/anthropics-new-fable-release-is-cheaper-less-restrictive/":
        "A new model's launch price, not a change",
    "https://the-decoder.com/alibaba-launches-qwen-audio-3-1-with-five-new-models-and-slashes-ai-audio-prices-by-up-to-95-percent/":
        "New models' launch prices, not a change",
    "https://the-decoder.com/anthropic-drops-the-surcharge-for-million-token-context-windows-making-opus-4-6-and-sonnet-4-6-far-cheaper/":
        "Long-context surcharge dropped, standard price unchanged; its date and the API aren't stated",
    "https://siliconangle.com/2026/04/09/anthropic-openai-target-big-businesses-enterprise-grade-controls-lower-pricing/":
        "Subscription plan prices, not the API",
    "https://techcrunch.com/2026/04/09/chatgpt-pro-plan-100-month-codex/":
        "Subscription price, not the API",
    "https://the-decoder.com/openai-shifts-to-usage-based-pricing-for-codex-in-chatgpt-business-plans/":
        "Codex plan pricing, not the API",
    "https://openai.com/index/codex-flexible-pricing-for-teams":
        "Codex plan pricing, not the API",
    "https://the-decoder.com/claude-cowork-expands-to-all-paid-plans-on-macos-and-windows-with-new-org-controls/":
        "An app's plans, not a model reaching places",
    "https://techcrunch.com/2026/03/26/bytedances-new-ai-video-generation-model-dreamina-seedance-2-0-comes-to-capcut/":
        "An app, not a model reaching countries or regions",
    "https://deepmind.google/blog/gemini-3-1-flash-lite-built-for-intelligence-at-scale/":
        "A new model's launch price, not a change",
    "https://the-decoder.com/bytedances-seed2-0-adds-even-more-price-pressure-on-western-ai-models/":
        "New models' launch prices, not a change",
    "https://the-decoder.com/chinese-ai-lab-zhipu-releases-glm-5-under-mit-license-claims-parity-with-top-western-models/":
        "A new model's release, not a change",
    "https://techcrunch.com/2026/01/27/googles-ai-plus-plan-rolls-out-to-all-markets-including-the-u-s/":
        "A subscription plan, not a model",
    "https://openai.com/index/introducing-chatgpt-go":
        "A subscription plan, not a model",
    "https://techcrunch.com/2026/02/04/alexa-amazons-ai-assistant-is-now-available-to-everyone-in-the-u-s/":
        "An assistant app, not a model",
    "https://techcrunch.com/2026/01/05/alexa-without-an-echo-amazons-ai-chatbot-comes-to-the-web-and-a-revamped-alexa-app/":
        "An assistant app, not a model",
    "https://www.minimax.io/blog/minimax-m31f":
        "A new model's launch price, not a change",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=279066":
        "A temporary Google cut: the model, prices and dates aren't stated",
    "https://olhardigital.com.br/2026/10/21/reviews/openai-amplia-presenca-na-nuvem-e-chega-ao-google-cloud/":
        "Models added to a cloud platform, not countries or regions",
    "https://dplnews.com/anthropic-propone-ley-suspender-ia/":
        "A proposed law, not a model the lab took away",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=279057":
        "A data center deal, not an AI model",
    "https://www.xataka.com/empresas-y-economia/google-suspende-inversion-miles-millones-centros-datos-espana-a-espera-decreto-gobierno":
        "A data center investment, not an AI model",
    "http://www.bernama.com/en/news.php?id=2622246":
        "A company dividend, not an AI model",
    "https://www.channelnewsasia.com/business/stocks-mixed-day-after-ai-related-selloff-oil-prices-rise-again-6485001":
        "Stock market news, not an AI model's price",
    "https://developers.googleblog.com/streaming-comes-to-api-gateway-real-time-and-ai-ready-apis-without-changing-your-spec/":
        "A cloud API product feature, not an AI model",
    "https://www.marktechpost.com/2026/10/20/cloudflare-releases-clairic-a-system-one-extraction-model-on-workers-ai/":
        "A new model release, not a change to an existing one",
    "https://openai.com/index/introducing-gpt-6-1-terra":
        "A new model's launch, not a change to an existing model's price",
    "https://www.apple.com/newsroom/2026/10/siri-ai-is-available-in-more-languages-starting-today/":
        "An assistant app's languages, not an AI model",
    "https://the-decoder.com/openais-partner-content-arrives-in-chatgpt-pre-summarized-while-the-rest-of-the-web-gets-raw-scraps/":
        "About how ChatGPT shows content, not a model's price or places",
    "https://www.itweb.co.za/article/unframe-removes-another-barrier-between-ai-capabilities-and-adoption/KBpdg7pmw2VMLEew":
        "A company product, not an AI model's price or places",
    "https://the-decoder.com/deepmind-founder-hassabis-shortens-agi-timeline-from-five-to-two-to-three-years/":
        "An opinion, not a model change",
    "https://blogs.nvidia.com/blog/cudss-generally-available-engineering-scientific-simulation/":
        "A software library, not an AI model",
    "https://theconversation.com/new-ai-shopping-agents-promise-better-bargains-but-who-pays-the-price-294461":
        "Opinion on shopping agents, not a model price",
    "https://www.xataka.com/seleccion/hoy-coolmod-este-brutal-combo-rebajado-black-friday-pc-gaming-monitor-esquiva-escalada-precios-ia":
        "Hardware deals, not an AI model",
    "https://www.xataka.com/seleccion/intel-i7-nvidia-rtx-precio-top-asi-portatil-gaming-asus-que-mediamarkt-esta-liquidando-hoy-su-outlet":
        "Hardware deals, not an AI model",
    "https://www.xataka.com/seleccion/fichamos-este-portatil-gaming-acer-outlet-mediamarkt-tiene-1-tb-ssd-grafica-nvidia-precio-liquidacion":
        "Hardware deals, not an AI model",
    "https://www.xataka.com/televisores/ultima-sensacion-viral-ia-eliminar-anuncios-bloatware-smart-tv-he-tontificado-mi-chromecast-maravilloso":
        "A TV how-to, not an AI model",
    "https://tecnoblog.net/noticias/usuarios-usam-ia-para-remover-anuncios-e-mudar-interfaces-de-tvs/":
        "A TV how-to, not an AI model",
    "https://siliconangle.com/2026/10/19/minimax-launches-m3-1-flash-model-says-it-cuts-ai-agent-costs-by-70/":
        "A new model's launch price, not a change",
    "https://openai.com/index/openai-models-google-cloud":
        "Models added to a cloud platform, not countries or regions",
    "https://the-decoder.com/openais-upcoming-chat-and-work-merger-in-chatgpt-signals-the-end-of-all-you-can-prompt-pricing/":
        "Subscription pricing of an app, not an API price",
    "https://www.engadget.com/2300253/how-to-use-claude-duet/":
        "An app feature in US preview, not an AI model reaching places",
    "https://the-decoder.com/openai-raises-just-11-billion-of-its-30-billion-target-as-big-investors-lose-their-ai-appetite/":
        "Funding news, not a model change",
    "https://www.channelnewsasia.com/business/us-airlines-deploy-ai-pricing-tools-startups-help-travelers-cash-in-fare-drops-6506646":
        "Airline fares, not an AI model's price",
    "https://www.itweb.co.za/article/itweb-tv-ai-boom-sends-pc-prices-soaring-across-africa/mQwkoM6Y5lE73r9A":
        "Hardware prices, not an AI model",
    "https://techcabal.com/2026/10/30/enzi-oji-udezue-cheaper-ai-africa/":
        "An opinion, not a model change",
    "https://w.media/australian-dc-pipeline-reaches-26-8gw-as-development-shifts-beyond-sydney/":
        "Data centres, not an AI model",
    "https://www.marktechpost.com/2026/10/29/baseten-joey-1-2b-decision-model/":
        "A new model's launch price, not a change",
    "https://www.marktechpost.com/2026/10/29/assemblyai-tts-1-text-to-speech-api-voice-agents/":
        "A new model's launch price, not a change",
    "https://siliconangle.com/2026/10/29/solink-raises-more-than-100m-to-pull-business-data-from-security-cameras-with-ai/":
        "Funding news for a company, not a model change",
    "https://siliconangle.com/2026/10/28/virtana-lets-its-ai-agents-pull-in-agents-from-other-vendors-to-work-it-incidents/":
        "A company product feature, not a model pulled",
    "https://blogs.nvidia.com/blog/local-ai-rtx-spark-laptops-updates-models-agents-games/":
        "Models added to laptops, not countries or regions",
    "https://dplnews.com/lark-llega-mexico/":
        "A workspace app reaching Mexico, not an AI model",
    "https://cloud.google.com/blog/products/ai-machine-learning/gemini-robotics-embodied-reasoning-2-is-now-available-on-google-cloud/":
        "A model added to a cloud platform in preview, with no countries or regions or price change stated",
    "https://www.apple.com/newsroom/2026/10/apple-creator-studio-adds-powerful-new-ai-features-and-even-more-creative-tools/":
        "An app's features, not an AI model",
    "https://pandaily.com/qwen-jiang-guanjun-cncc-personal-agent-framework-model-memory-ecosystem-8000-atomic-capabilities":
        "A talk on an agent framework, not a model change",
    "https://pandaily.com/moore-threads-wuxi-huishan-mtt-s5000-cluster-2112-gpus-92-9-percent-utilization-deepseek-v4-flash":
        "A GPU cluster going commercial, not a model price or place change",
    "https://the-decoder.com/goldman-sachs-pulls-ai-coding-tools-from-traders-and-bankers/":
        "A bank removing tools from its staff, not a lab taking a model away",
    "https://siliconangle.com/2026/11/12/cloud-native-developers-top-21-million-lead-ai-adoption-kubeconna/":
        "Survey news on developers, not a model price or place change",
    "https://techcrunch.com/2026/11/11/nvidias-stock-drops-as-board-reportedly-preps-to-oust-ceo-jensen-huang/":
        "A company's stock and leadership news, not a model price change",
    "https://dplnews.com/openshift-5-ya-esta-disponible-red-hat-suma-agentes-de-ia-a-la-operacion-de-nube-hibrida/":
        "A software platform release, not a model price or place change",
    "https://aws.amazon.com/blogs/machine-learning/amazon-sagemaker-inference-2026-launches-in-review-part-2/":
        "A review of cloud service launches, not a model price or place change",
    "https://www.xataka.com/seleccion/llegan-a-espana-primeros-minipcs-nvidia-rtx-spark-quieres-comprarlos-prepara-cartera":
        "Computer hardware reaching Spain, not an AI model",
    "https://techcentral.co.za/anthropic-81-billion-ipo-biggest-in-history/288534/":
        "A company's IPO, not a model price change",
    "https://siliconangle.com/2026/11/18/after-anthropic-prices-ipo-higher-than-expected-shares-shoot-up-34-trading-debut/":
        "A company's IPO share price, not a model price change",
    "https://japantoday.com/category/tech/anthropic-forges-ahead-with-its-ipo-even-as-ai-fears-mount-and-markets-wobble":
        "A company's IPO, not a model price change",
    "https://techcrunch.com/2026/11/17/google-to-keep-gemini-chats-for-two-months-up-from-72-hours-even-with-history-off/":
        "A consumer app's data retention setting, not a model price, place or pulled change",
    "https://www.together.ai/blog/qwen3-tts":
        "A model added to another company's platform, not countries or regions",
    "https://siliconangle.com/2026/11/18/anthropics-record-breaking-ipo-priced-at-83-per-share-higher-than-expected/":
        "A share price for a stock offering, not an AI model's price",
    "https://openai.com/index/introducing-gpt-6-2-astra-sol":
        "Looks like a new model's launch; the page couldn't be read to show a price or place change",
    "https://about.fb.com/news/2026/11/muse-is-now-available-in-australia/":
        "An app (a personal AI agent) reaching Australia, not an AI model",
    "https://www.channelnewsasia.com/business/us-data-centers-slash-electric-bills-brief-demand-cuts-raising-questions-over-who-pays-6559321":
        "Data centre electricity bills, not a model price change",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=281496":
        "Copper market prices, not an AI model price change",
    "https://techcrunch.com/2026/11/16/cybersecurity-ai-startup-corma-reaches-1b-valuation-in-about-3-months/":
        "A startup's valuation, not a model price change",
    "https://www.marktechpost.com/2026/11/16/alibaba-qwen4-max-release/":
        "Looks like a new model's release; the page couldn't be read to show a price or place change",
    "https://aws.amazon.com/blogs/machine-learning/meta-ads-is-now-available-in-aws-quick/":
        "An advertising product on a cloud platform, not an AI model's price or places",
    "https://olhardigital.com.br/2026/11/20/pro/acoes-da-anthropic-caem-quase-6-apos-estreia-recorde-na-nasdaq/":
        "A company's share price, not a model price change",
    "https://blog.google/innovation-and-ai/products/gemini-app/gemini-lower-memory-devices/":
        "An app on more devices, not an AI model reaching countries or regions",
    "https://the-decoder.com/hugging-face-now-routes-model-requests-through-openrouter-for-the-best-price-or-speed/":
        "A routing service, not a lab's model price change",
    "https://huggingface.co/inworld/voice-isolator":
        "A model page on Hugging Face, no price, place or pulled change stated",
    "https://techcrunch.com/2026/11/23/anthropic-launches-claude-ship-letting-ai-agents-review-fix-and-approve-code-changes/":
        "A coding product launch for Team and Enterprise plans, not a model price, place or pulled change",
    "https://www.404media.co/im-not-going-to-remove-the-repository/":
        "A hacking tool taken down by its author, not an AI model pulled by a lab",
    "https://www.thelec.net/news/articleView.html?idxno=15795":
        "A company's stock price, not a model price change",
    "https://www.channelnewsasia.com/business/stocks-wobble-focus-anthropic-debut-oil-prices-rise-6564336":
        "Stock and oil prices, not a model price change",
    "https://techpolicy.press/could-the-government-seize-anthropic-at-a-discount":
        "Opinion on a company's ownership, not a model price, place or pulled change",
    "https://montrealethics.ai/the-ai-ethics-brief-204-surveillance-pricing-reaches-parliament/":
        "Policy newsletter on consumer pricing practices, not a model price change",
    "https://montrealethics.ai/opening-statement-by-maiei-to-the-standing-committee-on-access-to-information-privacy-and-ethics-ethi-on-its-study-of-the-use-of-artificial-intelligence-in-algorithmic-pricing/":
        "Policy statement on algorithmic pricing, not a model price change",
    "https://www.together.ai/blog/introducing-preemptible-compute-the-same-compute-half-the-price":
        "Cloud compute pricing, not a lab's model API price",
    "https://www.xataka.com/empresas-y-economia/resurgir-jensen-huang-nvidia-apoyo-trump-tiene-precio-a-china-no-le-van-a-pasar":
        "Business analysis of Nvidia, not a model price, place or pulled change",
    "https://techcrunch.com/2026/11/24/tidal-to-ban-and-remove-millions-of-ai-generated-tracks-as-ai-slop-inundates-music-streaming/":
        "A music service removing tracks, not an AI model pulled by a lab",
    "https://blog.google/innovation-and-ai/products/gemini-app/switch-ai-assistants-transfer-history/":
        "An app feature for moving chat history, not a model price, place or pulled change",
    "https://the-decoder.com/gpt-6-2-astra-users-now-hit-limits-40-faster-after-openai-patched-a-pricing-error/":
        "Subscription usage limits after a billing bug, not an API price change",
    "https://www.xataka.com/energia/capital-energy-abandona-su-tercer-centro-datos-aragon-vende-150-mw-a-blackstone-para-su-proyecto-rhodes":
        "A data centre project withdrawn, not a model pulled",
    "https://www.xataka.com/seleccion/no-tiene-pantalla-entrenador-ia-45-dias-bateria-descuento-asi-pulsera-espanola-duckdik-sense":
        "A consumer gadget's discount, not a model price change",
    "https://dplnews.com/microsoft-lanza-en-espana-una-plataforma-para-formar-a-los-docentes-en-inteligencia-artificial/":
        "A training platform launch, not an AI model reaching regions",
    "https://nairametrics.com/2026/11/25/cardoso-says-ai-investment-could-cushion-impact-of-high-energy-prices/":
        "Energy prices and policy, not a model price change",
    "https://olhardigital.com.br/2026/11/30/pro/resumo-do-od-no-aniversario-do-chatgpt-a-festa-da-ia-chega-ao-fim/":
        "A news roundup about Nvidia's chief and ChatGPT's anniversary, no model price, place or pulled change",
    "https://tecnoblog.net/noticias/desenvolvedor-do-linux-remove-codigo-para-calar-ias-que-apontam-bugs/":
        "Code removed from the Linux kernel, not an AI model pulled",
    "https://www.xataka.com/robotica-e-ia/google-quiere-que-gemini-4-neon-sea-tu-modelo-para-casi-todo-rapido-que-carbon-barato-tarea":
        "A new model's launch price, not a change",
    "https://the-decoder.com/google-ships-gemini-4-neon-its-fourth-new-gemini-model-in-a-month/":
        "A new model's launch price, not a change",
    "https://arxiv.org/abs/2612.02442":
        "A research paper, not a model price, place or pulled change",
    "https://olhardigital.com.br/2026/12/01/pro/chips-proibidos-da-nvidia-aparecem-em-servidores-de-empresas-ligadas-a-alice-huang-na-china/":
        "Chip export news, not an AI model price, place or pulled change",
    "https://www.channelnewsasia.com/business/anthropic-shakes-post-ipo-slump-surpass-debut-opening-price-6597056":
        "A company's share price, not a model price change",
    "https://www.channelnewsasia.com/business/c3ai-withdraws-full-year-forecast-it-shifts-new-c3-code-business-model-6600431":
        "A company's financial forecast, not a model price or place change",
    "https://nairametrics.com/2026/12/02/anthropic-stock-cfds-are-now-available-on-justmarkets/":
        "Trading of a company's shares, not a model price or place change",
    "https://www.marktechpost.com/2026/12/02/cheaper-aws-alternatives/":
        "A comparison of cloud providers, not a model price change",
    "https://techcrunch.com/2026/12/02/openai-rolls-out-dots-agent-to-chatgpt-plus/":
        "A consumer app feature for subscribers, not a model price or place change",
    "https://mistral.ai/news/glm-5-4/":
        "Another lab's model added to a cloud service, not a lab's own model reaching new places",
    "https://japantoday.com/category/world/nvidia%27s-huang-denies-sharing-secrets-with-suspected-china-spy-as-trump-comes-to-his-defense1":
        "Company and political news, not a model price or place change",
    "https://www.thelec.net/news/articleView.html?idxno=15755":
        "A company's IPO, not a model price change",
    "https://siliconangle.com/2026/11/18/googles-latest-midtier-model-gemini-4-neon-is-three-times-faster-than-carbon-and-wins-on-some-metrics/":
        "A new model's launch, not a change to an existing model's price",
    "https://about.fb.com/news/2026/12/muse-is-now-available-in-india-the-worlds-first-personal-ai-agent-built-for-everyone/":
        "An agent app reaching India, no model named",
    "https://www.engadget.com/2348587/muse-is-starting-to-roll-out-to-meta-smart-glasses/":
        "An agent app on glasses (US beta), not a model reaching regions",
    "https://the-decoder.com/deepseeks-newest-model-beat-rivals-on-hacking-performance-and-price/":
        "A benchmark report; the price shown is a test cost, not an API price change",
    "https://siliconangle.com/2026/12/08/meta-launches-muse-ember-1-1-with-major-efficiency-improvements/":
        "A new model's launch price, not a change",
    "https://www.together.ai/blog/kimi-k3-1-pro-api":
        "A new model's launch price, not a change to an existing model's price",
    "https://www.together.ai/blog/step-5-api":
        "A new model's launch on a host, not a price or place change",
    "https://www.databricks.com/blog/databricks-decisions-api-now-generally-available-28x-faster-and-10x-cheaper-frontier-llms":
        "A product going generally available, regions not named, not a model price or place change",
    "https://www.xataka.com/robotica-e-ia/meta-lanza-espana-muse-su-agente-ia-gratuito-capaz-realizar-compras-gestionar-correos-reservar-viajes":
        "An agent app reaching Spain, no model named",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=283555":
        "An agent app reaching South Korea, no model named",
    "https://techcrunch.com/2026/12/09/as-google-launches-its-ai-agent-minis-metas-muse-comes-to-messenger/":
        "Agent apps and a Messenger feature, not a model price or place change",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=284153":
        "Consumer price statistics, not an AI model price change",
    "https://www.xataka.com/ordenadores/llega-a-espana-asus-proart-gr1x-rtx-spark-1-petaflop-ia-agentica-15-centimetros":
        "Hardware reaching Spain, not an AI model",
    "https://the-decoder.com/google-opens-background-computer-use-to-free-gemini-mac-users/":
        "An app feature for free users, not a model price or place change",
    "https://olhardigital.com.br/2026/12/15/pro/nvidia-suspende-envio-de-chips-de-ia-autorizados-pelos-eua-a-china/":
        "Chip shipments, not an AI model pulled",
    "https://openai.com/business/customer-stories/meesho-code-review-codex":
        "A customer story, not a model price, place or pulled change",
    "https://www.itweb.co.za/article/xiaomi-18-pro-max-launches-in-sa-new-era-of-smartphone-innovation-with-dual-200mp-leica-cameras-ai-powered-back-display/xnklOvz1Xaoq4Ymz":
        "A phone launch, not an AI model",
    "https://huggingface.co/Qwen/Qwen4-35B-A3B":
        "A new model's release, not a price or place change",
    "https://www.engadget.com/2334587/characterai-reaches-a-deal-to-sell-whats-left-of-its-brand-and-business/":
        "A company sale, not an AI model pulled",
    "https://olhardigital.com.br/2026/12/10/inteligencia-artificial/chatgpt-podera-bloquear-conversas-e-suspender-contas-por-violencia/":
        "An app moderation policy, not a model price, place or pulled change",
    "https://www.dawn.com/news/2050290/nvidia-slashes-huang-salary-to-1-as-chipmaker-details-mounting-legal-woes":
        "A salary cut at Nvidia, not a model price change",
    "https://www.dawn.com/news/2050290/nvidia-slashes-huangs-salary-to-1-as-chipmaker-details-mounting-legal-woes":
        "A salary cut at Nvidia, not a model price change",
    "https://arxiv.org/abs/2612.21769":
        "Not a model price, place or pulled change",
    "https://www.engadget.com/2345900/court-docs-detail-meta-plan-to-buy-millions-of-dollars-worth-of-books-for-ai-training/":
        "Not a model price, place or pulled change",
    "https://datacenterpost.com/tee-up-for-a-purpose-the-first-annual-nomad-ho%ca%bbohui-invitational-comes-to-o%ca%bbahu/?utm_source=rss&utm_medium=rss&utm_campaign=tee-up-for-a-purpose-the-first-annual-nomad-ho%25ca%25bbohui-invitational-comes-to-o%25ca%25bbahu":
        "Not a model price, place or pulled change",
    "https://www.microsoft.com/en-us/research/blog/small-model-edits-can-remove-ai-refusal-behavior-but-a-training-based-defense-persists/":
        "Not a model price, place or pulled change",
    "https://theconversation.com/ai-is-making-cyber-crime-cheaper-can-australian-businesses-catch-up-298720":
        "Not a model price, place or pulled change",
    "https://the-decoder.com/openai-details-codexs-persistent-mode-for-keeping-gpt-6-3-astra-working-without-repeated-prompts/":
        "Not a model price, place or pulled change",
    "https://the-decoder.com/google-releases-gemini-transcribe-1-and-gemini-transcribe-live-1-with-lower-prices-and-fewer-errors/":
        "New models' launch prices, not a change to an existing model's price",
    "https://www.dawn.com/news/2050290/nvidia-slashes-ceo-huangs-salary-to-1-as-chipmaker-details-mounting-legal-woes":
        "A salary cut at Nvidia, not a model price change",
    "https://w.media/nextdc-pushes-back-against-goodman-and-digital-realty-as-stake-reaches-19-9/":
        "Not a model price, place or pulled change",
    "https://www.channelnewsasia.com/business/apollo-ceo-warns-some-risks-ai-ecosystem-if-dominant-player-pulls-back-6659081":
        "Not a model price, place or pulled change",
    "https://www.businesskorea.co.kr/news/articleView.html?idxno=283242":
        "Not a model price, place or pulled change",
    "https://the-decoder.com/ai-is-turning-the-search-for-anti-aging-pills-into-a-faster-cheaper-race-though-proof-remains-elusive/":
        "Not a model price, place or pulled change",
    "https://www.microsoft.com/en-us/research/publication/the-price-of-local-stopping-in-distributed-mean-estimation/":
        "Not a model price, place or pulled change",
    "https://datacenterpost.com/before-residents-come-to-the-hearing-they-ask-ai/?utm_source=rss&utm_medium=rss&utm_campaign=before-residents-come-to-the-hearing-they-ask-ai":
        "Not a model price, place or pulled change",
    "https://siliconangle.com/2026/12/03/three-holes-and-a-truck-what-the-pga-tours-ai-playbook-can-teach-enterprise-it/":
        "Not a model price, place or pulled change",
    "https://elevenlabs.io/blog/nerdwallet":
        "Not a model price, place or pulled change",
}
# the newest day every story was read for PRICES, PLACES and LEFT_OUT; the daily job moves it on
CHECKED_TO = "2026-10-18"
# a headline that may be a price change or a model reaching new places
_PRICE = re.compile(r"\b(price[sd]?|pricing|cheaper|dearer|discount|per million|per 1M|halves|slash(es)?)\b", re.I)
_PLACE = re.compile(r"\b(now available|available (in|to)|rolls? out (in|to)|expands? to|arrives? in|launch(es)? in|"
                    r"comes? to|reaches)\b", re.I)
_PULL = re.compile(r"\b(pull(s|ed)?|withdraw[sn]?|withdrew|roll(s|ed)? back|rollback|revert(s|ed)?|takes? down|"
                   r"taken down|removes?|suspend(s|ed)?|disables?)\b", re.I)


def candidates(cards: list[dict], since: str = "", today: date | None = None) -> list[dict]:
    """Stories from after CHECKED_TO (or `since`, if later) that no row uses and LEFT_OUT doesn't hold, whose headline
    may be an AI model's price change, its reaching new places or its being pulled. Newest first."""
    since = max(since, CHECKED_TO + "~")
    used = {r[-1] for r in PRICES + PLACES + PULLED} | set(LEFT_OUT)
    return [c for c in sorted(cards, key=lambda c: c["date"], reverse=True)
            if c["date"] >= since and not any(s["url"] in used for s in [c, *(c.get("also") or [])])
            and any(_PRICE.search(s["title"]) or _PLACE.search(s["title"]) or _PULL.search(s["title"]) for s in [c, *(c.get("also") or [])])]


def note(base: str, branch: str) -> tuple[str, str, str] | None:
    """The project inbox's note for a timelines/<day> branch: each price change and new place it adds, and the
    stories it left out; None when it adds nothing. `base` is main's copy of this file."""
    from . import approve
    had = approve.lists_in(base, ("PRICES", "PLACES", "PULLED", "LEFT_OUT"))
    rows = [(d, lab, m, f"Price {k}: {detail}", u) for d, lab, m, k, _, detail, u in PRICES if u not in had["PRICES"]]
    rows += [(d, lab, m, where, u) for d, lab, m, where, u in PLACES if u not in had["PLACES"]]
    rows += [(d, lab, m, f"Pulled: {why}", u) for d, lab, m, why, u in PULLED if u not in had["PULLED"]]
    dropped = [u for u in LEFT_OUT if u not in had["LEFT_OUT"]]
    if not rows and not dropped:
        return None
    return approve.note("Lab timelines", f"change{'s' * (len(rows) != 1)}", branch,
                        ("Day", "Lab", "Model", "What changed", "Source"), sorted(rows), dropped)


def events(saved: dict, today: date) -> list[dict]:
    """Every row on the timelines since SINCE: releases, price changes, new places, and shutdowns up to AHEAD days
    from today (a shutdown day's models in one row)."""
    end = (today + timedelta(days=AHEAD)).isoformat()
    ev = [{"day": r["day"], "lab": r["lab"], "kind": "release", "weights": r["weights"], "text": r["model"],
           "detail": r["weights"] + (f" · launch price {r['price'].split('|')[0]}" if r["price"].split("|")[0] else ""),
           "url": r["url"]} for r in release_cards.rows()]
    ev += [{"day": d, "lab": lab, "kind": k, "text": f"{m} {short}", "detail": detail, "url": u}
           for d, lab, m, k, short, detail, u in PRICES if d >= SINCE]
    ev += [{"day": d, "lab": lab, "kind": "place", "text": f"{m} {where}", "detail": "", "url": u}
           for d, lab, m, where, u in PLACES if d >= SINCE]
    ev += [{"day": d, "lab": lab, "kind": "pulled", "text": f"{m} pulled", "detail": why, "url": u}
           for d, lab, m, why, u in PULLED if d >= SINCE]
    for lab, got in saved.items():
        days = defaultdict(list)
        for r in got.get("rows", []):
            if SINCE <= r["shuts"] <= end:
                days[r["shuts"]].append(r["model"])
        ev += [{"day": d, "lab": lab, "kind": "shut", "n": len(ms), "text": ", ".join(ms), "detail": "",
                "url": f"/{retired.PATH}"} for d, ms in days.items()]
    return sorted(ev, key=lambda e: e["day"])


_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def _months(today: date) -> list[str]:
    y, m = map(int, SINCE[:7].split("-"))
    out = []
    while (y, m) <= (today.year, today.month):
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


DOT = {"Open": "lt-o", "Weights only": "lt-wo", "Closed": "lt-c"}


def _cell(es: list[dict], ahead: bool) -> str:
    out = [f'<span class="lt-r"><b class="lt-dot {DOT[e["weights"]]}"></b>{escape(e["text"])}</span>'
           for e in es if e["kind"] == "release"]
    out += [f'<span class="lt-p">{"↓" if e["kind"] == "cut" else "↑" if e["kind"] == "rise" else "+"} '
            f'{escape(e["text"])}</span>' for e in es if e["kind"] in ("cut", "rise", "place")]
    out += [f'<span class="lt-x">✕ {escape(e["text"])}</span>' for e in es if e["kind"] == "pulled"]
    n = sum(e["n"] for e in es if e["kind"] == "shut")
    if n:
        out.append(f'<span class="lt-s">{n} shut down{" (scheduled)" if ahead else ""}</span>')
    return "".join(out)


def _details(lab: str, es: list[dict], today: date) -> str:
    what = {"release": "Release", "cut": "Price cut", "rise": "Price rise", "place": "New places", "pulled": "Pulled",
            "shut": "Shut down"}
    rows = []
    for e in sorted(es, key=lambda e: e["day"], reverse=True):
        if e["kind"] == "shut":
            kind = "Shuts down" if e["day"] > today.isoformat() else "Shut down"
            text = (f'<a href="{e["url"]}">{e["n"]} model{"s" * (e["n"] != 1)}</a>'
                    f'<small>{escape(e["text"])}</small>')
        else:
            kind = what[e["kind"]]
            text = (f'<a href="{escape(e["url"])}" rel="noopener">{escape(e["text"])}</a>'
                    + (f'<small>{escape(e["detail"])}</small>' if e["detail"] else ""))
        rows.append(f'<tr><td class="rm-d">{_day(e["day"])}</td><td>{kind}</td><td>{text}</td></tr>')
    return (f'<section class="lt-lab" data-lab="{escape(lab, quote=True)}" hidden><h2>{escape(lab)}</h2>'
            '<div class="rm-wrap"><table class="mt rm-t lt-d"><thead><tr><th>Date</th><th>What</th><th>Details</th>'
            '</tr></thead><tbody>' + "".join(rows) + "</tbody></table></div></section>")


def _day(d: str) -> str:
    y, m, day = d.split("-")
    return f"{int(day)} {_MONTHS[int(m) - 1]} {y}"


def _lead(by: dict, today: date) -> str:
    since = _day(SINCE).rsplit(" ", 1)[0]
    rel = Counter({lab: sum(e["kind"] == "release" for e in es) for lab, es in by.items()})
    shut = Counter({lab: sum(e.get("n", 0) for e in es) for lab, es in by.items()})
    say = []
    for counts, verb in ((rel, "released the most models"), (shut, "shut down or scheduled for shutdown the most models")):
        if not counts or not max(counts.values()):
            continue
        top = max(counts.values())
        names = sorted(lab for lab, n in counts.items() if n == top)
        who = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        say.append(f"{who} {verb} ({top})")
    return f"Since {since}, " + ". ".join(say) + "." if say else ""


# the lab buttons and the collapsed labs, in the reader's browser
SCRIPT = """<script>
(()=>{const pg=document.querySelector('.lt');
pg.querySelectorAll('.lt-name').forEach(b=>b.addEventListener('click',()=>{const on=b.getAttribute('aria-pressed')!=='true';
pg.querySelectorAll('.lt-name').forEach(o=>o.setAttribute('aria-pressed','false'));
pg.querySelectorAll('.lt-lab').forEach(s=>s.hidden=!on||s.dataset.lab!==b.dataset.lab);
if(on){b.setAttribute('aria-pressed','true');pg.querySelector('.lt-lab:not([hidden])').scrollIntoView({behavior:'smooth',block:'nearest'})}}));
const more=pg.querySelector('.lt-more');if(more)more.addEventListener('click',()=>{const t=pg.querySelector('.lt-few'),open=t.hidden;
t.hidden=!open;more.setAttribute('aria-expanded',open);more.textContent=open?more.dataset.hide:more.dataset.show})})();
</script>"""


def body(ev: list[dict], today: date) -> str:
    months = _months(today)
    by = defaultdict(list)
    for e in ev:
        by[e["lab"]].append(e)
    nrel = lambda lab: sum(e["kind"] == "release" for e in by[lab])  # noqa: E731
    one = lambda lab: len(by[lab]) == 1 and by[lab][0]["kind"] == "release"  # noqa: E731
    order = sorted(by, key=lambda lab: (-nrel(lab), -len(by[lab]), lab))
    main, few = [lab for lab in order if not one(lab)], [lab for lab in order if one(lab)]
    now = today.isoformat()

    def row(lab: str) -> str:
        cells = "".join(f'<td data-l="{_MONTHS[int(m[5:]) - 1]} {m[:4]}">'
                        f"{_cell([e for e in by[lab] if e['day'][:7] == m and e['day'] <= now], False)}</td>"
                        for m in months)  # data-l: the month, for phones, where each lab is a card
        cells += f'<td class="lt-fut" data-l="Next 3 months">{_cell([e for e in by[lab] if e["day"] > now], True)}</td>'
        return (f'<tr><th scope="row"><button type="button" class="lt-name" data-lab="{escape(lab, quote=True)}" '
                f'aria-pressed="false">{escape(lab)}</button></th>{cells}</tr>')

    head = "".join(f"<th>{_MONTHS[int(m[5:]) - 1]}{' ' + m[:4] if m[5:] == '01' else ''}</th>" for m in months)
    limits = [
        ("Releases", "New models from Release cards. Dot: green, open for commercial use; orange, download only; black, "
         "nothing to download."),
        ("↓ ↑ Price", "A model's API price cut or raised after launch, checked against its story or the lab's page. A "
         "cheaper new model is a release, not a cut."),
        ("+ New places", "A model reaching new countries after launch, as the lab or a story names them."),
        ("Shut down", "From Models being retired: OpenAI, Anthropic, Google and Mistral models switched off, or due "
         "within three months (the grey column). Other labs give no dates."),
    ] + ([("✕ Pulled", "A model the lab withdrew after launch. Cancelled models and removed app features don't "
           "count.")] if PULLED else []) + [
        ("Each lab", "Tap a name for its rows, each linked to its source."),
    ]
    few_rows = (f'<tbody class="lt-few" hidden>{"".join(row(lab) for lab in few)}</tbody>' if few else "")
    more = (f'<button type="button" class="lt-more" aria-expanded="false" '
            f'data-show="{len(few)} more labs with one release each: show them" data-hide="Hide them">'
            f'{len(few)} more labs with one release each: show them</button>' if few else "")
    return ('<div class="ft jb rm lt">\n'
            + pages.feature_head(PATH, "Lab timelines", "Who ships, who reprices, who switches models off?",
                                 escape(_lead(by, today)))
            + '<div class="lt-leg"><span><b class="lt-dot lt-o"></b>Open weights</span><span><b class="lt-dot lt-wo"></b>'
            'Weights only</span><span><b class="lt-dot lt-c"></b>Closed</span><span class="lt-p">↓ price cut · ↑ price '
            'rise · + new places</span>' + ('<span class="lt-x">✕ pulled</span>' if PULLED else "")
            + '<span class="lt-s">grey = scheduled</span></div>\n'
            '<div class="rm-wrap lt-wrap"><table class="mt lt-t"><thead><tr><th>Lab</th>' + head
            + '<th class="lt-fut">Next 3 months</th></tr></thead><tbody>' + "".join(row(lab) for lab in main)
            + "</tbody>" + few_rows + "</table></div>\n" + more
            + "".join(_details(lab, by[lab], today) for lab in order)
            + '\n<section class="jb-lim am-about"><h2>About these timelines</h2>\n'
            + "".join(f"<details><summary>{escape(a)}</summary><p>{escape(b)}</p></details>" for a, b in limits)
            + "</section></div>\n" + SCRIPT)


def build(conn, cards: list[dict], out: Path, today) -> list[str]:
    ev = events(retired.load(conn), today)
    if not ev:
        return []
    what = ("What each AI lab released, repriced and switched off, month by month since July 2026, with the "
            "shutdowns scheduled for the next three months.")
    data = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Lab timelines", "description": what,
            "url": f"{rss.SITE}{PATH}"}
    (out / PATH).mkdir(parents=True, exist_ok=True)
    (out / PATH / "index.html").write_text(
        pages.page("Lab timelines · Pulse Central", what, PATH, body(ev, today), data, pages.frame(conn, len(cards)),
                   ("/releases/", "Back to Releases"),
                   "Releases come from Release cards and shutdowns from the labs' own deprecation pages. Price "
                   "changes and new places are added once checked by hand."),
        encoding="utf-8")
    return [PATH]
