"""AI provider abstraction.

The rest of the application depends ONLY on this interface, never on a concrete
SDK. Swapping providers (Claude ↔ OpenAI ↔ Gemini ↔ …) means adding an adapter
and changing AI_PROVIDER — no pipeline changes. This satisfies the posting's
"modular AI architecture / replaceable provider" requirement.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import ExtractionResult


# JSON Schema the extractor must return. Real adapters pass this to their
# structured-output feature; the mock adapter conforms to it by construction.
EXTRACTION_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "doc_type": {"type": "string", "enum": ["structured_form", "free_text", "mixed"]},
        "language": {"type": "string"},
        "overall_image_quality": {"type": "number"},
        "diagnosis_text": {"type": ["string", "null"]},
        "notes": {"type": "string"},
        "raw_items": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "text": {"type": "string"},
                    "checked": {"type": "boolean"},
                    "code": {"type": ["string", "null"]},
                    "tube": {"type": ["string", "null"]},
                    "confidence": {"type": "number"},
                },
                "required": ["text", "checked", "code", "tube", "confidence"],
            },
        },
    },
    "required": [
        "doc_type", "language", "overall_image_quality",
        "diagnosis_text", "notes", "raw_items",
    ],
}


EXTRACTION_INSTRUCTIONS = (
    "You read Hungarian laboratory referral documents and extract ONLY the tests "
    "the referrer actually requested.\n"
    "Rules:\n"
    "1. For checkbox/grid forms (e.g. SYNLAB): return ONLY rows whose checkbox is "
    "marked with an X or tick. Ignore unmarked rows. Capture each row's printed "
    "code and tube-type letter (L/K/N/F/V/SZ) if visible.\n"
    "2. For free-text / handwritten notes: extract the named test(s) requested.\n"
    "3. NEVER invent tests from the diagnosis field — capture it into "
    "'diagnosis_text' but do not turn it into requested tests.\n"
    "4. Set 'checked' true for genuinely-requested items. Put your per-item "
    "reading confidence in 'confidence' (0..1). Set 'overall_image_quality' low "
    "if the scan is rotated, shadowed, or blurry.\n"
    "5. Do not guess. If a row is ambiguous, give it a low confidence rather than "
    "omitting or fabricating it.\n"
    "Return the requested JSON only."
)


class AIProvider(ABC):
    name: str = "base"

    @abstractmethod
    def extract(self, image_b64: str, media_type: str, filename: str = "") -> ExtractionResult:
        """Classify + extract requested tests from a single document image.

        `filename` is an optional hint (used by the mock provider for routing);
        real vision adapters classify from the image itself and may ignore it.
        """
        raise NotImplementedError
