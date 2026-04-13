import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.images.models import Modality, StudyPriority, StudyStatus


class StudyCreate(BaseModel):
    patient_id: str
    patient_name: str | None = None
    modality: Modality
    body_part: str | None = None
    description: str | None = None
    referring_physician: str | None = None
    institution: str | None = None
    clinical_history: str | None = None
    priority: StudyPriority = StudyPriority.ROUTINE


class StudyResponse(BaseModel):
    id: uuid.UUID
    patient_id: str
    patient_name: str | None
    study_instance_uid: str
    study_date: date | None
    modality: Modality
    body_part: str | None
    description: str | None
    referring_physician: str | None
    institution: str | None
    clinical_history: str | None
    priority: StudyPriority
    status: StudyStatus
    thumbnail_path: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class StudyListResponse(BaseModel):
    studies: list[StudyResponse]
    total: int


class ImageInstanceResponse(BaseModel):
    id: uuid.UUID
    sop_instance_uid: str
    instance_number: int | None
    file_path: str
    file_size_bytes: int | None

    model_config = {"from_attributes": True}


class SeriesResponse(BaseModel):
    id: uuid.UUID
    series_instance_uid: str
    series_number: int | None
    series_description: str | None
    num_instances: int
    instances: list[ImageInstanceResponse] = []

    model_config = {"from_attributes": True}


class StudyDetailResponse(StudyResponse):
    series: list[SeriesResponse] = []
    metadata_json: dict | None = None
