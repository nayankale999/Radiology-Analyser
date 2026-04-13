import logging
import uuid
from datetime import datetime, timezone

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analysis.models import AnalysisRequest, AnalysisStatus
from app.images.models import ImageStudy
from app.reports.models import Report, ReportStatus, ReportVersion

logger = logging.getLogger(__name__)

# Jinja2 template environment
_template_dir = str(__import__("pathlib").Path(__file__).parent / "templates")
_jinja_env = Environment(
    loader=FileSystemLoader(_template_dir),
    autoescape=select_autoescape(["html"]),
)


async def generate_report_from_analysis(
    session: AsyncSession,
    analysis_id: uuid.UUID,
    user_id: uuid.UUID,
    language: str = "en",
) -> Report:
    """Generate a draft report from a completed analysis."""
    result = await session.execute(
        select(AnalysisRequest)
        .where(AnalysisRequest.id == analysis_id)
        .options(selectinload(AnalysisRequest.findings))
    )
    analysis = result.scalar_one_or_none()
    if analysis is None:
        raise ValueError(f"Analysis {analysis_id} not found")
    if analysis.status != AnalysisStatus.COMPLETED:
        raise ValueError(f"Analysis is not completed (status: {analysis.status.value})")

    # Load study for context
    study_result = await session.execute(
        select(ImageStudy).where(ImageStudy.id == analysis.study_id)
    )
    study = study_result.scalar_one()

    # Build findings narrative from structured findings
    findings_lines = []
    for i, finding in enumerate(analysis.findings, 1):
        severity_display = finding.severity.value.capitalize()
        confidence_pct = f"{finding.confidence * 100:.0f}%"
        line = f"{i}. **{finding.category.capitalize()}**"
        if finding.location:
            line += f" - {finding.location}"
        line += f" ({severity_display}, confidence: {confidence_pct}): {finding.description}"
        if finding.is_incidental:
            line += " [Incidental]"
        findings_lines.append(line)

    findings_narrative = "\n".join(findings_lines) if findings_lines else "No significant findings."

    # Extract impression from analysis output
    parsed = None
    if analysis.raw_response:
        from app.providers.base import BaseProvider
        bp = BaseProvider()
        parsed = bp._parse_response_json(analysis.raw_response)

    impression = parsed.get("impression", "") if parsed else ""
    technique = parsed.get("technique_notes", "") if parsed else ""
    recommendations = parsed.get("recommendations", "") if parsed else ""

    # Build structured data
    structured_data = {
        "findings": [
            {
                "category": f.category,
                "location": f.location,
                "severity": f.severity.value,
                "confidence": f.confidence,
                "description": f.description,
                "is_incidental": f.is_incidental,
            }
            for f in analysis.findings
        ],
        "provider": analysis.provider_name,
        "model": analysis.model_name,
        "processing_time_ms": analysis.processing_time_ms,
    }

    report = Report(
        study_id=analysis.study_id,
        analysis_id=analysis.id,
        version=1,
        status=ReportStatus.DRAFT,
        impression=impression,
        findings_narrative=findings_narrative,
        technique=technique,
        recommendations=recommendations,
        structured_data=structured_data,
        template_used=study.modality.value,
        language=language,
        generated_by="ai",
    )
    session.add(report)
    await session.flush()

    # Create initial version snapshot
    version = ReportVersion(
        report_id=report.id,
        version=1,
        content_snapshot={
            "impression": impression,
            "findings_narrative": findings_narrative,
            "technique": technique,
            "recommendations": recommendations,
        },
        changed_by=user_id,
        change_reason="Initial AI-generated report",
    )
    session.add(version)
    await session.flush()

    # Update study status
    study.status = __import__("app.images.models", fromlist=["StudyStatus"]).StudyStatus.REPORTED

    return report


async def update_report(
    session: AsyncSession,
    report_id: uuid.UUID,
    user_id: uuid.UUID,
    impression: str | None = None,
    findings_narrative: str | None = None,
    technique: str | None = None,
    comparison: str | None = None,
    recommendations: str | None = None,
    change_reason: str | None = None,
) -> Report:
    """Update a report (doctor editing)."""
    result = await session.execute(select(Report).where(Report.id == report_id))
    report = result.scalar_one_or_none()
    if report is None:
        raise ValueError(f"Report {report_id} not found")
    if report.status in (ReportStatus.FINAL,):
        raise ValueError("Cannot edit a finalized report")

    # Apply updates
    if impression is not None:
        report.impression = impression
    if findings_narrative is not None:
        report.findings_narrative = findings_narrative
    if technique is not None:
        report.technique = technique
    if comparison is not None:
        report.comparison = comparison
    if recommendations is not None:
        report.recommendations = recommendations

    report.version += 1
    report.status = ReportStatus.IN_REVIEW
    report.reviewed_by = user_id

    # Create version snapshot
    version = ReportVersion(
        report_id=report.id,
        version=report.version,
        content_snapshot={
            "impression": report.impression,
            "findings_narrative": report.findings_narrative,
            "technique": report.technique,
            "comparison": report.comparison,
            "recommendations": report.recommendations,
        },
        changed_by=user_id,
        change_reason=change_reason or "Doctor edit",
    )
    session.add(version)
    await session.flush()

    return report


async def approve_report(
    session: AsyncSession,
    report_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Report:
    """Approve a report (doctor sign-off)."""
    result = await session.execute(select(Report).where(Report.id == report_id))
    report = result.scalar_one_or_none()
    if report is None:
        raise ValueError(f"Report {report_id} not found")

    report.status = ReportStatus.APPROVED
    report.approved_by = user_id
    report.approved_at = datetime.now(timezone.utc)

    # Update study status
    study_result = await session.execute(
        select(ImageStudy).where(ImageStudy.id == report.study_id)
    )
    study = study_result.scalar_one()
    study.status = __import__("app.images.models", fromlist=["StudyStatus"]).StudyStatus.APPROVED

    await session.flush()
    return report


def render_report_html(report: Report, study: ImageStudy) -> str:
    """Render a report as HTML using Jinja2 templates."""
    try:
        template = _jinja_env.get_template("base_report.html")
    except Exception:
        # Fallback to simple HTML if template not found
        return _render_fallback_html(report, study)

    return template.render(
        report=report,
        study=study,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )


def _render_fallback_html(report: Report, study: ImageStudy) -> str:
    """Simple HTML fallback when templates are not available."""
    return f"""
    <html>
    <head><title>Radiology Report</title></head>
    <body>
        <h1>Radiology Report</h1>
        <p><strong>Patient ID:</strong> {study.patient_id}</p>
        <p><strong>Modality:</strong> {study.modality.value}</p>
        <p><strong>Study Date:</strong> {study.study_date or 'N/A'}</p>
        <hr>
        <h2>Technique</h2>
        <p>{report.technique or 'N/A'}</p>
        <h2>Findings</h2>
        <p>{report.findings_narrative or 'N/A'}</p>
        <h2>Impression</h2>
        <p>{report.impression or 'N/A'}</p>
        <h2>Recommendations</h2>
        <p>{report.recommendations or 'N/A'}</p>
        <hr>
        <p><em>Report Status: {report.status.value}</em></p>
        <p><em>Generated by: {report.generated_by}</em></p>
    </body>
    </html>
    """
