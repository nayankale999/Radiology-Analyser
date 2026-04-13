import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.rbac import require_any, require_doctor
from app.db.session import get_session
from app.feedback.models import DoctorFeedback
from app.feedback.schemas import FeedbackCreate, FeedbackResponse, FeedbackStats
from app.feedback.service import get_feedback_stats, submit_feedback

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("/", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
async def create_feedback(
    data: FeedbackCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_doctor),
):
    try:
        feedback = await submit_feedback(session, data, current_user.id)
        return feedback
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/analysis/{analysis_id}", response_model=list[FeedbackResponse])
async def get_analysis_feedback(
    analysis_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    result = await session.execute(
        select(DoctorFeedback)
        .where(DoctorFeedback.analysis_id == analysis_id)
        .order_by(DoctorFeedback.created_at.desc())
    )
    return result.scalars().all()


@router.get("/stats", response_model=FeedbackStats)
async def feedback_statistics(
    modality: str | None = Query(None),
    provider: str | None = Query(None),
    days: int = Query(30, ge=1, le=365),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_doctor),
):
    return await get_feedback_stats(session, modality, provider, days)


@router.get("/export/finetune")
async def export_finetune(
    modality: str | None = Query(None),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_doctor),
):
    from app.feedback.learning import export_finetune_data
    data = await export_finetune_data(session, modality)
    return {"count": len(data), "data": data}
