"""Release cards (release-cards/): every new AI model from the labs we follow (COUNTRY, the same list for US and
Chinese labs) since 1 July 2026, newest first, with whether its weights can be downloaded, under what licence, where it
can be used and its price at launch. Any kind of model counts, found on the lab's own pages, its Hugging Face or GitHub,
or in a story; no count of news outlets (until 7 Dec 2026 a release needed two outlets within three days, which our
mostly English sources met far less often for Chinese labs). Tools, quantised copies and fine-tunes of another lab's
model don't count. Every row was checked by hand: weights and licence on the model's Hugging Face
page and its licence text, the rest against the story or lab page it links to. Linked from Releases' strip.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from html import escape
from pathlib import Path

from . import pages, rss

PATH = "release-cards/"
SINCE = "2026-07-01"
# each lab's home country, as the stories give it
COUNTRY = {
    "Alibaba": "China", "Amazon": "US", "Aleph Alpha": "Germany", "Anthropic": "US", "Baidu": "China", "Black Forest Labs": "Germany",
    "Cisco": "US",
    "Cloudflare": "US", "DeepSeek": "China", "Google": "US", "IBM": "US", "Meta": "US", "Microsoft": "US",
    "MiniMax": "China", "Mistral": "France", "Moonshot": "China", "Nvidia": "US", "OpenAI": "US", "PolyAI": "UK",
    "Poolside": "France", "PrismML": "US", "Reflection AI": "US", "Ricursive Intelligence": "US", "StepFun": "China", "Tencent": "China",
    "Thinking Machines": "US", "Writer": "US", "xAI": "US", "Z.ai": "China",
}
# Open: weights can be downloaded and used commercially (a licence may still ask big companies for a deal);
# Weights only: weights can be downloaded but the licence bars commercial use; Closed: no weights to download
WEIGHTS = ("Open", "Weights only", "Closed")
# (day, lab, model, weights, access note, licence as the lab names it, its main limit, where it can be used ("" =
#  no limits stated), whether that leaves places out, price at launch on the lab's own API ($ in / $ out per 1M
#  tokens; "|" then a note), the story or lab page, the weights' Hugging Face page)
RELEASES = [
    ("2026-04-17", "Alibaba", "Qwen3.6-35B-A3B", "Open", "", "Apache-2.0", "", "", False, "",
     "https://the-decoder.com/alibabas-open-model-qwen3-6-leads-googles-gemma-4-across-agentic-coding-benchmarks/",
     "https://huggingface.co/Qwen/Qwen3.6-35B-A3B"),
    ("2026-04-20", "Moonshot", "Kimi K2.6", "Open", "", "Modified MIT License",
     "Products over 100M monthly users or $20M a month must show \"Kimi K2.6\"", "", False, "",
     "https://the-decoder.com/open-weight-kimi-k2-6-takes-on-gpt-5-4-and-claude-opus-4-6-with-agent-swarms/",
     "https://huggingface.co/moonshotai/Kimi-K2.6"),
    ("2026-04-23", "OpenAI", "GPT-5.5", "Closed", "API from 25 Apr", "", "", "", False, "$5 / $30",
     "https://the-decoder.com/openai-unveils-gpt-5-5-claims-a-new-class-of-intelligence-at-double-the-api-price/", ""),
    ("2026-04-24", "DeepSeek", "DeepSeek V4 Preview", "Open", "", "MIT", "", "", False,
     "Flash $0.14 / $0.28; Pro $1.74 / $3.48",
     "https://the-decoder.com/as-agentic-ai-pushes-rivals-to-raise-prices-and-cap-usage-deepseek-ships-a-good-enough-model-for-almost-nothing/",
     "https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro"),
    ("2026-04-28", "Nvidia", "Nemotron 3 Nano Omni", "Open", "", "NVIDIA Open Model Agreement",
     "Licence ends if you sue alleging the model infringes patents or copyright", "", False, "",
     "https://blogs.nvidia.com/blog/nemotron-3-nano-omni-multimodal-ai-agents/",
     "https://huggingface.co/nvidia/Nemotron-3-Nano-Omni-30B-A3B-Reasoning-BF16"),
    ("2026-05-05", "OpenAI", "GPT-5.5 Instant", "Closed", "In the API as chat-latest", "", "", "", False, "",
     "https://techcrunch.com/2026/05/05/openai-releases-gpt-5-5-instant-a-new-default-model-for-chatgpt/", ""),
    ("2026-05-19", "Google", "Gemini 3.5 Flash", "Closed", "", "", "", "", False, "$1.50 / $9",
     "https://the-decoder.com/googles-gemini-3-5-flash-follows-anthropic-and-openai-in-making-newer-ai-models-significantly-pricier/", ""),
    ("2026-05-19", "Google", "Gemini Omni Flash", "Closed", "No API at launch; preview from 30 Jun", "", "", "", False, "",
     "https://techcrunch.com/2026/05/19/googles-gemini-omni-turns-images-audio-and-text-into-video-and-thats-just-the-start/", ""),
    ("2026-05-28", "Anthropic", "Claude Opus 4.8", "Closed", "", "", "", "", False, "$5 / $25",
     "https://the-decoder.com/anthropic-ships-claude-opus-4-8-as-a-modest-but-tangible-improvement-that-tops-gpt-5-5-in-most-benchmarks/", ""),
    ("2026-05-31", "Nvidia", "Cosmos 3", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://the-decoder.com/nvidia-bets-big-on-physical-ai-at-gtc-taipei-with-a-new-world-model-driving-brain-and-open-humanoid-robot/",
     "https://huggingface.co/nvidia/Cosmos3-Super"),
    ("2026-06-01", "MiniMax", "MiniMax M3", "Open", "Weights promised within 10 days", "MiniMax Community License",
     "Companies over $20M a year need MiniMax's permission", "", False, "",
     "https://the-decoder.com/minimax-m3-open-weight-model-with-a-million-token-context-challenges-proprietary-leaders/",
     "https://huggingface.co/MiniMaxAI/MiniMax-M3"),
    ("2026-06-01", "Nvidia", "Nemotron 3 Ultra", "Open", "Weights from 4 Jun", "OpenMDW-1.1", "", "", False, "",
     "https://the-decoder.com/nvidias-nemotron-3-ultra-becomes-the-smartest-open-us-model-but-china-still-leads/",
     "https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16"),
    ("2026-06-09", "Google", "Gemini 3.5 Live Translate", "Closed", "Preview for developers and businesses", "", "", "",
     False, "",
     "https://the-decoder.com/googles-gemini-3-5-live-translate-delivers-real-time-voice-translation-across-70-languages/", ""),
    ("2026-06-10", "Google", "DiffusionGemma", "Open", "", "Apache-2.0", "", "", False, "",
     "https://the-decoder.com/googles-new-open-model-diffusiongemma-generates-text-from-noise-instead-of-word-by-word/",
     "https://huggingface.co/google/diffusiongemma-26B-A4B-it"),
    ("2026-06-15", "Z.ai", "GLM-5.2", "Open", "", "MIT", "", "", False, "",
     "https://the-decoder.com/zhipu-ais-glm-5-2-closes-in-on-closed-source-leaders-in-coding-marathons/",
     "https://huggingface.co/zai-org/GLM-5.2"),
    ("2026-06-30", "Google", "Nano Banana 2 Lite", "Closed", "", "", "", "", False, "$0.034|an image at 1K",
     "https://the-decoder.com/google-launches-nano-banana-2-lite-for-fast-ai-images-and-gemini-omni-flash-for-video-via-api/", ""),
    ("2026-07-02", "Mistral", "Leanstral 1.5", "Open", "", "Apache-2.0", "", "", False, "Free API",
     "https://mistral.ai/news/leanstral-1-5/", "https://huggingface.co/mistralai/Leanstral-1.5-119B-A6B"),
    ("2026-07-08", "OpenAI", "GPT-Live", "Closed", "No API at launch", "", "", "", False, "",
     "https://www.marktechpost.com/2026/07/08/openai-releases-gpt-live-and-gpt-live-1-mini-full-duplex-voice-models-that-delegate-deeper-reasoning-to-gpt-5-5/", ""),
    ("2026-07-08", "xAI", "Grok 4.5", "Closed", "", "", "", "Not in the EU at launch; EU from 17 Jul", True, "$2 / $6",
     "https://docs.x.ai/developers/release-notes", ""),
    ("2026-07-09", "Meta", "Muse Spark 1.1", "Closed", "", "", "", "API preview in the US only at launch", True,
     "$1.25 / $4.25", "https://www.marktechpost.com/2026/07/09/meta-superintelligence-labs-releases-muse-spark-1-1/", ""),
    ("2026-07-15", "Thinking Machines", "Inkling", "Open", "", "Apache-2.0", "", "", False, "",
     "https://www.marktechpost.com/2026/07/15/thinking-machines-lab-releases-inkling-a-975b-parameter-open-weights-multimodal-moe-with-41b-active-parameters-and-controllable-thinking-effort/",
     "https://huggingface.co/thinkingmachines/Inkling"),
    ("2026-07-16", "Moonshot", "Kimi K3", "Open", "Weights from 27 Jul", "Kimi K3 License",
     "API businesses over $20M a year need a deal with Moonshot", "", False, "$3 / $15",
     "https://www.marktechpost.com/2026/07/16/moonshot-ai-releases-kimi-k3-a-2-8-trillion-parameter-open-moe-model-with-kimi-delta-attention-and-1m-context/",
     "https://huggingface.co/moonshotai/Kimi-K3"),
    ("2026-07-21", "Poolside", "Laguna S 2.1", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://the-decoder.com/poolsides-laguna-s-2-1-is-a-small-open-weight-coding-model-that-punches-well-above-its-size/",
     "https://huggingface.co/poolside/Laguna-S-2.1"),
    ("2026-07-24", "Anthropic", "Claude Opus 5", "Closed", "", "", "", "", False, "$5 / $25",
     "https://the-decoder.com/anthropic-claims-its-new-claude-opus-5-delivers-near-fable-5-performance-at-half-the-token-price/", ""),
    ("2026-07-27", "Microsoft", "MAI-Cyber-1-Flash", "Closed", "Gated access", "", "", "", False, "",
     "https://www.marktechpost.com/2026/07/28/microsoft-ai-releases-mai-cyber-1-flash-a-5b-active-parameter-cyber-model-that-pushes-mdash-to-95-95-on-cybergym/", ""),
    ("2026-07-28", "Google", "Gemini Robotics 2", "Closed", "Early access by waitlist", "", "", "", False, "",
     "https://the-decoder.com/google-deepmind-unveils-gemini-robotics-2-to-power-robots-of-all-shapes-from-tabletop-arms-to-humanoids/", ""),
    ("2026-07-28", "MiniMax", "MiniMax H3", "Open", "", "MiniMax H3 Community License",
     "Companies over $20M a year need MiniMax's permission", "", False, "",
     "https://the-decoder.com/chinas-minimax-h3-is-the-first-open-model-to-top-an-ai-video-ranking/",
     "https://huggingface.co/MiniMaxAI/MiniMax-H3"),
    ("2026-07-30", "PolyAI", "Dialog-RSN-1", "Closed", "Only on PolyAI's own platform", "", "", "", False, "",
     "https://www.marktechpost.com/2026/07/30/polyai-releases-dialog-rsn-1-an-audio-native-dialog-model-that-fuses-turn-taking-speech-recognition-function-calling-and-response/", ""),
    ("2026-07-31", "Thinking Machines", "Inkling Small", "Open", "", "Apache-2.0", "", "", False, "",
     "https://www.marktechpost.com/2026/08/02/thinking-machines-lab-releases-inkling-small-276b-open-weights-multimodal-moe-model/",
     "https://huggingface.co/thinkingmachines/Inkling-Small"),
    ("2026-08-03", "Alibaba", "Qwen3.8-Max", "Open", "Weights from 8 Aug", "Qwen3.8-Max License",
     "API businesses over $50M a year need a separate licence", "", False, "$2 / $6",
     "https://www.marktechpost.com/2026/08/03/alibaba-qwen-releases-qwen3-8-max/",
     "https://huggingface.co/Qwen/Qwen3.8-2.4T-A95B"),
    ("2026-08-10", "Meta", "Muse Glimmer", "Open", "", "Apache-2.0", "", "", False, "",
     "https://www.marktechpost.com/2026/08/10/meta-ai-releases-muse-glimmer/",
     "https://huggingface.co/meta-models/Muse-Glimmer-30B"),
    ("2026-08-10", "OpenAI", "GPT-5.6-Cyber", "Closed", "Daybreak Red tier only", "", "", "", False, "",
     "https://the-decoder.com/openai-launches-gpt-5-6-cyber-to-help-defenders-find-vulnerabilities-before-attackers-do/", ""),
    ("2026-08-11", "Nvidia", "Nemotron 3.5 Lightning", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://www.marktechpost.com/2026/08/11/nvidia-ai-releases-nemotron-3-5-lightning-and-nemo-switchyard/",
     "https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16"),
    ("2026-08-12", "xAI", "Grok 4.6", "Closed", "", "", "", "", False, "$2 / $6",
     "https://www.marktechpost.com/2026/08/12/spacexai-releases-grok-4-6/", ""),
    ("2026-08-13", "Google", "Gemini 3.7 Flash", "Closed", "", "", "", "", False,
     "$0.75 / $3.75|introductory, until 31 Dec",
     "https://deepmind.google/blog/introducing-gemini-3-7-flash/", ""),
    ("2026-08-13", "Writer", "Palmyra X6", "Closed", "", "", "", "", False, "$2 / $8",
     "https://siliconangle.com/2026/08/13/writer-launches-major-agentic-ai-improvements-palmyra-x6-flagship-model/", ""),
    ("2026-08-14", "Z.ai", "GLM-5.3", "Open", "Weights from 25 Aug", "GLM-5.3 License",
     "API businesses over $10B a year need Z.ai's security review", "", False, "",
     "https://siliconangle.com/2026/08/14/z-ai-debuts-glm-5-3-long-horizon-coding-cybersecurity-upgrades/",
     "https://huggingface.co/zai-org/GLM-5.3"),
    ("2026-08-24", "Alibaba", "Qwen3.8-Flash-Next", "Open", "", "Qwen Community License 1.0",
     "API and AI-assistant businesses need a separate licence", "", False, "",
     "https://www.marktechpost.com/2026/08/26/alibabas-qwen-team-releases-qwen3-8-flash-next-a-125b-multimodal-moe-with-6b-active-parameters-previewing-the-qwen4-architecture/",
     "https://huggingface.co/Qwen/Qwen3.8-Flash-Next"),
    ("2026-08-25", "Z.ai", "GLM-5.3-Flash", "Open", "", "MIT", "", "", False, "$0.15 / $0.50",
     "https://www.marktechpost.com/2026/08/26/z-ai-releases-glm-5-3-flash-a-320b-a18b-natively-multimodal-moe-with-a-1m-token-context/",
     "https://huggingface.co/zai-org/GLM-5.3-Flash"),
    ("2026-08-25", "IBM", "Granite 4.2", "Open", "", "Apache-2.0", "", "", False, "",
     "https://the-decoder.com/ibm-drops-open-weight-granite-4-2-family-with-built-in-agentic-capabilities-under-apache-2-0/",
     "https://huggingface.co/ibm-granite/granite-4.2-30b"),
    ("2026-08-26", "Google", "Gemini 3.5 Transcribe", "Closed", "", "", "",
     "Gemini app on Mac in English; Rambler on Android in some countries", True, "",
     "https://deepmind.google/blog/intelligent-transcription-with-gemini-3-5-transcribe/", ""),
    ("2026-09-01", "Anthropic", "Claude Fable 5.1", "Closed", "", "", "", "", False, "$10 / $50",
     "https://www.marktechpost.com/2026/09/01/anthropic-releases-claude-fable-5-1-and-claude-mythos-5-1-52-6-on-terminal-bench-science-and-75-cheaper-cache-reads/", ""),
    ("2026-09-02", "Google", "Gemini 3.8 Flash", "Closed", "Its Cyber version: trusted defenders only", "", "", "",
     False, "$0.75 / $3.75|introductory, until 31 Dec",
     "https://deepmind.google/blog/introducing-gemini-3-8-flash-and-38-flash-cyber/", ""),
    ("2026-09-02", "Meta", "Muse Spark 1.3", "Closed", "", "", "", "", False, "$1.25 / $4.25",
     "https://www.marktechpost.com/2026/09/03/meta-ai-released-muse-spark-1-3-an-agentic-coding-model-that-uses-20-fewer-tool-calls-and-25-fewer-tokens-than-muse-spark-1-2/", ""),
    ("2026-09-03", "OpenAI", "GPT-6 Astra", "Closed", "Gated at launch", "", "", "", False,
     "$10 / $50", "https://www.marktechpost.com/2026/09/03/openai-releases-gpt-6-astra-a-1-05m-context-computer-use-model-gated-behind-a-critical-cyber-threshold/", ""),
    ("2026-09-10", "DeepSeek", "DeepSeek V4.1 Flash", "Open", "", "MIT", "", "", False,
     "$0.15 / $0.60|off-peak; double at weekday peaks",
     "https://siliconangle.com/2026/09/10/deepseek-releases-v4-1-flash-says-it-outperforms-flagship-v4-pro/",
     "https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash"),
    ("2026-09-15", "Google", "Gemini 3.8 Live", "Closed", "", "", "", "", False, "$0.005 / $0.018|a minute of audio",
     "https://siliconangle.com/2026/09/15/googles-new-speech-model-gemini-3-8-live-supports-real-time-reasoning/", ""),
    ("2026-09-18", "Alibaba", "Qwen3.8-Omni-Flash", "Closed", "", "", "", "", False, "$0.15 / $0.47",
     "https://www.marktechpost.com/2026/09/18/alibaba-qwen-releases-qwen3-8-omni-flash/", ""),
    ("2026-09-21", "xAI", "Grok 4.7", "Closed", "", "", "", "", False, "$2 / $6",
     "https://the-decoder.com/xai-launches-grok-4-7-at-bargain-prices-but-benchmarks-reveal-a-wide-gap-to-claude-and-gpt-6/", ""),
    ("2026-09-22", "Anthropic", "Claude Opus 5.5", "Closed", "", "", "", "", False, "$4 / $20",
     "https://www.anthropic.com/claude-opus-5-5", ""),
    ("2026-09-22", "OpenAI", "GPT-6 Sol and Luna", "Closed", "", "", "", "", False, "Sol $2 / $10; Luna $0.10 / $0.50",
     "https://the-decoder.com/openais-gpt-6-sol-and-luna-cut-prices-in-half-but-barely-move-the-needle-on-performance/", ""),
    ("2026-09-24", "Black Forest Labs", "FLUX 3 Action", "Weights only", "", "FLUX Kommunity License",
     "Non-commercial use only", "", False, "",
     "https://www.marktechpost.com/2026/09/24/black-forest-labs-releases-flux-3-action-a-7b-open-weights-world-action-model-that-tops-robolab-120/",
     "https://huggingface.co/black-forest-labs/flux-3-action-base"),
    ("2026-09-28", "Anthropic", "Claude Sonnet 5.5", "Closed", "", "", "", "", False, "$2 / $10",
     "https://www.anthropic.com/claude-sonnet-5-5", ""),
    ("2026-09-29", "OpenAI", "GPT-6.1 Sol", "Closed", "", "", "", "", False, "$2 / $10",
     "https://the-decoder.com/gpt-6-1-sol-comes-close-to-astra-at-a-fifth-of-the-price/", ""),
    ("2026-09-30", "Google", "Gemini 4 Argon", "Closed", "Everyone from 13 Oct", "", "",
     "Worldwide from 13 Oct, says Google", False, "$2 / $10|introductory, until 30 Nov",
     "https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-argon/", ""),
    ("2026-10-02", "Microsoft", "MAI-Transcribe-2", "Closed", "Public preview", "", "", "", False,
     "$0.54|an hour of streaming audio",
     "https://www.marktechpost.com/2026/10/02/microsoft-ai-releases-mai-transcribe-2-streaming-1-real-time-speech-to-text-model-on-artificial-analysis/", ""),
    ("2026-10-02", "Aleph Alpha", "Kolibri", "Open", "", "Apache-2.0", "", "", False, "",
     "https://the-decoder.com/aleph-alpha-releases-kolibri-an-open-weight-model-that-makes-the-case-for-european-ai-sovereignty/",
     "https://huggingface.co/Aleph-Alpha/Kolibri-1"),
    ("2026-10-05", "Reflection AI", "Beam", "Open", "Weights from 16 Oct", "Apache-2.0", "", "",
     False, "", "https://the-decoder.com/reflections-beam-becomes-the-most-capable-open-weight-model-built-outside-china/",
     "https://huggingface.co/reflection/Beam-1.0-501B-A23B"),
    ("2026-10-06", "Mistral", "Mistral Large 4", "Open", "Weights from 29 Oct", "Mistral Ecosystem Open-Weight License",
     "Businesses that sell access to the model (Model as a Service) need a separate commercial licence", "", False, "",
     "https://mistral.ai/news/mistral-large-4-oss/", "https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B"),
    ("2026-10-07", "Anthropic", "Claude Haiku 5.5", "Closed", "", "", "", "", False,
     "$0.10 / $0.50|prompts up to 100K tokens",
     "https://www.marktechpost.com/2026/10/07/anthropic-releases-claude-haiku-5-5-a-small-model-with-1m-context-priced-at-0-10-per-million-input-tokens/", ""),
    ("2026-10-12", "Meta", "Muse Wonder", "Closed", "Wonder Full only in Muse Code", "", "", "", False, "$4 / $20",
     "https://the-decoder.com/metas-new-frontier-model-muse-wonder-full-breaks-into-the-ai-top-tier/", ""),
    ("2026-10-14", "xAI", "Grok Voice 3.0", "Closed", "", "", "", "", False, "$0.08|a minute",
     "https://siliconangle.com/2026/10/14/grok-voice-3-0-from-spacexsi-outscores-openai-and-google-on-speech-to-speech-index/", ""),
    ("2026-10-15", "Meta", "Muse Spark Open", "Open", "Download after Meta approves the request", "Muse Model License",
     "\"Built with Muse Spark Open\" label; API services over $20M a year need a deal", "", False, "",
     "https://the-decoder.com/muse-spark-open-is-metas-answer-to-qwen-glm-and-kimi-in-the-open-weight-race/",
     "https://huggingface.co/meta-models/Muse-Spark-Open-816B-A42B"),
    ("2026-10-15", "Nvidia", "Nemotron 3.5 Super VL", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://www.marktechpost.com/2026/10/15/nvidia-nemotron-3-5-super-vl-release/",
     "https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16"),
    ("2026-10-15", "StepFun", "Step 5 Preview", "Open", "Weights from 15 Oct", "StepFun Model License 1.0",
     "API businesses over $20M a year and device makers need a commercial licence", "", False, "$1.00 / $2.70",
     "https://www.marktechpost.com/2026/10/16/stepfun-releases-step-5-preview-open-weights-600b-moe-27b-active-1m-context/",
     "https://huggingface.co/stepfun-ai/Step-5-Preview"),
    ("2026-10-15", "Nvidia", "Nemotron 3.5 Bolt 74B-A9B 24GB", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://the-decoder.com/nvidias-nemotron-3-5-super-vl-is-an-open-model-built-to-run-enterprise-ai-agents-nonstop/",
     "https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB"),
    ("2026-10-19", "MiniMax", "MiniMax M3.1 Flash", "Open", "Weights from 23 Oct", "MINIMAX COMMUNITY LICENSE", "Companies over $20M a year need MiniMax's permission", "", False, "$0.15 / $0.60",
     "https://www.minimax.io/blog/minimax-m31f", "https://huggingface.co/MiniMaxAI/MiniMax-M3.1-Flash"),
    ("2026-10-23", "Moonshot", "Kimi K3.1 Pro", "Open", "Weights from 2 Nov", "Kimi K3.1-Pro License", "API businesses over $20M a year need a deal with Moonshot", "", False, "$2 / $10|highspeed version $4 / $20",
     "https://the-decoder.com/chinese-ai-model-kimi-k3-1-pro-is-closing-in-on-anthropics-claude-opus-5-5/", "https://huggingface.co/moonshotai/Kimi-K3.1-Pro"),
    ("2026-10-26", "OpenAI", "GPT-6.1 Terra", "Closed", "", "", "", "", False, "$1 / $5",
     "https://the-decoder.com/gpt-6-1-terra-halves-openais-api-prices-and-still-gains-ground-on-its-larger-models/", ""),
    ("2026-10-27", "Google", "Genie 4", "Closed", "Research preview for trusted testers", "", "", "", False, "",
     "https://deepmind.google/blog/genie-4-a-new-generation-of-world-simulation/", ""),
    ("2026-10-28", "Google", "Gemini 4 Carbon", "Closed", "Cyber defenders first", "", "", "", False,
     "$2 / $10|introductory, then $4 / $20",
     "https://deepmind.google/blog/gemini-4-carbon-our-next-frontier-model/", ""),
    ("2026-10-28", "Nvidia", "Nemotron 3.5 Transcribe", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://the-decoder.com/nvidias-open-nemotron-3-5-transcribe-combines-transcription-translation-and-speaker-recognition/",
     "https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Transcribe-30B-A4B"),
    ("2026-11-04", "Tencent", "Hy4", "Open", "Weights from 18 Nov", "Tencent Hy License, Version 1.0", "API businesses over $50M a year, or products over 100M monthly users, need a separate licence", "", False, "",
     "https://siliconangle.com/2026/11/04/tencent-releases-hy4-powerful-frontier-llm-introducing-visual-understanding-and-computer-use/", "https://huggingface.co/tencent/Hy4"),
    ("2026-11-04", "Ricursive Intelligence", "Ripple-65B Preview", "Open", "", "Apache-2.0", "", "", False, "",
     "https://the-decoder.com/ripple-65b-preview-delivers-strong-agentic-coding-results-as-a-fully-apache-2-0-open-us-model/",
     "https://huggingface.co/ricursiveAI/Ripple-65B-Preview"),
    ("2026-11-05", "Baidu", "ERNIE 5.5 Flash Base", "Open", "", "ERNIE 5.5 Flash Base Model License Agreement v1.0",
     "Businesses over $50M a year need Baidu's written authorization", "Not licensed in the EU, UK or South Korea", True, "",
     "https://the-decoder.com/baidu-releases-ernie-5-5-flash-base-with-280-billion-parameters-as-an-open-source-foundation-model/",
     "https://huggingface.co/baidu/ERNIE-5.5-Flash-Base"),
    ("2026-11-05", "Google", "Gemini Omni 1.2 Flash", "Closed", "Paid Gemini API tier", "", "", "", False,
     "$1.50 / $12|video output; about $0.07 a second at 720p",
     "https://the-decoder.com/googles-gemini-omni-1-2-flash-stretches-ai-video-clips-to-15-seconds-and-cuts-pricing-by-30-percent/", ""),
    ("2026-11-05", "OpenAI", "GPT-6 Cyber", "Closed", "Daybreak Red tier only", "", "", "", False, "",
     "https://the-decoder.com/openais-gpt-6-cyber-can-both-break-into-systems-and-propose-how-to-fix-them/", ""),
    ("2026-11-05", "Thinking Machines", "Inkling 2 Small", "Closed", "Weights promised next week", "", "", "", False, "",
     "https://the-decoder.com/thinking-machines-inkling-2-small-claims-top-spot-among-western-open-weight-models/", ""),
    ("2026-11-09", "Anthropic", "Claude Fable 5.2", "Closed", "Its Mythos 5.2 version: vetted organizations only", "", "",
     "", False, "$8 / $40", "https://www.anthropic.com/claude-fable-and-mythos-5-2", ""),
    ("2026-11-09", "Meta", "Muse Ember", "Closed", "", "", "", "", False, "$0.10 / $0.50|prompts up to 200K tokens",
     "https://research.meta.ai/blog/muse-ember", ""),
    ("2026-11-11", "Google", "Gemini Decision 1", "Closed", "", "", "", "", False, "$0.10 / $0",
     "https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/", ""),
    ("2026-11-12", "Google", "Gemini 4 Hydrogen", "Closed", "", "", "", "Worldwide from launch, says Google", False,
     "$1.50 / $7.50", "https://deepmind.google/blog/introducing-gemini-4-hydrogen/", ""),
    ("2026-11-16", "Alibaba", "Qwen4-Max", "Closed", "", "", "", "", False, "$1.50 / $4.50",
     "https://the-decoder.com/alibabas-qwen4-max-takes-on-opus-5-5-gpt-6-and-kimi-k3-1-pro-at-much-lower-prices/", ""),
    ("2026-11-17", "OpenAI", "GPT-6.2 Astra and Sol", "Closed", "", "", "", "", False,
     "Astra $8 / $40; Sol $2 / $10",
     "https://the-decoder.com/openai-launches-gpt-6-2-astra-and-sol-with-lower-api-prices-and-some-benchmark-gains/", ""),
    ("2026-11-18", "Google", "Gemini 4 Neon", "Closed", "", "", "", "", False, "$3 / $15",
     "https://the-decoder.com/google-ships-gemini-4-neon-its-fourth-new-gemini-model-in-a-month/", ""),
    ("2026-11-20", "Thinking Machines", "Inkling 2 Mini", "Open", "", "Apache-2.0", "", "", False, "",
     "https://the-decoder.com/new-open-model-inkling-2-mini-thinks-in-loops-to-solve-problems-with-fewer-words-and-still-runs-on-a-laptop/",
     "https://huggingface.co/thinkingmachines/Inkling-2-Mini"),
    ("2026-11-23", "Z.ai", "GLM-5.4", "Open", "Weights from 23 Dec", "GLM-5.4 License",
     "Model as a Service businesses with over $1B revenue in 12 months must pass Z.AI's security review", "", False, "",
     "https://pandaily.com/zhipu-ai-glm-5-4-open-weights-754b-loop-transformer", "https://huggingface.co/zai-org/GLM-5.4"),
    ("2026-12-01", "Amazon", "Ergo", "Open", "", "Amazon Ergo Open-Weights License",
     "Businesses selling access to the model (Model as a Service) with over $20M a year need a separate agreement with Amazon",
     "Not on Amazon Bedrock in Hong Kong, UAE, Saudi Arabia or Bahrain", True,
     "$1 / $3|global routing; US-only routing $1.10 / $3.30",
     "https://the-decoder.com/amazon-pitches-open-weight-model-ergo-against-chinas-top-ai-but-restricts-resellers-above-20-million/",
     "https://huggingface.co/Amazon-FMR/Ergo"),
    ("2026-12-02", "Google", "Gemini 4 Live and Gemini 4 Live Translate", "Closed", "Gemini 4 Live in preview for developers",
     "", "", "", False, "Live $3 / $12; Live Translate $3.50 / $21|audio, per 1M tokens",
     "https://the-decoder.com/google-launches-real-time-audio-models-gemini-4-live-and-gemini-4-live-translate/", ""),
    ("2026-12-03", "Alibaba", "Qwen4-35B-A3B", "Open", "", "Apache-2.0", "", "", False, "",
     "https://huggingface.co/Qwen/Qwen4-35B-A3B", "https://huggingface.co/Qwen/Qwen4-35B-A3B"),
    ("2026-12-03", "MiniMax", "MiniMax M4", "Open", "Reported open-weight", "", "Licence not yet checked", "", False, "$0.80 / $3.10",
     "https://www.marktechpost.com/2026/12/03/minimax-m4-open-weight-2-74t-moe-model/", ""),
    # every model from the labs we follow (7 Dec 2026): found on the labs' own pages, Hugging Face or GitHub, checked by hand
    ("2026-07-02", "Tencent", "Hy3", "Open", "", "Apache-2.0", "", "", False, "",
     "https://github.com/Tencent-Hunyuan/Hy3", "https://huggingface.co/tencent/Hy3"),
    ("2026-07-15", "Nvidia", "Cosmos 3 Edge", "Open", "Weights from 20 Jul", "OpenMDW-1.1", "", "", False, "",
     "https://siliconangle.com/2026/07/16/nvidia-launches-cosmos-3-edge-model-expands-physical-ai-push-japan/", "https://huggingface.co/nvidia/Cosmos3-Edge"),
    ("2026-07-21", "Google", "Gemini 3.5 Flash Cyber", "Closed", "Governments and trusted partners only, through CodeMender", "", "", "", False, "",
     "https://deepmind.google/blog/introducing-gemini-3-5-flash-cyber/", ""),
    ("2026-07-21", "Google", "Gemini 3.6 Flash", "Closed", "", "", "", "", False, "$1.50 / $7.50",
     "https://deepmind.google/blog/introducing-gemini-3-6-flash-3-5-flash-lite-and-3-5-flash-cyber/", ""),
    ("2026-07-21", "Google", "Gemini 3.5 Flash-Lite", "Closed", "", "", "", "", False, "$0.30 / $2.50",
     "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-6-flash-3-5-flash-lite-3-5-flash-cyber/", ""),
    ("2026-07-27", "Nvidia", "StormScope-Meteosat", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://huggingface.co/nvidia/stormscope-meteosat", "https://huggingface.co/nvidia/stormscope-meteosat"),
    ("2026-07-29", "Google", "Lyria 3.5", "Closed", "Only in Google Flow Music at launch", "", "", "", False, "",
     "https://deepmind.google/blog/were-launching-lyria-35-in-google-flow-music-with-advances-across-musicality-lyrics-vocals-and-creative-control/", ""),
    ("2026-07-29", "xAI", "Grok Voice 2.0", "Closed", "", "", "", "", False, "$0.08|a minute",
     "https://x.ai/news/grok-voice-think-fast-2", ""),
    ("2026-07-31", "DeepSeek", "DeepSeek V4 Flash 0731", "Open", "", "MIT", "", "", False, "",
     "https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-0731", "https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-0731"),
    ("2026-08-03", "Nvidia", "NemotronLabs VoiceChat 11B", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://huggingface.co/nvidia/NVIDIA-NemotronLabs-VoiceChat-11B", "https://huggingface.co/nvidia/NVIDIA-NemotronLabs-VoiceChat-11B"),
    ("2026-08-04", "Mistral", "Shieldstral", "Open", "", "Apache-2.0", "", "", False, "",
     "https://mistral.ai/news/shieldstral/", "https://huggingface.co/mistralai/Shieldstral-1.0-3B"),
    ("2026-08-04", "Nvidia", "Alpamayo 2 Super", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://huggingface.co/nvidia/Alpamayo2-Super", "https://huggingface.co/nvidia/Alpamayo2-Super"),
    ("2026-08-05", "Alibaba", "Qwen3.8-27B", "Open", "", "Apache-2.0", "", "", False, "",
     "https://the-decoder.com/alibabas-qwen-team-releases-qwen-3-8-models-with-open-weights-under-the-apache-2-0-license/", "https://huggingface.co/Qwen/Qwen3.8-27B"),
    ("2026-08-06", "Google", "WeatherNext Cyclones and WeatherNext 2-mini", "Open", "No licence named for the weights", "", "", "", False, "",
     "https://deepmind.google/blog/weathernext-ai-model-achieves-breakthrough-in-forecasting-cyclones/", ""),
    ("2026-08-07", "Alibaba", "Wan-Animate-2", "Open", "", "Apache-2.0", "", "", False, "",
     "https://huggingface.co/Wan-AI/Wan2.2-Animate-2-14B", "https://huggingface.co/Wan-AI/Wan2.2-Animate-2-14B"),
    ("2026-08-07", "MiniMax", "MiniMax Music 3", "Open", "", "MiniMax-Music3 COMMUNITY LICENSE", "Companies over $20M a year need MiniMax's permission", "", False, "",
     "https://github.com/MiniMax-AI/MiniMax-Music3", "https://huggingface.co/MiniMaxAI/MiniMax-Music3"),
    ("2026-08-13", "DeepSeek", "DeepSeek V4 Pro 0813", "Open", "", "MIT", "", "", False, "",
     "https://api-docs.deepseek.com/news/news260813", "https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro-0813"),
    ("2026-08-21", "DeepSeek", "DeepSeek V4 Flash Vision Exp", "Open", "Weights from 31 Aug", "MIT", "", "", False, "",
     "https://api-docs.deepseek.com/news/news260821", "https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-Vision-Exp"),
    ("2026-08-25", "Alibaba", "Qwen-Drive-1.0", "Open", "", "Apache-2.0", "", "", False, "",
     "https://github.com/QwenLM/Qwen-Drive-1.0", "https://huggingface.co/Qwen/Qwen-Drive-1.0-4B"),
    ("2026-08-27", "Tencent", "Hy4 preview", "Open", "", "Apache-2.0", "", "", False, "",
     "https://github.com/Tencent-Hunyuan/Hy4-preview", "https://huggingface.co/tencent/Hy4-preview"),
    ("2026-08-27", "Google", "Gemini Omni 1.1 Flash", "Closed", "", "", "", "", False, "",
     "https://deepmind.google/blog/gemini-omni-1-1-flash-lets-you-build-with-more-control/", ""),
    ("2026-08-31", "Google", "TimesFM-3", "Weights only", "Commercial use through BigQuery", "TimesFM Non-Commercial License v1.0", "Non-commercial use only", "", False, "",
     "https://research.google/blog/timesfm-3-a-zero-shot-foundation-model-for-multivariate-forecasting/", "https://huggingface.co/google/timesfm-3.0-pytorch"),
    ("2026-09-03", "Google", "WeatherNext 3", "Closed", "Forecast data in BigQuery and Earth Engine", "", "", "", False, "",
     "https://deepmind.google/blog/introducing-weathernext-3-our-most-advanced-and-accurate-global-weather-ai-model/", ""),
    ("2026-09-08", "OpenAI", "GPT-Image-2.5 Flare and Sunburst", "Closed", "", "", "", "", False, "",
     "https://the-decoder.com/chatgpt-images-2-5-faster-more-precise-but-not-the-same-for-everyone/", ""),
    ("2026-09-09", "Tencent", "AuK", "Open", "", "MIT", "", "", False, "",
     "https://github.com/Tencent-Hunyuan/AuK", "https://huggingface.co/tencent/AuK"),
    ("2026-09-14", "Alibaba", "Qwen-Image-2.1", "Weights only", "", "Qwen RESEARCH LICENSE AGREEMENT", "Non-commercial use only", "", False, "",
     "https://huggingface.co/Qwen/Qwen-Image-2.1", "https://huggingface.co/Qwen/Qwen-Image-2.1"),
    ("2026-09-17", "xAI", "Grok Voice Transcribe 2.0", "Closed", "", "", "", "", False, "",
     "https://docs.x.ai/developers/release-notes?entry=grok-voice-transcribe-20#grok-voice-transcribe-20", ""),
    ("2026-09-23", "Alibaba", "Qwen-Audio-3.1", "Closed", "", "", "", "", False, "",
     "https://the-decoder.com/alibaba-launches-qwen-audio-3-1-with-five-new-models-and-slashes-ai-audio-prices-by-up-to-95-percent/", ""),
    ("2026-09-23", "Google", "Gemini 3.8 Flash TTS and Flash-Lite TTS", "Closed", "", "", "", "Voice replication not in the EEA, UK, Switzerland, India, Illinois or Texas", True, "",
     "https://deepmind.google/blog/say-hello-to-gemini-38-text-to-speech/", ""),
    ("2026-09-23", "Nvidia", "Nemotron 3 Diarization", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://huggingface.co/nvidia/Nemotron-3-Diarization", "https://huggingface.co/nvidia/Nemotron-3-Diarization"),
    ("2026-09-24", "Nvidia", "Nemotron-Labs-Image-30B-A3B", "Weights only", "", "NVIDIA License", "Non-commercial research and evaluation only", "", False, "",
     "https://huggingface.co/nvidia/Nemotron-Labs-Image-30B-A3B", "https://huggingface.co/nvidia/Nemotron-Labs-Image-30B-A3B"),
    ("2026-10-06", "Google", "EmbeddingGemma 2", "Open", "", "Apache-2.0", "", "", False, "",
     "https://deepmind.google/blog/embeddinggemma-2-an-open-lightweight-multimodal-embedding-model/", "https://huggingface.co/google/embeddinggemma-2"),
    ("2026-10-09", "Alibaba", "Qwen-Image-2.1-Turbo", "Weights only", "", "Qwen RESEARCH LICENSE AGREEMENT", "Non-commercial use only", "", False, "",
     "https://huggingface.co/Qwen/Qwen-Image-2.1-Turbo", "https://huggingface.co/Qwen/Qwen-Image-2.1-Turbo"),
    ("2026-10-15", "Tencent", "Hy-Memory-30B-A3B", "Open", "", "Apache-2.0", "", "", False, "",
     "https://huggingface.co/tencent/Hy-Memory-30B-A3B", "https://huggingface.co/tencent/Hy-Memory-30B-A3B"),
    ("2026-10-15", "Black Forest Labs", "FLUX 3 Image Klein", "Open", "", "FLUX Kommunity License", "Non-commercial use, plus commercial output for firms under $5M revenue a year; others need a commercial licence", "", False, "$0.009|per 1K image, starting price",
     "https://bfl.ai/blog/flux-3-image-klein", "https://huggingface.co/black-forest-labs/flux-3-image-klein-base"),
    ("2026-10-15", "Mistral", "Timestral", "Open", "", "Modified MIT License", "Companies with over $20M monthly revenue need a commercial licence from Mistral", "", False, "",
     "https://mistral.ai/news/timestral/", "https://huggingface.co/mistralai/Timestral-209M"),
    ("2026-10-15", "OpenAI", "GPT-Live-1.1", "Closed", "In the API by 21 Nov", "", "", "", False, "",
     "https://www.marktechpost.com/2026/11/21/openai-gpt-live-1-1-api-standby-mode/", ""),
    ("2026-10-17", "DeepSeek", "DeepSeek V4.1 Flash 1017", "Open", "", "MIT", "", "", False, "",
     "https://api-docs.deepseek.com/news/news261017", "https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017"),
    ("2026-10-20", "IBM", "Granite Speech 5.0", "Open", "", "Apache-2.0", "", "", False, "",
     "https://huggingface.co/ibm-granite/granite-speech-5.0-2b", "https://huggingface.co/ibm-granite/granite-speech-5.0-2b"),
    ("2026-10-21", "Tencent", "Hy-Nomas", "Open", "", "Apache-2.0", "", "", False, "",
     "https://github.com/Tencent-Hunyuan/Hy-Nomas", "https://huggingface.co/tencent/Hy-Nomas"),
    ("2026-10-21", "Nvidia", "Nemotron 3.5 Parse", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://huggingface.co/blog/nvidia/nemotron-retriever-world-class-agentic-retrieval", "https://huggingface.co/nvidia/Nemotron-3.5-Parse"),
    ("2026-10-26", "Tencent", "Hy-SimulMT", "Open", "", "Apache-2.0", "", "", False, "",
     "https://github.com/Tencent-Hunyuan/Hy-SimulMT", "https://huggingface.co/tencent/Hy-SimulMT-30B-A3B"),
    ("2026-10-26", "Baidu", "Unlimited OCR 2", "Open", "", "MIT", "", "", False, "",
     "https://huggingface.co/baidu/Unlimited-OCR-2", "https://huggingface.co/baidu/Unlimited-OCR-2"),
    ("2026-11-04", "OpenAI", "GPT-Image-2.6 Flare and Sunburst", "Closed", "", "", "", "", False, "$8 / $30|image tokens; text input $5",
     "https://openai.com/index/introducing-images-2-6", ""),
    ("2026-11-09", "Google", "Gemini Robotics 2.5", "Closed", "Robotics partners only", "", "", "", False, "",
     "https://deepmind.google/blog/gemini-robotics-2-5-accelerates-real-world-physical-intelligence/", ""),
    ("2026-11-10", "MiniMax", "MiniMax-H3-Image", "Open", "", "MiniMax-H3-Image Community License Agreement", "Companies over $1M a year, or hosting it for others, need MiniMax's written authorization", "Not licensed in the EU, UK, South Korea or US", True, "",
     "https://github.com/MiniMax-AI/MiniMax-H3-Image", "https://huggingface.co/MiniMaxAI/MiniMax-H3-Image"),
    ("2026-11-10", "Nvidia", "Alpamayo 2 Edge", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://www.marktechpost.com/2026/11/22/nvidia-alpamayo-2-edge-2b-reasoning-vla-drive-thor/", "https://huggingface.co/nvidia/Alpamayo2-Edge"),
    ("2026-11-12", "Nvidia", "Nemotron-Labs-Sigma", "Open", "", "NVIDIA Nemotron Open Model License", "Licence ends if you sue alleging the model infringes patents or copyright", "", False, "",
     "https://www.marktechpost.com/2026/11/20/nvidia-nemotron-labs-sigma-continuous-diffusion-language-model/", "https://huggingface.co/nvidia/Nemotron-Labs-Sigma-8B"),
    ("2026-11-17", "Tencent", "Hy4 flash", "Open", "", "Tencent Hy License, Version 1.0", "API businesses over $50M a year, or products over 100M monthly users, need a separate licence", "", False, "",
     "https://huggingface.co/tencent/Hy4-flash", "https://huggingface.co/tencent/Hy4-flash"),
    ("2026-11-17", "Microsoft", "MAI-Code-2 and MAI-Code-2-Flash", "Closed", "On GitHub; Flash in private preview in Foundry", "", "", "", False, "",
     "https://siliconangle.com/2026/11/17/microsoft-rolls-out-new-first-party-models-and-updates-to-agentic-ai-continuous-improvement/", ""),
    ("2026-11-17", "Microsoft", "MAI-Image-2.7 and MAI-Image-2.7-Flash", "Closed", "Preview", "", "", "", False, "",
     "https://siliconangle.com/2026/11/17/microsoft-rolls-out-new-first-party-models-and-updates-to-agentic-ai-continuous-improvement/", ""),
    ("2026-11-17", "Microsoft", "MAI-Cyber-2-Flash", "Closed", "Preview for eligible organizations", "", "", "", False, "",
     "https://siliconangle.com/2026/11/17/microsoft-rolls-out-new-first-party-models-and-updates-to-agentic-ai-continuous-improvement/", ""),
    ("2026-11-18", "Microsoft", "Aion-1.0-Instruct-2.3B", "Open", "", "MIT", "", "", False, "",
     "https://huggingface.co/microsoft/Aion-1.0-Instruct-2.3B", "https://huggingface.co/microsoft/Aion-1.0-Instruct-2.3B"),
    ("2026-11-23", "IBM", "Granite Docling V2", "Open", "", "Apache-2.0", "", "", False, "",
     "https://huggingface.co/ibm-granite/granite-docling-v2-2b", "https://huggingface.co/ibm-granite/granite-docling-v2-2b"),
    ("2026-11-24", "Tencent", "Hy-MT3", "Open", "", "Apache-2.0", "", "", False, "",
     "https://huggingface.co/tencent/Hy-MT3-30B-A3B", "https://huggingface.co/tencent/Hy-MT3-30B-A3B"),
    ("2026-11-30", "Reflection AI", "Iris Content Guard and Iris Cyber Probe", "Open", "", "Apache-2.0", "", "", False, "",
     "https://reflection.ai/blog/iris-safety-release", "https://huggingface.co/reflection/Iris-Content-Guard"),
    ("2026-11-30", "Mistral", "Mistral Multimodal Embed", "Open", "", "Apache-2.0", "", "", False, "",
     "https://mistral.ai/news/mistral-multimodal-embed/", "https://huggingface.co/mistralai/Mistral-Multimodal-Embed-1B"),
    ("2026-12-01", "Google", "CellGemma", "Open", "", "Apache-2.0", "", "", False, "",
     "https://blog.google/innovation-and-ai/models-and-research/google-deepmind/cellgemma/", "https://huggingface.co/google/cellgemma-e4b"),
    ("2026-12-03", "Black Forest Labs", "FLUX 3.1 Image", "Closed", "", "", "", "", False, "$0.015|an image at 1 MP in fast mode; quality mode $0.030",
     "https://bfl.ai/blog/flux-3-1", ""),
    ("2026-12-03", "Google", "MedGemma 2", "Open", "Gated access", "Health AI Developer Foundations Terms of Use", "Patient care needs health regulators' approval; no use that would make Google a medical device maker", "", False, "",
     "https://research.google/blog/introducing-medgemma-2-our-most-capable-open-model-for-health-ai-developers/", "https://huggingface.co/google/medgemma-2-26B-A4B-it"),
    ("2026-12-04", "Black Forest Labs", "FLUNG 8B", "Weights only", "", "CC BY-NC 4.0", "No commercial use", "", False, "",
     "https://huggingface.co/black-forest-labs/flung-8b", "https://huggingface.co/black-forest-labs/flung-8b"),
    ("2026-12-04", "Amazon", "Chronos-3", "Open", "", "Apache-2.0", "", "", False, "",
     "https://www.amazon.science/blog/introducing-chronos-3-steering-forecasts-with-natural-language",
     "https://huggingface.co/amazon/chronos-3-base"),
    ("2026-12-08", "Meta", "Muse Ember 1.1", "Closed", "", "", "", "", False, "$0.07 / $0.35|free through 15 Dec",
     "https://research.meta.ai/blog/muse-ember-1-1", ""),
    ("2026-12-08", "Google", "Nano Banana 3", "Closed", "API from 9 Dec", "", "", "", False, "$0.034|an image at 1K",
     "https://cloud.google.com/blog/products/ai-machine-learning/announcing-nano-banana-3", ""),
    ("2026-12-09", "Black Forest Labs", "FLUX 3.1 Video", "Closed", "", "", "", "", False, "$0.05|per second of HD video in fast mode, 50% off until 23 Dec; quality mode $0.06",
     "https://bfl.ai/blog/flux-3-1-video", ""),
    ("2026-12-10", "Google", "Gemini Transcribe 1 and Gemini Transcribe Live 1", "Closed", "", "", "", "", False,
     "$3.20|per 1,000 minutes; Transcribe Live 1 $6.40",
     "https://the-decoder.com/google-releases-gemini-transcribe-1-and-gemini-transcribe-live-1-with-lower-prices-and-fewer-errors/", ""),
    ("2026-12-11", "OpenAI", "GPT-6.3 Astra", "Closed", "", "", "", "", False, "$8 / $40",
     "https://openai.com/index/introducing-gpt-6-3-astra", ""),
    ("2026-12-15", "Google", "Lyria 4", "Closed", "", "", "", "", False, "$0.10|per song",
     "https://blog.google/innovation-and-ai/models-and-research/google-deepmind/lyria-4/", ""),
    ("2026-12-15", "Nvidia", "Nemotron 3.5 Decision", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://developer.nvidia.com/blog/nvidia-nemotron-3-5-decision-brings-fast-accurate-decisions-to-ai-agents/",
     "https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Decision-8B-BF16"),
    ("2026-12-17", "Thinking Machines", "Inkling Interaction", "Closed", "Limited preview; API by waitlist", "", "",
     "Web demo for people in the US only", True, "",
     "https://thinkingmachines.ai/news/inkling-interaction/", ""),
    ("2026-12-18", "Google", "Gemini Helium", "Closed", "", "", "", "", False, "$1.50 / $7.50",
     "https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/", ""),
    ("2026-12-18", "OpenAI", "GPT-Live-1.2", "Closed", "", "", "", "", False,
     "$0.05|per minute of audio; $0.07 with video; $0.02 on standby",
     "https://openai.com/index/introducing-gpt-live-1-2", ""),
    ("2026-12-22", "Nvidia", "Nemotron-Labs-Dory2.0-4B", "Open", "", "OpenMDW-1.1", "", "", False, "",
     "https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16",
     "https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16"),
    ("2026-12-12", "DeepSeek", "DeepSeek V4.1 Flash 1214", "Open", "", "MIT", "", "", False, "",
     "https://api-docs.deepseek.com/news/news261214", "https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214"),
    ("2026-12-16", "Google", "Gemini Titanium", "Closed", "Gated access", "", "", "", False, "$6 / $30",
     "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-titanium-frontier-cyber-defense/", ""),
    ("2026-12-16", "Google", "EmbeddingGemma for Biomedicine", "Open", "Gated access",
     "Health AI Developer Foundations Terms of Use", "No use that would make Google a medical device maker", "", False, "",
     "https://blog.google/innovation-and-ai/technology/health/embeddinggemma-biomed/",
     "https://huggingface.co/google/embeddinggemma-biomed"),
    ("2026-12-16", "Google", "Gemini Live 1 and Gemini Live Duplex 1", "Closed", "", "", "", "", False, "",
     "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-live-duplex-1/", ""),
    ("2026-12-17", "Meta", "Muse Realtime Voice", "Closed", "", "", "", "", False, "",
     "https://research.meta.ai/blog/muse-realtime-voice", ""),
    ("2026-12-17", "Mistral", "Mistral 5 Nano and Flash", "Open", "Preview", "Mistral 5 Ecosystem Open-Weight License",
     "Model-as-a-Service businesses, and organizations with over $1B revenue in 12 months, need a separate commercial licence from Mistral",
     "", False, "Flash $0.21 / $0.60; Nano $0.105 / $0.30",
     "https://mistral.ai/news/mistral-5/", "https://huggingface.co/mistralai/NemoChonk-Flash-422B-A24B-Preview"),
    ("2026-12-18", "Meta", "Muse Glimmer 1.5", "Open", "", "Apache-2.0", "", "", False, "",
     "https://research.meta.ai/blog/muse-glimmer-1-5",
     "https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B"),
    ("2026-12-21", "OpenAI", "GPT-6.2 Cyber", "Closed", "Limited group of Daybreak Red customers", "", "", "", False, "",
     "https://openai.com/index/introducing-gpt-6-2-cyber", ""),
    ("2026-12-21", "Anthropic", "Claude Opus 5.6", "Closed", "", "", "", "", False, "$4 / $20",
     "https://www.anthropic.com/claude-opus-5-6", ""),
    ("2026-12-21", "Anthropic", "Claude Sonnet 5.6", "Closed", "", "", "", "", False, "$2 / $10",
     "https://www.anthropic.com/claude-sonnet-5-6", ""),
    ("2026-12-21", "OpenAI", "GPT-Ada", "Closed", "Invitation-only preview for selected organizations", "", "", "", False, "",
     "https://openai.com/index/voyager/", ""),
    ("2026-12-22", "Moonshot", "Kimi K3.2 Flash", "Closed", "Weights and API promised in the coming weeks", "", "", "", False, "",
     "https://www.kimi.ai/blog/kimi-k3-2-flash", ""),
    ("2026-12-22", "Tencent", "Hy4.1 flash", "Open", "", "Tencent Hy License, Version 1.0", "API businesses over $50M a year, or products over 100M monthly users, need a separate licence", "", False, "",
     "https://huggingface.co/tencent/Hy4.1-flash", "https://huggingface.co/tencent/Hy4.1-flash"),
    ("2026-12-24", "Meta", "Stem Fission", "Open", "", "MIT", "", "", False, "",
     "https://huggingface.co/facebook/stem-fission", "https://huggingface.co/facebook/stem-fission"),
]
# what each release is for, from its story: "General" reads and writes text (images or audio too, for some);
# the rest do one job. The adoption planner lists a model only for the jobs its kind can do
KINDS = ("General", "Extraction", "Classification", "Code", "Maths proofs", "Cyber", "Voice", "Image", "Video",
         "Robots and world models", "Search and embeddings", "Science and health", "Music", "Forecasting", "Translation")
KIND = {
    "Qwen3.6-35B-A3B": "General", "Kimi K2.6": "General", "GPT-5.5": "General", "DeepSeek V4 Preview": "General",
    "Nemotron 3 Nano Omni": "General", "GPT-5.5 Instant": "General", "Gemini 3.5 Flash": "General",
    "Gemini Omni Flash": "Video", "Claude Opus 4.8": "General", "Cosmos 3": "Robots and world models",
    "MiniMax M3": "General", "Nemotron 3 Ultra": "General", "Gemini 3.5 Live Translate": "Voice",
    "DiffusionGemma": "General", "GLM-5.2": "General", "Nano Banana 2 Lite": "Image", "Leanstral 1.5": "Maths proofs",
    "GPT-Live": "Voice", "Grok 4.5": "General", "Muse Spark 1.1": "General",
    "GPT-6.1 Terra": "General", "Gemini 4 Carbon": "General", "Genie 4": "Robots and world models",
    "Nemotron 3.5 Transcribe": "Voice",
    "Inkling": "General", "Kimi K3": "General", "Kimi K3.1 Pro": "General", "Laguna S 2.1": "Code", "Claude Opus 5": "General",
    "MAI-Cyber-1-Flash": "Cyber", "Gemini Robotics 2": "Robots and world models", "MiniMax H3": "Video",
    "Dialog-RSN-1": "Voice", "Inkling Small": "General", "Qwen3.8-Max": "General", "Muse Glimmer": "General",
    "GPT-5.6-Cyber": "Cyber", "Nemotron 3.5 Lightning": "General", "Grok 4.6": "General",
    "Gemini 3.7 Flash": "General", "Palmyra X6": "General", "GLM-5.3": "General", "Qwen3.8-Flash-Next": "General",
    "GLM-5.3-Flash": "General", "Granite 4.2": "General", "Gemini 3.5 Transcribe": "Voice",
    "Claude Fable 5.1": "General", "Gemini 3.8 Flash": "General", "Muse Spark 1.3": "General",
    "GPT-6 Astra": "General", "DeepSeek V4.1 Flash": "General", "Gemini 3.8 Live": "Voice",
    "Qwen3.8-Omni-Flash": "General", "Grok 4.7": "General", "Claude Opus 5.5": "General",
    "GPT-6 Sol and Luna": "General", "FLUX 3 Action": "Robots and world models", "Claude Sonnet 5.5": "General",
    "GPT-6.1 Sol": "General", "Gemini 4 Argon": "General", "MAI-Transcribe-2": "Voice",
    "Kolibri": "General", "Beam": "General", "Mistral Large 4": "General", "Claude Haiku 5.5": "General",
    "Muse Wonder": "General", "Grok Voice 3.0": "Voice", "Muse Spark Open": "General",
    "Nemotron 3.5 Super VL": "General", "Step 5 Preview": "General", "Nemotron 3.5 Bolt 74B-A9B 24GB": "General",
    "MiniMax M3.1 Flash": "General", "Hy4": "General", "Ripple-65B Preview": "General",
    "ERNIE 5.5 Flash Base": "General", "Gemini Omni 1.2 Flash": "Video", "GPT-6 Cyber": "Cyber",
    "Inkling 2 Small": "General", "Inkling 2 Mini": "General", "Claude Fable 5.2": "General", "Muse Ember": "General",
    "Gemini Decision 1": "Classification", "Gemini 4 Hydrogen": "General",
    "GPT-6.2 Astra and Sol": "General",
    "Qwen4-Max": "General",
    "Gemini 4 Neon": "General",
    "GLM-5.4": "General",
    "Ergo": "General",
    "Gemini 4 Live and Gemini 4 Live Translate": "Voice",
    "Qwen4-35B-A3B": "General",
    "MiniMax M4": "General",
    "Hy3": "General",
    "DeepSeek V4 Flash 0731": "General",
    "Qwen3.8-27B": "General",
    "Wan-Animate-2": "Video",
    "DeepSeek V4 Pro 0813": "General",
    "DeepSeek V4 Flash Vision Exp": "General",
    "Qwen-Drive-1.0": "Robots and world models",
    "Hy4 preview": "General",
    "AuK": "Voice",
    "Qwen-Image-2.1": "Image",
    "Qwen-Audio-3.1": "Voice",
    "Qwen-Image-2.1-Turbo": "Image",
    "Hy-Memory-30B-A3B": "Extraction",
    "DeepSeek V4.1 Flash 1017": "General",
    "Hy-Nomas": "Robots and world models",
    "Hy-SimulMT": "Voice",
    "Unlimited OCR 2": "Extraction",
    "MiniMax-H3-Image": "Image",
    "Hy4 flash": "General",
    "MiniMax Music 3": "Music",
    "Hy-MT3": "Translation",
    "Gemini 3.5 Flash Cyber": "Cyber",
    "Gemini 3.6 Flash": "General",
    "Gemini 3.5 Flash-Lite": "General",
    "NemotronLabs VoiceChat 11B": "Voice",
    "Shieldstral": "Classification",
    "Gemini Omni 1.1 Flash": "Video",
    "Gemini 3.8 Flash TTS and Flash-Lite TTS": "Voice",
    "Nemotron 3 Diarization": "Voice",
    "Nemotron-Labs-Image-30B-A3B": "Image",
    "Lyria 3.5": "Music",
    "WeatherNext Cyclones and WeatherNext 2-mini": "Forecasting",
    "TimesFM-3": "Forecasting",
    "WeatherNext 3": "Forecasting",
    "Grok Voice 2.0": "Voice",
    "FLUX 3 Image Klein": "Image",
    "StormScope-Meteosat": "Forecasting",
    "Grok Voice Transcribe 2.0": "Voice",
    "EmbeddingGemma 2": "Search and embeddings",
    "Timestral": "Forecasting",
    "Gemini Robotics 2.5": "Robots and world models",
    "Granite Docling V2": "Extraction",
    "Iris Content Guard and Iris Cyber Probe": "Classification",
    "FLUX 3.1 Image": "Image",
    "FLUNG 8B": "General",
    "Mistral Multimodal Embed": "Search and embeddings",
    "MedGemma 2": "Science and health",
    "CellGemma": "Science and health",
    "Cosmos 3 Edge": "Robots and world models",
    "Alpamayo 2 Super": "Robots and world models",
    "GPT-Image-2.5 Flare and Sunburst": "Image",
    "GPT-Live-1.1": "Voice",
    "Granite Speech 5.0": "Voice",
    "Nemotron 3.5 Parse": "Extraction",
    "GPT-Image-2.6 Flare and Sunburst": "Image",
    "Alpamayo 2 Edge": "Robots and world models",
    "Nemotron-Labs-Sigma": "General",
    "MAI-Code-2 and MAI-Code-2-Flash": "Code",
    "MAI-Image-2.7 and MAI-Image-2.7-Flash": "Image",
    "MAI-Cyber-2-Flash": "Cyber",
    "Aion-1.0-Instruct-2.3B": "General",
    "Chronos-3": "Forecasting",
    "Muse Ember 1.1": "General",
    "Nano Banana 3": "Image",
    "FLUX 3.1 Video": "Video",
    "Gemini Transcribe 1 and Gemini Transcribe Live 1": "Voice",
    "GPT-6.3 Astra": "General",
    "Lyria 4": "Music",
    "Nemotron 3.5 Decision": "Classification",
    "Inkling Interaction": "Voice",
    "Gemini Helium": "General",
    "GPT-Live-1.2": "Voice",
    "Nemotron-Labs-Dory2.0-4B": "General",
    "DeepSeek V4.1 Flash 1214": "General",
    "Gemini Titanium": "Cyber",
    "EmbeddingGemma for Biomedicine": "Search and embeddings",
    "Gemini Live 1 and Gemini Live Duplex 1": "Voice",
    "Muse Realtime Voice": "Voice",
    "Mistral 5 Nano and Flash": "General",
    "Muse Glimmer 1.5": "General",
    "GPT-6.2 Cyber": "Cyber",
    "Kimi K3.2 Flash": "General",
    "Hy4.1 flash": "General",
    "Claude Opus 5.6": "General",
    "Claude Sonnet 5.6": "General",
    "GPT-Ada": "General",
    "Stem Fission": "Music",
}
# the lab's first document with safety test results for a release (a system card, a safety report, a launch post that
# gives results, or a model card or technical report with a safety section that gives them): model -> (its day, its link, a note). A model missing
# here, or with no day, had none on the lab's own pages when last checked; text on safety with no results doesn't count.
# The daily job looks again for each release still without one until RECHECK days after its launch, and moves
# SAFETY_CHECKED on; every release was first checked on FIRST_CHECKED
FIRST_CHECKED = "2026-10-20"
SAFETY_CHECKED = "2026-12-29"
RECHECK = 30
SAFETY = {
    "GPT-Live": ("2026-07-08", "https://deploymentsafety.openai.com/gpt-live", ""),
    "Muse Spark 1.1": ("2026-07-09", "https://ai.meta.com/static-resource/muse-spark-1-1-evaluation-report", ""),
    "Inkling": ("2026-07-15", "https://huggingface.co/thinkingmachines/Inkling", "In its model card"),
    "Claude Opus 5": ("2026-07-24", "https://anthropic.com/claude-opus-5-system-card", ""),
    "MAI-Cyber-1-Flash": ("2026-07-27", "https://microsoft.ai/pdf/MAI-Cyber-1-Flash-Model-Card.pdf", "In its model card"),
    "Inkling Small": ("2026-07-31", "https://huggingface.co/thinkingmachines/Inkling-Small", "In its model card"),
    "Muse Glimmer": ("2026-08-10", "https://huggingface.co/meta-models/Muse-Glimmer-30B", "In its model card"),
    "Gemini 3.7 Flash": ("2026-08-13", "https://deepmind.google/models/model-cards/gemini-3-7-flash/", "In its model card"),
    "Palmyra X6": ("2026-08-17", "https://arxiv.org/abs/2608.16620", "In its technical report"),
    "Claude Fable 5.1": ("2026-09-01", "https://www.anthropic.com/claude-fable-5-1-mythos-5-1-system-card", ""),
    "Gemini 3.8 Flash": ("2026-09-02", "https://deepmind.google/models/model-cards/gemini-3-8-flash/", "In its model card"),
    "GPT-6 Astra": ("2026-09-03", "https://deploymentsafety.openai.com/gpt-6-astra", ""),
    "GPT-6 Sol and Luna": ("2026-09-22", "https://deploymentsafety.openai.com/gpt-6-astra",
                           "An appendix to the GPT-6 Astra card"),
    "Claude Opus 5.5": ("2026-09-22", "https://www.anthropic.com/claude-opus-5-5-system-card", ""),
    "Claude Sonnet 5.5": ("2026-09-28", "https://www.anthropic.com/claude-sonnet-5-5-system-card", ""),
    "GPT-6.1 Sol": ("2026-09-29", "https://deploymentsafety.openai.com/gpt-6-1-sol", ""),
    "Claude Haiku 5.5": ("2026-10-07", "https://www.anthropic.com/claude-haiku-5-5-system-card", ""),
    "Muse Wonder": ("2026-10-12", "https://research.meta.ai/static/muse-wonder-model-card", "In its model card"),
    "Gemini 4 Argon": ("2026-09-30", "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-4-argon/",
                       "In the launch post; model card 13 Oct"),
    "Muse Spark Open": ("2026-10-15", "https://huggingface.co/meta-models/Muse-Spark-Open-816B-A42B",
                        "In its model card"),
    "Beam": ("2026-10-16", "https://reflection.ai/beam-safety-report", "With the weights"),
    "Grok 4.7": ("2026-09-21", "https://x.ai/news/grok-4-7", "In the launch post"),
    "Mistral Large 4": ("2026-10-06", "https://mistral.ai/news/mistral-large-4/", "In the launch post"),
    "GPT-6.1 Terra": ("2026-10-26", "https://deploymentsafety.openai.com/gpt-6-1-terra",
                      "An addendum to the GPT-6 Astra card"),
    "Gemini 4 Carbon": ("2026-10-28", "https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-carbon/",
                        "In the launch post"),
    "Gemini Robotics 2": ("2026-07-29", "https://storage.googleapis.com/deepmind-media/gemini-robotics/Gemini-Robotics-2-Safety.pdf", ""),
    "GPT-6 Cyber": ("2026-11-05", "https://deploymentsafety.openai.com/gpt-6-cyber", ""),
    "Inkling 2 Small": ("2026-11-05", "https://thinkingmachines.ai/model-card/inkling-2-small/", "In its model card"),
    "Inkling 2 Mini": ("2026-11-20", "https://huggingface.co/thinkingmachines/Inkling-2-Mini", "In its model card"),
    "Claude Fable 5.2": ("2026-11-09", "https://www.anthropic.com/claude-fable-and-mythos-5-2", "In the launch post"),
    "Gemini 4 Hydrogen": ("2026-11-12", "https://deepmind.google/models/model-cards/gemini-4-hydrogen/",
                          "In its model card"),
    "GPT-6.2 Astra and Sol": ("2026-11-17", "https://deploymentsafety.openai.com/gpt-6-2-astra-sol", ""),
    "Gemini 4 Neon": ("2026-11-18", "https://deepmind.google/models/model-cards/gemini-4-neon/", "In its model card"),
    "Gemini Omni 1.2 Flash": ("", "https://deepmind.google/models/model-cards/gemini-omni-1-2-flash/",
                              "Model card gives no test results for it"),
    "Genie 4": ("", "https://deepmind.google/models/model-cards/genie-4/", "Model card gives no test results for it"),
    "Muse Ember": ("", "https://research.meta.ai/static/muse-ember-evaluation-report",
                   "Evaluation report gives no safety test results for it"),
    "Gemini 3.8 Live": ("", "https://deepmind.google/models/model-cards/gemini-3-8-audio/",
                        "Model card gives no test results for it"),
    "Gemini 3.5 Transcribe": ("", "https://deepmind.google/models/model-cards/gemini-3-5-audio/",
                              "Model card gives no test results for it"),
    "Gemini 4 Live and Gemini 4 Live Translate": ("", "https://deepmind.google/models/model-cards/gemini-4-audio/",
                                                  "Model card gives no test results for it"),
    "Gemini 3.6 Flash": ("2026-07-21", "https://deepmind.google/models/model-cards/gemini-3-6-flash/", "In its model card"),
    "Gemini 3.5 Flash-Lite": ("2026-07-21", "https://deepmind.google/models/model-cards/gemini-3-5-flash-lite/", "In its model card"),
    "Gemini Robotics 2.5": ("2026-11-09", "https://deepmind.google/blog/gemini-robotics-2-5-accelerates-real-world-physical-intelligence/", "In the launch post"),
    "GPT-Image-2.5 Flare and Sunburst": ("2026-09-08", "https://deploymentsafety.openai.com/chatgpt-images-2-5", ""),
    "GPT-Live-1.1": ("2026-10-15", "https://deploymentsafety.openai.com/gpt-live-1-1", ""),
    "GPT-Image-2.6 Flare and Sunburst": ("2026-11-04", "https://deploymentsafety.openai.com/chatgpt-images-2-6", ""),
    "Muse Ember 1.1": ("2026-12-08", "https://research.meta.ai/blog/muse-ember-1-1", "In the launch post"),
    "Nano Banana 3": ("2026-12-08", "https://deepmind.google/models/model-cards/nano-banana-3/", "In its model card"),
    "Gemini Transcribe 1 and Gemini Transcribe Live 1": ("", "https://deepmind.google/models/model-cards/gemini-transcribe-1/",
                                                         "Model card gives no test results for it"),
    "GPT-6.3 Astra": ("2026-12-11", "https://deploymentsafety.openai.com/gpt-6-3-astra", ""),
    "Lyria 4": ("", "https://deepmind.google/models/model-cards/lyria-4/", "Model card gives no test results for it"),
    "Nemotron 3.5 Decision": ("", "https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Decision-8B-BF16/blob/main/safety.md",
                              "Safety page gives no test results for it"),
    "Inkling Interaction": ("", "https://thinkingmachines.ai/news/inkling-interaction/",
                            "Launch post gives no test results for it"),
    "Gemini Helium": ("2026-12-18", "https://deepmind.google/models/model-cards/gemini-helium/", "In its model card"),
    "GPT-Live-1.2": ("2026-12-18", "https://deploymentsafety.openai.com/gpt-live-1-2", ""),
    "Gemini Titanium": ("2026-12-16", "https://storage.googleapis.com/deepmind-media/gemini/gemini_titanium_safety_report.pdf",
                        "In its safety and security report"),
    "Gemini Live 1 and Gemini Live Duplex 1": ("", "https://deepmind.google/models/model-cards/gemini-live-1",
                                               "Model cards give no test results for them"),
    "Mistral 5 Nano and Flash": ("2026-12-17", "https://mistral.ai/news/mistral-5/", "In the launch post"),
    "Muse Glimmer 1.5": ("2026-12-18", "https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B", "In its model card"),
    "GPT-6.2 Cyber": ("2026-12-21", "https://deploymentsafety.openai.com/gpt-6-2-cyber", ""),
    "Claude Opus 5.6": ("2026-12-21", "https://www.anthropic.com/document/claude-opus-5-6-sonnet-5-6-system-card", ""),
    "Claude Sonnet 5.6": ("2026-12-21", "https://www.anthropic.com/document/claude-opus-5-6-sonnet-5-6-system-card", ""),
    "GPT-Ada": ("2026-12-21", "https://deploymentsafety.openai.com/gpt-ada", "An addendum to the GPT-6.3 Astra card"),
}
# release stories checked by hand and left out, with why, so they aren't checked again
LEFT_OUT = {
    "https://techcrunch.com/2026/06/30/google-introduces-a-faster-cheaper-image-generator-with-nano-banana-2-lite/":
        "same as Nano Banana 2 Lite",
    "https://deepmind.google/blog/fluid-natural-voice-translation-with-gemini-35-live-translate/":
        "same as Gemini 3.5 Live Translate",
    "https://www.marktechpost.com/2026/04/24/deepseek-ai-releases-deepseek-v4-compressed-sparse-attention-and-heavily-compressed-attention-enable-one-million-token-contexts/":
        "same as DeepSeek V4 Preview",
    "https://huggingface.co/blog/openai-privacy-filter-web-apps": "OpenAI Privacy Filter: one news outlet within 3 days",
    "https://the-decoder.com/googles-i-o-announcements-new-models-a-cloud-agent-that-never-sleeps-and-a-redesigned-gemini-app/":
        "same as Gemini 3.5 Flash and Gemini Omni Flash",
    "https://arstechnica.com/ai/2026/05/googles-gemma-4-open-ai-models-use-speculative-decoding-to-get-up-to-3x-faster/":
        "Gemma 4 MTP drafters: speed-up add-ons for Gemma 4, not a new model",
    "https://openai.com/index/previewing-gpt-5-6-sol": "GPT-5.6 Sol: one news outlet within 3 days",
    "https://the-decoder.com/google-bakes-computer-control-directly-into-gemini-3-5-flash-letting-the-model-see-and-operate-your-screen/":
        "same as Gemini 3.5 Flash",
    "https://mistral.ai/news/ocr-4/": "Mistral OCR 4: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/06/02/alibabas-qwen-team-launches-qwen3-7-plus-adding-vision-deep-reasoning-tool-invocation-and-autonomous-iteration-on-the-bailian-platform/":
        "Qwen3.7-Plus: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/05/21/qwen-introduces-qwen3-7-max-a-reasoning-agent-model-with-a-1m-token-context-window/":
        "Qwen3.7-Max: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/06/02/jetbrains-releases-mellum2-a-12b-moe-model-for-fast-specialized-tasks-in-multi-model-ai-pipelines/":
        "Mellum2: one news outlet within 3 days",
    "https://openai.com/index/introducing-openai-privacy-filter": "OpenAI Privacy Filter: one news outlet within 3 days",
    "https://techcrunch.com/2026/05/20/stability-ai-release-a-new-audio-model-that-can-create-six-minute-songs/":
        "Stable Audio 3.0: some sizes open, the largest closed; its licence terms unclear",
    "https://openai.com/index/advancing-voice-intelligence-with-new-models-in-the-api":
        "GPT-Realtime-2: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/07/06/openai-gpt-realtime-2-1-mini-reasoning-realtime-api/":
        "GPT-Realtime-2.1: one news outlet within 3 days",
    "https://mistral.ai/news/robostral-navigate/": "Robostral Navigate: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/07/15/soofi-consortium-releases-soofi-s-30b-a3b-an-open-hybrid-mamba-transformer-moe-foundation-model-for-german-and-english/":
        "Soofi S: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/08/05/nvidia-alpamayo-2-super-open-vla-model-autonomous-driving/":
        "Alpamayo 2 Super: one news outlet within 3 days",
    "https://techcrunch.com/2026/08/05/meta-launches-muse-code-an-ai-agent-for-large-code-bases/":
        "Muse Code is an agent; its model Muse Spark 1.2 named by one outlet",
    "https://the-decoder.com/gen-1-5-generalist-ai-teaches-robots-new-tasks-from-a-single-demo/":
        "GEN-1.5: one news outlet within 3 days",
    "https://the-decoder.com/deepseek-releases-experimental-flash-vision-model-that-rivals-opus-4-8-on-agent-benchmarks/":
        "DeepSeek V4 Flash Vision: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/09/06/ifm-releases-k2-horizon-six-apache-2-0-models-from-0-9b-to-375b/":
        "K2 Horizon: one news outlet within 3 days",
    "https://siliconangle.com/2026/09/18/prismml-launches-bonsai-2-27b-a-high-intelligence-ai-model-so-small-it-fits-on-consumer-hardware/":
        "Bonsai 2 27B: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/09/20/stepfun-launches-step-5-preview/":
        "Step 5 Preview's API: one news outlet; counted when its weights came out",
    "https://siliconangle.com/2026/09/22/xiaomi-introduces-mimo-v2-6-series-open-source-ai-model-family/":
        "MiMo-V2.6: one news outlet within 3 days",
    "https://pandaily.com/meituan-longcat-2-5-preview-1-6t-moe-multimodal-agent-1m-context":
        "LongCat-2.5-Preview: one news outlet within 3 days",
    "https://the-decoder.com/odyssey-3-is-a-new-generative-world-model-that-you-can-try-for-free/":
        "Odyssey-3: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/09/alibaba-qwen-releases-qwen-image-2-1-turbo-an-8-step-7b-image-model/":
        "Qwen-Image-2.1-Turbo: one news outlet within 3 days",
    "https://blog.cloudflare.com/clef-faster-cheaper-multimodal/": "Clef-omni: one news outlet within 3 days",
    "https://www.liquid.ai/blog/lfm2-5-24b-a2b": "LFM2.5-24B-A2B: one news outlet (and Hugging Face's blog) within 3 days",
    "https://www.liquid.ai/blog/d1-ultra": "d1-ultra: one news outlet within 3 days",
    "https://pandaily.com/deepseek-v4-1-flash-1017-official-release-mit-weights-terminal-bench-wish-style-programming":
        "same as DeepSeek V4.1 Flash 1017: an update to V4.1 Flash, not a new model",
    "https://siliconangle.com/2026/10/18/deepseek-releases-updated-v4-1-flash-model-it-says-completes-tasks-faster/":
        "same as DeepSeek V4.1 Flash 1017: an update to V4.1 Flash, not a new model",
    "https://pandaily.com/skywork-matrix-game-4-open-source-game-engine-real-time-neural-rendering-rtx-5090":
        "Matrix-Game 4.0: one news outlet within 3 days",
    "https://the-decoder.com/kling-ai-drops-version-4-0-with-stereo-audio-multilingual-lip-sync-and-a-lighter-flash-variant/":
        "Kling 4.0: its weights, price and home country are not stated in the stories",
    "https://techcrunch.com/2026/10/19/nvidia-launches-new-open-models-to-run-agents-in-the-enterprise-and-on-pcs/":
        "same as Nemotron 3.5 Super VL and Nemotron 3.5 Bolt 74B-A9B 24GB",
    "https://siliconangle.com/2026/10/19/ai-developer-doubleai-debuts-maxwell-code-execution-model/":
        "Maxwell: one news outlet within 3 days",
    "https://ollama.com/blog/clef": "same as Clef",
    "https://aws.amazon.com/blogs/machine-learning/pegasus-1-5-from-twelvelabs-is-now-available-in-amazon-bedrock/":
        "Pegasus 1.5: no news outlet within 3 days (a hosting blog only)",
    "https://pandaily.com/ace-robotics-ace-brain-0-6-9b-visual-grounding-spatial-supervision-qwen3-5-gpt-6-astra":
        "ACE-Brain-0.6: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/18/mistral-timestral-time-series-foundation-model/":
        "Timestral: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/19/minimax-m3-1-flash-release/": "same as MiniMax M3.1 Flash",
    "https://siliconangle.com/2026/10/19/minimax-launches-m3-1-flash-model-says-it-cuts-ai-agent-costs-by-70/":
        "same as MiniMax M3.1 Flash",
    "https://techcrunch.com/2026/10/21/recursive-launches-flint-a-laptop-coding-model-it-says-was-largely-built-by-ai/":
        "Flint: Recursive's home country is not stated in the stories",
    "https://www.marktechpost.com/2026/10/21/recursive-flint-local-coding-model/": "same as Flint",
    "https://the-decoder.com/recursive-shows-first-result-of-its-ai-driven-research-process-with-flint/": "same as Flint",
    "https://www.marktechpost.com/2026/10/22/ibm-granite-speech-5-0-2b-release/":
        "Granite Speech 5.0: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/22/cohere-rerank-5-context-focus/": "Rerank 5: one news outlet within 3 days",
    "https://pandaily.com/xiaomi-lens-0-4b-open-source-pixel-mask-grounding-lensbench":
        "Xiaomi-Lens-0: one news outlet within 3 days",
    "https://pandaily.com/sensetime-sensenova-roborsi-open-source-embodied-ai-harness-27b-preview":
        "SenseNova-RoboRSI: one news outlet within 3 days",
    "https://the-decoder.com/elevenlabs-releases-two-new-speech-to-speech-models-designed-for-real-time-ai-conversations/":
        "ElevenLabs speech-to-speech models: one news outlet within 3 days",
    "https://siliconangle.com/2026/10/20/scaled-cognition-targets-customer-service-with-low-cost-voice-model/":
        "Scaled Cognition voice model: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/19/nace-ai-drex-max-multimodal-decision-model/":
        "Drex Max: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/20/cloudflare-releases-clairic-a-system-one-extraction-model-on-workers-ai/":
        "same as Clairic",
    "https://the-decoder.com/cloudflares-clairic-pulls-data-from-documents-faster-and-cheaper-than-llms/":
        "same as Clairic",
    "https://mistral.ai/news/voxtral-3/":
        "Voxtral 3: weights and licence not stated in its stories (a family of models with per-minute prices)",
    "https://www.marktechpost.com/2026/10/20/mistral-voxtral-3-speech-models-voice-agent-sdk/": "same as Voxtral 3",
    "https://the-decoder.com/mistral-ai-launches-voxtral-3-a-full-voice-agent-stack-that-listens-thinks-and-talks-in-real-time/":
        "same as Voxtral 3",
    "https://www.marktechpost.com/2026/10/19/inception-mercury-3-diffusion-llm/":
        "Mercury 3: Inception's home country and weights are not stated in the stories",
    "https://siliconangle.com/2026/10/20/inception-says-mercury-3-beats-gpt-6-luna-and-claude-haiku-5-5-at-up-to-8x-the-speed/":
        "same as Mercury 3",
    "https://the-decoder.com/inceptions-mercury-3-diffusion-model-claims-to-beat-gpt-6-luna-and-claude-haiku-5-5-at-a-fraction-of-the-wait/":
        "same as Mercury 3",
    "https://the-decoder.com/blocks-new-ai-model-dessa-was-trained-entirely-on-human-speech-to-catch-emotions-text-based-models-miss/":
        "Dessa: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/23/nvidia-nemotron-3-5-bolt-e4b-4gb/":
        "Nemotron 3.5 Bolt E4B: one news outlet within 3 days",
    "https://pandaily.com/iflytek-healthcare-spark-medical-model-v3-7-multimodal-agents-medbench-5-0":
        "Spark Medical V3.7: one news outlet within 3 days",
    "https://pandaily.com/amap-lambda-0-open-source-whole-body-humanoid-model-egocentric-human-data-unitree-g1":
        "Lambda-0: one news outlet within 3 days",
    "https://siliconangle.com/2026/10/23/moonshot-ai-launches-new-flagship-kim-k3-1-pro-model-with-3t-parameters/":
        "same as Kimi K3.1 Pro",
    "https://www.marktechpost.com/2026/10/22/gradium-phonon-31m-on-device-tts/":
        "Phonon: one news outlet within 3 days",
    "https://techcrunch.com/2026/10/22/openai-makes-its-jev-competitor-widely-available-as-decision-model-competition-heats-up/":
        "OpenAI Decisions API model: one news outlet within 3 days",
    "https://www.thelec.net/news/articleView.html?idxno=14781": "Kakao image recognition models: one news outlet within 3 days",
    "https://siliconangle.com/2026/10/22/ai2-releases-olmoearth-v1-3-state-of-the-art-ai-ready-satellite-embeddings-for-the-whole-planet/":
        "OlmoEarth v1.3: one news outlet within 3 days",
    "https://huggingface.co/blog/allenai/olmoearth-v1-3": "same as OlmoEarth v1.3",
    "https://www.marktechpost.com/2026/10/23/moonshot-ai-kimi-k3-1-pro-open-weight-model/": "same as Kimi K3.1 Pro",
    "https://www.fayerwayer.com/internet/2026/10/23/canva-lanza-craft-su-primer-modelo-propio-de-generacion-de-imagenes-con-inteligencia-artificial/":
        "Canva Craft: Canva's home country and weights are not stated in the stories",
    "https://pandaily.com/mosi-openmoss-moss-image-5b-text-to-image-layout-control-huggingface-trending":
        "MOSS-Image: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/23/kyutai-cadre-video-autoencoders-interactive-world-models/":
        "Kyutai CADRE: one news outlet within 3 days",
    "https://pandaily.com/moss-image-1-million-downloads-four-days-hugging-face-trending-community-lora-quantized-versions":
        "MOSS-Image: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/25/nanbeige-releases-nanbeige4-3-33b-open-agentic-coding-model/":
        "Nanbeige4.3-33B: Nanbeige's home country is not stated in the stories",
    "https://pandaily.com/nanbeige4-3-33b-open-source-agent-coding-model-512k-context-apache-2-boss-zhipin":
        "same as Nanbeige4.3-33B",
    "https://openai.com/index/introducing-gpt-6-1-terra":
        "same as GPT-6.1 Terra",
    "https://blog.google/products-and-platforms/products/gemini/gemini-4-argon-in-action/":
        "same as Gemini 4 Argon",
    "https://the-decoder.com/google-deepmind-releases-gemini-4-carbon-just-two-weeks-after-argon-with-gains-across-the-board/":
        "same as Gemini 4 Carbon",
    "https://huggingface.co/blog/nvidia/nemotron-transcribe-granary":
        "same as Nemotron 3.5 Transcribe",
    "https://www.liquid.ai/blog/lfm3":
        "LFM3: one news outlet within 3 days",
    "https://github.com/MiniMax-AI/mcode-stack":
        "MiniMax mcode-stack: a tool, not a model",
    "https://pandaily.com/ant-group-ling-3-1-flash-1019-ling-3-1-flash-base-open-source-personal-agent-aa-index-44":
        "Ling-3.1-flash-1019: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/27/mirendil-fern-10m-token-context-model/":
        "Fern 0.1: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/26/vllm-semantic-router-d3-ultra-27b-multimodal-decision-model/":
        "d3-ultra: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/26/baidu-unlimited-ocr-2-open-source-long-document-ocr/":
        "Unlimited OCR 2: Baidu's home country and licence text are not in the pages read",
    "https://pandaily.com/rock-matrix-edgerock-4b-open-source-bounded-state-model-qwen3-5-4b-72mib-kv-cache":
        "EdgeRock-4B: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/26/nace-ai-releases-drex-for-search-for-ai-agents/":
        "Drex: one news outlet within 3 days",
    "https://pandaily.com/iflytek-sparkaudio-1-0-speech-foundation-model-99-languages-robot-super-brain-platform-3-0":
        "SparkAudio 1.0: one news outlet within 3 days",
    "https://pandaily.com/primotion-paimon-0-embodied-foundation-model-300ms-action-chunk-fpga-control-chip-roadmap":
        "Paimon-0: one news outlet within 3 days",
    "https://pandaily.com/somark-open-sources-oxr-1-0-1-3b-document-parsing-model-omnidocbench-olmocr-docparsingbench":
        "OXR-1.0: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/28/flashmap-flow-map-speculative-decoding/":
        "FlashMap: a speed-up add-on for LLM decoding, not a new model",
    "https://cloud.google.com/blog/products/ai-machine-learning/gemini-robotics-embodied-reasoning-2-is-now-available-on-google-cloud/":
        "Gemini Robotics Embodied Reasoning 2: no news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/29/baseten-joey-1-2b-decision-model/":
        "joey-1: one news outlet within 3 days",
    "https://elevenlabs.io/blog/sound-effects-v3":
        "SFX v3: no news outlet within 3 days",
    "https://huggingface.co/blog/anydecisionmodel":
        "AnySpeechRecognizer and AnyDecisionModel: no news outlet within 3 days",
    "https://huggingface.co/blog/ibm-granite/granite-switch-4-1-1":
        "Granite Switch 4.1.1: an update on a hosting blog, no news outlet within 3 days",
    "https://pandaily.com/diffuspace-clover-35b-a3b-preview-open-source-diffusion-language-model-swe-bench-73-6":
        "Clover-35B-A3B: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/29/block-dessa-full-duplex-speech-model/":
        "Dessa: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/29/assemblyai-tts-1-text-to-speech-api-voice-agents/":
        "AssemblyAI-TTS-1: one news outlet within 3 days",
    "https://pandaily.com/first-fengyun-satellite-extreme-weather-ai-models-typhoon-cloud-image-interpretation-severe-convection-nowcasting":
        "Fengyun satellite AI models: one news outlet within 3 days",
    "https://pandaily.com/apex-intelligence-apex-35b-v1-0-qwen3-6-35b-a3b-apex-research-automated-ai-research-cfd-bench":
        "Apex-35B-V1.0: one news outlet within 3 days",
    "https://aws.amazon.com/blogs/machine-learning/accelerate-agentic-ai-with-nvidia-nemotron-models-on-amazon-eks-and-sagemaker-hyperpod-eks/":
        "Nemotron on AWS: a partner blog, not a new model",
    "https://www.marktechpost.com/2026/10/30/samaya-sterling-post-trained-finance-research-model-frontierfinance/":
        "Sterling: one news outlet within 3 days",
    "https://www.kimi.ai/blog/kimi-k3-1-pro": "same as Kimi K3.1 Pro",
    "https://www.thelec.net/news/articleView.html?idxno=15053": "Kakao search models: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/10/29/edge0-audio8-tts-realistic-0-6b-voice-cloning/":
        "Audio8-TTS-Realistic: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/11/03/soniox-stt-v6-agent-text-input-echo-cancellation/":
        "Soniox STT v6: one news outlet within 3 days",
    "https://www.sarvam.ai/blogs/sarvam-prism/": "Sarvam Prism: no news outlet within 3 days (lab post only)",
    "https://www.marktechpost.com/2026/11/02/deep-principle-hydrogen-1-0-open-weight-scientific-model/":
        "Hydrogen-1.0: one news outlet within 3 days",
    "https://pandaily.com/meituan-longcat-2-5-official-release-1-6t-native-multimodal-long-horizon-agentic-coding-w4a4":
        "LongCat-2.5: one news outlet within 3 days",
    "https://pandaily.com/tencent-cloud-wand-vega-multimodal-application-model-real-time-intelligence-ai-voice-agent-apec":
        "WAND-Vega: one news outlet within 3 days",
    "https://www.thelec.net/news/articleView.html?idxno=15128": "same as Gemini 4 Carbon",
    "https://elevenlabs.io/blog/sfx-v3-for-developers": "same as SFX v3",
    "https://www.marktechpost.com/2026/11/01/nace-ai-open-sources-drex-max-v1-local-inference/":
        "Drex Max v1: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/11/07/nous-research-arete-27b-qwen3-8-27b-propaganda-fine-tune/":
        "Arete-27B: one news outlet within 3 days",
    "https://huggingface.co/NousResearch/Arete-27B":
        "same as Arete-27B",
    "https://pandaily.com/opencsg-agentic-27b-tool-workflows-single-gpu-commercial-license":
        "Agentic-27B: one news outlet within 3 days",
    "https://pandaily.com/china-merchants-lionrock-ai-lab-lion-er-35b-a3b-embodied-reasoning-model-open-source":
        "Lion-ER-35B-A3B: one news outlet within 3 days",
    "https://the-decoder.com/chatgpt-can-now-turn-text-prompts-and-photos-into-animated-gifs-with-openais-images-2-6-model/":
        "same as Images 2.6",
    "https://www.marktechpost.com/2026/11/04/webai-twil-8b-reasoning-model/":
        "TwIL-8B: one news outlet within 3 days",
    "https://cognition.ai/blog/swe-2-flash":
        "SWE-2 Flash: no news outlet within 3 days (lab post only)",
    "https://huggingface.co/blog/Dharma-AI/dharma-field-extractor":
        "Dharma Field Extractor: no news outlet within 3 days (a hosting blog only)",
    "https://www.thelec.net/news/articleView.html?idxno=15364":
        "Kakao text and image decision model: one news outlet within 3 days",
    "https://pandaily.com/sensetime-sensenova-6-8-flash-official-release-long-term-memory-animated-ppt-blender-figma":
        "SenseNova 6.8 Flash: one news outlet within 3 days",
    "https://huggingface.co/blog/nvidia/cosmos-interactive-world-simulation":
        "Cosmos 3 interactive world simulation models: no news outlet within 3 days (a hosting blog only)",
    "https://huggingface.co/blog/phonon-tts":
        "same as Phonon",
    "https://mistral.ai/news/build-with-studio/":
        "same as Mistral Large 4",
    "https://pandaily.com/huawei-ascend-day-zero-kimi-k3-1-pro-vllm-ascend-sglang-atlas-900-a3-950-superpod":
        "same as Kimi K3.1 Pro",
    "https://cohere.com/blog/embed-rerank-5-openrouter":
        "Cohere Embed 5 and Rerank 5 on OpenRouter: hosting news, no news outlet within 3 days",
    "https://the-decoder.com/google-deepminds-gemini-robotics-2-5-scores-96-percent-sorting-metal-parts-in-a-mercedes-benz-assembly-pilot/":
        "same as Gemini Robotics 2.5",
    "https://pandaily.com/tokenrhythm-neohorse-1-5-flash-preview-agent-model-limited-beta":
        "NeoHorse-1.5-Flash Preview: one news outlet within 3 days",
    "https://aws.amazon.com/blogs/machine-learning/nvidia-nemotron-3-5-super-vl-is-now-available-in-amazon-sagemaker-jumpstart/":
        "same as Nemotron 3.5 Super VL",
    "https://aws.amazon.com/blogs/machine-learning/introducing-claude-fable-5-2-on-aws/":
        "same as Claude Fable 5.2",
    "https://japantoday.com/category/tech/anthropic-launches-powerful-new-models-ahead-of-wall-street-debut":
        "same as Claude Fable 5.2",
    "https://www.xataka.com/robotica-e-ia/anthropic-acaba-lanzar-sus-dos-modelos-ia-avanzados-uno-tendra-acceso-general-otro-estara-restringido":
        "same as Claude Fable 5.2",
    "https://the-decoder.com/claude-fable-5-2-and-mythos-5-2-cement-anthropics-ai-lead-just-before-its-ipo/":
        "same as Claude Fable 5.2",
    "https://techcrunch.com/2026/11/09/anthropic-releases-new-mythos-and-fable-models-amid-rsi-concerns/":
        "same as Claude Fable 5.2",
    "https://www.channelnewsasia.com/business/anthropic-unveils-new-fable-mythos-models-competition-heats-up-ahead-ipo-6536966":
        "same as Claude Fable 5.2",
    "https://siliconangle.com/2026/11/09/anthropic-launches-fable-5-2-and-mythos-5-2-with-science-coding-upgrades/":
        "same as Claude Fable 5.2",
    "https://www.marktechpost.com/2026/11/10/anthropic-claude-fable-5-2-mythos-5-2-release/":
        "same as Claude Fable 5.2",
    "https://techcrunch.com/2026/11/09/meta-releases-muse-ember-a-new-lightweight-model-for-agent-execution/":
        "same as Muse Ember",
    "https://the-decoder.com/meta-launches-muse-ember-a-small-ai-model-built-for-the-repetitive-work-agents-actually-do/":
        "same as Muse Ember",
    "https://siliconangle.com/2026/11/09/meta-introduces-muse-ember-to-power-cost-efficient-ai-agents/":
        "same as Muse Ember",
    "https://www.marktechpost.com/2026/11/09/meta-muse-ember-small-agent-model/":
        "same as Muse Ember",
    "https://the-decoder.com/nvidias-model-gr00t-2-watches-humans-on-video-then-imagines-itself-as-the-robot/":
        "GR00T 2: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/11/10/zyphra-zonos3-mini-open-source-tts/":
        "ZONOS3-Mini: one news outlet within 3 days",
    "https://elevenlabs.io/blog/scribe-v3": "Scribe v3: one news outlet within 3 days",
    "https://deepmind.google/blog/introducing-alphaproof-code/": "AlphaProof Code: one news outlet within 3 days",
    "https://arxiv.org/abs/2611.10224": "Jais 3: no news outlet within 3 days",
    "https://www.engadget.com/2311855/gemini-4-carbon-now-available-worldwide/": "same as Gemini 4 Carbon",
    "https://pytorch.org/blog/optimizing-muse-spark-open-on-tpu-v7-with-sglang-torchtpu/": "same as Muse Spark Open",
    "https://runway.com/research/praxis-1-video-pretraining-to-robot-control":
        "Praxis-1: one news outlet within 3 days",
    "https://deepmind.google/blog/alphagenome-2-deciphering-how-cells-read-dna-to-better-understand-disease/":
        "AlphaGenome 2: Kind unclear",
    "https://www.marktechpost.com/2026/11/10/ifm-pan-2-open-world-model/": "PAN 2: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/11/10/fish-audio-live-3-full-duplex-voice-model/":
        "Live 3: one news outlet within 3 days",
    "https://huggingface.co/blog/qvac/botpsy": "BotPsy: no news outlet within 3 days",
    "https://aws.amazon.com/blogs/machine-learning/introducing-kimi-k3-1-pro-on-amazon-bedrock/":
        "same as Kimi K3.1 Pro",
    "https://www.marktechpost.com/2026/11/12/liquid-ai-liquidcodec-streaming-audio-codec/":
        "LiquidCodec: one news outlet within 3 days",
    "https://pandaily.com/alibaba-qwen4-max-preview-token-plan-1m-context":
        "Qwen4-Max Preview: one news outlet within 3 days",
    "https://pandaily.com/agibot-life-lifelong-embodied-intelligence-framework-robobeats-open-source":
        "AgiBot RoboBeats: one news outlet within 3 days",
    "https://blog.google/products-and-platforms/products/search/gemini-4-hydrogen-search-upgrade/":
        "same as Gemini 4 Hydrogen",
    "https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-4-hydrogen/":
        "same as Gemini 4 Hydrogen",
    "https://the-decoder.com/googles-gemini-4-hydrogen-outscores-the-bigger-argon-just-four-weeks-after-its-launch/":
        "same as Gemini 4 Hydrogen",
    "https://siliconangle.com/2026/11/12/google-releases-gemini-4-hydrogen-a-lower-cost-model-said-to-outscore-argon/":
        "same as Gemini 4 Hydrogen",
    "https://tecnoblog.net/noticias/gemini-4-hydrogen-e-o-novo-modelo-do-google-para-tarefas-do-dia-a-dia/":
        "same as Gemini 4 Hydrogen",
    "https://www.marktechpost.com/2026/11/13/google-gemini-4-hydrogen/": "same as Gemini 4 Hydrogen",
    "https://www.xataka.com/robotica-e-ia/google-cree-haber-dado-santo-grial-ia-gemini-4-hydrogen-rapido-bueno-casi-barato":
        "same as Gemini 4 Hydrogen",
    "https://openai.com/index/introducing-gpt-6-2-astra-sol": "same as GPT-6.2 Astra and Sol",
    "https://siliconangle.com/2026/11/17/openai-rolls-out-gpt-6-2-astra-for-professional-work-and-gpt-6-2-sol-for-everyday-work/":
        "same as GPT-6.2 Astra and Sol",
    "https://www.marktechpost.com/2026/11/17/openai-gpt-6-2-astra-sol-release/": "same as GPT-6.2 Astra and Sol",
    "https://olhardigital.com.br/2026/11/17/pro/openai-lanca-gpt-6-2-astra-e-sol-com-novas-restricoes-de-seguranca/":
        "same as GPT-6.2 Astra and Sol",
    "https://developers.googleblog.com/gemini-hydrogen-for-robotics/": "same as Gemini 4 Hydrogen",
    "https://the-decoder.com/google-deepminds-project-genie-update-brings-genie-4-chainable-worlds-and-a-community-gallery-for-remixing/":
        "same as Genie 4",
    "https://deepmind.google/blog/genie-4-is-now-available/":
        "same as Genie 4",
    "https://siliconangle.com/2026/11/18/google-upgrades-geminis-agentic-task-mode-with-new-model-e-commerce-features/":
        "Gemini agentic Task mode: one news outlet within 3 days",
    "https://blog.cloudflare.com/open-clairic/":
        "same as Clairic (open weights: no news outlet within 3 days)",
    "https://huggingface.co/blog/RadixArk/daisyrose-27b-pushing-the-frontier-of-post-trainin":
        "DaisyRose-27B: one news outlet within 3 days",
    "https://huggingface.co/blog/rumble-2-flash":
        "Rumble-2-Flash: no news outlet within 3 days",
    "https://pandaily.com/kling-image-4-native-8k-text-coordinated-image-sets":
        "Kling Image 4.0: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/11/17/sid-ai-sid-2-agentic-search-swarm/":
        "SID-2: one news outlet within 3 days",
    "https://siliconangle.com/2026/11/18/googles-latest-midtier-model-gemini-4-neon-is-three-times-faster-than-carbon-and-wins-on-some-metrics/":
        "same as Gemini 4 Neon",
    "https://www.marktechpost.com/2026/11/18/google-gemini-4-neon-release/": "same as Gemini 4 Neon",
    "https://elevenlabs.io/blog/scribe-v3-live-medical": "Scribe v3 Live Medical: no news outlet within 3 days",
    "https://huggingface.co/inworld/voice-isolator": "voice-isolator: no news outlet within 3 days",
    "https://huggingface.co/blog/inkling2mini": "same as Inkling 2 Mini",
    "https://www.marktechpost.com/2026/11/21/thinking-machines-inkling-2-mini-looped-transformer/":
        "same as Inkling 2 Mini",
    "https://www.sarvam.ai/blogs/sarvam-105b-1711/": "Sarvam-105B-1711: one news outlet within 3 days",
    "https://pandaily.com/zoellent-gr-sac-gated-residual-controller-frozen-vla":
        "GR-SAC: one news outlet within 3 days",
    "https://www.liquid.ai/blog/d1-2": "d1.2: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/11/17/liquid-ai-d1-2-omnimodal-decision-models/":
        "d1.2: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/11/23/zai-glm-5-4-loop-transformer/": "same as GLM-5.4",
    "https://the-decoder.com/z-ai-follows-openai-into-loop-transformer-territory-with-its-new-750b-flagship-model/":
        "same as GLM-5.4",
    "https://huggingface.co/blog/inkling-2-mini-inference-hillclimb": "same as Inkling 2 Mini",
    "https://sakana.ai/namazu-small/": "Namazu Small: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/11/26/sakana-ai-namazu-small-30b-nemotron-3-nano/":
        "Namazu Small: one news outlet within 3 days",
    "https://huggingface.co/KRAFTON/Raon-1-mini": "Raon-1-mini: one news outlet within 3 days",
    "https://www.thelec.net/news/articleView.html?idxno=15933": "Raon-1-mini: one news outlet within 3 days",
    "https://pandaily.com/sand-ai-full-magi-2-video-model-open-weights-planned":
        "MAGI-2: one news outlet within 3 days",
    "https://cognition.ai/blog/swe-2-1": "SWE-2.1: no news outlet within 3 days (lab post only)",
    "https://yourstory.com/2026/11/sarvam-new-model-make-ai-assistants-cheaper-to-run":
        "Sarvam model: one news outlet within 3 days",
    "https://yourstory.com/2026/11/nvidia-reinstates-jensen-huang-as-ceo-sarvam-unveils-upgraded-model":
        "Sarvam model: one news outlet within 3 days",
    "https://pandaily.com/galaxea-g07-embodied-foundation-model-wam-fast-mode":
        "Galaxea G0.7: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/11/13/perplexity-decider-v1-3-open-weight-decision-models-locate/":
        "Decider v1.3: one news outlet within 3 days",
    "https://pandaily.com/huawei-cloud-cloudrobo-wm1-2-ascend-native-embodied-world-model-launch-preview":
        "CloudRobo-WM1.2: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/11/15/bland-tofu-1-full-duplex-speech-to-speech-model/":
        "Tofu-1: one news outlet within 3 days",
    "https://the-decoder.com/meituan-releases-a-1-6-trillion-parameter-agent-model-that-never-touched-an-nvidia-gpu/":
        "LongCat-2.5: one news outlet within 3 days",
    "https://pandaily.com/endless-frontier-fx-bio-1031-open-weights-bioinformatics-agent-model-biomysterybench":
        "Fx-Bio-1031: one news outlet within 3 days",
    "https://siliconangle.com/2026/11/19/resolve-ais-sre-1-model-finds-root-causes-of-production-alerts-as-ai-agents-go-on-call/":
        "SRE-1: one news outlet within 3 days",
    "https://the-decoder.com/googles-latest-ai-model-is-faster-cheaper-and-smarter-than-its-flagship-predecessor-from-just-weeks-ago/":
        "same as Gemini 4 Neon",
    "https://aws.amazon.com/blogs/machine-learning/polyai-dialog-rsn-1-is-now-on-amazon-sagemaker-jumpstart/":
        "same as Dialog-RSN-1",
    "https://www.marktechpost.com/2026/11/20/baseten-bison-1-groundhog-1-gemma-4-decision-models/":
        "Bison-1 and Groundhog-1: one news outlet within 3 days",
    "https://the-decoder.com/bytedance-argues-most-ai-training-phases-are-unnecessary-and-backs-it-up-with-a-competitive-open-model/":
        "Bytedance open model: one news outlet within 3 days",
    "https://www.together.ai/blog/qwen4-max": "same as Qwen4-Max",
    "https://www.marktechpost.com/2026/11/28/ant-group-lingsante-3-1-flash-open-source-medical-ai/":
        "LingSante-3.1-flash: one news outlet within 3 days",
    "https://pandaily.com/internlm-sage-interaction-minicpm-o-45-full-duplex":
        "Sage-Interaction: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/11/28/lamaindex-ocria-nano-1-cpu-document-parser/":
        "OCRia-nano-1: one news outlet within 3 days",
    "https://huggingface.co/blog/allenai/olmicro": "Olmicro: no news outlet within 3 days",
    "https://huggingface.co/blog/ibm-granite/granite-docling-v2-compact-vision-language-models":
        "Granite Docling V2: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/12/02/ibm-granite-docling-v2-doclang-document-conversion/":
        "Granite Docling V2: one news outlet within 3 days",
    "https://pandaily.com/manifold-ai-worldscape-policy-2-5-preview-world-action-model":
        "WorldScape Policy 2.5-Preview: one news outlet within 3 days",
    "https://pandaily.com/qwen-audio-jev-decision-head-model-code-weights-release":
        "Qwen-Audio-Jev: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/12/01/mistral-ai-releases-mistral-multimodal-embed-clipstral/":
        "Mistral Multimodal Embed: Kind unclear",
    "https://the-decoder.com/mistral-releases-its-first-open-multimodal-embedding-model-and-it-rivals-systems-six-times-its-size/":
        "Mistral Multimodal Embed: Kind unclear",
    "https://siliconangle.com/2026/12/01/aws-adds-open-weight-ai-model-ergo-for-agentic-coding-and-complex-workloads/":
        "same as Ergo",
    "https://techcrunch.com/2026/12/01/amazon-releases-its-first-open-weight-model-ergo-to-protect-enterprise-exhaust/":
        "same as Ergo",
    "https://siliconangle.com/2026/12/01/google-deepmind-launches-lightweight-cellgemma-model-to-accelerate-cancer-treatment-research/":
        "CellGemma: Kind unclear",
    "https://siliconangle.com/2026/12/01/nvidia-previews-new-nemotron-reasoning-decision-models/":
        "Nemotron 4: preview only, no weights, licence or price yet",
    "https://pandaily.com/stepfun-formal-step-5-api-qoder-command-code":
        "Step 5: one news outlet within 3 days",
    "https://siliconangle.com/2026/12/01/interhuman-launches-inter-2-deep-an-ai-model-that-explains-how-it-reads-social-signals/":
        "Inter-2 Deep: one news outlet within 3 days",
    "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-4-live-gemini-4-live-translate/":
        "same as Gemini 4 Live and Gemini 4 Live Translate",
    "https://siliconangle.com/2026/12/02/googles-gemini-4-live-and-gemini-4-live-translate-models-are-much-faster-and-smarter/":
        "same as Gemini 4 Live and Gemini 4 Live Translate",
    "https://mistral.ai/news/glm-5-4/": "same as GLM-5.4",
    "https://www.marktechpost.com/2026/12/02/alibaba-qwen-audio-3-1-live-full-duplex-speech-model/":
        "Qwen-Audio-3.1-Live: one news outlet within 3 days",
    "https://siliconangle.com/2026/12/02/subquadratic-releases-savant-ai-model-to-bring-low-cost-ultra-long-context-reasoning-to-agents/":
        "Savant: one news outlet within 3 days",
    "https://huggingface.co/blog/allenai/molmoweb2": "MolmoWeb 2: one news outlet within 3 days",
    "https://siliconangle.com/2026/12/03/salesforce-open-weight-ai-model-that-turns-spoken-requests-into-actions/":
        "SOV-Omni-1-Mini: one news outlet within 3 days",
    "https://github.com/MiniMax-AI/MiniMax-M4": "same as MiniMax M4",
    "https://siliconangle.com/2026/12/03/exclusive-0g-labs-unveils-0gm-2-0-ai-model-with-120-times-the-memory-of-leading-ai-models/":
        "0GM-2.0: one news outlet within 3 days",
    "https://www.marktechpost.com/2026/12/03/nvidia-codonfm-5b-rna-foundation-model/":
        "CodonFM 5B: one news outlet within 3 days",
    "https://huggingface.co/blog/allenai/molmo3": "Molmo 3: no news outlet within 3 days",
    "https://mistral.ai/news/mistral-crash-dynamics/": "Mistral Crash Dynamics: no news outlet within 3 days",
    "https://huggingface.co/blog/qvac/visionpsy2-blog": "VisionPsy2: no news outlet within 3 days",
    "https://www.marktechpost.com/2026/12/02/prior-labs-tabpfn-4-tabular-foundation-model-10-million-rows/":
        "TabPFN-4: one news outlet within 3 days",
    "https://the-decoder.com/bonsai-27b-is-a-full-open-reasoning-model-that-fits-on-an-iphone/": "Bonsai 27B: built on another lab's model (taken out 7 Dec 2026)",
    "https://siliconangle.com/2026/07/21/cisco-releases-antares-open-weight-small-models-locating-code-vulnerabilities/": "Antares: built on another lab's model (taken out 7 Dec 2026)",
    "https://blog.cloudflare.com/clef-decision-models/": "Clef: built on another lab's model (taken out 7 Dec 2026)",
    "https://blog.cloudflare.com/clairic-extraction-model/": "Clairic: built on another lab's model (taken out 7 Dec 2026)",
    "https://pandaily.com/migu-music-mgc-music-chinese-style-model-china-ai-conference":
        "MGC: lab not on the watchlist",
    "https://www.marktechpost.com/2026/12/05/sakana-ai-hilbnets-geometric-deep-learning-framework/":
        "HilbNets: lab not on the watchlist",
    "https://siliconangle.com/2026/12/08/meta-launches-muse-ember-1-1-with-major-efficiency-improvements/":
        "same as Muse Ember 1.1",
    "https://blog.google/innovation-and-ai/products/gemini-app/nano-banana-3-gemini-app/": "same as Nano Banana 3",
    "https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-nano-banana/":
        "same as Nano Banana 3",
    "https://reflection.ai/blog/pretraining-beam2": "Beam 2: pretraining finished, no release yet",
    "https://pandaily.com/alibaba-launches-happywan-ai-video-model":
        "HappyWan: page text not readable; date, weights, licence and price not confirmed",
    "https://pandaily.com/kunlun-skywork-skyaudio-audio-understanding-generation-editing":
        "SkyAudio: lab not on the watchlist",
    "https://techcrunch.com/2026/12/09/reflection-robotics-new-model-aims-to-one-shot-electronics-manufacturing/":
        "RM-1: lab not on the watchlist",
    "https://blog.google/products-and-platforms/products/search/search-live-visual-responses-gemini-4-live/":
        "same as Gemini 4 Live and Gemini 4 Live Translate",
    "https://www.marktechpost.com/2026/12/09/google-gemini-4-live-and-live-translate-release/":
        "same as Gemini 4 Live and Gemini 4 Live Translate",
    "https://huggingface.co/blog/allenai/specter3": "SPECTER3: lab not on the watchlist",
    "https://pandaily.com/infix-v1-open-weight-moe-pace-training-paradigm": "InfiX-V1: lab not on the watchlist",
    "https://the-decoder.com/black-forest-labs-releases-flung-8b-its-first-language-model-built-with-its-flux-image-generation-technique/":
        "same as FLUNG 8B",
    "https://the-decoder.com/anthropic-officially-launches-claude-duet-in-more-than-150-countries-without-a-waitlist/":
        "Claude Duet: an app running on Claude Opus 5.5, not a new model",
    "https://the-decoder.com/meta-brings-the-foundation-model-approach-behind-modern-ai-to-brain-research/":
        "Universal Brain Model: story is paywalled; release, weights and licence not confirmed",
    "https://deepmind.google/blog/alphafold-kinome-mapping-the-internal-wiring-of-the-cell/":
        "AlphaFold Kinome: model not released, only precomputed predictions",
    "https://openai.com/index/reconstructing-molecular-structures-with-ai": "CryoAnalysisBench: a benchmark, not a model",
    "https://huggingface.co/blog/nvidia/open-data-behind-nemotron-models": "Nemotron data: not a model",
    "https://pandaily.com/phanes-ai-touchwam-tactile-dexterous-world-action-model": "TouchWAM: lab not on the watchlist",
    "https://huggingface.co/blog/phonon-15-languages": "same as Phonon",
    "https://huggingface.co/blog/qvac/transcribepsy2": "TranscribePsy2: lab not on the watchlist",
    "https://siliconangle.com/2026/12/10/nextlm-launches-savant-4-0-an-ai-model-that-helps-take-guesswork-out-of-business-prospecting/":
        "Savant 4.0: lab not on the watchlist",
    "https://huggingface.co/blog/color-speech": "Color's beta: a product built on open models, not a new model",
    "https://pandaily.com/kunlun-tech-skyproduction-dubbing-desk": "SkyProduction Dubbing Desk: a tool, not a model",
    "https://www.marktechpost.com/2026/12/09/minimax-mflashkv-ssd-kv-cache-engine/": "MFlashKV: an inference engine, not a model",
    "https://olhardigital.com.br/2026/12/11/inteligencia-artificial/novo-modelo-da-openai-consegue-analisar-videos-e-relacionar-sons-a-movimentos/":
        "same as GPT-6.3 Astra",
    "https://the-decoder.com/openai-launches-gpt-6-3-astra-with-direct-audio-video-processing-and-a-day-long-persistent-mode/":
        "same as GPT-6.3 Astra",
    "https://the-decoder.com/midjourney-is-back-with-a-major-v9-update-to-its-ai-image-generator/":
        "Midjourney V9: lab not on the watchlist",
    "https://www.databricks.com/blog/instructed-retriever-2-frontier-quality-search-across-enterprise-data":
        "Instructed-Retriever-2: lab not on the watchlist",
    "https://www.marktechpost.com/2026/12/11/zyphra-zaya1-5-8b-diffusion-release/":
        "ZAYA1.5-8B-Diffusion: lab not on the watchlist",
    "https://pandaily.com/qwen-svg-pure-code-unified-image-video-text-audio-generation":
        "Qwen-SVG: a research system with a technical report and no model weights, kind unclear",
    "https://the-decoder.com/deepseeks-newest-model-beat-rivals-on-hacking-performance-and-price/":
        "same as DeepSeek V4.1 Flash 1214",
    "https://siliconangle.com/2026/12/15/google-launches-lyria-4-an-ai-music-model-that-plans-a-song-before-producing-any-audio/":
        "same as Lyria 4",
    "https://techcrunch.com/2026/12/15/nvidia-is-latest-to-challenge-jev-with-its-first-open-weight-decision-model/":
        "same as Nemotron 3.5 Decision",
    "https://huggingface.co/blog/nvidia/nvidia-kumo-labs-tabular-language-prediction-model":
        "Kumo-Labs Tabular Language Predictor: licence unclear (the language model part is under the separate NVIDIA Nemotron Open Model License, not read) and no release date on its card",
    "https://www.marktechpost.com/2026/12/15/genmo-mochi-2-world-model-robot-control/":
        "Mochi 2: lab not on the watchlist",
    "https://the-decoder.com/kling-ai-launches-kling-4-5-preview-generating-45-second-ai-video-clips-in-one-pass/":
        "Kling 4.5 Preview: lab not on the watchlist",
    "https://huggingface.co/blog/phonon-small": "Phonon text-to-speech models: lab not on the watchlist",
    "https://pandaily.com/sensetime-sensenova-6-9-flash-3d-creation-code2video":
        "SenseNova 6.9 Flash: lab not on the watchlist",
    "https://huggingface.co/Maincode/Matilda-Quokka-1-40B": "Matilda-Quokka-1-40B: lab not on the watchlist",
    "https://sakana.ai/sakana-code-release/": "Sakana Code and Fugu Max v2: lab not on the watchlist",
    "https://pandaily.com/striding-ai-lento-1-ruainfer-real-time-robot-use-agent":
        "Lento 1.0: lab not on the watchlist",
    "https://huggingface.co/blog/ibm-granite/granite-switch-4-1-2":
        "Granite Switch 4.1.2: an update to Granite Switch 4.1, not a new model",
    "https://siliconangle.com/2026/12/18/thinking-machines-debuts-multimodal-inkling-interaction-model/":
        "same as Inkling Interaction",
    "https://techcrunch.com/2026/12/17/thinking-machines-launches-its-real-time-ai-model-in-limited-preview-about-seven-months-after-first-showing-it/":
        "same as Inkling Interaction",
    "https://the-decoder.com/anthropics-internal-model-7-can-solve-complex-problems-without-showing-its-work/":
        "Model 7: an internal model, not released",
    "https://the-decoder.com/alibaba-says-its-new-ai-music-model-happyshrimp-2-0-can-copy-a-singers-voice-accent-and-all/":
        "HappyShrimp 2.0: no page read says whether its weights can be downloaded; its price is per track, not per token",
    "https://the-decoder.com/tencent-claims-hy4-1-flash-nearly-matches-deepseek-on-office-work-for-far-less/":
        "same as Hy4.1 flash",
    "https://the-decoder.com/gemini-helium-for-cyber-is-googles-latest-ai-model-for-cyber-defense/":
        "Gemini Helium for cyber: added to the Gemini Helium launch post on 23 Dec; whether it is a separate model is unclear",
    "https://the-decoder.com/nvidias-open-source-nano-code2video-agent-turns-code-into-editable-3d-scenes/":
        "nano-code2video: an agent harness, not a model",
    "https://pandaily.com/zhipu-ai-glm-5-4-open-weights-754b-loop-transformer": "same as GLM-5.4",
    "https://openai.com/index/animating-worlds": "same as GPT-Ada",
    "https://research.google/blog/transforming-raw-nmr-spectra-into-precise-molecular-structures/":
        "NMR structure system: an agent system built on existing models, not a new model",
    "https://pandaily.com/ant-group-inclusionai-agent-venus-multimodal-moe-agent-models-open-source":
        "Agent-Venus: lab not on the watchlist",
    "https://pandaily.com/modelbest-minicpm-o-5-5-native-full-duplex-omnimodal-agent":
        "MiniCPM-o 5.5: lab not on the watchlist",
    "https://pandaily.com/apus-reflex-4-decision-model-open-source-10-million-token-context":
        "Reflex 4: lab not on the watchlist",
    "https://pandaily.com/tensorworld-tensoraxiom-physics-foundation-model-industrial-simulation":
        "TensorAxiom: lab not on the watchlist",
    "https://pandaily.com/baai-braintoken-cross-species-multimodal-neuroscience-encoder-open-source":
        "BrainToken: lab not on the watchlist",
    "https://pandaily.com/phancy-phai-e1-4b-on-device-robot-planner-open-source":
        "Phai-E1: lab not on the watchlist",
    "https://pandaily.com/deepseek-search-api-image-search-text-image-region-queries":
        "DeepSeek image search: a search API feature, not a model",
    "https://huggingface.co/blog/qwen4": "same as Qwen4-35B-A3B",
    "https://www.together.ai/blog/step-5-api": "Step 5: weights, licence and StepFun's own launch price not confirmed",
    "https://the-decoder.com/minimax-m4-ties-kimi-k3-1-pro-as-the-top-open-chinese-ai-model-while-cutting-task-costs-by-more-than-half/": 
        "same as MiniMax M4",
    "https://pandaily.com/modelbest-openbmb-minicpm5-15b-a2-5b-on-device": 
        "MiniCPM5-15B-A2.5B: lab not on the watchlist",
    "https://huggingface.co/CohereLabs/cohere-transcribe-2.0": "cohere-transcribe-2.0: lab not on the watchlist",
    "https://huggingface.co/ideogram-ai/Ideogram-4.6-dev-Comfy": "Ideogram-4.6-dev-Comfy: lab not on the watchlist",
    "https://cohere.com/blog/transcribe-2": "Cohere Transcribe 2: lab not on the watchlist",
    "https://the-decoder.com/molmo-3-brings-open-source-3d-spatial-understanding-to-compact-vision-models/": 
        "Molmo 3: lab not on the watchlist",
    "https://pandaily.com/aixcoder-aixdecision-4b-open-source-software-engineering-decision-model": 
        "aiXdecision-4B: lab not on the watchlist",
    "https://pandaily.com/unitree-robotskills-open-source-robot-skill-library": 
        "RobotSkills: lab not on the watchlist, and a skill library, not a model",
    "https://pandaily.com/shanghai-innovation-institute-openeta-eta0-27b-embodied-agent-model": 
        "ETA0-27B: lab not on the watchlist",
    "https://pandaily.com/peking-university-dagroup-pyrua-coder-1-0-robot-use-agent": 
        "PyRUA-Coder 1.0: lab not on the watchlist",
    "https://www.marktechpost.com/2026/12/13/aleph-alpha-bienenelfe-mini-moe-model/": 
        "Bienenelfe-Mini: story could not be read (HTTP 403), facts unchecked; look again if Aleph Alpha's own page appears",
    "https://www.marktechpost.com/2026/12/12/cloudflare-clef-2-decision-model-workers-ai/": 
        "Clef 2: story could not be read (HTTP 403), facts unchecked; earlier Clef was built on another lab's model",
    "https://cohere.com/blog/parse-5-1": "Parse 5.1: lab not on the watchlist",
    "https://docs.perplexity.ai/changelog?entry=perplexity-hydra-1-flash-on-the-agent-api-and-orchestrator-api#perplexity-hydra-1-flash-on-the-agent-api-and-orchestrator-api": 
        "Hydra 1 Flash: lab not on the watchlist",
    "https://elevenlabs.io/blog/voice-design-v4": "Voice Design v4: lab not on the watchlist",
    "https://pandaily.com/fingpt-v3-flash-preview-financial-foundation-model-quantitative-research": 
        "FinGPT v3 Flash: lab not on the watchlist",
    "https://www.marktechpost.com/2026/12/15/base-labs-nibbling-inkling-2-small-post-trained-model/": 
        "Nibbling: lab not on the watchlist, and built on another lab's model",
    "https://siliconangle.com/2026/12/16/british-ai-firm-macrocosmos-trains-30b-parameter-model-using-only-off-peak-gpu-capacity/": 
        "Macrocosmos 30B: lab not on the watchlist",
    "https://olhardigital.com.br/2026/12/16/inteligencia-artificial/nvidia-lanca-modelo-de-ia-que-toma-decisoes-sem-precisar-escrever-textos/": 
        "same as Nemotron 3.5 Decision",
    "https://pandaily.com/alibaba-open-sources-qwenpaw-data-2-0-enterprise-analytics-agent": 
        "QwenPaw-Data 2.0 is an agent system, not a model",
    "https://elevenlabs.io/blog/eleven-lipsync": "Eleven Lipsync: lab not on the watchlist",
    "https://stability.ai/news-updates/introducing-stable-audio-signature-models": 
        "Stable Audio Signature Models: lab not on the watchlist",
    "https://www.marktechpost.com/2026/12/17/typesafe-ai-jev-1-16-decision-model-long-term-support/": 
        "Jev 1.16: lab not on the watchlist",
    "https://www.marktechpost.com/2026/12/16/perplexity-guardian-1-decider-security-detection-model/": 
        "Guardian 1 Decider: lab not on the watchlist",
    "https://huggingface.co/blog/allenai/molmo3-vllm": "Molmo 3: lab not on the watchlist",
    "https://pandaily.com/alibaba-happywan-4k-hdr-video-generation-modes": 
        "HappyWan 4K modes: new modes of HappyWan, which is left out (weights, licence not confirmed)",
    "https://pandaily.com/tencent-hunyuan-hy-image-3-5-agentic-image-generation": 
        "Hy Image3.5: no page read says whether its weights can be downloaded, and no licence is named",
    "https://www.marktechpost.com/2026/12/15/alibaba-openguardrail-ai-agent-guardrails/": 
        "OpenGuardrail: a guardrail tool on GitHub with no model weights",
    "https://nairametrics.com/2026/12/19/dataphyte-launches-kolabit-to-help-african-publishers-track-ai-content-scraping/": 
        "KolaBit: a tool, not a model",
    "https://www.marktechpost.com/2026/12/19/inworld-realtime-stt-1-5-speech-to-text/": 
        "Realtime STT-1.5: lab not on the watchlist",
    "https://the-decoder.com/anthropic-to-block-claude-users-from-ai-pretraining-research-while-exempting-its-own-labs/": 
        "Anthropic usage policy: not a model release",
    "https://pandaily.com/x-humanoid-unveils-wheeled-humanoid-robot-embodied-ai-stack": 
        "X-Humanoid models: lab not on the watchlist",
    "https://pandaily.com/unitree-open-sources-unifolm-wbt-dataset-v3-humanoid-manipulation": 
        "UnifoLM-WBT-Dataset V3.0: a dataset, not a model; lab not on the watchlist",
    "https://pandaily.com/deepseek-open-sources-3fs-vnext-storage-architecture-system-paper": 
        "3FS vnext: a storage system, not a model",
    "https://siliconangle.com/2026/12/18/foundation-friday-google-openai-and-meta-release-new-ai-models/": 
        "same as Gemini Helium, GPT-Live-1.2 and Muse Glimmer 1.5",
    "https://pandaily.com/nanjing-university-mig-miniskydive-open-source-real-time-desktop-agent": 
        "MiniSkydive: lab not on the watchlist",
    "https://pandaily.com/taichuai-zdtaichu5-1-4b-multimodal-embodied-foundation-model-open-source": 
        "ZDTaichu5.1-4B: lab not on the watchlist",
    "https://www.marktechpost.com/2026/12/20/prime-intellect-intellect-4-release/": "INTELLECT-4: lab not on the watchlist",
    "https://pandaily.com/deepseek-v4-1-flash-1214-openrouter-first-week-110-trillion-tokens": 
        "same as DeepSeek V4.1 Flash 1214",
    "https://openai.com/index/chatgpt-financial-services-updates": "same as GPT-6.3 Astra",
    "https://openai.com/business/customer-stories/hebbia-gpt-6-3-astra": "same as GPT-6.3 Astra",
    "https://siliconangle.com/2026/12/22/moonshot-launches-kimi-k3-2-flash-the-companys-first-small-model-for-everyday-work/": 
        "same as Kimi K3.2 Flash",
    "https://openai.com/index/voyager":
        "same as GPT-Ada",
    "https://openai.com/index/next-generation-game-development":
        "same as GPT-Ada",
    "https://the-decoder.com/openai-is-restricting-its-new-gpt-ada-research-model-to-select-voyager-partners/":
        "same as GPT-Ada",
    "https://techcrunch.com/2026/12/21/openai-wants-partners-for-gpt-ada-a-powerful-unreleased-ai-model/":
        "same as GPT-Ada",
    "https://siliconangle.com/2026/12/21/openais-latest-gpt-ada-model-makes-chip-design-physics-advances/":
        "same as GPT-Ada",
    "https://aws.amazon.com/blogs/machine-learning/introducing-claude-opus-5-6-and-claude-sonnet-5-6-on-aws/":
        "same as Claude Opus 5.6 and Claude Sonnet 5.6",
    "http://www.bernama.com/en/news.php?id=2653106": "same as GPT-6.3 Astra",
    "https://pandaily.com/tencent-hunyuan-hypa-physical-agent-hy4-hypa-robot-control":
        "Hypa: an agent framework; its Hy4-Hypa model has no published weights or page",
    "https://www.marktechpost.com/2026/12/29/telegram-tinyasr-apache-2-on-device-speech-recognition/":
        "TinyASR: lab not on the watchlist",
    "https://pandaily.com/ant-digital-technologies-dt-ocr-1-0-document-parsing-model":
        "DT-OCR-1.0: lab not on the watchlist",
    "https://huggingface.co/openbmb/MiniCPM-o-5_5": "MiniCPM-o-5_5: lab not on the watchlist",
    "https://pandaily.com/dexmal-open-sources-dm1-flash-5b-embodied-foundation-model":
        "DM1-Flash: lab not on the watchlist",
    "https://www.marktechpost.com/2026/12/27/cybertofue-superintelligence-1-release/":
        "Superintelligence 1: lab not on the watchlist",
}
# the newest day every story was read for RELEASES and LEFT_OUT; the candidates start after it. The daily job moves
# it on to the last day it checked, so stories that aren't model releases need no entry
CHECKED_TO = "2026-12-29"
WINDOW = 3  # days a release has to be reported by a second outlet; a story is checked once they are over
# a headline from another stream that may be a model release: a release word and a model (the word, weights, or a
# name with a version number: "Grok 4.7", "Kimi K3", "GLM-5.3"), and not hardware, a product plan or a platform
_RELEASE = re.compile(r"\b(releases?|launch(es)?|introduc(es|ing)|unveils?|debuts?|open-sources?|drops|rolls out|ships|"
                      r"publishes|now available|is available|open weights?|open-weights?)\b", re.I)
_MODEL = re.compile(r"(?i:\b(models?|weights|llms?)\b)|\b[A-Z][\w.]*[- ]?[A-Z]?\d+(\.\d+)?\b")
_NOT = re.compile(r"\b(chips?|GPUs?|CPUs?|racks?|servers?|TV|HomePod|phones?|laptops?|platforms?|subscriptions?|"
                  r"plans|benchmark|harness|framework|sandbox|lines?|residency|funding|raises)\b", re.I)


def safety_due(today: date | None = None) -> list[str]:
    """Releases still without a safety report that the daily job should look for again: launched RECHECK days ago or
    less."""
    since = ((today or date.today()) - timedelta(days=RECHECK)).isoformat()
    return [m for d, _, m, *_ in sorted(RELEASES, reverse=True) if d >= max(since, SINCE) and not SAFETY.get(m, ("",))[0]]


def candidates(cards: list[dict], since: str = "", today: date | None = None) -> list[dict]:
    """Stories from after CHECKED_TO (or `since`, if later) up to WINDOW days ago, that no row uses and LEFT_OUT
    doesn't hold: every Releases story (but GitHub versions), and other streams' headlines that look like a model
    release. Newest first. Each needs a second outlet found among the stories, then the row's facts checked."""
    since = max(since, CHECKED_TO + "~")  # '~' sorts after any time of day, so CHECKED_TO itself is done
    until = ((today or date.today()) - timedelta(days=WINDOW)).isoformat() + "~"
    used = {r[10] for r in RELEASES} | set(LEFT_OUT)
    return [c for c in sorted(cards, key=lambda c: c["date"], reverse=True)
            if since <= c["date"] <= until and "releases version" not in c["title"]
            and not any(s["url"] in used for s in [c, *(c.get("also") or [])])
            and (c.get("category") == "tool" or any(_RELEASE.search(s["title"]) and _MODEL.search(s["title"])
                                                    and not _NOT.search(s["title"])
                                                    for s in [c, *(c.get("also") or [])]))]


