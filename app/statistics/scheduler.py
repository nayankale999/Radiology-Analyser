"""Scheduled jobs for statistics aggregation."""

import logging
from datetime import date, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.db.session import async_session_factory
from app.statistics.service import compute_daily_stats

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def end_of_day_job():
    """Run at end of day to compute daily statistics."""
    target = date.today()
    logger.info(f"Running end-of-day statistics for {target}")

    async with async_session_factory() as session:
        try:
            await compute_daily_stats(session, target)
            await session.commit()
            logger.info(f"Daily statistics computed for {target}")
        except Exception as e:
            await session.rollback()
            logger.error(f"Failed to compute daily stats: {e}")


async def weekly_report_job():
    """Run weekly to generate summary report."""
    end = date.today()
    start = end - timedelta(days=7)
    logger.info(f"Running weekly report for {start} to {end}")

    async with async_session_factory() as session:
        try:
            from app.statistics.service import get_date_range_stats
            stats = await get_date_range_stats(session, start, end)
            logger.info(
                f"Weekly stats: {stats.total_studies} studies, "
                f"{stats.total_analyses} analyses, {stats.total_reports} reports"
            )
        except Exception as e:
            logger.error(f"Failed to generate weekly report: {e}")


def setup_scheduler():
    """Configure scheduled jobs."""
    # End of day at 23:59
    scheduler.add_job(end_of_day_job, "cron", hour=23, minute=59, id="eod_stats")

    # Weekly on Sunday at midnight
    scheduler.add_job(weekly_report_job, "cron", day_of_week="sun", hour=0, id="weekly_report")

    # Monthly on 1st at midnight
    scheduler.add_job(weekly_report_job, "cron", day=1, hour=0, id="monthly_report")

    return scheduler
