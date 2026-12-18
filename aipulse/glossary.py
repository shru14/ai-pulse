"""The glossary: plain-English meanings of the hard words in AI stories, written by hand (no AI, nothing fetched).

Each entry: the term, its group, a short definition and `match`, the ways stories write it (regular expressions
that work in both Python and the browser; `case` makes them case-sensitive, for acronyms like RAG or MoE).
The site marks the first few terms in each card's summary and lists them all behind the Glossary button;
build() adds how many recent stories mention each term, so the panel can show what's in the news in the past 7 days, and
the newest story that uses it, as an example. Each entry has the day it was added (ADDED) and a level: Technical
for the words specialists use (TECHNICAL), Everyday for the rest.
New words come from new stories: candidates() finds the acronyms, hyphenated words and technical phrases that 3+
outlets used lately and no entry explains. `python -m aipulse glossary` and each run's summary list them; each is
written up by hand and goes live only once approved.
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from datetime import date, timedelta

GROUPS = ["Models", "Training", "Agents & products", "Safety & security", "Chips & compute", "Law & policy",
          "Money & business", "Research", "Names"]

# (term, group, definition, patterns, case-sensitive)
_ENTRIES = [
    # ---- Models ------------------------------------------------------------------------------------------------
    ("LLM", "Models", "Large language model: an AI system trained on huge amounts of text to predict the next word, "
     "which lets it write, answer questions, summarise and code. ChatGPT, Claude and Gemini are built on LLMs.",
     [r"LLMs?", r"large language models?"], True),
    ("Small language model", "Models", "A language model small enough to run cheaply or on a phone or laptop, "
     "trading some ability for speed, cost and privacy.", [r"small language models?", r"SLMs?"], False),
    ("Foundation model", "Models", "A large model trained on broad data that many products are then built on, "
     "instead of training a new model for every task.", [r"foundation models?"], False),
    ("Frontier model", "Models", "One of the most capable AI models at a given time, usually from the biggest labs. "
     "Laws and safety rules often apply to these first.", [r"frontier(?:-| )(?:AI|models?|labs?)"], False),
    ("GPT", "Models", "Generative Pre-trained Transformer: the name of OpenAI's model family (GPT-5, GPT-6…), "
     "also used loosely for any chatbot model.", [r"GPT(?=-|\b)"], True),
    ("Multimodal", "Models", "Able to take in or produce more than one kind of data, such as text, images, audio "
     "and video, in the same model.", [r"multi-?modal", r"MLLMs?"], False),
    ("Time-series foundation model", "Models", "A model trained on many records of numbers collected over time (sales, "
     "sensors, web traffic) so it can forecast a new series without being retrained for it.",
     [r"time[- ]series(?: foundation models?)?", r"TSFMs?"], False),
    ("VLM", "Models", "Vision-language model: a model that understands pictures (or video) and text together, "
     "e.g. describing a photo or reading a chart.", [r"VLMs?", r"[Vv]ision[- ][Ll]anguage [Mm]odels?"], True),
    ("VLA", "Models", "Vision-language-action model: a model that sees, reads an instruction and outputs actions, "
     "used to control robots.", [r"VLAs?", r"[Vv]ision[- ][Ll]anguage[- ][Aa]ction"], True),
    ("Reasoning model", "Models", "A model that works through a problem step by step before answering, spending "
     "more computing time to get harder questions right.", [r"reasoning models?", r"LRMs?"], False),
    ("World model", "Models", "A model that learns how an environment behaves (objects, physics, cause and effect) "
     "so it can predict what happens next; used for robots, games and video.", [r"world models?"], False),
    ("World action model", "Models", "WAM: a world model for robots that predicts both what will happen next in a "
     "scene and the actions to take, in one model, instead of planning and acting separately.",
     [r"WAMs?", r"[Ww]orld [Aa]ction [Mm]odel\w*"], True),
    ("Decision model", "Models", "A model that answers a set question with a choice and how sure it is (a probability) "
     "instead of writing text, so it is much faster and cheaper than an LLM for yes/no or pick-one tasks. TypeSafe's Jev "
     "and Microsoft's Decision-1 are examples.", [r"decision models?"], False),
    ("Text-to-image model", "Models", "A model that makes a picture from a written description; text-to-video models do "
     "the same for short videos. Most are diffusion models.", [r"text-to-(?:image|video)"], False),
    ("Diffusion model", "Models", "A type of model that creates images, video or audio by starting from random noise "
     "and removing it step by step until a picture appears.", [r"diffusion models?", r"diffusion transformers?"], False),
    ("Transformer", "Models", "The neural-network design behind almost all modern language models (the T in GPT). "
     "It looks at how every word relates to every other word.", [r"transformers?(?! robot)"], False),
    ("Attention", "Models", "The part of a transformer that decides which earlier words matter most for the next one. "
     "Much research is about making it faster for long texts.", [r"self-attention", r"attention (?:mechanism|layers?|heads?)",
                                                                  r"sparse attention", r"linear attention"], False),
    ("Parameters", "Models", "The numbers inside a model that are adjusted during training; a rough measure of size. "
     "\"70B\" means 70 billion parameters, \"1.6T\" 1.6 trillion.", [r"parameters?", r"(?<![$€£¥\d.,])\b\d+(?:\.\d+)?[BT](?=\b)"], False),  # not money: "$3.36B"
    ("Mixture of Experts", "Models", "MoE: a model split into many smaller \"expert\" parts, with only a few switched on "
     "for each word. \"35B-A3B\" means 35 billion parameters in all, 3 billion active at a time: big but cheap to run.",
     [r"MoE", r"[Mm]ixture[- ]of[- ][Ee]xperts", r"A\d+(?:\.\d+)?B"], True),
    ("Dense model", "Models", "A model that uses all of its parameters for every word, unlike a mixture of experts.",
     [r"dense models?"], False),
    ("Token", "Models", "The small chunk of text a model reads and writes: a word or part of a word (about ¾ of an "
     "English word on average). Usage and prices are counted in tokens.", [r"tokens?"], False),
    ("Tokenizer", "Models", "The tool that cuts text into tokens before a model reads it.", [r"tokeni[sz]ers?"], False),
    ("Context window", "Models", "How much text (in tokens) a model can take in at once: its working memory for one "
     "conversation or document.", [r"context windows?", r"context lengths?"], False),
    ("Embedding", "Models", "A list of numbers that stands for the meaning of a word, sentence or image, so that "
     "similar things get similar numbers. Search and recommendation run on them.", [r"embeddings?"], False),
    ("Open-weight model", "Models", "A model whose trained parameters (its \"weights\") anyone can download and run. "
     "Not always fully open source: the training data and code may stay private.",
     [r"open[- ]weights?", r"open models?", r"model weights"], False),
    ("Open source", "Models", "Software (or a model) released with its code under a licence that lets anyone use, "
     "change and share it.", [r"open[- ]sourced?", r"Apache[- ]2\.0", r"MIT licen[cs]e"], False),
    ("Checkpoint", "Models", "A saved copy of a model at one point in its training, which can be released or trained "
     "further.", [r"checkpoints?"], False),
    ("Hallucination", "Models", "When an AI states something false or made up as if it were fact.",
     [r"hallucinat\w*"], False),

    ("Neural network", "Models", "A computer system made of layers of simple maths units, loosely inspired by the "
     "brain. Trained on examples, it adjusts its numbers until it gives useful answers; nearly all modern AI is "
     "built this way.",
     [r"neural networks?", r"neural nets?"], False),
    ("Deep learning", "Models", "Machine learning with neural networks that have many layers. It is the approach "
     "behind today's chatbots, image generators and speech tools.",
     [r"deep[- ]learning"], False),
    ("Generative AI", "Models", "AI that creates new text, images, sound, video or code, instead of only sorting or "
     "scoring existing data. Chatbots and image generators are generative AI.",
     [r"generative AI", r"GenAI", r"gen AI"], False),
    ("Long context", "Models", "A model's ability to read and use a very long input at once, such as a whole book, "
     "a codebase or hours of transcript. How long depends on its context window.",
     [r"long[- ]context"], False),
    ("Autoregressive model", "Models", "A model that produces its output one piece at a time, each new piece based "
     "on everything before it. Most chatbots write this way, one token after another.",
     [r"autoregressive(?: models?)?"], False),
    ("State space model", "Models", "A type of model that reads text as a running summary it updates step by step, "
     "instead of comparing every word with every other word as a transformer does. It handles long inputs with less "
     "memory. Mamba is one well-known example.",
     [r"state[- ]space models?", r"Mamba-?\d?"], False),
    ("Flow matching", "Models", "A way of building image, video and audio generators: the model learns to move step "
     "by step from random noise to a finished picture or sound along a smooth path. A close cousin of diffusion "
     "that often needs fewer steps.",
     [r"flow[- ]matching"], False),
    ("Autoencoder", "Models", "A neural network that learns to squeeze data into a short code and rebuild it. A "
     "sparse autoencoder does this with a model's own inner numbers, to find the separate ideas the model uses; "
     "researchers use it to look inside models.",
     [r"autoencoders?", r"sparse autoencoders?"], False),
    ("Closed model", "Models", "A model whose weights its maker keeps private. People can use it only through the "
     "company's app or API, not download or change it. The opposite of an open-weight model.",
     [r"closed(?:-weights?|-source)? models?", r"proprietary models?", r"closed-weights?", r"closed-source"], False),
    ("Physical AI", "Models", "AI that senses and acts in the real world through machines such as robots, "
     "self-driving cars and drones, not only on a screen.",
     [r"physical AI"], False),
    ("Embodied AI", "Models", "AI that has a body, usually a robot, and learns by moving, seeing and touching "
     "things in the world.",
     [r"embodied (?:AI|agents?|intelligence|models?|robots?)"], False),
    ("Computer vision", "Models", "The part of AI that understands images and video: recognising objects, faces, "
     "text and movement.",
     [r"computer vision"], False),
    ("Multilingual model", "Models", "A model trained to understand and write many languages, not only English.",
     [r"multilingual"], False),
    ("Sparsity", "Models", "When most of a model's numbers are zero, or most of its parts sit idle for a given "
     "input. Sparse models do less work per answer, which saves compute.",
     [r"sparsity", r"sparse models?"], False),
    ("Activations", "Models", "The numbers a neural network produces inside itself as it works through an input. "
     "Researchers read them to see what a model is doing.",
     [r"activations", r"activation functions?", r"neuron activations?"], False),
    ("Softmax", "Models", "A formula that turns a list of raw scores into probabilities that add up to 100%. Models "
     "use it to pick the next word and to decide where to pay attention.",
     [r"softmax"], False),
    ("Reasoning trace", "Models", "The step-by-step working a reasoning model writes before its final answer. Some "
     "apps show it, others hide or summarise it. Thinking tokens and a thinking budget refer to the same working.",
     [r"reasoning traces?", r"thinking traces?", r"thinking tokens", r"thinking budgets?", r"thinking mode"], False),
    # ---- Training ----------------------------------------------------------------------------------------------
    ("Pre-training", "Training", "The first, most expensive stage: a model reads a vast amount of data to learn "
     "language and facts in general.", [r"pre-?train(?:ing|ed)?"], False),
    ("Post-training", "Training", "Everything done after pre-training to make a model useful and safe: "
     "fine-tuning, reinforcement learning, safety training.", [r"post-?train(?:ing|ed)?"], False),
    ("Fine-tuning", "Training", "Training an existing model a little more on a specific set of examples, so it "
     "gets better at one task or style.", [r"fine-?tun(?:e|es|ed|ing)"], False),
    ("Frozen model", "Training", "A model whose weights (its learned settings) are locked, so it is used as it is and "
     "not changed by further training; new skills come from what is built around it.", [r"frozen[- ]models?"], False),
    ("LoRA", "Training", "Low-Rank Adaptation: a cheap way to fine-tune a big model by training a small add-on "
     "instead of changing every parameter.", [r"LoRAs?", r"QLoRA"], True),
    ("Reinforcement learning", "Training", "RL: training by trial and reward. The model tries, gets a score for the "
     "result, and learns to do more of what scored well.", [r"reinforcement learning", r"RL(?=\b|-)", r"RLVR", r"GRPO"], False),
    ("RLHF", "Training", "Reinforcement learning from human feedback: people rate a model's answers and the model "
     "learns to give the kind people prefer.", [r"RLHF"], True),
    ("Distillation", "Training", "Training a small, cheap model to copy a big model's answers, so it keeps much of "
     "the ability at a fraction of the cost.", [r"distill(?:ation|ed|ing|s)?"], False),
    ("Synthetic data", "Training", "Training data made by computers (often by other AI models) rather than collected "
     "from people or the real world.", [r"synthetic data"], False),
    ("Scaling laws", "Training", "The observed pattern that models get predictably better as you add more data, "
     "parameters and computing power.", [r"scaling laws?"], False),
    ("Quantization", "Training", "Storing a model's numbers with less precision (e.g. 4 bits instead of 16) so it "
     "needs less memory and runs faster, usually losing a little quality.",
     [r"quanti[sz](?:ation|ed|ing)", r"FP4", r"GGUF"], False),
    ("Supervised fine-tuning", "Training", "SFT: training a model on example questions paired with good answers "
     "written or picked by people, usually the first step after pre-training.",
     [r"SFT", r"[Ss]upervised [Ff]ine-?[Tt]uning"], True),
    ("Reward model", "Training", "A model that scores another model's answers, standing in for human judges during "
     "reinforcement learning.", [r"reward models?"], False),
    ("On-policy distillation", "Training", "OPD: a student model writes its own answers and a bigger teacher model "
     "grades each word, so the student learns from its own mistakes rather than only copying the teacher.",
     [r"OPD", r"[Oo]n-[Pp]olicy [Dd]istillation"], True),
    ("On-policy learning", "Training", "Reinforcement learning from the model's own fresh attempts, rather than from "
     "older attempts or another model's (off-policy). Usually slower, but steadier.", [r"[Oo]n-[Pp]olicy(?! [Dd]istillation)",
     r"[Oo]ff-[Pp]olicy"], True),
    ("Self-supervised learning", "Training", "Training where the data supplies its own answers, e.g. hiding part of a "
     "sentence or picture and asking the model to fill it in. It lets models learn from huge amounts of unlabelled data.",
     [r"self-supervised"], False),
    ("In-context learning", "Training", "A model picking up a new task from examples or instructions in its prompt, "
     "without retraining: its weights don't change, and it forgets once the conversation ends.",
     [r"in-context(?: learning)?"], False),
    ("KL divergence", "Training", "A measure of how far one model's word choices drift from another's. Training often "
     "caps it so a model learns new behaviour without forgetting what it knew.",
     [r"KL[- ](?:divergence|constrained|regulari[sz]ed|penalty|objective|loss)", r"(?:reverse|forward|full)-KL",
      r"Kullback[- ]Leibler"], True),

    ("Dataset", "Training", "A collection of examples, such as text, images or recordings, used to train or test an "
     "AI model.",
     [r"datasets?", r"data sets?"], False),
    ("Optimizer", "Training", "The method that decides how a model's numbers change at each step of training. Adam "
     "and Muon are common ones.",
     [r"optimi[sz]ers?"], False),
    ("Hyperparameter", "Training", "A setting people choose before training starts, such as how big each learning "
     "step is or how many examples the model sees at once. It shapes how well the model learns.",
     [r"hyper-?parameters?"], False),
    ("Generalisation", "Training", "How well a model handles new cases it never saw in training. A model that only "
     "memorises its examples generalises badly.",
     [r"generali[sz]ation", r"generali[sz]es?", r"generali[sz]ing"], False),
    ("Continual learning", "Training", "Teaching a model new things over time without retraining it from scratch, "
     "and without it forgetting what it already knew (a problem called catastrophic forgetting).",
     [r"continual learning", r"catastrophic forgetting", r"lifelong learning"], False),
    ("Imitation learning", "Training", "Training a robot or agent by having it copy examples of people doing the "
     "task, for example a person guiding a robot arm.",
     [r"imitation learning", r"behaviou?r cloning"], False),
    ("Contrastive learning", "Training", "Training a model by showing it pairs that match (a photo and its caption) "
     "and pairs that don't, so it learns to place similar things close together.",
     [r"contrastive(?: learning| loss| training)?"], False),
    ("Pruning", "Training", "Cutting out the parts of a trained model that matter least, to make it smaller and "
     "faster while keeping most of its skill.",
     [r"pruning", r"pruned"], False),
    ("Sim-to-real", "Training", "Training a robot in a computer simulation, then moving what it learned onto a real "
     "robot. The hard part is the gap between the two.",
     [r"sim-to-real", r"sim2real"], False),
    # ---- Agents & products -------------------------------------------------------------------------------------
    ("AI agent", "Agents & products", "An AI system that doesn't just answer but takes actions on its own, step by "
     "step (browsing, clicking, running code, sending emails) to finish a task.", [r"agents?", r"agentic"], False),
    ("Computer-use agent", "Agents & products", "An agent that operates a computer like a person: looking at the "
     "screen, moving the mouse and typing.", [r"computer[- ]use", r"CUAs?"], False),
    ("Coding agent", "Agents & products", "An AI that writes, runs and fixes code by itself inside a software "
     "project, rather than just suggesting lines.", [r"coding agents?", r"vibe[- ]coding"], False),
    ("Copilot", "Agents & products", "An AI assistant built into a tool you already use (an editor, Office, a browser) "
     "that helps as you work. Also Microsoft's brand name.", [r"copilots?"], False),
    ("MCP", "Agents & products", "Model Context Protocol: an open standard, started by Anthropic, for plugging AI "
     "assistants into tools and data (a calendar, a database, GitHub) in one common way.",
     [r"MCP", r"Model Context Protocol"], True),
    ("RAG", "Agents & products", "Retrieval-augmented generation: the AI first looks up relevant documents, then "
     "answers using them, so it can cite sources and use private or recent information.",
     [r"RAG", r"retrieval[- ]augmented"], True),
    ("Vector database", "Agents & products", "A database that stores embeddings and finds the most similar ones "
     "quickly; the usual memory behind RAG.", [r"vector (?:databases?|search|stores?)"], False),
    ("API", "Agents & products", "Application programming interface: the way one program talks to another. An AI "
     "company's API lets developers send text to its model and get answers back, paying per token.", [r"APIs?"], True),
    ("SDK", "Agents & products", "Software development kit: ready-made code that makes it easier to build on a "
     "product or API.", [r"SDKs?"], True),
    ("Inference", "Agents & products", "Running a trained model to get answers (as opposed to training it). Most of "
     "the everyday cost of AI is inference.", [r"inference"], False),
    ("AI gateway", "Agents & products", "Software that sits between a company's apps and AI model providers. It sends "
     "each request to a chosen model and tracks spending, limits use and keeps logs in one place.",
     [r"(?:AI|LLM) gateways?"], False),
    ("Latency", "Agents & products", "The delay between asking and getting an answer.", [r"latency"], False),
    ("On-device AI", "Agents & products", "AI that runs on your own phone, laptop or car instead of in a company's "
     "data center: faster and more private. Also called edge AI.", [r"on-device", r"edge AI", r"at the edge"], False),
    ("Humanoid robot", "Agents & products", "A robot shaped roughly like a person, with arms and legs, meant to work "
     "in spaces built for people.", [r"humanoids?"], False),
    ("Speech recognition", "Agents & products", "ASR (automatic speech recognition) turns speech into text; "
     "TTS (text-to-speech) does the reverse.", [r"ASR", r"TTS", r"speech recognition", r"text-to-speech"], False),
    ("OCR", "Agents & products", "Optical character recognition: reading the text in images or scanned documents.",
     [r"OCR"], True),
    ("Long-horizon task", "Agents & products", "A task that takes an AI agent many steps over a long time (hours, "
     "hundreds of actions), where an early mistake can spoil the end. A hard test for today's agents.",
     [r"long-horizon"], False),
    ("Multi-turn", "Agents & products", "Over several back-and-forth exchanges: a conversation, or a task where an agent "
     "acts, sees the result and acts again. Many models do worse the more turns there are.", [r"multi-turn"], False),
    ("Self-improving agent", "Agents & products", "An AI agent that gets better from its own experience (keeping notes, "
     "rewriting its own tools or prompts, training on its successful attempts) without a person retraining it.",
     [r"[Ss]elf-[Ii]mprov(?:ing|ement)", r"[Ss]elf-[Ee]volving"], True),
    ("Full-duplex voice model", "Agents & products", "A voice AI that listens and speaks at the same time, so you can "
     "interrupt it mid-sentence as you would a person, instead of taking strict turns.", [r"full[- ]duplex"], False),
    ("Speech-to-speech model", "Agents & products", "A voice model that hears speech and answers in speech directly, "
     "without turning it into text in between: replies come faster and keep the tone of voice.",
     [r"speech-to-speech", r"speech-native"], False),
    ("Model Hardware Standard", "Agents & products", "MHS: Anthropic's proposed shared specification (a research preview "
     "since Aug 2026) that lets AI agents find and safely operate physical devices such as robotic arms and lab "
     "instruments, as MCP does for software.", [r"Model Hardware Standard", r"MHS"], True),

    ("Chatbot", "Agents & products", "A program you talk to in plain language, by text or voice, that answers "
     "questions and carries out requests. Today's chatbots run on large language models.",
     [r"chatbots?", r"chat bots?"], False),
    ("Prompt", "Agents & products", "The instruction or question you give an AI model. A system prompt is the "
     "hidden set of instructions a company gives its model before you type; prompt engineering is the craft of "
     "writing prompts that work well.",
     [r"system prompts?", r"prompt engineering", r"prompting", r"(?:text|AI|user|written) prompts?"], False),
    ("Orchestration", "Agents & products", "Software that coordinates several AI models, agents or tools so they "
     "work through a task together, deciding who does what and in which order.",
     [r"orchestrat(?:ion|ors?|es|ed|ing|e)"], False),
    ("Tool use", "Agents & products", "A model's ability to call outside tools, such as a web search, a calculator, "
     "a database or another app, in the middle of answering. Also called function calling.",
     [r"tool[- ]use", r"tool[- ]calling", r"tool calls?", r"function[- ]calling"], False),
    ("A2A", "Agents & products", "Agent2Agent: an open standard, started by Google, that lets AI agents from "
     "different companies talk to each other and hand tasks over.",
     [r"A2A", r"Agent2Agent", r"agent-to-agent"], False),
    ("Multi-agent system", "Agents & products", "Several AI agents working on one job, each with its own role, such "
     "as one that plans, one that writes code and one that checks it.",
     [r"multi-?agent(?: systems?)?"], False),
    ("Agent memory", "Agents & products", "Ways for an AI agent to keep information between conversations, such as "
     "your preferences or what it did last week, instead of starting from nothing each time.",
     [r"long-term memory", r"agent memory", r"memory layer"], False),
    ("Agent harness", "Agents & products", "The software wrapped around a model that turns it into an agent: the "
     "tools it can use, the instructions it follows, how it keeps track of its work and when it stops. Also called "
     "scaffolding.",
     [r"(?:agent|agentic) harness(?:es)?", r"harness engineering", r"scaffolding"], False),
    ("Agent skills", "Agents & products", "Packaged instructions, scripts and files an AI agent can load when a "
     "task needs them, such as how to fill in a company's report template, so it does not need everything in its "
     "prompt at once.",
     [r"agent skills", r"Agent Skills"], False),
    ("Human-in-the-loop", "Agents & products", "A setup where a person reviews or approves an AI's work at key "
     "steps, instead of letting it act fully on its own.",
     [r"human[- ]in[- ]the[- ]loop", r"HITL"], False),
    ("Grounding", "Agents & products", "Tying an AI's answer to real sources, such as search results or a company's "
     "documents, so it can show where its facts come from and makes fewer up.",
     [r"grounding", r"grounded in"], False),
    ("Reranker", "Agents & products", "A second model in a search system that takes the first batch of results and "
     "puts them in a better order, so the most useful ones come first.",
     [r"re-?rank(?:ers?|ing)"], False),
    ("Model routing", "Agents & products", "Sending each request to the model best suited to it, for example a "
     "small, cheap model for easy questions and a large one for hard ones.",
     [r"model rout(?:ing|ers?)", r"LLM rout(?:ing|ers?)"], False),
    ("AI search", "Agents & products", "Search that answers your question in written paragraphs built from web "
     "pages, instead of only showing a list of links.",
     [r"AI [Ss]earch", r"AI-powered [Ss]earch", r"[Aa]nswer engines?", r"AI Overviews?", r"AI Mode"], True),
    ("Deep research", "Agents & products", "An AI feature that spends minutes searching and reading many web pages "
     "on one question, then writes a report with sources.",
     [r"deep research"], False),
    ("Voice assistant", "Agents & products", "An AI you talk to out loud that talks back, on a phone, speaker or "
     "car. Newer ones can hold natural conversations and take actions.",
     [r"voice assistants?", r"voice agents?", r"voice AI"], False),
    ("Smart glasses", "Agents & products", "Glasses with cameras, microphones and speakers, and sometimes a small "
     "display, so an AI assistant can see what you see and answer.",
     [r"smart ?glasses", r"AI glasses"], False),
    ("AI companion", "Agents & products", "A chatbot made to act as a friend or partner that remembers you and "
     "talks about your life. Its effect on young and lonely users is a growing concern for regulators.",
     [r"AI companions?", r"companion (?:chatbots?|apps?|bots?)"], False),
    ("Rate limit", "Agents & products", "A cap on how many requests or tokens a user can send to an AI service in a "
     "given time. Going over means waiting.",
     [r"rate limits?", r"rate-limit(?:ed|ing|s)?", r"usage limits?"], False),
    ("Recommender system", "Agents & products", "Software that picks what to show each person, such as videos, "
     "posts, products or ads, based on what they and people like them have done before.",
     [r"recommend(?:er|ation) (?:systems?|algorithms?|engines?)", r"recommenders?"], False),
    ("Self-driving car", "Agents & products", "A car that drives itself using cameras, sensors and AI. Robotaxis "
     "are self-driving cars that carry paying passengers with no driver.",
     [r"self-driving", r"driverless", r"robo-?taxis?", r"autonomous (?:driving|vehicles?|cars?)"], False),
    ("Knowledge graph", "Agents & products", "A database that stores facts as things and the links between them "
     "(Paris – capital of – France), so software can follow the connections.",
     [r"knowledge graphs?"], False),
    ("Music generation", "Agents & products", "AI that writes and performs music, often with vocals, from a short "
     "text description. It raises questions about artists' rights.",
     [r"AI music", r"AI-generated (?:music|songs?)", r"music generat(?:ion|ors?)", r"AI songs?"], False),
    # ---- Safety & security -------------------------------------------------------------------------------------
    ("Alignment", "Safety & security", "Making an AI system do what its makers and users actually intend, and hold "
     "to human values, even in situations nobody tested. Misalignment is when it doesn't.",
     [r"alignment", r"misalign(?:ed|ment)"], False),
    ("AGI", "Safety & security", "Artificial general intelligence: a hypothetical AI as capable as people across "
     "almost all tasks. There's no agreed test for when it arrives.", [r"AGI", r"artificial general intelligence"], True),
    ("Superintelligence", "Safety & security", "A hypothetical AI far smarter than the best humans in nearly every "
     "field.", [r"superintelligen\w+", r"ASI"], False),
    ("Red teaming", "Safety & security", "Deliberately attacking your own AI system to find harmful or unsafe "
     "behaviour before others do.", [r"red[- ]team\w*"], False),
    ("Jailbreak", "Safety & security", "A trick prompt that gets an AI to ignore its safety rules.",
     [r"jailbreak\w*"], False),
    ("Prompt injection", "Safety & security", "Hidden instructions planted in a web page, email or file that hijack an "
     "AI which reads it, e.g. telling an agent to leak data.", [r"prompt injections?"], False),
    ("Guardrails", "Safety & security", "Rules and filters around an AI system that block harmful requests or "
     "answers.", [r"guardrails?"], False),
    ("Sandbox", "Safety & security", "A sealed-off space where software (or an AI agent) can run without touching "
     "the real system. A regulatory sandbox is the legal version: a supervised trial with relaxed rules.",
     [r"sandbox(?:es|ed|ing)?"], False),
    ("Evals", "Safety & security", "Evaluations: tests that measure what a model can do or how it misbehaves, e.g. "
     "whether it can help build a weapon.", [r"evals", r"(?:safety|model|capability|dangerous[- ]capability) evaluations?"], False),
    ("Interpretability", "Safety & security", "Research into what is happening inside a model: which parts do what, "
     "and why it gives the answers it gives.", [r"interpretab\w+", r"explainab\w+"], False),
    ("Recursive self-improvement", "Safety & security", "RSI: an AI system that improves itself, or helps build its "
     "own successor, so each version makes the next better faster. Safety researchers watch it closely.",
     [r"RSI", r"[Rr]ecursive [Ss]elf-[Ii]mprov\w+"], True),
    ("Deepfake", "Safety & security", "A realistic fake video, image or voice made with AI, often of a real person.",
     [r"deep-?fakes?"], False),
    ("Watermarking", "Safety & security", "Hiding an invisible signal in AI-made text, images or audio so it can be "
     "recognised as AI-made later. Content provenance (e.g. C2PA) records where a file came from.",
     [r"watermark\w*", r"provenance", r"C2PA"], False),
    ("SynthID", "Safety & security", "Google DeepMind's invisible watermark for AI-made images, video, audio and text, "
     "and the detector that finds it; since Oct 2026 anyone can check a file on Google's SynthID website.",
     [r"SynthID"], True),
    ("AI Safety Institute", "Safety & security", "A government body that tests advanced AI models for risks (the UK, "
     "US, Japan, Korea and others have one; some were renamed, e.g. the UK AI Security Institute).",
     [r"AISIs?", r"AI (?:Safety|Security) Institutes?", r"CAISI"], False),

    ("Vulnerability", "Safety & security", "A weakness in software or hardware that attackers can use to get in or "
     "cause harm. A zero-day is one the maker doesn't know about yet, so no fix exists. Known ones get a CVE "
     "number.",
     [r"vulnerabilit(?:y|ies)", r"zero-days?", r"CVE-\d{4}-\d+", r"CVEs?"], False),
    ("Malware", "Safety & security", "Software made to harm, spy on or take over a computer, such as viruses, "
     "spyware and ransomware.",
     [r"malware", r"malicious software", r"spyware"], False),
    ("Cyberattack", "Safety & security", "An attempt to break into, damage or disrupt computers, networks or data. "
     "AI is now used both to carry out attacks and to defend against them.",
     [r"cyber-?attacks?", r"cyber attacks?"], False),
    ("Shadow AI", "Safety & security", "Staff using AI tools at work that their employer hasn't approved or doesn't "
     "know about, which can put company data at risk.",
     [r"shadow AI"], False),
    ("Voice cloning", "Safety & security", "Copying a person's voice with AI from a short recording, so a computer "
     "can say anything in it. Used for dubbing and accessibility, and also for scams.",
     [r"voice clon(?:ing|es?|ed)", r"cloned voices?"], False),
    ("AI slop", "Safety & security", "Low-quality AI-generated content, such as fake images, junk articles and spam "
     "videos, made in bulk to get clicks.",
     [r"(?:AI )?slop"], False),
    ("CSAM", "Safety & security", "Child sexual abuse material. It is illegal to make or share, and laws in many "
     "countries now cover AI-generated images too.",
     [r"CSAM", r"[Cc]hild sexual abuse (?:material|imagery|images)"], True),
    ("Existential risk", "Safety & security", "The worry that advanced AI could one day cause human extinction or a "
     "permanent global catastrophe. Experts disagree strongly about how likely it is.",
     [r"existential (?:risks?|threats?)", r"x-risk", r"human extinction"], False),
    ("Autonomous weapons", "Safety & security", "Weapons that can choose and attack targets without a person "
     "deciding each strike. Countries are debating rules or a ban at the UN.",
     [r"autonomous weapons?", r"lethal autonomous", r"killer robots?"], False),
    ("Encryption", "Safety & security", "Scrambling data so only someone with the right key can read it. It "
     "protects messages, payments and stored files.",
     [r"encrypt(?:ion|ed|s|ing)?", r"end-to-end encrypt\w*"], False),
    ("Post-quantum cryptography", "Safety & security", "New ways of encrypting data designed to stay safe even "
     "against future quantum computers, which could break today's common methods.",
     [r"post-quantum(?: cryptography| encryption)?", r"quantum-safe", r"quantum-resistant", r"PQC"], False),
    # ---- Chips & compute ---------------------------------------------------------------------------------------
    ("Compute", "Chips & compute", "Computing power, used as a noun: the chips, servers and electricity it takes to "
     "train and run AI.", [r"compute(?= |,|\.|$)(?!r)"], False),
    ("GPU", "Chips & compute", "Graphics processing unit: a chip first made for games that does many small sums at "
     "once, which is exactly what AI needs. Nvidia makes most of them.", [r"GPUs?"], True),
    ("CPU", "Chips & compute", "Central processing unit: a computer's general-purpose main chip. AI agents lean on "
     "CPUs again, to run the code and tools they call.", [r"CPUs?"], True),
    ("TPU", "Chips & compute", "Tensor processing unit: Google's own chip designed just for AI.", [r"TPUs?"], True),
    ("NPU", "Chips & compute", "Neural processing unit: a small AI chip inside phones and laptops for on-device AI.",
     [r"NPUs?"], True),
    ("ASIC", "Chips & compute", "A chip custom-built for one job; many AI companies now design their own for AI.",
     [r"ASICs?", r"custom (?:AI )?(?:chips?|silicon)"], False),
    ("HBM", "Chips & compute", "High-bandwidth memory: fast memory stacked next to AI chips; often the bottleneck, "
     "made mainly by SK Hynix, Samsung and Micron.", [r"HBM\d?e?"], True),
    ("CUDA", "Chips & compute", "Nvidia's software for programming its GPUs; a big reason developers stay with Nvidia.",
     [r"CUDA"], True),
    ("GPU kernel", "Chips & compute", "A small program that runs on a graphics chip, with thousands of copies working "
     "in parallel on pieces of the data. Faster kernels for steps like attention make models cheaper to train and run.",
     [r"(?:GPU |CUDA |TPU |compute |attention |fused |custom )?kernels?"], False),
    ("JAX", "Chips & compute", "An open-source Python library for fast number-crunching that runs on GPUs and TPUs "
     "and works out gradients automatically; widely used to build and train AI models.", [r"JAX"], True),
    ("Data center", "Chips & compute", "A building full of servers. AI data centers hold tens of thousands of chips "
     "and can use as much power as a small city.", [r"data cent(?:er|re)s?", r"datacent(?:er|re)s?"], False),
    ("KV cache", "Chips & compute", "Memory a model keeps of the conversation so far so it doesn't recompute it for "
     "every new word; managing it well makes long chats cheaper.", [r"KV(?:[- ]cach\w*)?"], False),
    ("Speculative decoding", "Chips & compute", "A speed-up: a small model drafts several words ahead and the big "
     "model checks them in one go.", [r"speculative decoding"], False),
    ("BF16 and FP8", "Chips & compute", "Number formats for a model's numbers: BF16 uses 16 bits each, FP8 8 bits. "
     "Fewer bits mean less memory and faster chips, at some cost in accuracy.",
     [r"BF16", r"FP(?:8|16|32)", r"INT[48]"], True),
    ("Rack-scale system", "Chips & compute", "A whole server rack built to work as one computer, e.g. Nvidia's NVL72, "
     "which links 72 GPUs so a giant model can run across all of them.",
     [r"NVL\d+", r"[Rr]ack-scale"], True),
    ("FLOPs", "Chips & compute", "Floating-point operations: the count of basic sums a computer does. Some laws use "
     "training FLOPs (e.g. 10^25) to decide which models count as the most powerful.", [r"FLOPs?", r"FLOP/s"], True),
    ("Export controls", "Chips & compute", "Government rules limiting which countries can buy advanced chips or "
     "chip-making tools, mainly US rules aimed at China.", [r"export controls?"], False),
    ("Sovereign AI", "Chips & compute", "A country building its own AI models, data centers and chips so it doesn't "
     "depend on foreign companies.", [r"sovereign AI", r"AI sovereignty"], False),

    ("AI accelerator", "Chips & compute", "A chip built to run AI calculations fast, such as a GPU, a TPU or "
     "another custom chip.",
     [r"AI accelerators?", r"accelerator chips?", r"AI chips?"], False),
    ("Semiconductor", "Chips & compute", "The material, usually silicon, that computer chips are made from; also "
     "the usual word for the chips themselves and the industry that makes them.",
     [r"semiconductors?", r"chipmakers?", r"chipmaking"], False),
    ("Supercomputer", "Chips & compute", "A very large computer made of thousands of linked processors, used for "
     "science, weather forecasts and now AI training. HPC (high-performance computing) is the field.",
     [r"supercomput(?:er|ers|ing)", r"HPC", r"high-performance computing"], False),
    ("GPU cluster", "Chips & compute", "Thousands of GPUs in a data center wired together to work as one machine, "
     "so a single large model can be trained or run across all of them.",
     [r"(?:GPU|AI|compute|training) clusters?", r"superclusters?"], False),
    ("Neocloud", "Chips & compute", "A newer cloud company that mainly rents out GPUs for AI, instead of offering "
     "every kind of cloud service like the biggest providers.",
     [r"neo-?clouds?", r"GPU clouds?"], False),
    ("Liquid cooling", "Chips & compute", "Cooling chips with liquid piped right to them, or by dipping whole "
     "servers in fluid, because air can no longer carry away the heat of dense AI racks.",
     [r"liquid[- ]cool(?:ing|ed)", r"immersion cool(?:ing|ed)", r"direct-to-chip"], False),
    ("DRAM", "Chips & compute", "The main working memory in computers and servers: fast, but wiped when the power "
     "goes off. HBM is a stacked kind of DRAM made for AI chips.",
     [r"DRAM", r"DDR\d", r"LPDDR\d\w*"], True),
    ("Flash storage", "Chips & compute", "Memory chips that keep data when the power is off, used in SSDs "
     "(solid-state drives). NAND is the main type. AI data centers need large amounts of it.",
     [r"NAND", r"SSDs?", r"[Ss]olid-[Ss]tate [Dd]rives?", r"[Ff]lash (?:memory|storage)"], True),
    ("Interconnect", "Chips & compute", "The links that carry data between chips, servers and racks. In AI clusters "
     "they often limit speed, so fast ones such as NVLink and InfiniBand matter.",
     [r"interconnects?", r"NVLink", r"InfiniBand"], False),
    ("Silicon photonics", "Chips & compute", "Using light instead of electricity to move data on and between chips. "
     "Co-packaged optics puts these light parts right next to the chip, cutting power use.",
     [r"silicon photonics", r"photonics?", r"photonic chips?", r"co-packaged optics"], False),
    ("RISC-V", "Chips & compute", "An open design for the basic instructions a processor understands. Any company "
     "can build chips on it without paying a licence fee.",
     [r"RISC-V"], True),
    ("Quantum computing", "Chips & compute", "Computers that use the rules of quantum physics to work on some "
     "problems, such as chemistry or code-breaking, far faster than ordinary computers could. Today's machines are "
     "still small and make many errors.",
     [r"quantum comput(?:ing|ers?)"], False),
    ("Qubit", "Chips & compute", "The basic unit of a quantum computer. A normal bit is 0 or 1; a qubit can hold a "
     "mix of both until it is measured.",
     [r"qubits?"], False),
    ("Grid connection", "Chips & compute", "Hooking a new data center or power plant up to the electricity network. "
     "In many places the wait now runs to years.",
     [r"grid connections?", r"interconnection queues?", r"grid queues?"], False),
    ("Behind the meter", "Chips & compute", "Power made on site, such as gas turbines or solar panels next to a "
     "data center, used directly instead of drawn from the public grid.",
     [r"behind[- ]the[- ]meter", r"on-?site power"], False),
    ("Data center water use", "Chips & compute", "The water data centers use, mostly to cool their servers, plus "
     "the water used to make their electricity. It is a common local worry where they are built.",
     [r"water (?:use|usage|consumption)", r"cooling water"], False),
    ("On-premises", "Chips & compute", "Running software or AI models on an organisation's own computers instead of "
     "renting them in the cloud. Self-hosted means the same; air-gapped systems are also cut off from the internet.",
     [r"on-?prem(?:ises?)?", r"self-hosted", r"air-gapped"], False),
    ("Kubernetes", "Chips & compute", "Open-source software that runs and manages apps across many servers, "
     "starting, moving and restarting them as needed. Many AI services run on it.",
     [r"Kubernetes", r"K8s"], True),
    ("Throughput", "Chips & compute", "How much work a system gets through in a given time; for AI, usually tokens "
     "per second across all users. Latency is how long one answer takes, throughput is how many it can serve.",
     [r"throughput"], False),
    ("Prefill and decode", "Chips & compute", "The two stages of a model answering. Prefill reads your whole prompt "
     "at once; decode then writes the answer one token at a time. They load the chips differently, so some systems "
     "run them on separate machines.",
     [r"pre-?fill"], False),
    # ---- Law & policy ------------------------------------------------------------------------------------------
    ("EU AI Act", "Law & policy", "The European Union's AI law: it bans some uses, puts strict duties on high-risk "
     "systems and sets rules for general-purpose models, coming into force in stages from 2025.",
     [r"(?:EU )?AI Act"], False),
    ("General-purpose AI", "Law & policy", "GPAI: the EU AI Act's name for models that can do many different tasks "
     "(like LLMs), with their own transparency and safety duties.", [r"general-purpose AI", r"GPAI"], False),
    ("High-risk AI", "Law & policy", "In the EU AI Act, AI used where mistakes can hurt people's lives or rights "
     "(hiring, credit, policing, medical devices), which must meet strict checks.", [r"high-risk"], False),
    ("Code of practice", "Law & policy", "A voluntary rulebook that companies can sign to show they meet a law's "
     "requirements, e.g. the EU's for general-purpose AI.", [r"codes? of (?:practice|conduct)"], False),
    ("Executive order", "Law & policy", "A direction from a president (or governor) to government agencies; "
     "faster than a law, but the next leader can undo it.", [r"executive orders?"], False),
    ("Preemption", "Law & policy", "A national law overriding state or local laws on the same subject; in the US, "
     "a fight over whether states may pass their own AI rules.", [r"pre-?empt\w*", r"moratorium"], False),
    ("NIST", "Law & policy", "The US National Institute of Standards and Technology: it writes voluntary technical "
     "standards, including the AI Risk Management Framework.", [r"NIST"], True),
    ("ISO/IEC standard", "Law & policy", "International technical standards; ISO/IEC 42001, for example, sets out how "
     "an organisation should manage AI.", [r"ISO/IEC(?: \d+)?", r"ISO \d{4,5}"], True),
    ("Copyright and fair use", "Law & policy", "The legal fight over whether training AI on books, art and news "
     "without permission is allowed. In the US it turns on \"fair use\"; the EU has text-and-data-mining rules.",
     [r"fair use", r"text and data mining", r"TDM"], False),
    ("Liability", "Law & policy", "Who is legally responsible, and pays, when an AI system causes harm.",
     [r"liability"], False),
    ("Algorithmic bias", "Law & policy", "When an AI system treats groups of people unfairly because of patterns in "
     "its training data or design.", [r"algorithmic bias", r"AI bias", r"biased"], False),

    ("Personal data", "Law & policy", "Any information that can identify a person, such as a name, email, face, "
     "location or health record. Laws like the EU's GDPR limit how it is collected and used, including for training "
     "AI.",
     [r"personal (?:data|information)", r"GDPR", r"personally identifiable", r"PII"], False),
    ("AI governance", "Law & policy", "The rules, checks and people an organisation or government puts in place to "
     "decide how AI is built and used, and who answers for it when it goes wrong.",
     [r"AI governance"], False),
    ("Data sovereignty", "Law & policy", "Keeping data inside a country, under its laws, often by requiring it to "
     "be stored and processed there. Sovereign cloud services are built for this.",
     [r"data (?:sovereignty|residency|locali[sz]ation)", r"sovereign clouds?"], False),
    ("AI literacy", "Law & policy", "Knowing enough about AI to use it well and spot its limits. The EU AI Act "
     "requires companies that use AI to make sure their staff have it.",
     [r"AI literacy", r"AI skills", r"upskill(?:ing|ed)?", r"reskill(?:ing|ed)?"], False),
    ("Chip smuggling", "Law & policy", "Moving restricted AI chips into a country, mostly China, against export "
     "controls, often through other countries or shell companies.",
     [r"(?:chip|GPU) smuggling", r"smuggl(?:ed|ing|ers?)"], False),
    ("Web crawler", "Law & policy", "A program that visits websites automatically and copies their pages, used by "
     "search engines and by AI companies to gather training data. A site can ask crawlers to stay out with a "
     "robots.txt file.",
     [r"(?:web )?crawlers?", r"(?:web )?scrap(?:ing|ers?)", r"robots\.txt"], False),
    # ---- Money & business --------------------------------------------------------------------------------------
    ("Funding rounds", "Money & business", "Seed, Series A, B, C…: successive rounds in which a startup sells a share "
     "of itself to investors; later letters usually mean a bigger, older company.",
     [r"seed rounds?", r"pre-seed", r"Series [A-H]\b"], False),
    ("Valuation", "Money & business", "What investors agree a company is worth in a funding round. A $10B valuation "
     "is not money raised; it's the price put on the whole company.", [r"valuations?", r"valued at"], False),
    ("IPO", "Money & business", "Initial public offering: when a company first sells shares on a stock exchange.",
     [r"IPOs?"], True),
    ("Acquihire", "Money & business", "Buying a company mainly to hire its team, or a licensing deal that brings over "
     "the founders without buying the company.", [r"acqui-?hire\w*"], False),
    ("Hyperscaler", "Money & business", "The giant cloud companies (Amazon Web Services, Microsoft Azure, Google "
     "Cloud, and others) that build most of the world's AI data centers.", [r"hyperscalers?"], False),
    ("ARR", "Money & business", "Annual recurring revenue: what a company's subscriptions and contracts bring in per "
     "year, the headline figure for AI startups.", [r"ARR", r"annuali[sz]ed revenue"], True),
    ("PBC", "Money & business", "Public benefit corporation: a company legally required to weigh a public mission "
     "alongside profits (Anthropic and OpenAI's business arm are PBCs).", [r"PBCs?", r"public benefit corporations?"], True),

    ("AI bubble", "Money & business", "The worry that money pouring into AI, through shares, start-up valuations "
     "and data centers, has run far ahead of the revenue AI brings in, and could fall sharply.",
     [r"AI bubble", r"bubble"], False),
    ("MoU", "Money & business", "Memorandum of understanding: a written agreement to work together that sets out "
     "intentions but is usually not legally binding.",
     [r"MoUs?", r"MOUs?", r"[Mm]emorand(?:um|a) of [Uu]nderstanding"], True),
    # ---- Research ----------------------------------------------------------------------------------------------
    ("Benchmark", "Research", "A standard test used to compare models, such as maths problems or coding tasks. "
     "Scores can mislead if a model has seen the answers in training.", [r"benchmarks?"], False),
    ("State of the art", "Research", "SOTA: the best result anyone has published so far on a task.",
     [r"state-of-the-art", r"state of the art", r"SOTA"], False),
    ("arXiv", "Research", "A free website where researchers post papers before (or instead of) formal peer review; "
     "most AI research appears there first.", [r"arXiv"], False),
    ("Preprint", "Research", "A research paper shared publicly before it has been peer-reviewed.",
     [r"preprints?"], False),
    ("Zero-shot / few-shot", "Research", "Doing a task with no examples given (zero-shot) or only a handful "
     "(few-shot), without extra training.", [r"zero-shot", r"few-shot"], False),
    ("Chain of thought", "Research", "A model writing out its reasoning step by step before the answer; it tends to "
     "improve answers and lets people inspect the reasoning.", [r"chain[- ]of[- ]thought", r"CoT"], False),
    ("Test-time compute", "Research", "Letting a model think longer (spend more computing) when answering, rather "
     "than only making it bigger during training.", [r"test-time (?:compute|scaling)", r"inference-time"], False),
    ("Machine learning", "Research", "ML: the broad field of computer systems that learn patterns from data instead "
     "of following hand-written rules. Today's AI is mostly machine learning.", [r"ML", r"[Mm]achine [Ll]earning"], True),
    ("SWE-bench", "Research", "A benchmark of real bug reports from open-source projects; the standard test of how "
     "well AI can do a software engineer's (SWE's) work.", [r"SWE-?bench\w*", r"SWE"], True),
    ("OSWorld", "Research", "A benchmark that tests AI agents on hundreds of real computer tasks, such as editing "
     "files and using desktop and web apps; the standard test for computer-use agents.", [r"OS-?World\w*"], False),
    ("JEPA", "Research", "Joint-embedding predictive architecture: Yann LeCun's approach to world models, predicting "
     "the meaning of what comes next rather than every pixel.", [r"V?-?JEPA\w*"], True),
    ("CSET and METR", "Research", "Research groups often cited on AI: CSET (Georgetown's Center for Security and "
     "Emerging Technology) studies AI policy and security; METR tests what frontier models can do on their own.",
     [r"CSET", r"METR"], True),
    ("Latent", "Research", "Hidden: a model's internal representation of data (a \"latent space\"), rather than the "
     "words or pixels you see.", [r"latent(?: space)?"], False),

    ("Training-free method", "Research", "A way to improve or adapt a model with no further training: it changes how "
     "the model is used (its prompt, decoding or inputs), not its weights.", [r"training-free"], False),
    ("Millennium Prize problems", "Research", "Seven famous maths problems, each with a $1 million prize from the Clay "
     "Mathematics Institute (2000); only one, the Poincaré conjecture, is solved. OpenAI says its AI solved a second, "
     "Navier-Stokes, which is not yet confirmed.", [r"Millennium Prize(?: [Pp]roblems?)?", r"Navier[-–]Stokes",
                                                     r"Hodge conjecture"], False),
    ("Leaderboard", "Research", "A public ranking of AI models by their scores on a benchmark or by people's votes.",
     [r"leaderboards?"], False),
    ("Open-ended task", "Research", "A task with no single right answer or fixed end point, such as running a "
     "project or doing research. Harder to train and test AI on than a quiz.",
     [r"open[- ]ended"], False),
    ("Formal verification", "Research", "Proving with strict logic, checked by a computer, that a maths proof or a "
     "program is correct. Tools like Lean let AI-written proofs be checked this way.",
     [r"formal(?:ly)? verif(?:ication|ied|y)", r"formal proofs?", r"theorem prov(?:ing|ers?)", r"Lean ?4"], False),
    ("AI scientist", "Research", "An AI system that does steps of research on its own: reading papers, forming "
     "ideas, running experiments (sometimes with lab robots) and writing up results.",
     [r"AI scientists?", r"AI co-scientists?", r"autonomous (?:labs?|laboratories)", r"self-driving labs?"], False),
    ("Protein structure prediction", "Research", "Working out the 3D shape a protein folds into from its chain of "
     "building blocks. AI made this fast and accurate, which helps drug and vaccine design.",
     [r"protein[- ](?:folding|structures?|structure prediction|design)"], False),
    ("Drug discovery", "Research", "Finding and developing new medicines. AI is used to suggest drug molecules, "
     "predict how they act and pick which ones to test.",
     [r"drug discovery", r"drug design"], False),
    ("Medical imaging", "Research", "Pictures of the inside of the body, such as X-rays, CT and MRI scans. Most AI "
     "medical devices approved in the US read these images to spot signs of disease.",
     [r"medical imag(?:ing|es)", r"radiolog(?:y|ists?)", r"X-rays?", r"MRI", r"CT scans?"], False),
    ("Clinical trial", "Research", "A study that tests a new treatment or medical device on patients, to see "
     "whether it is safe and works, before regulators approve it.",
     [r"clinical trials?"], False),
    ("Closed-loop", "Research", "A system that acts, measures the result and adjusts by itself, again and again, "
     "without waiting for a person. A closed-loop lab plans experiments, runs them with robots and learns from the "
     "results.",
     [r"closed[- ]loop"], False),
    ("LLM-as-a-judge", "Research", "Using one AI model to grade another model's answers, a cheaper and faster "
     "stand-in for human reviewers. The judge can carry its own biases.",
     [r"LLM-as-a-judge", r"LLM judges?", r"model-as-a-judge"], False),
    # ---- Names: companies' products and model families that headlines use without explaining -------------------
    ("Character.AI", "Names", "c.ai: an app for chatting and role-playing with AI characters. Its \"Chat Styles\" "
     "(such as PipSqueak and ShortSqueak) are the different AI models a user can pick to power a chat.",
     [r"Character\.AI", r"c\.ai", r"Chat Styles?", r"PipSqueak", r"ShortSqueak"], True),
    ("Claude", "Names", "Anthropic's AI assistant and model family. Opus is the largest, Sonnet the mid-size "
     "all-rounder, Haiku the small fast one; Claude Code is its coding agent.",
     [r"Claude(?: (?:Code|Opus|Sonnet|Haiku|Fable))?"], True),
    ("Gemini", "Names", "Google's AI assistant and model family. Gemma is Google's smaller open-weight family.",
     [r"Gemini", r"Gemma"], True),
    ("Grok", "Names", "The AI assistant and model family from xAI, Elon Musk's AI company, built into X.",
     [r"Grok"], True),
    ("Llama", "Names", "Meta's open-weight model family.", [r"Llama"], True),
    ("Qwen", "Names", "Alibaba's model family, one of the most used open-weight families (Qwen-Image, Qwen-Audio…).",
     [r"Qwen[\w-]*"], True),
    ("DeepSeek", "Names", "A Chinese AI lab known for strong open-weight models trained at low cost (V-series, "
     "R1 reasoning model).", [r"DeepSeek"], True),
    ("Kimi", "Names", "The model family and chatbot of Moonshot AI, a Chinese lab; its K-series (K2, K3) are "
     "open-weight.", [r"Kimi"], True),
    ("GLM", "Names", "The model family of Zhipu AI (Z.ai), a Chinese lab; many are open-weight.", [r"GLM[\w.-]*", r"Z\.ai"], True),
    ("Mistral", "Names", "Mistral AI, France's leading AI lab, and its models; several are open-weight.",
     [r"Mistral"], True),
    ("Nemotron", "Names", "Nvidia's own family of open models, often built on others' models and tuned for its chips.",
     [r"Nemotron"], True),
    ("Cosmos", "Names", "Nvidia's family of world models for robots and self-driving cars.", [r"(?:Nvidia |NVIDIA )?Cosmos"], True),
    ("LongCat", "Names", "The model family of Meituan, the Chinese food-delivery giant.", [r"LongCat[\w.-]*"], True),
    ("FLUX", "Names", "Image-generation models from Black Forest Labs, a German start-up.", [r"FLUX(?:\.\d)?"], True),
    ("Seedance", "Names", "ByteDance's video-generation model (ByteDance owns TikTok).", [r"Seedance"], True),
    ("Hugging Face", "Names", "The main website for sharing AI models and datasets, like GitHub for AI; also a company "
     "that builds open tools.", [r"Hugging ?Face"], True),
    ("OpenClaw", "Names", "A popular open-source AI agent that runs around the clock, connected to a person's apps "
     "and chats, doing the tasks it's given. Microsoft's Copilot Autopilot is built on it.", [r"OpenClaw"], True),
    ("Cloud AI platforms", "Names", "Amazon Bedrock, Google Vertex AI and Microsoft Foundry: services where companies "
     "rent many different AI models through one cloud account.", [r"Bedrock", r"Vertex AI", r"(?:Azure )?AI Foundry"], True),
]


def _key(term: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-")


# What "Show stories that mention it" types into the site's search, where the term itself isn't how stories write it
SEARCH = {"AI agent": "agent", "Open-weight model": "open-weight", "Parameters": "parameters", "Pre-training": "pretraining",
          "Speech recognition": "speech recognition", "Zero-shot / few-shot": "zero-shot", "CSET and METR": "METR",
          "Copyright and fair use": "fair use", "Cloud AI platforms": "Bedrock", "ISO/IEC standard": "ISO",
          "Funding rounds": "Series", "Preemption": "preemption", "AI Safety Institute": "AISI", "Evals": "evals",
          "Watermarking": "watermark", "Humanoid robot": "humanoid", "On-device AI": "on-device",
          "Algorithmic bias": "bias", "High-risk AI": "high-risk", "Test-time compute": "test-time",
          "Computer-use agent": "computer use", "Time-series foundation model": "time series", "GPU kernel": "kernel", "Chain of thought": "chain of thought", "State of the art": "state-of-the-art",
          "Multilingual model": "multilingual", "Reasoning trace": "thinking", "Agent memory": "memory", "Self-driving car": "self-driving",
          "Voice assistant": "voice", "Data center water use": "water", "On-premises": "on-prem", "Flash storage": "NAND",
          "Prefill and decode": "prefill", "GPU cluster": "cluster", "Supercomputer": "supercomput", "Vulnerability": "vulnerab",
          "Generalisation": "generali", "Multi-agent system": "multi-agent", "Tool use": "tool", "Activations": "activation",
          "Autoregressive model": "autoregressive", "Closed model": "closed", "Embodied AI": "embodied", "AI accelerator": "AI chip",
          "Semiconductor": "semiconductor", "Cyberattack": "cyber", "Personal data": "personal", "Web crawler": "crawl",
          "Agent harness": "harness", "Agent skills": "skills", "Contrastive learning": "contrastive", "Protein structure prediction": "protein",
          "Medical imaging": "imaging", "Optimizer": "optimi", "Encryption": "encrypt", "Silicon photonics": "photonic",
          "Interconnect": "interconnect", "Recommender system": "recommend", "Grounding": "grounding", "Reranker": "rerank",
          "Orchestration": "orchestrat", "Data sovereignty": "sovereign", "Existential risk": "existential", "Formal verification": "formal",
          "AI scientist": "AI scientist", "Open-ended task": "open-ended", "Autonomous weapons": "autonomous weapon", "Music generation": "AI music",
          "Hyperparameter": "hyperparameter", "Pruning": "pruning"}

# The day each entry went live: the first 123 on 29 Sep 2026 (LAUNCH), later ones as listed. Words added in the last
# NEW_DAYS days are "New" on the site.
LAUNCH = date(2026, 9, 29)
NEW_17DEC = ["Neural network", "Deep learning", "Generative AI", "Long context", "Autoregressive model", "State space model", "Flow matching",
             "Autoencoder", "Closed model", "Physical AI", "Embodied AI", "Computer vision", "Multilingual model", "Sparsity",
             "Activations", "Softmax", "Reasoning trace", "Dataset", "Optimizer", "Hyperparameter", "Generalisation",
             "Continual learning", "Imitation learning", "Contrastive learning", "Pruning", "Sim-to-real", "Chatbot", "Prompt",
             "Orchestration", "Tool use", "A2A", "Multi-agent system", "Agent memory", "Agent harness", "Agent skills",
             "Human-in-the-loop", "Grounding", "Reranker", "Model routing", "AI search", "Deep research", "Voice assistant",
             "Smart glasses", "AI companion", "Rate limit", "Recommender system", "Self-driving car", "Knowledge graph", "Music generation",
             "Vulnerability", "Malware", "Cyberattack", "Shadow AI", "Voice cloning", "AI slop", "CSAM",
             "Existential risk", "Autonomous weapons", "Encryption", "Post-quantum cryptography", "AI accelerator", "Semiconductor", "Supercomputer",
             "GPU cluster", "Neocloud", "Liquid cooling", "DRAM", "Flash storage", "Interconnect", "Silicon photonics",
             "RISC-V", "Quantum computing", "Qubit", "Grid connection", "Behind the meter", "Data center water use", "On-premises",
             "Kubernetes", "Throughput", "Prefill and decode", "Personal data", "AI governance", "Data sovereignty", "AI literacy",
             "Chip smuggling", "Web crawler", "AI bubble", "MoU", "Leaderboard", "Open-ended task", "Formal verification",
             "AI scientist", "Protein structure prediction", "Drug discovery", "Medical imaging", "Clinical trial", "Closed-loop", "LLM-as-a-judge"]
ADDED = {**dict.fromkeys(["Supervised fine-tuning", "Reward model", "On-policy distillation", "KL divergence",
                          "Recursive self-improvement", "BF16 and FP8", "Rack-scale system"], date(2026, 10, 6)),
         **dict.fromkeys(["World action model", "Decision model", "Text-to-image model", "On-policy learning",
                          "Self-supervised learning", "In-context learning", "Long-horizon task", "Multi-turn",
                          "Self-improving agent", "Full-duplex voice model", "Speech-to-speech model",
                          "Model Hardware Standard", "SynthID", "Training-free method", "Millennium Prize problems",
                          "OpenClaw"], date(2026, 10, 10)),
         **dict.fromkeys(["Frozen model"], date(2026, 10, 15)),
         **dict.fromkeys(["JAX", "OSWorld"], date(2026, 11, 2)),
         **dict.fromkeys(["Time-series foundation model"], date(2026, 11, 26)),
         **dict.fromkeys(["GPU kernel", "AI gateway"], date(2026, 12, 10)),
         **dict.fromkeys(NEW_17DEC, date(2026, 12, 17))}
NEW_DAYS = 30

# Technical: the words specialists use (how models are built, trained and run); every other entry is Everyday.
TECHNICAL = {"VLM", "VLA", "World model", "Diffusion model", "Transformer", "Attention", "Mixture of Experts",
             "Dense model", "Tokenizer", "Context window", "Embedding", "Checkpoint", "Pre-training", "Post-training",
             "Fine-tuning", "LoRA", "Reinforcement learning", "RLHF", "Distillation", "Synthetic data", "Scaling laws",
             "Quantization", "Supervised fine-tuning", "Reward model", "On-policy distillation", "KL divergence",
             "Computer-use agent", "MCP", "RAG", "Vector database", "SDK", "Latency", "Red teaming", "Prompt injection",
             "Sandbox", "Evals", "Interpretability", "Recursive self-improvement", "TPU", "NPU", "ASIC", "HBM", "CUDA",
             "KV cache", "Speculative decoding", "BF16 and FP8", "Rack-scale system", "FLOPs", "Test-time compute",
             "SWE-bench", "Zero-shot / few-shot", "JEPA", "Latent", "World action model", "On-policy learning",
             "Self-supervised learning", "In-context learning", "Training-free method", "Frozen model", "JAX", "OSWorld",
             "Time-series foundation model", "GPU kernel", "AI gateway",
             "Long context", "Autoregressive model", "State space model", "Flow matching", "Autoencoder", "Closed model", "Embodied AI",
             "Sparsity", "Activations", "Softmax", "Reasoning trace", "Optimizer", "Hyperparameter", "Generalisation",
             "Continual learning", "Imitation learning", "Contrastive learning", "Pruning", "Sim-to-real", "Orchestration", "Tool use",
             "A2A", "Multi-agent system", "Agent memory", "Agent harness", "Agent skills", "Grounding", "Reranker",
             "Model routing", "Rate limit", "Knowledge graph", "GPU cluster", "DRAM", "Flash storage", "Interconnect",
             "Silicon photonics", "RISC-V", "Qubit", "Kubernetes", "Throughput", "Prefill and decode", "Open-ended task",
             "Formal verification", "Closed-loop", "LLM-as-a-judge"}

# The words that can be the word of the week, hardest for a general reader first (chosen by hand): the first one in at
# least WEEK_WORD_STORIES of the week's stories. Words most readers already know (LLM, GPU, data center) are left out.
HARD = ["KL divergence", "Softmax", "Activations", "On-policy distillation", "On-policy learning",
        "Speculative decoding", "Prefill and decode", "KV cache", "BF16 and FP8", "JEPA", "Autoregressive model",
        "State space model", "Flow matching", "Autoencoder", "Latent", "Contrastive learning", "World action model",
        "VLA", "Optimizer", "Hyperparameter", "Sparsity", "Attention", "Transformer", "GPU kernel",
        "Formal verification", "Supervised fine-tuning", "Reward model", "RLHF", "Reinforcement learning",
        "Imitation learning", "Sim-to-real", "Continual learning", "Recursive self-improvement", "LoRA", "Pruning",
        "Quantization", "Mixture of Experts", "Test-time compute", "Training-free method", "In-context learning",
        "Self-supervised learning", "Zero-shot / few-shot", "Pre-training", "Post-training", "Fine-tuning",
        "Tokenizer", "Checkpoint", "Generalisation", "Synthetic data", "Reranker", "LLM-as-a-judge", "Closed-loop",
        "Rack-scale system", "HBM", "Silicon photonics", "Interconnect", "RISC-V", "Qubit",
        "Post-quantum cryptography", "ASIC", "FLOPs", "TPU", "NPU", "CUDA", "Frozen model", "Dense model",
        "Scaling laws", "Time-series foundation model", "VLM", "Reasoning trace", "Embodied AI", "Long-horizon task",
        "Interpretability", "Distillation", "Embedding", "Diffusion model", "World model", "Vector database",
        "Agent harness", "Orchestration", "Grounding", "Model routing", "Knowledge graph", "MCP", "RAG",
        "Context window", "Prompt injection", "Red teaming", "Acquihire", "Hyperscaler"]
WEEK_WORD_STORIES = 2


# Everyday words a reader still needs some background for: Medium, not Easy, on their pages (owner, 18 Dec 2026).
MEDIUM = {"Small language model", "Foundation model", "Frontier model", "Multimodal", "Reasoning model",
          "Decision model", "Parameters", "Token", "Open-weight model", "Neural network", "Deep learning",
          "Physical AI", "API", "Inference", "OCR", "Multi-turn", "Self-improving agent", "Full-duplex voice model",
          "Speech-to-speech model", "Model Hardware Standard", "Human-in-the-loop", "Recommender system",
          "Alignment", "SynthID", "Compute", "Sovereign AI", "AI accelerator", "Neocloud", "Grid connection",
          "Behind the meter", "On-premises", "General-purpose AI", "High-risk AI", "Code of practice", "Preemption",
          "NIST", "ISO/IEC standard", "Data sovereignty", "ARR", "PBC", "MoU", "State of the art", "arXiv",
          "Preprint", "Chain of thought", "CSET and METR", "Protein structure prediction", "Cloud AI platforms"}


LEVELS = ("Easy", "Medium", "Hard")  # each shaded on the site: pale, light and mid blue, black text (pages.css .lv)


def difficulty(e: dict) -> str:
    """A word's tag on its own page (owner, 18 Dec 2026): Hard if on HARD, Medium if Technical or on MEDIUM, else Easy."""
    return "Hard" if e["term"] in HARD else "Medium" if e["level"] == "Technical" or e["term"] in MEDIUM else "Easy"

