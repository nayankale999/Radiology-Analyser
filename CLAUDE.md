# Radiology AI Platform

## Project Overview
AI-powered radiology analysis platform for hospitals. Accepts medical images (DICOM, X-ray, MRI, CT, retina scans), runs AI analysis via configurable providers, generates structured reports for doctor review/approval, and learns from feedback.

## Tech Stack
- **Backend**: FastAPI + SQLAlchemy 2.0 async + PostgreSQL + Redis
- **AI Providers**: OpenAI GPT-4o, Google Gemini, Ollama (local), with abstract provider interface
- **Frontend**: Streamlit (MVP)
- **Infrastructure**: Docker Compose (app + postgres + redis + ollama)

## Project Structure
- `app/` - FastAPI backend (modular: auth, images, analysis, providers, reports, feedback, statistics, audit, notifications, integrations)
- `app/providers/` - AI model abstraction layer (base protocol + implementations)
- `app/analysis/prompts/` - Modality-specific prompt templates
- `frontend/` - Streamlit MVP application
- `alembic/` - Database migrations
- `tests/` - Test suite
- `docker/` - Docker Compose and Dockerfiles

## Key Commands
- Start backend: `uvicorn app.main:app --reload`
- Start frontend: `streamlit run frontend/app.py`
- Run tests: `pytest tests/`
- Seed database: `python scripts/seed_db.py`
- Docker: `docker-compose -f docker/docker-compose.yml up`

## Conventions
- All API routes prefixed with `/api/v1/`
- Async everywhere (SQLAlchemy async sessions, async providers)
- Provider abstraction via `AnalysisProvider` protocol in `app/providers/base.py`
- RBAC roles: admin, doctor, technician, viewer
- All models use UUID primary keys and timestamp mixins from `app/db/base.py`
- Pydantic schemas for all request/response validation
- Audit logging via middleware on all API requests