def note(base: str, branch: str) -> tuple[str, str, str] | None:
    """The project inbox's note for a releases/<day> branch: each release it adds or finds a safety report for, and
    the stories it left out; None when it adds nothing. `base` is main's copy of this file."""
    from . import approve
    had = approve.lists_in(base, ("RELEASES", "LEFT_OUT", "SAFETY"))

    def report(d: str, m: str) -> str:
        s = safety(d, m)
        said = {"day": "Day one", "later": f"{s['late']} day{'s' * (s['late'] != 1)} later", "none": "None found"}
        return said[s["when"]] + (f" ({s['url']})" if s["url"] and s["when"] != "none" else "")
    rows = [(d, lab, m, w, lic or "–", (p.split("|")[0] or "–"), report(d, m), u)
            for d, lab, m, w, _, lic, _, _, _, p, u, _ in RELEASES
            if u not in had["RELEASES"] or SAFETY.get(m, ("", ""))[1] not in had["SAFETY"] | {""}]
    dropped = [u for u in LEFT_OUT if u not in had["LEFT_OUT"]]
    if not rows and not dropped:
        return None
    return approve.note("Release cards", f"release{'s' * (len(rows) != 1)}", branch,
                        ("Day", "Lab", "Model", "Weights", "Licence", "Price", "Safety report", "Source"), rows, dropped)


