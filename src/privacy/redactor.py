"""PII redaction module for English, Hindi (Devanagari), and Hinglish grievance texts.

Redacts phone numbers, Aadhaar-like 12-digit numbers, person names, and street/house
addresses before any NLP processing or database persistence.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Dict


PHONE_TOKEN = "[PHONE]"
AADHAAR_TOKEN = "[AADHAAR]"
NAME_TOKEN = "[NAME]"
ADDRESS_TOKEN = "[ADDRESS]"
EMAIL_TOKEN = "[EMAIL]"
ID_TOKEN = "[ID]"

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")

_SAMAGRA_RE = re.compile(
    r"(?:samagra(?:\s+id)?|समग्र(?:\s*(?:आईडी|id))?|family\s+id)\s*[:#\-]?\s*[0-9०-९]{8,9}\b",
    re.IGNORECASE,
)

# 1. Explicit prefixed Indian mobile numbers (+91 / 91- / 0) - matched before Aadhaar
_PREFIXED_MOBILE_RE = re.compile(
    r"(?<![\d०-९A-Za-z])"
    r"(?:\+?91[\s.\-]?|0)"
    r"[6-9६-९](?:[\s.\-]?[0-9०-९]){9}"
    r"(?![\d०-९A-Za-z])"
)

# 2. Aadhaar-like 12-digit identifiers (spaced, dashed, or continuous)
_AADHAAR_RE = re.compile(
    r"(?<![\d०-९A-Za-z\-])"
    r"(?:[0-9०-९]{4}[\s\-]?[0-9०-९]{4}[\s\-]?[0-9०-९]{4})"
    r"(?![\d०-९A-Za-z\-])"
)

# 3. Standalone 10-digit Indian mobile numbers & STD landlines
_MOBILE_RE = re.compile(
    r"(?<![\d०-९A-Za-z])"
    r"[6-9६-९](?:[\s.\-]?[0-9०-९]){9}"
    r"(?![\d०-९A-Za-z])"
)
_LANDLINE_RE = re.compile(
    r"(?<![\d०-९A-Za-z])"
    r"0[1-9१-९][0-9०-९]{1,3}[\s\-][0-9०-९]{6,8}"
    r"(?![\d०-९A-Za-z])"
)

# 4. Addresses (street/house/colony/PIN) while preserving aggregated Ward/Block/District
_ADDRESS_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:Address|Pata)\s*[:\-]\s*[^|\n;।]+?"
        r"(?=(?:\s*(?:,?\s*(?:Ward|Block|District|Phone|Mobile|Mob|Aadhaar|Email)\b|\n|$)))",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:पता|निवासी)\s*[:\-]?\s*[^|\n;।]+?"
        r"(?=(?:\s*(?:,?\s*(?:वार्ड|ब्लॉक|जिला|मोबाइल|फोन|आधार|Ward|Block)\b|[।\n]|$)))"
    ),
    re.compile(
        r"(?:\b(?:H\.?\s*No\.?|House\s*No\.?|Plot\s*No\.?|Flat\s*No\.?|Makan\s*(?:No\.?|Number)|Door\s*No\.?)"
        r"|मकान\s*(?:नं\.?|नंबर|संख्या)?)\s*[:#\-]?\s*[A-Za-z0-9०-९/\-]+"
        r"(?:\s*,\s*(?:(?!(?:Ward|Block|District|वार्ड|ब्लॉक|जिला)\b)[^,\n।;])+)?",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:\bGali\s*(?:No\.?)?|गली\s*(?:नं\.?|नंबर)?)\s*[:#\-]?\s*[A-Za-z0-9०-९/\-]+",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:Near|Behind|Opp\.?|Opposite)\s+[A-Za-z0-9\s\.\-]{2,45}?"
        r"(?:Mandir|Masjid|Temple|School|Colony|Nagar|Mohalla|Road|Marg|Chowk|Vihar)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:के\s+पास|के\s+सामने|मोहल्ला)\s+[^\s,।]+(?:\s+[^\s,।]+){0,3}"
    ),
    re.compile(
        r"\b(?:(?:(?!(?:in|at|on|of|from|near|the|our|my|water|road|power|issue|problem|ward|block|district)\b)[A-Za-z]{3,18})\s+){1,2}"
        r"(?:Colony|Nagar|Mohalla|Vihar|Enclave|Puram|Ganj|Basti)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:\bPIN(?:\s*Code)?|पिन\s*कोड)\s*[:\-]?\s*[1-9१-९][0-9०-९]{5}\b",
        re.IGNORECASE,
    ),
)

# 5. Person names (Hindi, English, Hinglish contextual patterns & honorifics)
_NAME_STOP_WORDS_EN = {
    "hai",
    "h",
    "hoon",
    "hu",
    "ji",
    "from",
    "of",
    "ka",
    "ki",
    "ke",
    "ko",
    "se",
    "in",
    "at",
    "on",
    "and",
    "phone",
    "mob",
    "mobile",
    "aadhaar",
    "aadhar",
    "address",
    "pata",
    "ward",
    "block",
    "district",
}
_NAME_STOP_WORDS_HI = {
    "है",
    "हैं",
    "हूँ",
    "जी",
    "का",
    "की",
    "के",
    "को",
    "से",
    "में",
    "पर",
    "और",
    "मोबाइल",
    "फोन",
    "आधार",
    "पता",
    "वार्ड",
    "ब्लॉक",
    "जिला",
}

_NAME_CONTEXT_EN_RE = re.compile(
    r"\b(?P<prefix>(?:my\s+name\s+is|mera\s+naam|naam|applicant(?:\s+name)?|"
    r"complainant(?:\s+name)?|caller(?:\s+name)?|contact(?:\s+person)?|"
    r"officer(?:\s+name)?|s/o|w/o|d/o|c/o))\s*(?:is|:|-|hai)?\s*"
    r"(?P<name>[A-Za-z]+(?:\s+[A-Za-z]+){0,3})",
    re.IGNORECASE,
)

_HONORIFIC_EN_RE = re.compile(
    r"\b(?P<prefix>(?:Shri|Smt\.?|Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Ku\.?))\s+"
    r"(?P<name>[A-Z][a-zA-Z]{1,20}(?:\s+[A-Z][a-zA-Z]{1,20}){0,2})"
)

_NAME_CONTEXT_HI_RE = re.compile(
    r"(?P<prefix>(?:मेरा\s+नाम|नाम|शिकायतकर्ता|आवेदक|अधिकारी|"
    r"(?:पिता|पति|पुत्र|पुत्री)\s*(?:श्री)?))\s*[:\-]?\s*"
    r"(?P<name>[\u0900-\u097F]+(?:\s+[\u0900-\u097F]+){0,3})"
)

_HONORIFIC_HI_RE = re.compile(
    r"(?P<prefix>(?:श्री|श्रीमती|सुश्री|डॉ\.?))\s+"
    r"(?P<name>[\u0900-\u097F]{2,20}(?:\s+[\u0900-\u097F]{2,20}){0,2})"
)

_FILED_BY_EN_RE = re.compile(
    r"\b(?P<prefix>(?:filed\s+by|submitted\s+by|reported\s+by|by\s+citizen))\s+"
    r"(?P<name>[A-Z][a-zA-Z]{1,20}(?:\s+[A-Z][a-zA-Z]{1,20}){0,2})"
)

_FILED_BY_HI_RE = re.compile(
    r"(?P<name>[\u0900-\u097F]{2,20}(?:\s+[\u0900-\u097F]{2,20}){0,2})\s+"
    r"(?P<suffix>द्वारा\s+(?:शिकायत|आवेदन))"
)


@dataclass(frozen=True)
class RedactionResult:
    """Output of PII redaction containing sanitized text, counts, and SHA-256 hash."""

    redacted_text: str
    counts: Dict[str, int]
    inputs_hash: str


def compute_inputs_hash(text: str) -> str:
    """Return SHA-256 hex digest for input provenance without retaining raw PII."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _trim_name_tokens(raw_name: str, stop_words: set[str]) -> str:
    """Trim trailing grammatical particles or field keywords from a candidate name span."""
    tokens = raw_name.split()
    kept: list[str] = []
    for tok in tokens:
        cleaned = tok.strip(".,;:!?।").lower()
        if cleaned in stop_words:
            break
        kept.append(tok)
    return " ".join(kept)


