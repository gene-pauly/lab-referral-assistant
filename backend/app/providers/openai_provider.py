"""OpenAI vision adapter — stub proving provider swappability.

Fill in with the OpenAI SDK (Responses API + JSON schema / structured outputs)
during the pilot if the client selects OpenAI for v1. The pipeline needs nothing
beyond a working `extract()` that returns an ExtractionResult.
"""
from __future__ import annotations

from ..models import ExtractionResult
from .base import AIProvider


class OpenAIProvider(AIProvider):
    name = "openai"

    def __init__(self) -> None:
        raise NotImplementedError(
            "OpenAI adapter is a stub. Implement extract() with the OpenAI vision + "
            "JSON-schema structured output, mirroring anthropic_provider.py, then set "
            "AI_PROVIDER=openai."
        )

    def extract(self, image_b64: str, media_type: str, filename: str = "") -> ExtractionResult:  # pragma: no cover
        raise NotImplementedError
