import logging
from enum import Enum

from app.config import settings
from app.providers.base import AnalysisProvider

logger = logging.getLogger(__name__)


class RoutingStrategy(str, Enum):
    DEFAULT = "default"
    PRIORITY = "priority"
    COST = "cost"
    MODALITY = "modality"
    ENSEMBLE = "ensemble"


class ProviderRegistry:
    """Registry and factory for AI analysis providers."""

    def __init__(self):
        self._providers: dict[str, AnalysisProvider] = {}
        self._modality_routing: dict[str, str] = {}

    def register(self, provider: AnalysisProvider) -> None:
        self._providers[provider.name] = provider
        logger.info(f"Registered provider: {provider.name}")

    def get(self, name: str) -> AnalysisProvider:
        if name not in self._providers:
            raise ValueError(f"Provider '{name}' not registered. Available: {list(self._providers)}")
        return self._providers[name]

    def list_providers(self) -> list[str]:
        return list(self._providers.keys())

    def set_modality_routing(self, modality: str, provider_name: str) -> None:
        self._modality_routing[modality] = provider_name

    def select_provider(
        self,
        strategy: RoutingStrategy = RoutingStrategy.DEFAULT,
        modality: str | None = None,
        priority: str | None = None,
    ) -> AnalysisProvider:
        """Select a provider based on the routing strategy."""
        if strategy == RoutingStrategy.MODALITY and modality:
            provider_name = self._modality_routing.get(modality, settings.default_provider)
            return self.get(provider_name)

        if strategy == RoutingStrategy.PRIORITY and priority:
            if priority in ("stat", "urgent"):
                return self.get(settings.urgent_provider)
            return self.get(settings.routine_provider)

        if strategy == RoutingStrategy.COST:
            # Prefer local providers (zero cost)
            for name, provider in self._providers.items():
                if name == "ollama":
                    return provider
            return self.get(settings.default_provider)

        if strategy == RoutingStrategy.ENSEMBLE:
            from app.providers.ensemble import EnsembleProvider
            available = [p for p in self._providers.values() if p.name != "ensemble"]
            if len(available) < 2:
                return available[0] if available else self.get(settings.default_provider)
            return EnsembleProvider(providers=available)

        return self.get(settings.default_provider)

    async def health_check_all(self) -> dict[str, bool]:
        results = {}
        for name, provider in self._providers.items():
            try:
                results[name] = await provider.health_check()
            except Exception:
                results[name] = False
        return results


# Singleton registry
_registry: ProviderRegistry | None = None


def get_registry() -> ProviderRegistry:
    global _registry
    if _registry is None:
        _registry = _init_registry()
    return _registry


def _init_registry() -> ProviderRegistry:
    """Initialize the provider registry with configured providers."""
    registry = ProviderRegistry()

    # Register OpenAI if configured
    if settings.openai_api_key:
        from app.providers.openai_provider import OpenAIProvider
        registry.register(OpenAIProvider())

    # Register Gemini if configured
    if settings.gemini_api_key:
        from app.providers.gemini_provider import GeminiProvider
        registry.register(GeminiProvider())

    # Always register Ollama (local, no API key needed)
    from app.providers.ollama_provider import OllamaProvider
    registry.register(OllamaProvider())

    return registry
