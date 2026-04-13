import io
import logging
from pathlib import Path

from app.images.models import ImageStudy
from app.images.storage import get_storage
from app.reports.models import Report
from app.reports.service import render_report_html

logger = logging.getLogger(__name__)


async def generate_pdf(report: Report, study: ImageStudy) -> bytes:
    """Generate a PDF from a report using WeasyPrint."""
    html_content = render_report_html(report, study)

    try:
        from weasyprint import HTML
        pdf_bytes = HTML(string=html_content).write_pdf()
        return pdf_bytes
    except ImportError:
        logger.warning("WeasyPrint not installed, returning HTML as bytes")
        return html_content.encode("utf-8")
    except Exception as e:
        logger.error(f"PDF generation failed: {e}")
        raise


async def generate_and_store_pdf(report: Report, study: ImageStudy) -> str:
    """Generate PDF and store it, returning the storage path."""
    pdf_bytes = await generate_pdf(report, study)

    storage = get_storage()
    pdf_path = f"{study.study_instance_uid}/reports/{report.id}.pdf"
    await storage.save(pdf_path, pdf_bytes)

    return pdf_path
