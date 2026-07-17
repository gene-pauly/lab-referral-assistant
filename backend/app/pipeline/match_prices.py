"""Attach live price-list data to a canonical test. Never invents a price."""
from __future__ import annotations

from typing import Optional

from ..knowledge.catalog import Catalog, TestEntry


def price_for(canonical_id: str, catalog: Catalog) -> Optional[TestEntry]:
    """Return the catalog entry (price/prep/tube/...) or None if unmatched.

    None means 'no reliable price' → the item is flagged, never assigned a
    fabricated number.
    """
    return catalog.get(canonical_id)
