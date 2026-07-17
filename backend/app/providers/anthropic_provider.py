"""Claude (Anthropic) vision adapter — genuine extraction.

Uses the Messages API with structured outputs (output_config.format) so the model
returns exactly the EXTRACTION_SCHEMA shape. Model defaults to claude-opus-4-8.

Requires: `pip install anthropic` and ANTHROPIC_API_KEY (or an `ant auth login`
profile). Credentials belong to the client's own Anthropic org (Phase 11).
"""
from __future__ import annotations

import json

from ..config import settings
from ..models import ExtractionResult
from .base import EXTRACTION_INSTRUCTIONS, EXTRACTION_SCHEMA, AIProvider


class AnthropicProvider(AIProvider):
    name = "anthropic"

    def __init__(self) -> None:
        try:
            import anthropic  # noqa: F401
        except ImportError as e:  # pragma: no cover
            raise RuntimeError(
                "AI_PROVIDER=anthropic requires the 'anthropic' package: pip install anthropic"
            ) from e
        import anthropic

        # Zero-arg client resolves ANTHROPIC_API_KEY or an `ant auth login` profile.
        self._client = anthropic.Anthropic() if not settings.anthropic_api_key else anthropic.Anthropic(
            api_key=settings.anthropic_api_key
        )
        self._model = settings.anthropic_model

    def extract(self, image_b64: str, media_type: str, filename: str = "") -> ExtractionResult:
        resp = self._client.messages.create(
            model=self._model,
            max_tokens=8000,
            system=EXTRACTION_INSTRUCTIONS,
            thinking={"type": "adaptive"},
            output_config={
                "effort": "high",
                "format": {"type": "json_schema", "schema": EXTRACTION_SCHEMA},
            },
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": image_b64,
                            },
                        },
                        {
                            "type": "text",
                            "text": (
                                "Extract the requested laboratory tests from this "
                                "Hungarian referral document as the required JSON."
                            ),
                        },
                    ],
                }
            ],
        )

        # With output_config.format, the first text block is schema-valid JSON.
        text = next((b.text for b in resp.content if b.type == "text"), "")
        data = json.loads(text)
        result = ExtractionResult.model_validate(data)
        result.provider = "anthropic"
        return result
