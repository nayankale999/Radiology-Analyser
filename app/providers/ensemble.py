import asyncio
import logging
from collections import defaultdict

from app.providers.base import (
    AnalysisFinding,
    AnalysisInput,
    AnalysisOutput,
    AnalysisProvider,
    BaseProvider,
)

logger = logging.getLogger(__name__)


class EnsembleProvider(BaseProvider):
    """Runs multiple providers in parallel and returns consensus findings."""

    name = "ensemble"
    supports_vision = True

    def __init__(self, providers: list[AnalysisProvider], min_agreement: int = 2):
        self.providers = providers
        self.min_agreement = min_agreement

    async def analyze(self, input: AnalysisInput) -> AnalysisOutput:
        start = self._start_timer()

        # Run all providers in parallel
        tasks = [provider.analyze(input) for provider in self.providers]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter out failed results
        successful: list[AnalysisOutput] = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.warning(f"Provider {self.providers[i].name} failed: {result}")
            else:
                successful.append(result)

        if not successful:
            raise RuntimeError("All providers failed in ensemble analysis")

        # Merge findings using fuzzy matching
        consensus_findings = self._merge_findings(successful)

        # Take the most detailed impression
        best_impression = max(
            (r.impression for r in successful),
            key=len,
            default="",
        )

        # Aggregate token counts and pick best recommendations
        total_tokens_in = sum(r.tokens_in for r in successful)
        total_tokens_out = sum(r.tokens_out for r in successful)
        best_recommendations = max(
            (r.recommendations for r in successful),
            key=len,
            default="",
        )

        provider_names = [r.provider_name for r in successful]
        model_names = [r.model_name for r in successful]

        avg_confidence = (
            sum(f.confidence for f in consensus_findings) / len(consensus_findings)
            if consensus_findings else 0.0
        )

        return AnalysisOutput(
            raw_text="\n\n---\n\n".join(r.raw_text for r in successful),
            findings=consensus_findings,
            impression=best_impression,
            technique_notes=successful[0].technique_notes if successful else "",
            recommendations=best_recommendations,
            confidence=avg_confidence,
            model_name=", ".join(model_names),
            provider_name="ensemble(" + ", ".join(provider_names) + ")",
            tokens_in=total_tokens_in,
            tokens_out=total_tokens_out,
            latency_ms=self._elapsed_ms(start),
        )

    def _merge_findings(self, outputs: list[AnalysisOutput]) -> list[AnalysisFinding]:
        """Merge findings across providers using category+location matching."""
        all_findings: list[tuple[AnalysisFinding, str]] = []
        for output in outputs:
            for finding in output.findings:
                all_findings.append((finding, output.provider_name))

        # Group by normalized (category, location)
        groups: dict[tuple[str, str], list[tuple[AnalysisFinding, str]]] = defaultdict(list)
        for finding, provider in all_findings:
            key = (
                finding.category.lower().strip(),
                (finding.location or "").lower().strip(),
            )
            groups[key].append((finding, provider))

        consensus = []
        for key, group in groups.items():
            if len(group) >= self.min_agreement:
                # Multiple providers agree - boost confidence
                best_finding = max(group, key=lambda x: x[0].confidence)[0]
                boosted = AnalysisFinding(
                    category=best_finding.category,
                    location=best_finding.location,
                    severity=best_finding.severity,
                    confidence=min(best_finding.confidence * 1.2, 1.0),
                    description=best_finding.description,
                    coordinates=best_finding.coordinates,
                    is_incidental=best_finding.is_incidental,
                )
                consensus.append(boosted)
            elif len(group) == 1:
                # Single provider finding - keep but flag lower confidence
                finding = group[0][0]
                solo = AnalysisFinding(
                    category=finding.category,
                    location=finding.location,
                    severity=finding.severity,
                    confidence=finding.confidence * 0.8,
                    description=finding.description + " (single-provider finding)",
                    coordinates=finding.coordinates,
                    is_incidental=finding.is_incidental,
                )
                consensus.append(solo)

        return consensus

    async def health_check(self) -> bool:
        checks = await asyncio.gather(
            *(p.health_check() for p in self.providers),
            return_exceptions=True,
        )
        return any(c is True for c in checks)

    def estimated_cost(self, input: AnalysisInput) -> float:
        return sum(p.estimated_cost(input) for p in self.providers)
