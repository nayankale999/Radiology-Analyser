import uuid
from datetime import datetime

from pydantic import BaseModel

from app.reports.models import ReportStatus


class ReportCreate(BaseModel):
    study_id: uuid.UUID
    analysis_id: uuid.UUID | None = None
    impression: str | None = None
    findings_narrative: str | None = None
    technique: str | None = None
    comparison: str | None = None
    recommendations: str | None = None
    language: str = "en"


class ReportUpdate(BaseModel):
    impression: str | None = None
    findings_narrative: str | None = None
    technique: str | None = None
    comparison: str | None = None
    recommendations: str | None = None
    change_reason: str | None = None


class ReportResponse(BaseModel):
    id: uuid.UUID
    study_id: uuid.UUID
    analysis_id: uuid.UUID | None
    version: int
    status: ReportStatus
    impression: str | None
    findings_narrative: str | None
    technique: str | None
    comparison: str | None
    recommendations: str | None
    template_used: str | None
    language: str
    generated_by: str
    reviewed_by: uuid.UUID | None
    approved_by: uuid.UUID | None
    approved_at: datetime | None
    pdf_path: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReportVersionResponse(BaseModel):
    id: uuid.UUID
    report_id: uuid.UUID
    version: int
    content_snapshot: dict
    changed_by: uuid.UUID
    change_reason: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
