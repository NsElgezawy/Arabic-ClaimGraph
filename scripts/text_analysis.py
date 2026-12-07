"""Arabic / Latin script and language analysis.

Original text is never mutated here. All functions operate on derived
fields only, and any normalisation is returned separately.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Dict

import pandas as pd

from . import config

# Arabic script ranges (base, supplement, extended-A, presentation forms).
ARABIC_RE = re.compile(
    r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]"
)
LATIN_RE = re.compile(
    r"[A-Za-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u024F]"
)
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
MENTION_RE = re.compile(r"(?:^|\s)/?u/[A-Za-z0-9_-]+|\[user\]")
EMOJI_RE = re.compile(
    "[" "\U0001F300-\U0001FAFF" "\U00002600-\U000027BF"
    "\U0001F1E6-\U0001F1FF" "\U00002190-\U000021FF" "\U00002B00-\U00002BFF"
    "\uFE0F\u200D" "]"
)
ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
WHITESPACE_RE = re.compile(r"\s+")

# Heuristic Arabizi markers. These are *not* translations and never replace text.
ARABIZI_TOKENS = {
    "ana", "enta", "enti", "inta", "inti", "huwa", "hiya", "ehna", "e7na",
    "keda", "kida", "mesh", "mish", "m4", "3ashan", "ashan", "ya3ni", "yani",
    "walla", "wallahi", "habibi", "habibti", "khaled", "5alas", "khalas",
    "inshallah", "inshaallah", "el", "il", "fi", "fe", "men", "min", "3ala",
    "ala", "bass", "bas", "kaman", "tani", "shu", "shou", "halla2", "halla",
    "biddi", "baddi", "3arabi", "arabizi", "yalla", "ya", "aw", "aww",
}
ARABIZI_DIGIT_RE = re.compile(r"[A-Za-z]+[23579][A-Za-z0-9]*|[23579][A-Za-z]+")


def normalize_text(text: str) -> str:
    """Safe, lossless-for-meaning normalisation for a *derived* field.

    Applies NFC, removes zero-width/control characters and collapses
    whitespace. Punctuation, diacritics and character content are kept.
    """
    if not isinstance(text, str):
        return ""
    out = unicodedata.normalize("NFC", text)
    out = ZERO_WIDTH_RE.sub("", out)
    out = CONTROL_RE.sub("", out)
    out = WHITESPACE_RE.sub(" ", out).strip()
    return out


def count_letters(text: str) -> Dict[str, int]:
    text = text if isinstance(text, str) else ""
    return {
        "arabic_letters": len(ARABIC_RE.findall(text)),
        "latin_letters": len(LATIN_RE.findall(text)),
    }


def arabic_ratio(text: str) -> float:
    counts = count_letters(text)
    total = counts["arabic_letters"] + counts["latin_letters"]
    return counts["arabic_letters"] / total if total else 0.0


def classify_script(text: str) -> str:
    """arabic / latin / mixed / none using the project's 20% rule."""
    counts = count_letters(text)
    ar, la = counts["arabic_letters"], counts["latin_letters"]
    total = ar + la
    if total == 0:
        return "none"
    ratio = ar / total
    if ratio >= config.ARABIC_SHARE_MIXED_HIGH:
        return "arabic"
    if ratio <= config.ARABIC_SHARE_MIXED_LOW:
        return "latin"
    return "mixed"


def classify_language(text: str) -> str:
    """Human-facing language bucket: arabic / english / mixed / none."""
    script = classify_script(text)
    return {"latin": "english", "arabic": "arabic",
            "mixed": "mixed", "none": "none"}[script]


def is_nonlinguistic(text: str) -> bool:
    """True when a comment carries no Arabic or Latin letters at all."""
    text = text if isinstance(text, str) else ""
    counts = count_letters(text)
    return (counts["arabic_letters"] + counts["latin_letters"]) == 0


def is_arabizi(text: str) -> bool:
    """Heuristic Arabizi flag for Latin-dominant text. Never alters text."""
    if not isinstance(text, str) or not text.strip():
        return False
    counts = count_letters(text)
    if counts["latin_letters"] == 0:
        return False
    if counts["arabic_letters"] > counts["latin_letters"]:
        return False
    lowered = text.lower()
    tokens = set(re.findall(r"[a-z0-9]+", lowered))
    has_token = bool(tokens & ARABIZI_TOKENS)
    has_digit_style = bool(ARABIZI_DIGIT_RE.search(lowered))
    return has_token or has_digit_style


def text_flags(text: str) -> Dict[str, object]:
    """All derived per-text fields used by the audit."""
    text = text if isinstance(text, str) else ""
    counts = count_letters(text)
    total = counts["arabic_letters"] + counts["latin_letters"]
    return {
        "text_normalized": normalize_text(text),
        "arabic_letters": counts["arabic_letters"],
        "latin_letters": counts["latin_letters"],
        "ar_ratio_calc": (counts["arabic_letters"] / total) if total else 0.0,
        "script_calc": classify_script(text),
        "language_calc": classify_language(text),
        "is_nonlinguistic": is_nonlinguistic(text),
        "arabizi_suspected": is_arabizi(text),
        "has_url": bool(URL_RE.search(text)),
        "has_mention": bool(MENTION_RE.search(text)),
        "has_emoji": bool(EMOJI_RE.search(text)),
    }


def analyze_texts(series: pd.Series) -> pd.DataFrame:
    """Return a DataFrame of derived text fields for a Series of strings."""
    return pd.DataFrame([text_flags(v) for v in series]).reset_index(drop=True)
