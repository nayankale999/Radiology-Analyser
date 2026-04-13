import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.models import User
from app.auth.rbac import require_any, require_uploader
from app.db.session import get_session
from app.images.models import ImageStudy, Modality, StudyPriority, StudyStatus
from app.images.schemas import StudyDetailResponse, StudyListResponse, StudyResponse
from app.images.service import process_upload

router = APIRouter(prefix="/images", tags=["images"])


@router.post("/upload", response_model=StudyResponse, status_code=status.HTTP_201_CREATED)
async def upload_image(
    file: UploadFile = File(...),
    patient_id: str = Form(...),
    modality: Modality | None = Form(None),
    body_part: str | None = Form(None),
    clinical_history: str | None = Form(None),
    priority: StudyPriority = Form(StudyPriority.ROUTINE),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_uploader),
):
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Empty file")

    try:
        study = await process_upload(
            session=session,
            file_bytes=file_bytes,
            filename=file.filename or "unknown",
            user_id=current_user.id,
            patient_id=patient_id,
            modality=modality,
            body_part=body_part,
            clinical_history=clinical_history,
            priority=priority,
        )
        return study
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/studies", response_model=StudyListResponse)
async def list_studies(
    status_filter: StudyStatus | None = Query(None, alias="status"),
    modality_filter: Modality | None = Query(None, alias="modality"),
    patient_id: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    query = select(ImageStudy).where(ImageStudy.deleted_at.is_(None))

    if status_filter:
        query = query.where(ImageStudy.status == status_filter)
    if modality_filter:
        query = query.where(ImageStudy.modality == modality_filter)
    if patient_id:
        query = query.where(ImageStudy.patient_id == patient_id)

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = (await session.execute(count_query)).scalar() or 0

    # Fetch page
    query = query.order_by(ImageStudy.created_at.desc()).offset(offset).limit(limit)
    result = await session.execute(query)
    studies = result.scalars().all()

    return StudyListResponse(studies=studies, total=total)


@router.get("/studies/{study_id}", response_model=StudyDetailResponse)
async def get_study(
    study_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    result = await session.execute(
        select(ImageStudy)
        .where(ImageStudy.id == study_id, ImageStudy.deleted_at.is_(None))
        .options(selectinload(ImageStudy.series))
    )
    study = result.scalar_one_or_none()
    if study is None:
        raise HTTPException(status_code=404, detail="Study not found")
    return study


@router.delete("/studies/{study_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_study(
    study_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_uploader),
):
    from datetime import datetime, timezone

    result = await session.execute(
        select(ImageStudy).where(ImageStudy.id == study_id, ImageStudy.deleted_at.is_(None))
    )
    study = result.scalar_one_or_none()
    if study is None:
        raise HTTPException(status_code=404, detail="Study not found")

    study.deleted_at = datetime.now(timezone.utc)
    await session.flush()
