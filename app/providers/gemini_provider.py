import logging

from app.config import settings
from app.providers.base import (
    AnalysisFinding,
    AnalysisInput,
    AnalysisOutput,
    BaseProvider,
)

logger = logging.getLogger(__name__)


class GeminiProvider(BaseProvider):
    name = "gemini"
    supports_vision = True

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or settings.gemini_api_key
        self.model = model or settings.gemini_model

    def _get_client(self):
        from google import genai
        return genai.Client(api_key=self.api_key)

    async def analyze(self, input: AnalysisInput) -> AnalysisOutput:
        from google.genai import types

        start = self._start_timer()
        client = self._get_client()

        # Build parts: images + text prompt
        parts = []
        for img_bytes in input.image_data:
            parts.append(types.Part.from_bytes(data=img_bytes, mime_type="image/png"))

        full_prompt = ""
        if input.system_prompt:
            full_prompt = input.system_prompt + "\n\n"
        full_prompt += input.prompt

        parts.append(types.Part.from_text(text=full_prompt))

        try:
            response = client.models.generate_content(
                model=self.model,
                contents=parts,
                config=types.GenerateContentConfig(
                    temperature=0.1,
                    max_output_tokens=4096,
                ),
            )

            raw_text = response.text or ""
            tokens_in = getattr(response.usage_metadata, "prompt_token_count", 0) or 0
            tokens_out = getattr(response.usage_metadata, "candidates_token_count", 0) or 0

            # Parse structured output
            parsed = self._parse_response_json(raw_text)
            findings = []
            impression = ""
            technique = ""
            recommendations = ""

            if parsed:
                findings = self._parse_findings_from_json(parsed.get("findings", []))
                impression = parsed.get("impression", "")
                technique = parsed.get("technique_notes", "")
                recommendations = parsed.get("recommendations", "")

            avg_confidence = (
                sum(f.confidence for f in findings) / len(findings) if findings else 0.0
            )

            return AnalysisOutput(
                raw_text=raw_text,
                findings=findings,
                impression=impression,
                technique_notes=technique,
                recommendations=recommendations,
                confidence=avg_confidence,
                model_name=self.model,
                provider_name=self.name,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                latency_ms=self._elapsed_ms(start),
            )
        except Exception as e:
            logger.error(f"Gemini analysis failed: {e}")
            raise

    async def health_check(self) -> bool:
        try:
            client = self._get_client()
            client.models.get(model=self.model)
            return True
        except Exception:
            return False

    def estimated_cost(self, input: AnalysisInput) -> float:
        # Gemini 2.0 Flash: $0.10/1M input tokens, $0.40/1M output tokens
        num_images = len(input.image_data)
        est_input_tokens = num_images * 258 + 500
        est_output_tokens = 2000
        return (est_input_tokens * 0.10 + est_output_tokens * 0.40) / 1_000_000
