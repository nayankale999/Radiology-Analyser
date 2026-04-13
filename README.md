# Radiology AI Platform

AI-powered radiology analysis platform for hospitals and radiology centers. Upload medical images, get AI-assisted analysis, generate structured reports for doctor review and approval.

## Features

- **Multi-format image support**: DICOM, PNG, JPEG, TIFF with full DICOM metadata extraction
- **Pluggable AI providers**: OpenAI GPT-4o, Google Gemini, local Ollama models, ensemble mode
- **Smart provider routing**: Route by modality, priority, cost, or run ensemble consensus
- **Structured reporting**: AI-generated draft reports with doctor review/edit/approve workflow
- **Feedback learning loop**: Doctor corrections improve future AI analyses via prompt enhancement and few-shot examples
- **Comprehensive statistics**: Real-time dashboard, end-of-day summaries, weekly/monthly trends
- **RBAC**: Admin, Doctor, Technician, Viewer roles with fine-grained permissions
- **Audit trail**: Full compliance logging with hash-chain tamper detection
- **Hospital integration**: HL7 FHIR DiagnosticReport push, DICOMweb compatibility
- **Real-time notifications**: WebSocket + email alerts for completed analyses and critical findings
- **PDF export**: Professional radiology report PDF generation

## Quick Start

### Prerequisites
- Python 3.10+
- PostgreSQL 16+
- Redis 7+
- (Optional) Ollama for local AI models

### Setup

```bash
# Clone and install
cd "Radiology Project"
pip install -e ".[dev,frontend]"

# Configure environment
cp .env.example .env
# Edit .env with your database URL and API keys

# Start services (or use Docker)
docker-compose -f docker/docker-compose.yml up -d postgres redis

# Seed database
python scripts/seed_db.py

# Start backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Start frontend (separate terminal)
streamlit run frontend/app.py
```

### Docker (recommended)

```bash
docker-compose -f docker/docker-compose.yml up
```

### Default Credentials
| Role | Email | Password |
|------|-------|----------|
| Admin | admin@radiology.local | admin123 |
| Doctor | doctor@radiology.local | doctor123 |
| Technician | tech@radiology.local | tech123 |

> Change these immediately in production!

## API Documentation

Once running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Architecture

```
Client (Streamlit/React) -> FastAPI Backend -> AI Provider (OpenAI/Gemini/Ollama)
                                  |
                            PostgreSQL (data) + Redis (queue)
```

### AI Provider Abstraction

All providers implement the `AnalysisProvider` protocol:

```python
class AnalysisProvider(Protocol):
    async def analyze(self, input: AnalysisInput) -> AnalysisOutput: ...
    async def health_check(self) -> bool: ...
    def estimated_cost(self, input: AnalysisInput) -> float: ...
```

Add custom providers by implementing this protocol and registering in `app/providers/registry.py`.

### Feedback Learning Loop

1. **Prompt Enhancement** (immediate): Recent doctor corrections are injected into analysis prompts
2. **Few-Shot Library** (medium-term): Correction pairs used as few-shot examples
3. **Fine-Tune Export** (long-term): Export feedback as JSONL for model fine-tuning

## License

Proprietary - All rights reserved.