def _replace_name_match(match: re.Match[str], stop_words: set[str], counter: list[int]) -> str:
    prefix = match.group("prefix")
    raw_name = match.group("name")
    trimmed = _trim_name_tokens(raw_name, stop_words)
    if not trimmed:
        return match.group(0)
    counter[0] += 1
    remainder = raw_name[len(trimmed) :]
    sep = ": " if ":" in match.group(0) else " "
    return f"{prefix}{sep}{NAME_TOKEN}{remainder}"


def redact_text(text: str) -> RedactionResult:
    """Redact phone numbers, Aadhaar-like numbers, person names, and addresses from text.

    Args:
        text: Raw citizen grievance or resolution note in English, Hindi, or Hinglish.

    Returns:
        RedactionResult with sanitized text, per-entity replacement counts, and inputs_hash.
    """
    if not text:
        return RedactionResult(
            redacted_text="",
            counts={"phone": 0, "aadhaar": 0, "name": 0, "address": 0, "email": 0, "id": 0},
            inputs_hash=compute_inputs_hash(""),
        )

    inputs_hash = compute_inputs_hash(text)
    sanitized = text
    phone_count = 0
    aadhaar_count = 0
    address_count = 0

    def _count_sub(pattern: re.Pattern[str], token: str, s: str) -> tuple[str, int]:
        n = 0

        def _repl(_: re.Match[str]) -> str:
            nonlocal n
            n += 1
            return token

        return pattern.sub(_repl, s), n

    # Step 0: Email addresses and MP Samagra IDs
    sanitized, email_count = _count_sub(_EMAIL_RE, EMAIL_TOKEN, sanitized)
    sanitized, id_count = _count_sub(_SAMAGRA_RE, ID_TOKEN, sanitized)

    # Step 1: Prefixed +91/0 mobiles first so 12-digit 91XXXXXXXXXX isn't misread as Aadhaar
    sanitized, n1 = _count_sub(_PREFIXED_MOBILE_RE, PHONE_TOKEN, sanitized)
    phone_count += n1

    # Step 2: Aadhaar-like 12-digit sequences
    sanitized, aadhaar_count = _count_sub(_AADHAAR_RE, AADHAAR_TOKEN, sanitized)

    # Step 3: Remaining 10-digit mobiles and STD landlines
    sanitized, n2 = _count_sub(_MOBILE_RE, PHONE_TOKEN, sanitized)
    sanitized, n3 = _count_sub(_LANDLINE_RE, PHONE_TOKEN, sanitized)
    phone_count += n2 + n3

    # Step 4: Street/house/colony/PIN addresses
    for addr_re in _ADDRESS_PATTERNS:
        sanitized, n_addr = _count_sub(addr_re, ADDRESS_TOKEN, sanitized)
        address_count += n_addr

    # Step 5: Person names (contextual and honorifics)
    name_counter = [0]
    sanitized = _NAME_CONTEXT_EN_RE.sub(
        lambda m: _replace_name_match(m, _NAME_STOP_WORDS_EN, name_counter),
        sanitized,
    )
    sanitized = _HONORIFIC_EN_RE.sub(
        lambda m: _replace_name_match(m, _NAME_STOP_WORDS_EN, name_counter),
        sanitized,
    )
    sanitized = _FILED_BY_EN_RE.sub(
        lambda m: _replace_name_match(m, _NAME_STOP_WORDS_EN, name_counter),
        sanitized,
    )
    sanitized = _NAME_CONTEXT_HI_RE.sub(
        lambda m: _replace_name_match(m, _NAME_STOP_WORDS_HI, name_counter),
        sanitized,
    )
    sanitized = _HONORIFIC_HI_RE.sub(
        lambda m: _replace_name_match(m, _NAME_STOP_WORDS_HI, name_counter),
        sanitized,
    )

    def _replace_hi_by(match: re.Match[str]) -> str:
        name_counter[0] += 1
        return f"{NAME_TOKEN} {match.group('suffix')}"

    sanitized = _FILED_BY_HI_RE.sub(_replace_hi_by, sanitized)

    # Collapse repeated whitespace created by replacements
    sanitized = re.sub(r"[ \t]{2,}", " ", sanitized).strip()

    return RedactionResult(
        redacted_text=sanitized,
        counts={
            "phone": phone_count,
            "aadhaar": aadhaar_count,
            "name": name_counter[0],
            "address": address_count,
            "email": email_count,
            "id": id_count,
        },
        inputs_hash=inputs_hash,
    )


def contains_unredacted_numeric_pii(text: str) -> bool:
    """Return True if text still contains phone, Aadhaar, email, or Samagra ID PII."""
    normalized = text.translate(_DEVANAGARI_DIGITS)
    return bool(
        _EMAIL_RE.search(normalized)
        or _SAMAGRA_RE.search(normalized)
        or _PREFIXED_MOBILE_RE.search(normalized)
        or _AADHAAR_RE.search(normalized)
        or _MOBILE_RE.search(normalized)
        or _LANDLINE_RE.search(normalized)
    )