def safety(day: str, model: str) -> dict:
    """When the release's safety report came: "day" (on or before launch), "later" with its days, or "none"."""
    on, url, note = SAFETY.get(model, ("", "", ""))
    late = (date.fromisoformat(on) - date.fromisoformat(day)).days if on else 0
    last = (date.fromisoformat(day) + timedelta(days=RECHECK)).isoformat()  # the last day it is looked for
    return {"when": "none" if not on else "later" if late > 0 else "day", "late": late, "url": url, "note": note,
            "checked": min(SAFETY_CHECKED, max(last, FIRST_CHECKED))}


def rows() -> list[dict]:
    return [{"day": d, "lab": lab, "country": COUNTRY.get(lab, ""), "model": m, "weights": w, "note": n, "licence": lic,
             "limit": lim, "where": where, "out": out, "price": p, "url": u, "hf": hf, "safety": safety(d, m)}
            for d, lab, m, w, n, lic, lim, where, out, p, u, hf in sorted(RELEASES, key=lambda r: r[0], reverse=True)
            if d >= SINCE]


_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def _day(d: str) -> str:
    y, m, day = d.split("-")
    return f"{int(day)} {_MONTHS[int(m) - 1]} {y}"


def _row(r: dict) -> str:
    small = lambda t: f"<small>{escape(t)}</small>" if t else ""  # noqa: E731
    tag = {"Open": "rc-open", "Weights only": "rc-wo", "Closed": "rc-closed"}[r["weights"]]
    lic = (f'<a href="{escape(r["hf"])}" rel="noopener">{escape(r["licence"])}</a>' if r["hf"] else escape(r["licence"])) \
        if r["licence"] else "–"
    price, _, why = r["price"].partition("|")
    where = escape(r["where"]) if r["where"] else '<span class="rc-none">No limits stated</span>'
    text = escape(" ".join((r["model"], r["lab"], r["country"], r["licence"])).lower(), quote=True)
    s = r["safety"]
    said = {"day": "Day one", "later": f"{s['late']} day{'s' * (s['late'] != 1)} later",
            "none": "None found"}[s["when"]]
    pill = f'<span class="rc-w rc-s-{s["when"]}">{said}</span>'
    link = s["url"] and s["when"] != "none"
    checked = f"checked {_day(s['checked']).rsplit(' ', 1)[0]}" if s["when"] == "none" else ""
    report = (f'<a href="{escape(s["url"])}" rel="noopener">{pill}</a>' if link else pill) + small(checked) \
        + small(s["note"])
    return (f'<tr data-w="{r["weights"]}" data-out="{"1" if r["out"] else ""}" data-s="{s["when"]}" '
            f'data-text="{text}">'
            f'<td class="rm-d">{_day(r["day"])}<button type="button" class="rc-more" aria-expanded="false" '
            f'aria-label="Details for {escape(r["model"], quote=True)}">▾</button></td>'
            f'<td class="rc-m"><a href="{escape(r["url"])}" rel="noopener">{escape(r["model"])}</a>'
            f'{small(r["lab"] + (" · " + r["country"] if r["country"] else ""))}</td>'
            f'<td><span class="rc-w {tag}">{escape(r["weights"])}</span>{small(r["note"])}</td>'
            f'<td>{lic}{small(r["limit"])}</td>'
            f'<td{" class=rc-out" if r["out"] else ""}>{where}</td>'
            f'<td class="rc-p{" rc-p0" * (not price)}">{escape(price) or "–"}{small(why)}</td>'
            f'<td class="rc-s">{report}</td></tr>')


