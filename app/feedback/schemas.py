import uuid
from datetime import datetime

from pydantic import BaseModel

from app.feedback.models import FeedbackType


class FeedbackCreate(BaseModel):
    analysis_id: uuid.UUID
    report_id: uuid.UUID
    feedback_type: FeedbackType
    original_text: str | None = None
    corrected_text: str | None = None
    finding_category: str | None = None
    severity_original: str | None = None
    severity_corrected: str | None = None
    notes: str | None = None


class FeedbackResponse(BaseModel):
    id: uuid.UUID
    analysis_id: uuid.UUID
    report_id: uuid.UUID
    doctor_id: uuid.UUID
    feedback_type: FeedbackType
    original_text: str | None
    corrected_text: str | None
    finding_category: str | None
    modality: str | None
    body_part: str | None
    severity_original: str | None
    severity_corrected: str | None
    notes: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class FeedbackStats(BaseModel):
    total_feedbacks: int
    correction_rate: float
    miss_rate: float
    false_positive_rate: float
    severity_accuracy: float
    by_modality: dict[str, dict]
    by_provider: dict[str, dict]
