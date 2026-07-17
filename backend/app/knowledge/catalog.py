"""Canonical test catalog + price list.

Loads the bundled sample CSV (or, later, a live Google Sheet) into a normalized
in-memory catalog and builds an accent-tolerant lookup index over official names,
alternative names, and the supplemental synonym dictionary.

`PRICE_SOURCE=google_sheets` is a documented extension point — the pilot wires a
client-owned service account here; nothing else in the pipeline changes.
"""
from __future__ import annotations

import csv
import json
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

from ..config import DATA_DIR, settings


def normalize(text: str) -> str:
    """Lowercase, strip accents and punctuation → stable match key."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower()
    out = []
    for ch in text:
        if ch.isalnum() or ch.isspace():
            out.append(ch)
        else:
            out.append(" ")
    return " ".join("".join(out).split())


@dataclass(frozen=True)
class TestEntry:
    canonical_id: str
    official_name: str
    code: Optional[str]
    price_huf: Optional[int]
    tube: Optional[str]
    fasting: Optional[str]
    turnaround_days: Optional[int]
    prep_notes: Optional[str]
    alt_names: tuple[str, ...]


class Catalog:
    def __init__(self, entries: list[TestEntry], synonyms: dict[str, str]):
        self.entries: dict[str, TestEntry] = {e.canonical_id: e for e in entries}
        # index: normalized string -> canonical_id
        self._index: dict[str, str] = {}
        for e in entries:
            self._add(e.official_name, e.canonical_id)
            self._add(e.canonical_id.replace("-", " "), e.canonical_id)
            for alt in e.alt_names:
                self._add(alt, e.canonical_id)
        for raw, cid in synonyms.items():
            if cid in self.entries:
                self._add(raw, cid)

    def _add(self, key: str, canonical_id: str) -> None:
        n = normalize(key)
        if n:
            self._index.setdefault(n, canonical_id)

    def get(self, canonical_id: str) -> Optional[TestEntry]:
        return self.entries.get(canonical_id)

    def index_keys(self) -> list[str]:
        return list(self._index.keys())

    def lookup_exact(self, text: str) -> Optional[str]:
        return self._index.get(normalize(text))

    def resolve_index(self, normalized_key: str) -> Optional[str]:
        return self._index.get(normalized_key)


def _load_entries_from_csv(path) -> list[TestEntry]:
    entries: list[TestEntry] = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            def _int(v):
                v = (v or "").strip()
                return int(v) if v.isdigit() else None
            alt = tuple(
                a.strip() for a in (row.get("alt_names") or "").split(";") if a.strip()
            )
            entries.append(
                TestEntry(
                    canonical_id=row["canonical_id"].strip(),
                    official_name=row["official_name"].strip(),
                    code=(row.get("code") or "").strip() or None,
                    price_huf=_int(row.get("price_huf")),
                    tube=(row.get("tube") or "").strip() or None,
                    fasting=(row.get("fasting") or "").strip() or None,
                    turnaround_days=_int(row.get("turnaround_days")),
                    prep_notes=(row.get("prep_notes") or "").strip() or None,
                    alt_names=alt,
                )
            )
    return entries


@lru_cache(maxsize=1)
def get_catalog() -> Catalog:
    """Build (and cache) the catalog. Cache is process-lifetime.

    NOTE: 'always use the latest Sheet data' (Phase 4) means the live-Sheets
    implementation should invalidate this cache on each request or use a short
    TTL — never bake prices into the model. The sample CSV is static, so caching
    is safe here.
    """
    if settings.price_source == "google_sheets":
        raise NotImplementedError(
            "Live Google Sheets price source is a pilot extension point. "
            "Wire a client-owned service account here and return TestEntry rows."
        )
    entries = _load_entries_from_csv(DATA_DIR / "price_list.sample.csv")
    syn_path = DATA_DIR / "synonyms.sample.json"
    synonyms: dict[str, str] = {}
    if syn_path.exists():
        synonyms = json.loads(syn_path.read_text(encoding="utf-8")).get("map", {})
    return Catalog(entries, synonyms)


@lru_cache(maxsize=1)
def get_rules() -> dict:
    path = DATA_DIR / "rules.sample.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