# "How it works" on a word's own page (glossary/<id>/), under its meaning: steps, one example a reader can picture,
# and why it matters, in plain words; our own writing, approved by the owner (24 Nov 2026), for the words people
# search most. `head` only where "How <word> works" doesn't read right. Not in glossary.json: the pages only.
EXPLAIN: dict[str, dict] = {
    "rag": {
        "steps": ["You ask a question.",
                  "The system searches a set of documents (company files, a website, a database) for the parts that match.",
                  "The AI writes its answer from those parts and can point to where each fact came from."],
        "example": "A bank's help chatbot answers “what's the fee for an international transfer?” by finding the "
                   "bank's current fee page, not by guessing.",
        "why": "It cuts made-up answers and lets an AI use private or recent information it was never trained on."},
    "ai-agent": {
        "head": "How an AI agent works",
        "steps": ["You give it a goal.",
                  "It plans steps and uses tools: a browser, files, code, email.",
                  "After each step it checks the result and decides what to do next, until the task is done or it needs you."],
        "example": "Asked to “find three flights under £300 and put them in a table,” it searches airline sites, "
                   "compares prices and fills in the table.",
        "why": "It moves AI from giving advice to doing work, which also raises the stakes when it makes a mistake."},
    "llama": {
        "steps": ["Meta trains the models.",
                  "It publishes the weights, the model's learned numbers.",
                  "Developers run them on their own computers or servers and adapt them for their own uses, under Meta's licence."],
        "example": "A hospital could run a Llama model on its own servers so patient notes never leave the building.",
        "why": "Open-weight models let companies and researchers build AI without renting it from one provider."},
    "inference": {
        "steps": ["Training happens once: the model learns from huge amounts of data.",
                  "Inference happens every time someone uses it.",
                  "Each answer needs computing power, so millions of users mean millions of these runs."],
        "example": "Every message you send a chatbot is one inference.",
        "why": "Inference is most of AI's everyday running cost, which is why companies race to make it faster and cheaper."},
    "api": {
        "head": "How an API works",
        "steps": ["A developer's app sends a request, for example some text and a question.",
                  "The AI company's model processes it.",
                  "The answer comes back to the app, and the developer pays for how much text went in and out."],
        "example": "A travel app adds a “plan my trip” button that sends your request to an AI model through its API "
                   "and shows you the reply.",
        "why": "APIs are how most apps get AI features without building their own models."},
    "hugging-face": {
        "steps": ["Labs and developers upload models and data.",
                  "Anyone can browse, download or try them in the browser.",
                  "Each model has a page explaining what it does and its licence."],
        "example": "A developer looking for a model that translates Hindi to English can compare several options there "
                   "and download one in minutes.",
        "why": "It is where many open models first appear, so it shows what the open AI community is building."},
}

