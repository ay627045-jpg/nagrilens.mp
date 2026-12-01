"""Hindi, English, and Hinglish language detection and text normalization."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Dict


_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_ALPHA_RE = re.compile(r"[A-Za-z]")
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Common Hinglish lexical markers (romanized Hindi words frequent in CM Helpline 181)
_HINGLISH_LEXICON: frozenset[str] = frozenset(
    {
        "paani",
        "pani",
        "bijli",
        "bijlee",
        "sadak",
        "nali",
        "kachra",
        "shikayat",
        "samasya",
        "nahi",
        "nhi",
        "hai",
        "hain",
        "ho",
        "raha",
        "rahi",
        "rahe",
        "gaya",
        "gayi",
        "karwa",
        "karwayein",
        "karo",
        "karein",
        "din",
        "se",
        "mein",
        "me",
        "par",
        "pe",
        "aur",
        "ki",
        "ka",
        "ke",
        "ko",
        "hamare",
        "hamara",
        "mera",
        "meri",
        "aaj",
        "abhi",
        "tak",
        "bahut",
        "zyada",
        "kam",
        "kharab",
        "toot",
        "toota",
        "band",
        "chalu",
        "ganda",
        "badboo",
        "gaon",
        "basti",
        "dukaan",
        "gehun",
        "chawal",
        "dawai",
        "dawaiyan",
        "ilaj",
        "gaddha",
        "gaddhe",
        "khoda",
        "khodi",
        "khambha",
        "khambhe",
        "pareshan",
        "jaldi",
        "kripa",
        "pichhle",
        "baar",
        "jabki",
        "bolta",
        "atke",
        "atka",
        "ruka",
        "bhejo",
        "bhej",
    }
)

# Normalize frequent Hinglish spelling variants to canonical forms for downstream matching
_HINGLISH_CANONICAL_MAP: Dict[str, str] = {
    "paani": "pani",
    "bijlee": "bijli",
    "nhi": "nahi",
    "naheen": "nahi",
    "shikayt": "shikayat",
    "samasyaa": "samasya",
    "kharaab": "kharab",
    "hand pump": "handpump",
    "hand-pump": "handpump",
    "e-kyc": "ekyc",
    "e kyc": "ekyc",
    "street light": "streetlight",
    "street lights": "streetlight",
    "nal-jal": "nal jal",
    "water pipe": "pipeline",
    "pipe line": "pipeline",
    "naali": "nali",
    "gaddhe": "gaddha",
    "toota": "toot",
    "dawaiyan": "dawai",
    "dawa": "dawai",
    "mob": "mobile",
    "pichhle": "pichle",
    "nirakaran": "nirakaran",
    "jhootha": "jhoota",
}

_PHRASE_NORM_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in sorted(_HINGLISH_CANONICAL_MAP, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

# Bilingual domain keyword bridge so Devanagari and EN/Hinglish share semantic anchors
_DEVA_ANCHOR_BRIDGE: Dict[str, str] = {
    "हैंडपंप": "handpump",
    "सिलेंडर": "cylinder",
    "पाइपलाइन": "pipeline",
    "पाइप": "pipe",
    "पानी": "pani water",
    "ट्रांसफार्मर": "transformer",
    "बिजली": "bijli electricity",
    "वोल्टेज": "voltage",
    "लाइनमैन": "lineman",
    "नाली": "nali drain",
    "नाले": "nali drain",
    "पुलिया": "culvert",
    "सीवर": "sewage",
    "राशन": "ration",
    "ई-केवाईसी": "ekyc",
    "पोर्टल": "portal",
    "सर्वर": "server",
    "सड़क": "road",
    "गड्ढे": "pothole",
    "डॉक्टर": "doctor",
    "दवा": "medicine",
    "फोन": "phone",
    "फर्जी": "fake",
    "पीएचईडी": "phed",
    "पीडब्ल्यूडी": "pwd",
    "तालमेल": "coordination",
}


@dataclass(frozen=True)
class PreprocessedText:
    """Result of language detection and normalization on redacted grievance text."""

    language: str
    normalized_text: str


def detect_language(text: str) -> str:
    """Detect whether text is Hindi ('hi'), Hinglish ('hinglish'), or English ('en').

    Uses Devanagari vs. Latin script ratios combined with a curated Hinglish lexicon.
    """
    if not text or not text.strip():
        return "en"

    devanagari_chars = len(_DEVANAGARI_RE.findall(text))
    latin_chars = len(_LATIN_ALPHA_RE.findall(text))
    total_alpha = devanagari_chars + latin_chars

    if total_alpha == 0:
        return "en"

    dev_ratio = devanagari_chars / total_alpha
    if dev_ratio >= 0.45:
        return "hi"
    if dev_ratio >= 0.10:
        return "hinglish"

    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    if not tokens:
        return "en"
    hinglish_hits = sum(1 for t in tokens if t in _HINGLISH_LEXICON)
    if hinglish_hits >= 2 or (len(tokens) > 0 and (hinglish_hits / len(tokens)) >= 0.15):
        return "hinglish"
    return "en"


def normalize_text(text: str) -> str:
    """Normalize Unicode (NFC), Devanagari digits, Hinglish variants, and punctuation."""
    if not text:
        return ""

    # Preserve redaction placeholder tokens cleanly while normalizing text
    s = unicodedata.normalize("NFC", text).translate(_DEVANAGARI_DIGITS)
    s = s.replace("\u200d", "").replace("\u200c", "")
    s = s.lower()

    # Restore uppercase redaction tokens so downstream filters recognize them
    for tok in ("[phone]", "[aadhaar]", "[name]", "[address]"):
        s = s.replace(tok, tok.upper())

    s = _PHRASE_NORM_RE.sub(lambda m: _HINGLISH_CANONICAL_MAP[m.group(0).lower()], s)
    # Preserve redaction tags before punctuation cleanup, then append cross-lingual anchors
    s = re.sub(r"[^\w\s\[\]\u0900-\u097F\-]", " ", s)
    anchors = [eng for hi_kw, eng in _DEVA_ANCHOR_BRIDGE.items() if hi_kw in s]
    if anchors:
        s = f"{s} {' '.join(anchors)}"
    s = re.sub(r"\s+", " ", s).strip()
    return s


def preprocess_text(text: str) -> PreprocessedText:
    """Detect language and produce normalized text from a redacted grievance string."""
    lang = detect_language(text)
    norm = normalize_text(text)
    return PreprocessedText(language=lang, normalized_text=norm)
