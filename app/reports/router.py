import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.models import User
from app.auth.rbac import require_any, require_doctor
from app.db.session import get_session
from app.images.models import ImageStudy
from app.reports.models import Report, ReportVersion
from app.reports.schemas import (
    ReportCreate,
    ReportResponse,
    ReportUpdate,
    ReportVersionResponse,
)
from app.reports.service import approve_report, generate_report_from_analysis, update_report

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/generate", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def generate_report(
    data: ReportCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_doctor),
):
    try:
        report = await generate_report_from_analysis(
            session=session,
            analysis_id=data.analysis_id,
            user_id=current_user.id,
            language=data.language,
        )
        return report
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    result = await session.execute(select(Report).where(Report.id == report_id))
    report = result.scalar_one_or_none()
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return report


@router.get("/study/{study_id}", response_model=list[ReportResponse])
async def get_study_reports(
    study_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    result = await session.execute(
        select(Report)
        .where(Report.study_id == study_id)
        .order_by(Report.created_at.desc())
    )
    return result.scalars().all()


@router.put("/{report_id}", response_model=ReportResponse)
async def edit_report(
    report_id: uuid.UUID,
    data: ReportUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_doctor),
):
    try:
        report = await update_report(
            session=session,
            report_id=report_id,
            user_id=current_user.id,
            **data.model_dump(exclude_unset=True),
        )
        return report
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{report_id}/approve", response_model=ReportResponse)
async def approve(
    report_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_doctor),
):
    try:
        report = await approve_report(session, report_id, current_user.id)
        return report
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{report_id}/versions", response_model=list[ReportVersionResponse])
async def get_report_versions(
    report_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    result = await session.execute(
        select(ReportVersion)
        .where(ReportVersion.report_id == report_id)
        .order_by(ReportVersion.version.desc())
    )
    return result.scalars().all()


@router.get("/{report_id}/pdf")
async def download_pdf(
    report_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    result = await session.execute(select(Report).where(Report.id == report_id))
    report = result.scalar_one_or_none()
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")

    study_result = await session.execute(
        select(ImageStudy).where(ImageStudy.id == report.study_id)
    )
    study = study_result.scalar_one()

    from app.reports.pdf_generator import generate_pdf
    pdf_bytes = await generate_pdf(report, study)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=report_{report_id}.pdf"},
    )
