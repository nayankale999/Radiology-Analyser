"""Feedback learning loop - uses doctor corrections to improve future analyses.

Level 1: Prompt Enhancement (immediate)
  - Query recent corrections for same modality/body_part
  - Inject correction patterns into analysis prompts

Level 2: Few-Shot Examples (medium-term)
  - Build library of (AI_draft, doctor_corrected) pairs
  - Include as few-shot examples in future prompts

Level 3: Fine-Tune Data Export (long-term)
  - Export accumulated feedback as JSONL for model fine-tuning
"""

import json
import logging
from collections import Counter
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis.models import AnalysisRequest
from app.feedback.models import DoctorFeedback, FeedbackType

logger = logging.getLogger(__name__)


async def get_correction_patterns(
    session: AsyncSession,
    modality: str,
    body_part: str | None = None,
    limit: int = 20,
) -> str | None:
    """Level 1: Extract common correction patterns for prompt injection."""
    query = (
        select(DoctorFeedback)
        .where(
            DoctorFeedback.modality == modality,
            DoctorFeedback.feedback_type.in_([
                FeedbackType.CORRECTION,
                FeedbackType.REMOVAL,
                FeedbackType.ADDITION,
            ]),
        )
        .order_by(DoctorFeedback.created_at.desc())
        .limit(limit)
    )
    if body_part:
        query = query.where(DoctorFeedback.body_part == body_part)

    result = await session.execute(query)
    feedbacks = result.scalars().all()

    if not feedbacks:
        return None

    # Aggregate patterns
    false_positives = Counter()
    missed_findings = Counter()
    terminology_corrections = []
    severity_adjustments = []

    for fb in feedbacks:
        if fb.feedback_type == FeedbackType.REMOVAL:
            key = fb.finding_category or "unknown"
            false_positives[key] += 1

        elif fb.feedback_type == FeedbackType.ADDITION:
            key = fb.finding_category or "unknown"
            missed_findings[key] += 1

        elif fb.feedback_type == FeedbackType.CORRECTION:
            if fb.original_text and fb.corrected_text:
                terminology_corrections.append({
                    "original": fb.original_text[:200],
                    "corrected": fb.corrected_text[:200],
                    "category": fb.finding_category,
                })
            if fb.severity_original and fb.severity_corrected and fb.severity_original != fb.severity_corrected:
                severity_adjustments.append({
                    "category": fb.finding_category,
                    "original_severity": fb.severity_original,
                    "corrected_severity": fb.severity_corrected,
                })

    lines = []

    if false_positives:
        top_fp = false_positives.most_common(5)
        lines.append("Common false positives to avoid:")
        for category, count in top_fp:
            lines.append(f"  - '{category}' was a false positive {count} time(s)")

    if missed_findings:
        top_missed = missed_findings.most_common(5)
        lines.append("Commonly missed findings to watch for:")
        for category, count in top_missed:
            lines.append(f"  - '{category}' was missed {count} time(s)")

    if terminology_corrections:
        lines.append("Preferred terminology corrections:")
        for tc in terminology_corrections[:5]:
            lines.append(f"  - Use '{tc['corrected']}' instead of '{tc['original']}'")

    if severity_adjustments:
        lines.append("Severity assessment adjustments:")
        for sa in severity_adjustments[:5]:
            lines.append(
                f"  - '{sa['category']}': tend to rate as '{sa['corrected_severity']}' "
                f"rather than '{sa['original_severity']}'"
            )

    return "\n".join(lines) if lines else None


async def export_finetune_data(
    session: AsyncSession,
    modality: str | None = None,
    output_format: str = "jsonl",
) -> list[dict]:
    """Level 3: Export feedback as fine-tuning training data.

    Returns list of training examples in OpenAI fine-tuning format.
    """
    query = (
        select(DoctorFeedback)
        .where(DoctorFeedback.feedback_type == FeedbackType.CORRECTION)
        .where(DoctorFeedback.original_text.isnot(None))
        .where(DoctorFeedback.corrected_text.isnot(None))
    )
    if modality:
        query = query.where(DoctorFeedback.modality == modality)

    result = await session.execute(query)
    feedbacks = result.scalars().all()

    training_data = []
    for fb in feedbacks:
        # OpenAI fine-tuning format
        example = {
            "messages": [
                {
                    "role": "system",
                    "content": f"You are an expert radiologist analyzing {fb.modality or 'medical'} images.",
                },
                {
                    "role": "user",
                    "content": f"Analyze this {fb.modality or 'medical'} image finding: {fb.original_text}",
                },
                {
                    "role": "assistant",
                    "content": fb.corrected_text,
                },
            ]
        }
        training_data.append(example)

    return training_data