ENTRIES: list[dict] = [{"id": _key(t), "term": t, "group": g, "def": d, "match": m, "case": cs, "search": SEARCH.get(t, t),
            "added": ADDED.get(t, LAUNCH).isoformat(), "level": "Technical" if t in TECHNICAL else "Everyday"}
           for t, g, d, m, cs in _ENTRIES]


def _pattern(e: dict) -> re.Pattern:
    return re.compile(r"(?<!\w)(?:" + "|".join(e["match"]) + r")(?![\w])", 0 if e["case"] else re.I)


_PATTERNS = {e["id"]: _pattern(e) for e in ENTRIES}


def terms_in(text: str) -> list[str]:
    """The glossary entries a piece of text mentions, in glossary order."""
    return [e["id"] for e in ENTRIES if _PATTERNS[e["id"]].search(text or "")]


def mentions(entry_id: str, text: str) -> bool:
    return bool(_PATTERNS[entry_id].search(text or ""))


# The daily email's word of the day: every entry in turn, in an order that mixes the groups, one a day from
# ROTATION_START, so no word comes back for len(ENTRIES) days. Nothing to store, the same word for every reader.
ROTATION_START = date(2026, 9, 29)


def word_of_the_day(day: date, among: set[str] | None = None) -> dict:
    """The rotation's word for a day, among these entry ids (all by default); the daily email uses it, among its
    specialist words, when the day's stories use none."""
    order = sorted((e for e in ENTRIES if among is None or e["id"] in among),
                   key=lambda e: hashlib.sha256(e["id"].encode()).hexdigest())
    return order[(day - ROTATION_START).days % len(order)]


