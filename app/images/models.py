import enum
import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BaseMixin, SoftDeleteMixin


class Modality(str, enum.Enum):
    CR = "CR"       # Computed Radiography (X-ray)
    CT = "CT"       # Computed Tomography
    MR = "MR"       # Magnetic Resonance
    US = "US"       # Ultrasound
    XA = "XA"       # X-ray Angiography
    RF = "RF"       # Radiofluoroscopy
    OT = "OT"       # Other
    RET = "RET"     # Retinal scan
    MG = "MG"       # Mammography
    PT = "PT"       # PET scan


class StudyPriority(str, enum.Enum):
    STAT = "stat"
    URGENT = "urgent"
    ROUTINE = "routine"


class StudyStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    ANALYZING = "analyzing"
    ANALYZED = "analyzed"
    REPORTED = "reported"
    APPROVED = "approved"


class ImageStudy(BaseMixin, SoftDeleteMixin, Base):
    __tablename__ = "image_studies"

    patient_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    patient_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    study_instance_uid: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    study_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    modality: Mapped[Modality] = mapped_column(Enum(Modality), index=True, nullable=False)
    body_part: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    referring_physician: Mapped[str | None] = mapped_column(String(255), nullable=True)
    institution: Mapped[str | None] = mapped_column(String(255), nullable=True)
    clinical_history: Mapped[str | None] = mapped_column(Text, nullable=True)

    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    priority: Mapped[StudyPriority] = mapped_column(
        Enum(StudyPriority), default=StudyPriority.ROUTINE, nullable=False
    )
    status: Mapped[StudyStatus] = mapped_column(
        Enum(StudyStatus), default=StudyStatus.UPLOADED, index=True, nullable=False
    )

    file_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    thumbnail_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # Relationships
    uploaded_by_user = relationship("User", back_populates="studies")
    series = relationship("ImageSeries", back_populates="study", cascade="all, delete-orphan")
    analysis_requests = relationship("AnalysisRequest", back_populates="study")
    reports = relationship("Report", back_populates="study")


class ImageSeries(BaseMixin, Base):
    __tablename__ = "image_series"

    study_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("image_studies.id"), nullable=False
    )
    series_instance_uid: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    series_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    series_description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    num_instances: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    study = relationship("ImageStudy", back_populates="series")
    instances = relationship("ImageInstance", back_populates="series", cascade="all, delete-orphan")


class ImageInstance(BaseMixin, Base):
    __tablename__ = "image_instances"

    series_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("image_series.id"), nullable=False
    )
    sop_instance_uid: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    instance_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    pixel_data_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Relationships
    series = relationship("ImageSeries", back_populates="instances")
