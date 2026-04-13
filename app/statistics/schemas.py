from datetime import date

from pydantic import BaseModel


class DashboardStats(BaseModel):
    total_studies_today: int
    total_analyses_today: int
    total_reports_approved_today: int
    avg_processing_time_ms: int | None
    pending_analyses: int
    pending_reports: int
    critical_findings_today: int


class DailyStatsResponse(BaseModel):
    date: date
    total_studies: int
    studies_by_modality: dict | None
    total_analyses: int
    avg_processing_time_ms: int | None
    accuracy_score: float | None
    provider_breakdown: dict | None
    findings_distribution: dict | None
    report_turnaround_avg_min: float | None
    total_reports_approved: int
    total_critical_findings: int

    model_config = {"from_attributes": True}


class DateRangeStats(BaseModel):
    start_date: date
    end_date: date
    total_studies: int
    total_analyses: int
    total_reports: int
    avg_processing_time_ms: int | None
    avg_accuracy: float | None
    studies_by_modality: dict
    studies_by_day: list[dict]
    provider_comparison: dict
