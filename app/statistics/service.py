import logging
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis.models import AnalysisRequest, AnalysisStatus, Finding, FindingSeverity
from app.images.models import ImageStudy, StudyStatus
from app.reports.models import Report, ReportStatus
from app.statistics.models import DailyStatistics
from app.statistics.schemas import DashboardStats, DateRangeStats

logger = logging.getLogger(__name__)


async def get_dashboard_stats(session: AsyncSession) -> DashboardStats:
    """Get live dashboard statistics for today."""
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    # Studies uploaded today
    studies_today = (await session.execute(
        select(func.count()).select_from(ImageStudy).where(ImageStudy.created_at >= today_start)
    )).scalar() or 0

    # Analyses completed today
    analyses_today = (await session.execute(
        select(func.count()).select_from(AnalysisRequest).where(
            AnalysisRequest.created_at >= today_start,
            AnalysisRequest.status == AnalysisStatus.COMPLETED,
        )
    )).scalar() or 0

    # Reports approved today
    reports_approved = (await session.execute(
        select(func.count()).select_from(Report).where(
            Report.approved_at >= today_start,
            Report.status == ReportStatus.APPROVED,
        )
    )).scalar() or 0

    # Avg processing time today
    avg_time = (await session.execute(
        select(func.avg(AnalysisRequest.processing_time_ms)).where(
            AnalysisRequest.created_at >= today_start,
            AnalysisRequest.status == AnalysisStatus.COMPLETED,
        )
    )).scalar()

    # Pending analyses
    pending_analyses = (await session.execute(
        select(func.count()).select_from(AnalysisRequest).where(
            AnalysisRequest.status.in_([AnalysisStatus.QUEUED, AnalysisStatus.PROCESSING])
        )
    )).scalar() or 0

    # Pending reports
    pending_reports = (await session.execute(
        select(func.count()).select_from(Report).where(
            Report.status.in_([ReportStatus.DRAFT, ReportStatus.IN_REVIEW])
        )
    )).scalar() or 0

    # Critical findings today
    critical = (await session.execute(
        select(func.count()).select_from(Finding).where(
            Finding.created_at >= today_start,
            Finding.severity == FindingSeverity.CRITICAL,
        )
    )).scalar() or 0

    return DashboardStats(
        total_studies_today=studies_today,
        total_analyses_today=analyses_today,
        total_reports_approved_today=reports_approved,
        avg_processing_time_ms=int(avg_time) if avg_time else None,
        pending_analyses=pending_analyses,
        pending_reports=pending_reports,
        critical_findings_today=critical,
    )


async def get_date_range_stats(
    session: AsyncSession,
    start_date: date,
    end_date: date,
) -> DateRangeStats:
    """Get aggregated statistics for a date range."""
    start_dt = datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date + timedelta(days=1), datetime.min.time()).replace(
        tzinfo=timezone.utc
    )

    # Total studies
    total_studies = (await session.execute(
        select(func.count()).select_from(ImageStudy).where(
            ImageStudy.created_at >= start_dt,
            ImageStudy.created_at < end_dt,
        )
    )).scalar() or 0

    # Total analyses
    total_analyses = (await session.execute(
        select(func.count()).select_from(AnalysisRequest).where(
            AnalysisRequest.created_at >= start_dt,
            AnalysisRequest.created_at < end_dt,
            AnalysisRequest.status == AnalysisStatus.COMPLETED,
        )
    )).scalar() or 0

    # Total reports
    total_reports = (await session.execute(
        select(func.count()).select_from(Report).where(
            Report.created_at >= start_dt,
            Report.created_at < end_dt,
        )
    )).scalar() or 0

    # Avg processing time
    avg_time = (await session.execute(
        select(func.avg(AnalysisRequest.processing_time_ms)).where(
            AnalysisRequest.created_at >= start_dt,
            AnalysisRequest.created_at < end_dt,
            AnalysisRequest.status == AnalysisStatus.COMPLETED,
        )
    )).scalar()

    # Studies by modality
    modality_result = await session.execute(
        select(ImageStudy.modality, func.count())
        .where(ImageStudy.created_at >= start_dt, ImageStudy.created_at < end_dt)
        .group_by(ImageStudy.modality)
    )
    studies_by_modality = {row[0].value: row[1] for row in modality_result.all()}

    # Provider comparison
    provider_result = await session.execute(
        select(
            AnalysisRequest.provider_name,
            func.count(),
            func.avg(AnalysisRequest.processing_time_ms),
        )
        .where(
            AnalysisRequest.created_at >= start_dt,
            AnalysisRequest.created_at < end_dt,
            AnalysisRequest.status == AnalysisStatus.COMPLETED,
        )
        .group_by(AnalysisRequest.provider_name)
    )
    provider_comparison = {
        row[0]: {"count": row[1], "avg_time_ms": int(row[2]) if row[2] else None}
        for row in provider_result.all()
    }

    # Studies by day (for chart)
    daily_result = await session.execute(
        select(
            func.date_trunc("day", ImageStudy.created_at).label("day"),
            func.count(),
        )
        .where(ImageStudy.created_at >= start_dt, ImageStudy.created_at < end_dt)
        .group_by("day")
        .order_by("day")
    )
    studies_by_day = [
        {"date": str(row[0].date()), "count": row[1]} for row in daily_result.all()
    ]

    return DateRangeStats(
        start_date=start_date,
        end_date=end_date,
        total_studies=total_studies,
        total_analyses=total_analyses,
        total_reports=total_reports,
        avg_processing_time_ms=int(avg_time) if avg_time else None,
        avg_accuracy=None,  # Computed from feedback stats
        studies_by_modality=studies_by_modality,
        studies_by_day=studies_by_day,
        provider_comparison=provider_comparison,
    )


async def compute_daily_stats(session: AsyncSession, target_date: date) -> DailyStatistics:
    """Compute and store daily statistics. Called by scheduler."""
    range_stats = await get_date_range_stats(session, target_date, target_date)

    # Check if already exists
    result = await session.execute(
        select(DailyStatistics).where(DailyStatistics.date == target_date)
    )
    daily = result.scalar_one_or_none()

    if daily is None:
        daily = DailyStatistics(date=target_date)
        session.add(daily)

    daily.total_studies = range_stats.total_studies
    daily.studies_by_modality = range_stats.studies_by_modality
    daily.total_analyses = range_stats.total_analyses
    daily.avg_processing_time_ms = range_stats.avg_processing_time_ms
    daily.provider_breakdown = range_stats.provider_comparison
    daily.total_reports_approved = range_stats.total_reports

    await session.flush()
    return daily
