from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.rbac import require_any, require_doctor
from app.db.session import get_session
from app.statistics.schemas import DashboardStats, DailyStatsResponse, DateRangeStats
from app.statistics.service import get_dashboard_stats, get_date_range_stats

router = APIRouter(prefix="/statistics", tags=["statistics"])


@router.get("/dashboard", response_model=DashboardStats)
async def dashboard(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    return await get_dashboard_stats(session)


@router.get("/range", response_model=DateRangeStats)
async def stats_range(
    start: date = Query(...),
    end: date = Query(...),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_doctor),
):
    return await get_date_range_stats(session, start, end)
