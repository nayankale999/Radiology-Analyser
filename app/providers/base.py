from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


@dataclass
class AnalysisInput:
    """Input for AI analysis of medical images."""
    image_data: list[bytes]                # One or more images as bytes (PNG/JPEG)
    modality: str                          # CT, MR, CR, RET, etc.
    body_part: str | None = None
    clinical_history: str | None = None
    prompt: str = ""                       # Assembled analysis prompt
    system_prompt: str | None = None
    feedback_context: str | None = None    # Injected from learning loop
    few_shot_examples: list[dict] | None = None


@dataclass
class AnalysisFinding:
    """A single finding from AI analysis."""
    category: str
    location: str | None = None
    severity: str = "normal"               # normal, mild, moderate, severe, critical
    confidence: float = 0.0
    description: str = ""
    coordinates: dict | None = None
    is_incidental: bool = False


@dataclass
class AnalysisOutput:
    """Output from AI analysis."""
    raw_text: str                          # Full model response
    findings: list[AnalysisFinding] = field(default_factory=list)
    impression: str = ""                   # Summary impression
    technique_notes: str = ""
    recommendations: str = ""
    confidence: float = 0.0                # Overall confidence
    model_name: str = ""
    provider_name: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0


@runtime_checkable
class AnalysisProvider(Protocol):
    """Protocol that all AI providers must implement."""

    name: str
    supports_vision: bool

    async def analyze(self, input: AnalysisInput) -> AnalysisOutput:
        """Analyze medical images and return structured findings."""
        ...

    async def health_check(self) -> bool:
        """Check if the provider is available and responding."""
        ...

    def estimated_cost(self, input: AnalysisInput) -> float:
        """Estimate the cost in USD for analyzing the given input."""
        ...


class BaseProvider:
    """Base class with common utilities for providers."""

    name: str = "base"
    supports_vision: bool = True

    def _start_timer(self) -> float:
        return time.monotonic()

    def _elapsed_ms(self, start: float) -> int:
        return int((time.monotonic() - start) * 1000)

    def _parse_findings_from_json(self, findings_data: list[dict]) -> list[AnalysisFinding]:
        """Parse a list of finding dicts into AnalysisFinding objects."""
        results = []
        for f in findings_data:
            results.append(AnalysisFinding(
                category=f.get("category", "unknown"),
                location=f.get("location"),
                severity=f.get("severity", "normal"),
                confidence=float(f.get("confidence", 0.0)),
                description=f.get("description", ""),
                coordinates=f.get("coordinates"),
                is_incidental=f.get("is_incidental", False),
            ))
        return results

    def _parse_response_json(self, text: str) -> dict | None:
        """Try to extract JSON from model response text."""
        import json
        import re

        # Try direct JSON parse
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Try to find JSON block in markdown code fence
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass

        # Try to find JSON object in text
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass

        return None
