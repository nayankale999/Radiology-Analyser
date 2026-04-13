import uuid
from datetime import datetime

from pydantic import BaseModel

from app.analysis.models import AnalysisStatus, FindingSeverity


class AnalysisCreate(BaseModel):
    study_id: uuid.UUID
    provider_name: str | None = None
    priority: int | None = None


class FindingResponse(BaseModel):
    id: uuid.UUID
    category: str
    location: str | None
    severity: FindingSeverity
    confidence: float
    description: str
    coordinates_json: dict | None
    is_incidental: bool

    model_config = {"from_attributes": True}


class AnalysisResponse(BaseModel):
    id: uuid.UUID
    study_id: uuid.UUID
    provider_name: str
    model_name: str
    status: AnalysisStatus
    priority: int
    started_at: datetime | None
    completed_at: datetime | None
    processing_time_ms: int | None
    token_count_input: int | None
    token_count_output: int | None
    error_message: str | None
    created_at: datetime
    findings: list[FindingResponse] = []

    model_config = {"from_attributes": True}
