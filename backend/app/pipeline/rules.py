"""Clinic-specific interpretation rules applied to canonicalized items.

Implements the semantic rules from the posting:
  • one checked row → several tests (one_row_multiple)
  • packages expand to member tests
  • general category words expand via clinic rule
  • diagnosis must never create tests (enforced upstream — diagnosis_text is
    captured separately and never fed here)
Returns a list of (canonical_id, source_rule) with de-duplication.
"""
from __future__ import annotations

from ..knowledge.catalog import normalize


def expand(raw_text: str, matched_canonical_id: str | None, rules: dict) -> list[tuple[str, str | None]]:
    """Given a raw row and its direct match, return all canonical ids implied."""
    key = normalize(raw_text)
    out: list[tuple[str, str | None]] = []

    # 1) one-row-multiple (explicit)
    for phrase, ids in (rules.get("one_row_multiple", {}) or {}).items():
        if phrase.startswith("_"):
            continue
        if normalize(phrase) in key:
            out.extend((cid, f"one_row_multiple:{phrase}") for cid in ids)

    # 2) package expansion (matched to a package name)
    for pkg, ids in (rules.get("packages", {}) or {}).items():
        if pkg.startswith("_"):
            continue
        if normalize(pkg) in key:
            out.extend((cid, f"package:{pkg}") for cid in ids)

    # 3) category expansion
    for cat, ids in (rules.get("category_expansions", {}) or {}).items():
        if cat.startswith("_"):
            continue
        if normalize(cat) in key:
            out.extend((cid, f"category:{cat}") for cid in ids)

    # 4) the plain direct match, if any and not already added by a rule
    if matched_canonical_id and matched_canonical_id not in {cid for cid, _ in out}:
        out.append((matched_canonical_id, None))

    # de-dup preserving first source
    seen: set[str] = set()
    deduped: list[tuple[str, str | None]] = []
    for cid, src in out:
        if cid not in seen:
            seen.add(cid)
            deduped.append((cid, src))
    return deduped