def _filters(rs: list[dict]) -> str:
    """One row of tags: weights, then the releases that left places out; and a search of models, labs, countries."""
    items = [("w", w, w, sum(r["weights"] == w for r in rs)) for w in WEIGHTS] + \
            [("out", "1", "Left some places out", sum(r["out"] for r in rs)),
             ("s", "day", "Safety report on day one", sum(r["safety"]["when"] == "day" for r in rs))]
    return ('<div class="sh-filters rm-filters"><div class="sh-tabs" role="group" aria-label="Show">'
            f'<button type="button" class="sh-tab" data-f="" data-v="" aria-pressed="true">All <b>{len(rs)}</b></button>'
            + "".join(f'<button type="button" class="sh-tab" data-f="{f}" data-v="{v}" aria-pressed="false">{escape(t)} '
                      f'<b>{n}</b></button>' for f, v, t, n in items if n) + "</div>"
            '<input type="search" class="sh-q" placeholder="Search models, labs or countries" '
            'aria-label="Search models, labs or countries">'
            f'<p class="sh-count" aria-live="polite">Showing <b>{len(rs)}</b> of {len(rs)} releases</p></div>\n')


# the filters, in the reader's browser: one tag at a time, and every word typed in the search
SCRIPT = """<script>
(()=>{const pg=document.querySelector('.rc'),rows=[...pg.querySelectorAll('tbody tr[data-w]')],q=pg.querySelector('.sh-q'),
count=pg.querySelector('.sh-count b'),none=pg.querySelector('.sh-none');let f='',v='';
function run(){const words=q.value.toLowerCase().split(/\\s+/).filter(Boolean);let n=0;
rows.forEach(r=>{const ok=(!f||r.dataset[f]===v)&&words.every(w=>r.dataset.text.includes(w));r.hidden=!ok;n+=ok});
count.textContent=n;none.hidden=n>0}
pg.querySelectorAll('.sh-tab').forEach(b=>b.addEventListener('click',()=>{f=b.dataset.f;v=b.dataset.v;
pg.querySelectorAll('.sh-tab').forEach(t=>t.setAttribute('aria-pressed',t===b));run()}));
q.addEventListener('input',run);
rows.forEach(r=>r.addEventListener('click',e=>{if(e.target.closest('a')||!matchMedia('(max-width:640px)').matches)return;
const o=r.classList.toggle('rc-x');r.querySelector('.rc-more').setAttribute('aria-expanded',o)}))})();
</script>"""


