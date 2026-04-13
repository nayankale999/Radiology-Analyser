import base64
import logging

import httpx

from app.config import settings
from app.providers.base import (
    AnalysisFinding,
    AnalysisInput,
    AnalysisOutput,
    BaseProvider,
)

logger = logging.getLogger(__name__)


class OllamaProvider(BaseProvider):
    name = "ollama"
    supports_vision = True

    def __init__(self, base_url: str | None = None, model: str | None = None):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.ollama_model

    async def analyze(self, input: AnalysisInput) -> AnalysisOutput:
        start = self._start_timer()

        # Encode images as base64 for Ollama
        images_b64 = [base64.b64encode(img).decode("utf-8") for img in input.image_data]

        full_prompt = ""
        if input.system_prompt:
            full_prompt = input.system_prompt + "\n\n"
        full_prompt += input.prompt

        payload = {
            "model": self.model,
            "prompt": full_prompt,
            "images": images_b64,
            "stream": False,
            "options": {
                "temperature": 0.1,
                "num_predict": 4096,
            },
        }

        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                response = await client.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()

            raw_text = data.get("response", "")
            tokens_in = data.get("prompt_eval_count", 0)
            tokens_out = data.get("eval_count", 0)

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
            logger.error(f"Ollama analysis failed: {e}")
            raise

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except Exception:
            return False

    def estimated_cost(self, input: AnalysisInput) -> float:
        # Local models have zero API cost (only compute cost)
        return 0.0
