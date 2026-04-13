import uuid
from datetime import date

from sqlalchemy import Date, Float, Integer
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, BaseMixin


class DailyStatistics(BaseMixin, Base):
    __tablename__ = "daily_statistics"

    date: Mapped[date] = mapped_column(Date, unique=True, index=True, nullable=False)
    total_studies: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    studies_by_modality: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    total_analyses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_processing_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    accuracy_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    provider_breakdown: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    findings_distribution: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    report_turnaround_avg_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_reports_approved: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_critical_findings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
