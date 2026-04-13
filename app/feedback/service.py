import logging
import uuid
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis.models import AnalysisRequest
from app.feedback.models import DoctorFeedback, FeedbackType
from app.feedback.schemas import FeedbackCreate, FeedbackStats
from app.images.models import ImageStudy

logger = logging.getLogger(__name__)


async def submit_feedback(
    session: AsyncSession,
    data: FeedbackCreate,
    doctor_id: uuid.UUID,
) -> DoctorFeedback:
    """Submit doctor feedback on an analysis."""
    # Get analysis to determine modality and body part
    result = await session.execute(
        select(AnalysisRequest).where(AnalysisRequest.id == data.analysis_id)
    )
    analysis = result.scalar_one_or_none()
    if analysis is None:
        raise ValueError(f"Analysis {data.analysis_id} not found")

    study_result = await session.execute(
        select(ImageStudy).where(ImageStudy.id == analysis.study_id)
    )
    study = study_result.scalar_one()

    feedback = DoctorFeedback(
        analysis_id=data.analysis_id,
        report_id=data.report_id,
        doctor_id=doctor_id,
        feedback_type=data.feedback_type,
        original_text=data.original_text,
        corrected_text=data.corrected_text,
        finding_category=data.finding_category,
        modality=study.modality.value,
        body_part=study.body_part,
        severity_original=data.severity_original,
        severity_corrected=data.severity_corrected,
        notes=data.notes,
    )
    session.add(feedback)
    await session.flush()

    logger.info(
        f"Feedback submitted: type={data.feedback_type.value}, "
        f"modality={study.modality.value}, doctor={doctor_id}"
    )

    return feedback


async def get_feedback_stats(
    session: AsyncSession,
    modality: str | None = None,
    provider_name: str | None = None,
    days: int = 30,
) -> FeedbackStats:
    """Compute feedback statistics for accuracy tracking."""
    from datetime import datetime, timedelta, timezone

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    base_query = select(DoctorFeedback).where(DoctorFeedback.created_at >= cutoff)
    if modality:
        base_query = base_query.where(DoctorFeedback.modality == modality)

    result = await session.execute(base_query)
    all_feedback = result.scalars().all()

    if not all_feedback:
        return FeedbackStats(
            total_feedbacks=0,
            correction_rate=0.0,
            miss_rate=0.0,
            false_positive_rate=0.0,
            severity_accuracy=0.0,
            by_modality={},
            by_provider={},
        )

    total = len(all_feedback)
    corrections = sum(1 for f in all_feedback if f.feedback_type == FeedbackType.CORRECTION)
    additions = sum(1 for f in all_feedback if f.feedback_type == FeedbackType.ADDITION)
    removals = sum(1 for f in all_feedback if f.feedback_type == FeedbackType.REMOVAL)
    confirmations = sum(1 for f in all_feedback if f.feedback_type == FeedbackType.CONFIRMATION)

    # Correction rate: % of findings that needed correction
    correction_rate = corrections / total if total > 0 else 0.0

    # Miss rate: % of feedback that was additions (AI missed findings)
    miss_rate = additions / total if total > 0 else 0.0

    # False positive rate: % of feedback that was removals
    false_positive_rate = removals / total if total > 0 else 0.0

    # Severity accuracy: among corrections, how often was severity correct
    severity_corrections = [
        f for f in all_feedback
        if f.feedback_type == FeedbackType.CORRECTION
        and f.severity_original and f.severity_corrected
    ]
    severity_correct = sum(
        1 for f in severity_corrections if f.severity_original == f.severity_corrected
    )
    severity_accuracy = (
        severity_correct / len(severity_corrections) if severity_corrections else 1.0
    )

    # Group by modality
    by_modality: dict[str, dict] = defaultdict(lambda: {"total": 0, "corrections": 0})
    for f in all_feedback:
        mod = f.modality or "unknown"
        by_modality[mod]["total"] += 1
        if f.feedback_type == FeedbackType.CORRECTION:
            by_modality[mod]["corrections"] += 1

    # Group by provider (need to join with analysis)
    by_provider: dict[str, dict] = defaultdict(lambda: {"total": 0, "corrections": 0})
    analysis_ids = {f.analysis_id for f in all_feedback}
    if analysis_ids:
        analysis_result = await session.execute(
            select(AnalysisRequest).where(AnalysisRequest.id.in_(analysis_ids))
        )
        analysis_map = {a.id: a.provider_name for a in analysis_result.scalars().all()}
        for f in all_feedback:
            prov = analysis_map.get(f.analysis_id, "unknown")
            by_provider[prov]["total"] += 1
            if f.feedback_type == FeedbackType.CORRECTION:
                by_provider[prov]["corrections"] += 1

    return FeedbackStats(
        total_feedbacks=total,
        correction_rate=correction_rate,
        miss_rate=miss_rate,
        false_positive_rate=false_positive_rate,
        severity_accuracy=severity_accuracy,
        by_modality=dict(by_modality),
        by_provider=dict(by_provider),
    )