def payload(cards: list[dict], today: date | None = None, days: int = 7) -> dict:
    """glossary.json: every entry, plus how many of the last `days` days' cards mention each (for "In the news")
    and whether it is new (added in the last NEW_DAYS days)."""
    today = today or date.today()
    since = (today - timedelta(days=days)).isoformat()
    seen: Counter[str] = Counter()
    for c in cards:
        if (c.get("date") or "") >= since:
            seen.update(terms_in(f"{c.get('title') or ''} {c.get('summary') or ''}"))
    new_since = (today - timedelta(days=NEW_DAYS)).isoformat()
    return {"groups": GROUPS, "days": days, "levels": ["Everyday", "Technical"],
            "hard": [_key(t) for t in HARD], "weekWordStories": WEEK_WORD_STORIES,
            "entries": [{**e, "recent": seen.get(e["id"], 0),
                         "new": LAUNCH.isoformat() < e["added"] and e["added"] >= new_since} for e in ENTRIES]}


# candidates(): what the glossary may still need, found as AI stories write such words: acronyms and names with
# capitals inside (KV, SynthID), hyphenated words (long-horizon) and phrases ending in a technical noun (world action
# model). Counted once per story (its other outlets too); only those in 2+ stories from 3+ outlets, so one paper's
# coinage, one launch or one outlet's habit stays out.
CANDIDATE_OUTLETS, CANDIDATE_DAYS = 3, 45
_HEAD = (r"(?:model|models|learning|attention|agents?|inference|training|tuning|decoding|benchmarks?|architecture|"
         r"distillation|alignment|reasoning|retrieval|embeddings?|quantization|tokens?|window|cache|networks?|"
         r"transformers?|diffusion|optimization|sampling|memory|protocol|evals?|interpretability|hallucinations?)")
