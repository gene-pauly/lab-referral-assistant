"""Core domain models shared across the pipeline (Pydantic v2)."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class DocType(str, Enum):
    structured_form = "structured_form"   # SYNLAB-style checkbox grid
    free_text = "free_text"               # handwritten / typed free request
    mixed = "mixed"
    unknown = "unknown"


class Decision(str, Enum):
    accept = "accept"                     # high confidence → include
    confirm = "confirm"                   # medium → show to user for confirmation
    reject = "reject"                     # low → ask for better image / human review


class RawItem(BaseModel):
    """A candidate produced by the vision/OCR extractor, pre-canonicalization."""
    text: str
    checked: bool = True
    code: Optional[str] = None            # internal code printed on the form
    tube: Optional[str] = None            # tube-type letter (L/K/N/F/V/SZ)
    confidence: float = 0.9               # extractor's own confidence (OCR/mark)


class ExtractionResult(BaseModel):
    doc_type: DocType = DocType.unknown
    language: str = "hu"
    overall_image_quality: float = 1.0
    raw_items: list[RawItem] = Field(default_factory=list)
    diagnosis_text: Optional[str] = None  # captured but MUST NOT create tests
    notes: str = ""
    provider: str = "mock"


class MatchedTest(BaseModel):
    """A canonicalized test matched to the catalog + price list."""
    canonical_id: str
    official_name: str
    matched_from: str                     # the raw text this came from
    code: Optional[str] = None
    tube: Optional[str] = None
    price_huf: Optional[int] = None
    fasting: Optional[str] = None
    turnaround_days: Optional[int] = None
    prep_notes: Optional[str] = None
    confidence: float = 0.0
    decision: Decision = Decision.confirm
    source_rule: Optional[str] = None     # e.g. "package:Lipidprofil"


class ReviewFlag(BaseModel):
    kind: str                             # e.g. "low_image_quality", "unmatched", "handwriting"
    message: str
    raw_text: Optional[str] = None


class AssistantResult(BaseModel):
    """Final result returned to the widget."""
    doc_type: DocType
    provider: str
    overall_image_quality: float
    matched: list[MatchedTest] = Field(default_factory=list)
    needs_confirmation: list[MatchedTest] = Field(default_factory=list)
    unmatched: list[str] = Field(default_factory=list)
    flags: list[ReviewFlag] = Field(default_factory=list)
    total_huf: int = 0                    # sum of accepted-item prices only
    requires_human_review: bool = False
    message: str = ""
