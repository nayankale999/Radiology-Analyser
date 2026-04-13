"""HL7 FHIR integration for hospital system interoperability."""

import logging
import uuid

import httpx

from app.config import settings
from app.images.models import ImageStudy
from app.reports.models import Report

logger = logging.getLogger(__name__)


async def push_diagnostic_report(report: Report, study: ImageStudy) -> dict | None:
    """Push an approved report to a FHIR server as a DiagnosticReport resource."""
    if not settings.fhir_server_url:
        logger.info("FHIR server not configured, skipping push")
        return None

    fhir_report = {
        "resourceType": "DiagnosticReport",
        "status": "final" if report.status.value == "approved" else "preliminary",
        "category": [
            {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/v2-0074",
                        "code": "RAD",
                        "display": "Radiology",
                    }
                ]
            }
        ],
        "code": {
            "coding": [
                {
                    "system": "http://loinc.org",
                    "code": _modality_to_loinc(study.modality.value),
                    "display": f"{study.modality.value} Report",
                }
            ]
        },
        "subject": {
            "reference": f"Patient/{study.patient_id}",
        },
        "effectiveDateTime": study.study_date.isoformat() if study.study_date else None,
        "conclusion": report.impression,
        "presentedForm": [
            {
                "contentType": "text/plain",
                "data": None,  # Could base64-encode the full report
                "title": "Radiology Report",
            }
        ],
    }

    headers = {"Content-Type": "application/fhir+json"}
    if settings.fhir_auth_token:
        headers["Authorization"] = f"Bearer {settings.fhir_auth_token}"

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.fhir_server_url}/DiagnosticReport",
                json=fhir_report,
                headers=headers,
            )
            response.raise_for_status()
            return response.json()
    except Exception as e:
        logger.error(f"Failed to push FHIR DiagnosticReport: {e}")
        return None


def _modality_to_loinc(modality: str) -> str:
    """Map modality to approximate LOINC code."""
    mapping = {
        "CR": "36643-5",  # Chest X-ray
        "CT": "24627-2",  # CT
        "MR": "24590-2",  # MRI
        "US": "28614-6",  # Ultrasound
        "MG": "24606-6",  # Mammography
        "RET": "32451-7",  # Ophthalmology
    }
    return mapping.get(modality, "18748-4")  # Generic diagnostic imaging