_PHRASE = re.compile(rf"\b((?:[a-z][a-z0-9]+(?:-[a-z0-9]+)* )?[a-z][a-z0-9]+(?:-[a-z0-9]+)* {_HEAD})\b")
_HYPHEN = re.compile(r"(?<![\w-])([A-Za-z][a-z]+(?:-[A-Za-z][a-z]+){1,3})(?![\w-])")
_ACRONYM = re.compile(r"(?<![\w.-])([A-Z][A-Za-z0-9]*[A-Z][A-Za-z0-9]*)(?![\w-])")
# Not glossary words: plain words before a phrase, everyday hyphenated words, common acronyms and names
_PLAIN = set("a an the new its their our his her this that these those latest first open large ai own more most best "
             "top major leading key next other such based using via generative frontier small big real global agentic "
             "smarter better faster single multiple many several some any every each powerful advanced custom native "
             "popular enterprise one two three".split())
_JOINS = {"and", "or", "of", "for", "to", "with", "in", "on", "by", "as", "at", "from", "face"}  # "Hugging Face text model"
_EVERYDAY = re.compile(r"^(?:ai-.*|.*-(?:old|based|powered|driven|enabled|ready|native|focused|related|friendly|backed|"
                       r"owned|led|made|wide|level|scale|quality|term|time|world|purpose|performance|grade|class|step|"
                       r"source|sources|house|on|in|up|out|off|founder|founders|being|design|way|year|day|week|month)|"
                       r"co-.*|re-.*|non-.*|anti-.*|pre-.*|post-.*|multi-(?:billion|million|year|cloud)|"
                       r"high-.*|low-.*|well-.*|state-of-the-art|end-to-end|hands-.*|follow-up|start-up|"
                       r"t-shirt|e-mail|e-commerce|x-ray|mid-.*|on-device|open-sources?|open-sourced|cutting-edge|"
                       r"long-(?:form|running|standing|awaited)|full-stack|next-gen|machine-translated)$")
