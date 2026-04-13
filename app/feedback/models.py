import enum
import uuid

from sqlalchemy import Enum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BaseMixin


class FeedbackType(str, enum.Enum):
    CORRECTION = "correction"
    CONFIRMATION = "confirmation"
    ADDITION = "addition"
    REMOVAL = "removal"


class DoctorFeedback(BaseMixin, Base):
    __tablename__ = "doctor_feedback"

    analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("analysis_requests.id"), nullable=False
    )
    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reports.id"), nullable=False
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )

    feedback_type: Mapped[FeedbackType] = mapped_column(Enum(FeedbackType), nullable=False)
    original_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrected_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    finding_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    modality: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    body_part: Mapped[str | None] = mapped_column(String(64), nullable=True)
    severity_original: Mapped[str | None] = mapped_column(String(20), nullable=True)
    severity_corrected: Mapped[str | None] = mapped_column(String(20), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    analysis = relationship("AnalysisRequest", back_populates="feedbacks")
    report = relationship("Report", back_populates="feedbacks")
    doctor = relationship("User", back_populates="feedbacks")
