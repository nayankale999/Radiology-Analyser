import base64
import logging

from openai import AsyncOpenAI

from app.config import settings
from app.providers.base import (
    AnalysisFinding,
    AnalysisInput,
    AnalysisOutput,
    BaseProvider,
)

logger = logging.getLogger(__name__)


class OpenAIProvider(BaseProvider):
    name = "openai"
    supports_vision = True

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or settings.openai_api_key
        self.model = model or settings.openai_model
        self.client = AsyncOpenAI(api_key=self.api_key)

    async def analyze(self, input: AnalysisInput) -> AnalysisOutput:
        start = self._start_timer()

        messages = []

        # System prompt
        if input.system_prompt:
            messages.append({"role": "system", "content": input.system_prompt})

        # Build user message with images
        content = []
        for img_bytes in input.image_data:
            b64 = base64.b64encode(img_bytes).decode("utf-8")
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{b64}", "detail": "high"},
            })

        content.append({"type": "text", "text": input.prompt})
        messages.append({"role": "user", "content": content})

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=4096,
                temperature=0.1,
            )

            raw_text = response.choices[0].message.content or ""
            tokens_in = response.usage.prompt_tokens if response.usage else 0
            tokens_out = response.usage.completion_tokens if response.usage else 0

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
            logger.error(f"OpenAI analysis failed: {e}")
            raise

    async def health_check(self) -> bool:
        try:
            await self.client.models.list()
            return True
        except Exception:
            return False

    def estimated_cost(self, input: AnalysisInput) -> float:
        # Rough estimate: GPT-4o vision ~$2.50/1M input tokens, $10/1M output tokens
        # Each image ~765 tokens (high detail), ~1000 tokens for prompt
        num_images = len(input.image_data)
        est_input_tokens = num_images * 765 + 1000
        est_output_tokens = 2000
        return (est_input_tokens * 2.50 + est_output_tokens * 10.0) / 1_000_000
