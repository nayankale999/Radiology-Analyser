"""Tests for provider base classes."""

import json

import pytest

from app.providers.base import AnalysisFinding, AnalysisInput, AnalysisOutput, BaseProvider


class TestBaseProvider:
    def setup_method(self):
        self.provider = BaseProvider()

    def test_parse_response_json_direct(self):
        text = '{"findings": [{"category": "normal"}], "impression": "No abnormality"}'
        result = self.provider._parse_response_json(text)
        assert result is not None
        assert result["impression"] == "No abnormality"

    def test_parse_response_json_code_fence(self):
        text = """Here is my analysis:
```json
{"findings": [{"category": "opacity"}], "impression": "Opacity found"}
```
"""
        result = self.provider._parse_response_json(text)
        assert result is not None
        assert result["findings"][0]["category"] == "opacity"

    def test_parse_response_json_embedded(self):
        text = 'Some text before {"findings": [], "impression": "Normal"} some text after'
        result = self.provider._parse_response_json(text)
        assert result is not None
        assert result["impression"] == "Normal"

    def test_parse_response_json_invalid(self):
        result = self.provider._parse_response_json("This is not JSON at all")
        assert result is None

    def test_parse_findings_from_json(self):
        data = [
            {
                "category": "fracture",
                "location": "right 5th rib",
                "severity": "moderate",
                "confidence": 0.88,
                "description": "Non-displaced fracture",
            },
            {
                "category": "normal",
                "severity": "normal",
                "confidence": 0.95,
                "description": "No other abnormality",
            },
        ]
        findings = self.provider._parse_findings_from_json(data)
        assert len(findings) == 2
        assert findings[0].category == "fracture"
        assert findings[0].location == "right 5th rib"
        assert findings[0].confidence == 0.88
        assert findings[1].location is None

    def test_elapsed_ms(self):
        import time
        start = self.provider._start_timer()
        time.sleep(0.01)
        elapsed = self.provider._elapsed_ms(start)
        assert elapsed >= 10


class TestAnalysisInput:
    def test_defaults(self):
        inp = AnalysisInput(image_data=[b"fake"], modality="CR")
        assert inp.body_part is None
        assert inp.prompt == ""
        assert inp.feedback_context is None


class TestAnalysisOutput:
    def test_defaults(self):
        out = AnalysisOutput(raw_text="test")
        assert out.findings == []
        assert out.tokens_in == 0
        assert out.latency_ms == 0