def body(rs: list[dict]) -> str:
    since = _day(SINCE).rsplit(" ", 1)[0]
    n = len(rs)
    down = [r for r in rs if r["weights"] != "Closed"]
    china = sum(r["country"] == "China" for r in down)
    when = {k: sum(r["safety"]["when"] == k for r in rs) for k in ("day", "later", "none")}
    out = sum(r["out"] for r in rs)
    # the old big-number tiles as plain sentences, each set of counts adding up to the total
    short = [f"{len(down)} of {n} can be downloaded ({china} of those from labs in China); {n - len(down)} can't.",
             f"Safety test results: {when['day']} out on launch day, {when['later']} later, {when['none']} none found.",
             f"{out} left some places out at launch."]
    limits = [
        ("What counts", "Every new AI model, of any kind, from the labs we follow, the same list for US and Chinese "
         "labs, found on the lab's own pages, Hugging Face or GitHub, or in a story. Tools and fine-tunes of others' "
         "models don't count."),
        ("Weights", "Open: download and use commercially (some licences ask big firms for a deal). Weights only: "
         "download, no commercial use. Closed: nothing to download."),
        ("Licence", "As the lab names it, linked to Hugging Face, with its main limit under it."),
        ("Where you can use it", "Only places the lab or a story names. \"No limits stated\" doesn't mean "
         "everywhere."),
        ("Launch price", "The lab's API price on launch day, US dollars per 1M tokens in and out unless noted. Blank: "
         "no API at launch."),
        ("Safety report", "The lab's first document with safety test results: a system card, safety report, or a post "
         "or card that gives them. Day one: out at launch. \"None found\": none on the lab's pages on that date; "
         "saying it was tested, without results, doesn't count."),
        ("Each model", "Links to the story or lab page it was checked against."),
    ]
    return ('<div class="ft jb rm rc">\n'
            + pages.feature_head(PATH, "Release cards", "What came out and can I use it?",
                                 f"Every new AI model from the labs we follow since {since}, checked by hand: can you download it, "
                                 "under what licence, where, at what price, and with safety results?")
            + '<section class="rc-sum"><h2>In short</h2>' + "".join(f"<p>{escape(t)}</p>" for t in short)
            + "</section>\n"
            + _filters(rs)
            + '<div class="rm-wrap"><table class="mt rm-t rc-t"><thead><tr><th>Released</th><th>Model</th>'
              '<th>Weights</th><th>Licence</th><th>Where you can use it</th>'
              '<th>Launch price (in / out, per 1M tokens)</th><th>Safety report</th></tr></thead><tbody>'
            + "".join(_row(r) for r in rs) + "</tbody></table></div>\n"
            '<p class="sh-none" hidden>No release matches. Clear the tag or the search.</p>\n'
            '<section class="jb-lim am-about"><h2>About these releases</h2>\n'
            + "".join(f"<details><summary>{escape(a)}</summary><p>{escape(b)}</p></details>" for a, b in limits)
            + "</section></div>\n" + SCRIPT)


def build(conn, cards: list[dict], out: Path, today) -> list[str]:
    rs = rows()
    if not rs:
        return []
    what = ("What came out and can I use it? Every new AI model from the labs we follow since July 2026: whether you can download "
            "it, under what licence, where you can use it and its price at launch, each checked by hand.")
    data = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Release cards", "description": what,
            "url": f"{rss.SITE}{PATH}"}
    (out / PATH).mkdir(parents=True, exist_ok=True)
    (out / PATH / "index.html").write_text(
        pages.page("Release cards · Pulse Central", what, PATH, body(rs), data, pages.frame(conn, len(cards)),
                   ("/releases/", "Back to Releases"),
                   "Licences, prices and places are as the labs and stories give them, each model linking to its "
                   "source. New releases are added once checked by hand."),
        encoding="utf-8")
    return [PATH]
