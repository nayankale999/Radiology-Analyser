import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analysis.models import AnalysisRequest, AnalysisStatus
from app.analysis.schemas import AnalysisCreate, AnalysisResponse
from app.analysis.service import run_analysis
from app.auth.models import User
from app.auth.rbac import require_any, require_uploader
from app.db.session import get_session
from app.providers.registry import RoutingStrategy, get_registry

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("/run", response_model=AnalysisResponse, status_code=status.HTTP_201_CREATED)
async def trigger_analysis(
    data: AnalysisCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_uploader),
):
    try:
        analysis = await run_analysis(
            session=session,
            study_id=data.study_id,
            user_id=current_user.id,
            provider_name=data.provider_name,
        )
        # Reload with findings
        result = await session.execute(
            select(AnalysisRequest)
            .where(AnalysisRequest.id == analysis.id)
            .options(selectinload(AnalysisRequest.findings))
        )
        return result.scalar_one()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/{analysis_id}", response_model=AnalysisResponse)
async def get_analysis(
    analysis_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    result = await session.execute(
        select(AnalysisRequest)
        .where(AnalysisRequest.id == analysis_id)
        .options(selectinload(AnalysisRequest.findings))
    )
    analysis = result.scalar_one_or_none()
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return analysis


@router.get("/study/{study_id}", response_model=list[AnalysisResponse])
async def get_study_analyses(
    study_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    result = await session.execute(
        select(AnalysisRequest)
        .where(AnalysisRequest.study_id == study_id)
        .options(selectinload(AnalysisRequest.findings))
        .order_by(AnalysisRequest.created_at.desc())
    )
    return result.scalars().all()


@router.get("/providers/status")
async def provider_health(current_user: User = Depends(require_any)):
    registry = get_registry()
    health = await registry.health_check_all()
    return {
        "providers": registry.list_providers(),
        "health": health,
    }
