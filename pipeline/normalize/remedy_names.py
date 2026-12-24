"""Remedy-abbreviation normalization shared by every parser (Plan §3, `remedy_alias.alias_norm`).

    alias_norm("Nux-v.")  == "nux-v"
    alias_norm("Nux v.")  == "nux-v"
    alias_norm("Æsc.")    == "aesc"
    alias_norm("Calc. c.") == "calc-c"

Two printed forms that normalize to the same key are treated as the same remedy *within one
book*. Matching across books (Kent "Calc." vs Boericke "Calc. c.") is NOT done here — that needs
the curated alias table (Plan P2.2).
"""

from __future__ import annotations

import re
import unicodedata

_LIGATURES = {"æ": "ae", "Æ": "ae", "œ": "oe", "Œ": "oe", "ß": "ss"}


def fold(text: str) -> str:
    """Lower-case, expand ligatures, strip accents."""
    for k, v in _LIGATURES.items():
        text = text.replace(k, v)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower()


def alias_norm(abbrev: str) -> str:
    s = fold(abbrev.strip())
    s = re.sub(r"[.\s]+", "-", s)      # dots and spaces separate parts
    s = re.sub(r"-{2,}", "-", s)
    return s.strip("-")
