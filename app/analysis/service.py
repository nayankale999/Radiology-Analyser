import logging
import uuid
from datetime import datetime, timezone

from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis.models import AnalysisRequest, AnalysisStatus, Finding, FindingSeverity
from app.analysis.prompts.base import build_analysis_prompt
from app.analysis.prompts.chest_xray import get_chest_xray_prompt_addition
from app.analysis.prompts.ct_chest import get_ct_chest_prompt_addition
from app.analysis.prompts.mri_brain import get_mri_brain_prompt_addition
from app.analysis.prompts.retina import get_retina_prompt_addition
from app.images.models import ImageStudy, StudyStatus
from app.images.preprocessing import image_to_base64, preprocess_for_ai
from app.images.storage import get_storage
from app.providers.base import AnalysisInput, AnalysisOutput
from app.providers.registry import RoutingStrategy, get_registry

logger = logging.getLogger(__name__)


MODALITY_PROMPT_ADDITIONS = {
    "CR": get_chest_xray_prompt_addition,
    "CT": get_ct_chest_prompt_addition,
    "MR": get_mri_brain_prompt_addition,
    "RET": get_retina_prompt_addition,
}


async def run_analysis(
    session: AsyncSession,
    study_id: uuid.UUID,
    user_id: uuid.UUID,
    provider_name: str | None = None,
    routing_strategy: RoutingStrategy = RoutingStrategy.DEFAULT,
) -> AnalysisRequest:
    """Run AI analysis on a study."""
    # Load study
    result = await session.execute(select(ImageStudy).where(ImageStudy.id == study_id))
    study = result.scalar_one_or_none()
    if study is None:
        raise ValueError(f"Study {study_id} not found")

    # Get provider
    registry = get_registry()
    if provider_name:
        provider = registry.get(provider_name)
    else:
        provider = registry.select_provider(
            strategy=routing_strategy,
            modality=study.modality.value,
            priority=study.priority.value,
        )

    # Load and preprocess images
    storage = get_storage()
    image_bytes_list = await _load_study_images(study, storage)

    # Build feedback context (from learning loop)
    feedback_context = await _get_feedback_context(
        session, study.modality.value, study.body_part
    )

    # Build few-shot examples
    few_shot_examples = await _get_few_shot_examples(
        session, study.modality.value, study.body_part
    )

    # Build prompt
    system_prompt, analysis_prompt = build_analysis_prompt(
        modality=study.modality.value,
        body_part=study.body_part,
        clinical_history=study.clinical_history,
        feedback_context=feedback_context,
        few_shot_examples=few_shot_examples,
    )

    # Add modality-specific checklist
    prompt_addition_fn = MODALITY_PROMPT_ADDITIONS.get(study.modality.value)
    if prompt_addition_fn:
        analysis_prompt += "\n" + prompt_addition_fn()

    # Create analysis request record
    analysis_req = AnalysisRequest(
        study_id=study.id,
        requested_by=user_id,
        provider_name=provider.name,
        model_name=getattr(provider, "model", "unknown"),
        prompt_template=study.modality.value,
        prompt_text=analysis_prompt[:5000],  # Truncate for storage
        status=AnalysisStatus.PROCESSING,
        priority=_priority_to_int(study.priority.value),
        started_at=datetime.now(timezone.utc),
    )
    session.add(analysis_req)
    await session.flush()

    # Update study status
    study.status = StudyStatus.ANALYZING

    # Run analysis
    try:
        analysis_input = AnalysisInput(
            image_data=image_bytes_list,
            modality=study.modality.value,
            body_part=study.body_part,
            clinical_history=study.clinical_history,
            prompt=analysis_prompt,
            system_prompt=system_prompt,
            feedback_context=feedback_context,
        )

        output: AnalysisOutput = await provider.analyze(analysis_input)

        # Store results
        analysis_req.status = AnalysisStatus.COMPLETED
        analysis_req.completed_at = datetime.now(timezone.utc)
        analysis_req.processing_time_ms = output.latency_ms
        analysis_req.token_count_input = output.tokens_in
        analysis_req.token_count_output = output.tokens_out
        analysis_req.raw_response = output.raw_text[:50000]  # Truncate if very long

        # Create finding records
        for f in output.findings:
            finding = Finding(
                analysis_id=analysis_req.id,
                category=f.category,
                location=f.location,
                severity=_map_severity(f.severity),
                confidence=f.confidence,
                description=f.description,
                coordinates_json=f.coordinates,
                is_incidental=f.is_incidental,
            )
            session.add(finding)

        study.status = StudyStatus.ANALYZED
        await session.flush()

        return analysis_req

    except Exception as e:
        logger.error(f"Analysis failed for study {study_id}: {e}")
        analysis_req.status = AnalysisStatus.FAILED
        analysis_req.error_message = str(e)[:2000]
        analysis_req.completed_at = datetime.now(timezone.utc)
        study.status = StudyStatus.UPLOADED  # Reset status
        await session.flush()
        raise


