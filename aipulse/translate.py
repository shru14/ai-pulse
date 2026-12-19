"""English versions of non-English official records (Brazil's bill summaries, China's regulation titles), made offline.

The translation runs on this machine (or the GitHub runner): an OPUS-MT model (Tiedemann & Thottingal,
University of Helsinki, CC BY 4.0) as packaged by Argos Translate, loaded with CTranslate2 and
SentencePiece. No API is called and nothing is billed. The model file (~66 MB) is downloaded once into
data/translate-models/. Each text is translated once and kept in the database (table `translations`).

It's optional: without the two libraries (`pip install ctranslate2 sentencepiece`) or the model, the
records keep their original language and everything else works as before.
"""

from __future__ import annotations

import html
import logging
import hashlib
import json
import io
import re
import zipfile
from pathlib import Path

from . import config, feeds

logger = logging.getLogger(__name__)

MODELS = {"pt": "https://argos-net.com/v1/translate-pt_en-1_9.argosmodel",
          "zh": "https://argos-net.com/v1/translate-zh_en-1_9.argosmodel",
          "ja": "https://argos-net.com/v1/translate-ja_en-1_1.argosmodel",
          "vi": "https://argos-net.com/v1/translate-vi_en-1_9.argosmodel",
          "de": "https://argos-net.com/v1/translate-de_en-1_3.argosmodel",
          "nb": "https://argos-net.com/v1/translate-nb_en-1_9.argosmodel",  # Norway's Storting records
          # for news in other languages (see detect): downloaded only when a story in that language appears
          "es": "https://argos-net.com/v1/translate-es_en-1_0.argosmodel",  # 1.9 uses another tokenizer
          "fr": "https://argos-net.com/v1/translate-fr_en-1_9.argosmodel",
          "ko": "https://argos-net.com/v1/translate-ko_en-1_1.argosmodel",
          "ru": "https://argos-net.com/v1/translate-ru_en-1_9.argosmodel",
          "ar": "https://argos-net.com/v1/translate-ar_en-1_0.argosmodel"}
LANGUAGE_NAMES = {"pt": "Portuguese", "zh": "Chinese", "ja": "Japanese", "vi": "Vietnamese", "de": "German",
                  "es": "Spanish", "fr": "French", "ko": "Korean", "ru": "Russian", "ar": "Arabic",
                  "nb": "Norwegian"}
VERSION = "2"  # part of each stored translation's key: bump it when the term fixes below change

# Fixed terms, per language. BEFORE replaces a phrase in the original that the model mistranslates (only
# where mixing in English doesn't confuse it); AFTER corrects the model's English to the standard term in
# the English versions governments use ("办法" is "Measures", "意见" is "Opinions", "智能体" is "AI agents").
BEFORE = {"zh": [("“人工智能+”", "“AI+”"), ("人工智能+", "AI+")],
          "vi": [("Trí tuệ nhân tạo", "AI"), ("trí tuệ nhân tạo", "AI")]}  # else "manic intelligence"
AFTER = {"nb": [(re.compile(r"\bKIC?\b"), "AI")],  # "KI" (kunstig intelligens), which the model leaves or mangles
         "es": [(re.compile(r"\bIA\b"), "AI"), (re.compile(r"\ban ex-?fascal\b"), "a former prosecutor"),
                (re.compile(r"\bex-?fascal\b"), "former prosecutor")],  # "exfiscal"
         "pt": [(re.compile(r"\bIA\b"), "AI")],  # "agentes de IA" -> "IA agents"
         "zh": [(re.compile(p), r) for p, r in (
    (r"^Circular on the issuance of (the )?", "Notice on issuing the "),
    (r"\b[Ii]nterim (approach|method)(es|s)? (to|for) (the )?management of\b", "Interim Measures for the Administration of"),
    (r"\b[Ii]nterim (approach|method)(es|s)?\b", "Interim Measures"),
    (r"\b(approach|method)(es|s)?(?=[”\"]?$)", "Measures"), (r"\bManual for\b", "Measures for"),
    (r"^Views of\b", "Opinions of"), (r"\b[Ii]mplementation (advice|views)\b", "Implementing Opinions"),
    (r"\bgenerated artificial intelligence\b", "generative artificial intelligence"),
    (r"\b(smart|intelligent) bodies\b", "AI agents"), (r"\bhumanized\b", "human-like"),
    (r"“AI\+” (operation|initiative|campaign)", "“AI+” Action"), (r"\bMarking of\b", "Labelling of"))],
         "vi": [(re.compile(p), r) for p, r in (
    (r"^(The )?AI (Law|Act)\.?$", "Law on Artificial Intelligence"),
    (r"\b(the )?AI's laws?\b|\b(the )?AI (Law|Act)\b", "the Law on Artificial Intelligence"),
    (r"^The (resolution|decree) (stipulates|regulations) detail(s|ed)? (of )?(a number of |some of )(things |articles )?(of )?",
     "Decree detailing some articles of "), (r"\b(Application|Use) AI\b", r"\1 of AI"))]}