_ACRONYM_SKIP = {"AI", "US", "UK", "EU", "UN", "CEO", "CFO", "CTO", "COO", "VP", "IT", "PC", "TV", "OS", "UI", "UX",
                 "PDF", "URL", "ID", "HR", "PR", "QA", "CNN", "CNBC", "WIRED", "FBI", "FTC", "FAA", "FDA", "SEC", "DOJ",
                 "DOD", "DoD", "UAE", "MIT", "LLC", "IBM", "AMD", "AWS", "NVIDIA", "HPE", "HP", "II", "III", "IV", "OR",
                 "GO", "UP", "DATA", "JSON", "CLI", "MW", "GW", "TWh", "GWh", "MWh", "KW", "kW", "USD", "GDP", "NASDAQ",
                 "NYSE", "ICYMI", "FAQ", "ROI", "B2B", "SaaS", "IoT", "SME", "NGO", "ICT", "DNA", "RGB", "FX", "TL",
                 "DR", "PhD", "MSc", "OpenAI", "ChatGPT", "GitHub", "DeepMind", "WhatsApp", "YouTube", "LinkedIn",
                 "TikTok", "iPhone", "iOS", "macOS", "SpaceX", "PyTorch"}


def _names() -> set[str]:
    """Company and product names (data/brands.json, the site's brand icons) and the outlets we read, in lower case:
    not words to explain."""
    import json
    from pathlib import Path
    from .sources import SOURCES
    names = {s["name"].lower() for s in SOURCES}
    try:
        names |= {b["title"].lower() for b in json.loads(
            (Path(__file__).resolve().parent.parent / "data" / "brands.json").read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        pass
    return names


_NAME = re.compile("|".join(f"(?:{_PATTERNS[e['id']].pattern})" for e in ENTRIES if e["group"] == "Names"), re.I)


REPO = "https://github.com/shru14/ai-pulse"


def note(new: list[dict], branch: str) -> tuple[str, str, str]:
    """(subject, text, html) of the project inbox's note: the words a glossary/<day> branch adds, a row each (word,
    group, meaning), and how to publish them (they go live only once approved)."""
    from html import escape
    n = len(new)
    subject = f"Pulse Central glossary: {n} new word{'s' if n > 1 else ''} to approve"
    lead = f"Drafted today on the branch {branch}, not on the site yet:"
    tail = f"To publish them, tell Claude: merge {branch}. To change one, say which. Changes: {REPO}/compare/main...{branch}"
    text = [lead, ""] + [f"{e['term']} ({e['group']})\n  {e['def']}\n" for e in new] + [tail]
    cell = 'style="padding:8px 10px;border-bottom:1px solid #e3e5e8;vertical-align:top;font-size:14px"'
    html = ('<!doctype html><html><body style="margin:0;padding:16px;font-family:Arial,Helvetica,sans-serif;color:#1a1a1a">'
            f'<p style="font-size:15px">{escape(lead)}</p>'
            '<table cellpadding="0" cellspacing="0" style="border-collapse:collapse;width:100%;max-width:680px">'
            + '<tr>' + "".join(f'<th align="left" {cell}>{h}</th>' for h in ("Word", "Group", "Meaning")) + '</tr>'
            + "".join(f'<tr><td {cell}><b>{escape(e["term"])}</b></td><td {cell}>{escape(e["group"])}</td>'
                      f'<td {cell}>{escape(e["def"])}</td></tr>' for e in new)
            + f'</table><p style="font-size:13px;color:#5f6368">To publish them, tell Claude: merge {escape(branch)}. '
            f'To change one, say which. <a href="{REPO}/compare/main...{escape(branch)}" style="color:#1a4fd6">See the changes</a></p>'
            '</body></html>')
    return subject, "\n".join(text), html


def candidates(cards: list[dict], today: date | None = None, top: int = 30) -> list[dict]:
    """Words recent stories use that no entry explains, most outlets first: {"word", "stories", "outlets",
    "examples" (up to two headlines)}. To write up by hand; nothing here reaches the site."""
    since = ((today or date.today()) - timedelta(days=CANDIDATE_DAYS)).isoformat()
    names = _names()
    found: dict[str, dict] = {}
    for c in cards:
        if (c.get("date") or "") < since:
            continue
        title = (c.get("title") or "").strip()
        text = f"{title} {c.get('summary') or ''}"
        words = set()
        for m in _PHRASE.finditer(text.lower()):
            w = m.group(1).split()
            while w and w[0] in _PLAIN:
                w = w[1:]
            if len(w) >= 2 and not _JOINS & set(w):
                words.add(" ".join(w[:-1] + [w[-1][:-1] if w[-1].endswith("s") else w[-1]]))  # one key for "models"
        words |= {m.group(1).lower() for m in _HYPHEN.finditer(text) if not _EVERYDAY.match(m.group(1).lower())}
        for m in _ACRONYM.finditer(text):
            a = m.group(1)
            near = text[max(0, m.start() - 30):m.end() + 30]
            if (len(a) <= 12 and a not in _ACRONYM_SKIP and a.rstrip("s") not in _ACRONYM_SKIP
                    and not re.fullmatch(r"[A-Z]{1,2}\d+(?:\.\d+)?|[A-Z]\d[A-Z]?\d?", a)  # V4, K3, H100: versions
                    and len(re.findall(r"\b[A-Z]{3,}\b", near)) < 3):  # a headline in capitals ("KUALA LUMPUR")
                words.add(a)
        for w in words:
            if (w.lower() in names or any(x in names or _NAME.fullmatch(x) for x in w.lower().split()[:-1])  # "Gemini model"
                    or any(p.search(w) for p in _PATTERNS.values())):
                continue
            f = found.setdefault(w.lower(), {"word": w, "stories": 0, "outlets": set(), "examples": []})
            f["stories"] += 1
            f["outlets"] |= {c.get("source") or ""} | {x.get("source") or "" for x in c.get("also") or []}
            if len(f["examples"]) < 2 and title not in f["examples"]:
                f["examples"].append(title)
    out = [{**f, "outlets": len(f["outlets"])} for f in found.values()
           if len(f["outlets"]) >= CANDIDATE_OUTLETS and f["stories"] >= 2]
    return sorted(out, key=lambda f: (-f["outlets"], -f["stories"], f["word"].lower()))[:top]