async def _load_study_images(study: ImageStudy, storage) -> list[bytes]:
    """Load all image files for a study, preprocess them for AI input."""
    from sqlalchemy.orm import selectinload

    image_bytes = []

    # Load the primary file
    if study.file_path:
        try:
            raw_bytes = await storage.load(study.file_path)
            # Preprocess: convert DICOM to displayable image, then to PNG bytes
            try:
                from app.images.dicom_handler import parse_dicom_file, pixel_array_to_image, image_to_bytes
                parsed = parse_dicom_file(raw_bytes)
                if parsed["pixel_array"] is not None:
                    meta = parsed["metadata"]
                    wc = meta.get("window_center")
                    ww = meta.get("window_width")
                    if isinstance(wc, list):
                        wc = wc[0]
                    if isinstance(ww, list):
                        ww = ww[0]
                    pil_image = pixel_array_to_image(parsed["pixel_array"], wc, ww)
                    pil_image = preprocess_for_ai(pil_image, study.modality.value)
                    image_bytes.append(image_to_bytes(pil_image))
            except ValueError:
                # Not DICOM - try as standard image
                pil_image = Image.open(__import__("io").BytesIO(raw_bytes))
                pil_image = preprocess_for_ai(pil_image, study.modality.value)
                from app.images.dicom_handler import image_to_bytes
                image_bytes.append(image_to_bytes(pil_image))
        except FileNotFoundError:
            logger.warning(f"Image file not found: {study.file_path}")

    return image_bytes


async def _get_feedback_context(
    session: AsyncSession, modality: str, body_part: str | None
) -> str | None:
    """Build feedback context from prior doctor corrections for this modality."""
    from app.feedback.models import DoctorFeedback, FeedbackType

    query = (
        select(DoctorFeedback)
        .where(
            DoctorFeedback.modality == modality,
            DoctorFeedback.feedback_type.in_([FeedbackType.CORRECTION, FeedbackType.REMOVAL]),
        )
        .order_by(DoctorFeedback.created_at.desc())
        .limit(10)
    )
    if body_part:
        query = query.where(DoctorFeedback.body_part == body_part)

    result = await session.execute(query)
    feedbacks = result.scalars().all()

    if not feedbacks:
        return None

    lines = []
    for fb in feedbacks:
        if fb.feedback_type == FeedbackType.CORRECTION:
            lines.append(
                f"- Correction: '{fb.original_text}' should be '{fb.corrected_text}'"
                + (f" (category: {fb.finding_category})" if fb.finding_category else "")
            )
        elif fb.feedback_type == FeedbackType.REMOVAL:
            lines.append(
                f"- False positive to avoid: '{fb.original_text}'"
                + (f" (category: {fb.finding_category})" if fb.finding_category else "")
            )

    return "\n".join(lines)


async def _get_few_shot_examples(
    session: AsyncSession, modality: str, body_part: str | None
) -> list[dict] | None:
    """Get relevant few-shot examples from confirmed feedback."""
    from app.feedback.models import DoctorFeedback, FeedbackType

    query = (
        select(DoctorFeedback)
        .where(
            DoctorFeedback.modality == modality,
            DoctorFeedback.feedback_type == FeedbackType.CORRECTION,
            DoctorFeedback.original_text.isnot(None),
            DoctorFeedback.corrected_text.isnot(None),
        )
        .order_by(DoctorFeedback.created_at.desc())
        .limit(3)
    )

    result = await session.execute(query)
    feedbacks = result.scalars().all()

    if not feedbacks:
        return None

    return [
        {"original": fb.original_text, "corrected": fb.corrected_text}
        for fb in feedbacks
    ]


def _priority_to_int(priority: str) -> int:
    return {"stat": 0, "urgent": 100, "routine": 200}.get(priority, 200)


def _map_severity(severity_str: str) -> FindingSeverity:
    mapping = {
        "normal": FindingSeverity.NORMAL,
        "mild": FindingSeverity.MILD,
        "moderate": FindingSeverity.MODERATE,
        "severe": FindingSeverity.SEVERE,
        "critical": FindingSeverity.CRITICAL,
    }
    return mapping.get(severity_str.lower(), FindingSeverity.NORMAL)