MODEL_DIR = Path(__file__).resolve().parent.parent / "data" / "translate-models"

SCHEMA = """
CREATE TABLE IF NOT EXISTS translations (
    key  TEXT PRIMARY KEY,   -- language + hash of the original text
    lang TEXT NOT NULL,
    text TEXT NOT NULL       -- the English version
);
"""

# The model tends to start legal summaries with a subject ("It amends ..."); official English style doesn't.
_OPENERS = [(re.compile(p, re.I), r) for p, r in (
    (r"^It has on\b", "Provides for"), (r"^It provides (on|for|about)\b", "Provides for"),
    (r"^It deals with\b", "Provides for"), (r"^It (amends|alters|changes)\b", "Amends"),
    (r"^It (establishes|institutes)\b", "Establishes"), (r"^It\s+(\w)", r"\1"))]

_loaded: dict[str, tuple | None] = {}


def _key(lang: str, text: str) -> str:
    return f"{lang}:{VERSION}:{hashlib.sha1(text.encode('utf-8')).hexdigest()}"


def _installed(lang: str) -> Path | None:
    """The unpacked model for `lang` -> English (packages name their folder differently, so go by metadata)."""
    for meta in MODEL_DIR.glob("*/metadata.json"):
        try:
            m = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:  # a half-unpacked or damaged model folder
            logger.debug("model metadata not read: %s: %s", meta, exc)
            continue
        if (m.get("from_code") == lang and m.get("to_code") == "en" and (meta.parent / "model" / "model.bin").exists()
                and (meta.parent / "sentencepiece.model").exists()):  # a package with another tokenizer can't be used
            return meta.parent
    return None


def _model(lang: str):
    """(translator, tokenizer) for `lang` -> English, downloading the model once; None if unavailable."""
    if lang in _loaded:
        return _loaded[lang]
    if config.offline():  # tests: stored translations only
        return None
    try:
        import ctranslate2
        import sentencepiece
    except ImportError:
        _loaded[lang] = None
        return None
    url = MODELS.get(lang)
    if not url:
        _loaded[lang] = None
        return None
    folder = _installed(lang)
    if not folder:
        try:
            data = feeds.fetch(url, timeout=300)
        except Exception as exc:  # that language stays untranslated this run; tried again next run
            logger.warning("%s translation model not downloaded: %s", lang, exc)
            _loaded[lang] = None
            return None
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        zipfile.ZipFile(io.BytesIO(data)).extractall(MODEL_DIR)
        folder = _installed(lang)
        if not folder:
            _loaded[lang] = None
            return None
    _loaded[lang] = (ctranslate2.Translator(str(folder / "model"), device="cpu"),
                     sentencepiece.SentencePieceProcessor(model_file=str(folder / "sentencepiece.model")))
    return _loaded[lang]


def tidy(text: str) -> str:
    """The model's raw output as a clean English sentence."""
    text = re.sub(r"\s+", " ", text.replace("▁", " ")).strip()
    # "e dá outras providências", the closing formula of Brazilian bill summaries
    text = re.sub(r"\b(gives|makes|takes) other (measures|provisions|arrangements)\b", "makes other provisions", text)
    for pattern, repl in _OPENERS:
        new = pattern.sub(repl, text, count=1)
        if new != text:
            text = new
            break
    return text[:1].upper() + text[1:]


def plain(text: str) -> str:
    """`text` with HTML codes the model sometimes writes ("Government &apos; s", "R &amp; D") turned back into
    characters, and the apostrophe the tokenizer spaced out put back ("Government's", "years' imprisonment")."""
    if "&" not in text:
        return text
    text = html.unescape(text)
    text = re.sub(r"(\w) ' ?s\b", r"\1's", text)
    return re.sub(r"(\ws) '(?= )", r"\1'", text)


