"""Shared test fixtures."""

import asyncio
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.providers.base import AnalysisFinding, AnalysisOutput


@pytest.fixture
def mock_analysis_output():
    """Create a mock AnalysisOutput for testing."""
    return AnalysisOutput(
        raw_text='{"findings": [{"category": "opacity", "location": "right lower lobe"}]}',
        findings=[
            AnalysisFinding(
                category="opacity",
                location="right lower lobe",
                severity="moderate",
                confidence=0.85,
                description="Patchy opacity in the right lower lobe consistent with consolidation.",
            ),
            AnalysisFinding(
                category="normal",
                location="left lung",
                severity="normal",
                confidence=0.95,
                description="Left lung appears clear.",
            ),
        ],
        impression="Right lower lobe consolidation, likely pneumonia. Clear left lung.",
        technique_notes="PA chest radiograph, adequate inspiration.",
        recommendations="Clinical correlation recommended. Follow-up in 4-6 weeks.",
        confidence=0.9,
        model_name="test-model",
        provider_name="test-provider",
        tokens_in=1000,
        tokens_out=500,
        latency_ms=2500,
    )


@pytest.fixture
def sample_user_data():
    """Sample user data for testing."""
    return {
        "email": "test@radiology.local",
        "password": "testpass123",
        "full_name": "Test Doctor",
        "role": "doctor",
        "specialty": "General Radiology",
    }
