"""Canonicalization: raw extractor text → catalog canonical_id.

Strategy (accent-tolerant throughout):
  1. exact normalized match against the index (official names, alt names, synonyms)
  2. fuzzy match (difflib) with a threshold, returning a match confidence
Trailing parenthetical codes like "Vas (14)" are stripped before matching.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from typing import Optional

from ..knowledge.catalog import Catalog, normalize

_PAREN = re.compile(r"\([^)]*\)")


@dataclass
class CanonicalMatch:
    canonical_id: Optional[str]
    match_confidence: float          # 0..1 how sure the *name match* is
    method: str                      # "exact" | "fuzzy" | "none"


def _strip_noise(text: str) -> str:
    text = _PAREN.sub(" ", text)     # drop "(14)", "(31)", "(25-OH)" style codes
    return text.strip()


def canonicalize(text: str, catalog: Catalog) -> CanonicalMatch:
    cleaned = _strip_noise(text)

    cid = catalog.lookup_exact(cleaned)
    if cid:
        return CanonicalMatch(cid, 1.0, "exact")

    # Also try the raw text (some synonyms include parenthetical forms).
    cid = catalog.lookup_exact(text)
    if cid:
        return CanonicalMatch(cid, 0.98, "exact")

    key = normalize(cleaned)
    if not key:
        return CanonicalMatch(None, 0.0, "none")

    keys = catalog.index_keys()
    best = difflib.get_close_matches(key, keys, n=1, cutoff=0.86)
    if best:
        ratio = difflib.SequenceMatcher(None, key, best[0]).ratio()
        return CanonicalMatch(catalog.resolve_index(best[0]), round(ratio, 3), "fuzzy")

    # Token-subsequence fallback for free-text requests, e.g.
    #   "coliakia hla vizsgalat" → catalog key "coliakia hla".
    # Matches on WHOLE-WORD tokens (never on substrings inside a word — that
    # would let the "alat" (ALAT) abbreviation match inside "vizsgalat").
    # Prefers the longest matching key.
    tok = key.split()
    best_key: Optional[str] = None
    best_len = 0
    for k in keys:
        kt = k.split()
        if not kt:
            continue
        # skip 1-char tokens (noise) unless the whole key is that token
        if len(kt) == 1 and len(kt[0]) < 3:
            continue
        if _contiguous_sublist(kt, tok) and len(kt) > best_len:
            best_key, best_len = k, len(kt)
    if best_key:
        coverage = best_len / max(1, len(tok))
        confidence = round(min(0.9, 0.7 + 0.1 * best_len) * (0.85 + 0.15 * coverage), 3)
        return CanonicalMatch(catalog.resolve_index(best_key), confidence, "fuzzy")

    return CanonicalMatch(None, 0.0, "none")


def _contiguous_sublist(needle: list[str], haystack: list[str]) -> bool:
    """True if `needle` appears as a contiguous run of tokens in `haystack`."""
    n = len(needle)
    if n == 0 or n > len(haystack):
        return False
    for i in range(len(haystack) - n + 1):
        if haystack[i : i + n] == needle:
            return True
    return False