def _before(lang: str, text: str) -> str:
    for old, new in BEFORE.get(lang, []):
        text = text.replace(old, new)
    return text


def _after(lang: str, text: str) -> str:
    for pattern, repl in AFTER.get(lang, []):
        text = pattern.sub(repl, text)
    return text


def connect(conn) -> None:
    conn.executescript(SCHEMA)


def english(conn, lang: str, texts: list[str]) -> dict[str, str]:
    """English versions of `texts` (original -> English): from the database, translating the new ones.
    Texts that can't be translated (no model) are left out."""
    connect(conn)
    out, todo = {}, []
    for t in dict.fromkeys(t for t in texts if t):
        row = conn.execute("SELECT text FROM translations WHERE key = ?", (_key(lang, t),)).fetchone()
        if row:
            out[t] = plain(row[0])
        else:
            todo.append(t)
    model = _model(lang) if todo else None
    if model:
        translator, sp = model
        for i in range(0, len(todo), 16):
            batch = todo[i:i + 16]
            # disable_unk: the model picks a real word where it would write "<unk>" ("Syn<unk> Dataset")
            results = translator.translate_batch([sp.encode(_before(lang, t), out_type=str) for t in batch],
                                                 beam_size=2, max_decoding_length=400, disable_unk=True)
            for src, r in zip(batch, results):
                out[src] = _after(lang, plain(tidy("".join(r.hypotheses[0]))))
                conn.execute("INSERT OR REPLACE INTO translations VALUES (?, ?, ?)", (_key(lang, src), lang, out[src]))
            conn.commit()
    return out


# Which language a headline or summary is in, when it isn't English: by script (a quarter of its letters or more,
# so an English story naming "賴清德" stays English), else by the short words only that language uses.
_SCRIPTS = [("ja", re.compile(r"[぀-ヿ]")), ("ko", re.compile(r"[가-힯]")),
            ("zh", re.compile(r"[㐀-鿿]")), ("ru", re.compile(r"[Ѐ-ӿ]")),
            ("ar", re.compile(r"[؀-ۿ]"))]
_VIETNAMESE = re.compile(r"[ơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹđ]", re.I)
_WORDS = {"es": set("de la el los las del que por para con una como más pero sus este esta también sobre entre desde".split()),
          "fr": set("de la le les des est pour dans une sur pas qui aux du par avec sont cette nous vous leur plus".split()),
          "pt": set("de da os das dos em um uma para com não que ao na no são mais pela pelo sobre também como".split()),
          "de": set("der die das und ist mit für von zu auf den im ein eine nicht sich dem bei wird werden".split())}
_ENGLISH = set("the a an of and to in for on with is are from by at as how what why this that it be will has have "
               "was its our we you new can not more".split())


_SHARED = {"a"} | set().union(*_WORDS.values())  # short words other languages use as well


def reads_english(text: str) -> bool:
    """Whether a text has English's common words (a short headline whose own language detect() can't tell)."""
    words = re.findall(r"[a-z]{1,}", (text or "").lower())
    # "a" is Spanish and Portuguese too ("Nvidia contrata a un exfiscal ..."): it doesn't make a headline English
    return sum(w in _ENGLISH and w not in _SHARED for w in words) >= max(1, len(words) // 6)


def detect(text: str) -> str | None:
    """The language code of `text` when it's one we can recognise and it isn't English; None otherwise."""
    letters = re.findall(r"[^\W\d_]", text or "")
    if not letters:
        return None
    for lang, script in _SCRIPTS:
        if len(script.findall(text)) >= len(letters) / 4:
            # Chinese characters appear in Japanese too: kana decide (checked first)
            return lang
    if len(_VIETNAMESE.findall(text)) >= 3:
        return "vi"
    words = re.findall(r"[a-zà-öø-ÿ]{2,}", text.lower())
    if len(words) < 4:
        return None
    english = sum(w in _ENGLISH for w in words)
    lang, hits = max(((code, sum(w in vocab for w in words)) for code, vocab in _WORDS.items()), key=lambda x: x[1])
    return lang if hits >= 2 and hits > 2 * english else None


def cached(conn, lang: str, text: str) -> str | None:
    """The stored English version of `text`, if there is one (no translating)."""
    connect(conn)
    row = conn.execute("SELECT text FROM translations WHERE key = ?", (_key(lang, text),)).fetchone()
    return plain(row[0]) if row else None
