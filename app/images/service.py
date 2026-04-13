import uuid
from pathlib import Path

from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.images.dicom_handler import (
    generate_thumbnail,
    image_to_bytes,
    map_dicom_modality,
    parse_dicom_file,
    parse_standard_image,
    pixel_array_to_image,
)
from app.images.models import ImageInstance, ImageSeries, ImageStudy, Modality, StudyPriority
from app.images.storage import get_storage


DICOM_EXTENSIONS = {".dcm", ".dicom"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp"}


async def process_upload(
    session: AsyncSession,
    file_bytes: bytes,
    filename: str,
    user_id: uuid.UUID,
    patient_id: str,
    modality: Modality | None = None,
    body_part: str | None = None,
    clinical_history: str | None = None,
    priority: StudyPriority = StudyPriority.ROUTINE,
) -> ImageStudy:
    """Process an uploaded medical image file and create database records."""
    storage = get_storage()
    ext = Path(filename).suffix.lower()

    if ext in DICOM_EXTENSIONS or ext == "":
        return await _process_dicom_upload(
            session, storage, file_bytes, filename, user_id,
            patient_id, modality, body_part, clinical_history, priority,
        )
    elif ext in IMAGE_EXTENSIONS:
        return await _process_image_upload(
            session, storage, file_bytes, filename, user_id,
            patient_id, modality, body_part, clinical_history, priority,
        )
    else:
        raise ValueError(f"Unsupported file format: {ext}")


async def _process_dicom_upload(
    session, storage, file_bytes, filename, user_id,
    patient_id, modality, body_part, clinical_history, priority,
) -> ImageStudy:
    """Process a DICOM file upload."""
    parsed = parse_dicom_file(file_bytes)
    meta = parsed["metadata"]

    study_uid = meta.get("study_instance_uid", str(uuid.uuid4()))
    series_uid = meta.get("series_instance_uid", str(uuid.uuid4()))
    sop_uid = meta.get("sop_instance_uid", str(uuid.uuid4()))

    # Determine modality from DICOM if not provided
    if modality is None:
        modality = map_dicom_modality(meta.get("modality", "OT"))

    # Store the DICOM file
    file_path = f"{study_uid}/{series_uid}/{sop_uid}.dcm"
    await storage.save(file_path, file_bytes)

    # Generate thumbnail if pixel data exists
    thumbnail_path = None
    if parsed["pixel_array"] is not None:
        wc = meta.get("window_center")
        ww = meta.get("window_width")
        if isinstance(wc, list):
            wc = wc[0]
        if isinstance(ww, list):
            ww = ww[0]

        image = pixel_array_to_image(parsed["pixel_array"], wc, ww)
        thumb = generate_thumbnail(image)
        thumb_bytes = image_to_bytes(thumb)
        thumbnail_path = f"{study_uid}/thumbnails/{sop_uid}.png"
        await storage.save(thumbnail_path, thumb_bytes)

    # Create or get study
    study = ImageStudy(
        patient_id=patient_id or meta.get("patient_id", "UNKNOWN"),
        patient_name=meta.get("patient_name"),
        study_instance_uid=study_uid,
        study_date=_parse_date(meta.get("study_date")),
        modality=modality,
        body_part=body_part or meta.get("body_part"),
        description=meta.get("study_description"),
        referring_physician=meta.get("referring_physician"),
        institution=meta.get("institution"),
        clinical_history=clinical_history,
        uploaded_by=user_id,
        priority=priority,
        file_path=file_path,
        thumbnail_path=thumbnail_path,
        metadata_json=meta.get("full_header"),
    )
    session.add(study)
    await session.flush()

    # Create series
    series = ImageSeries(
        study_id=study.id,
        series_instance_uid=series_uid,
        series_number=meta.get("series_number"),
        series_description=meta.get("series_description"),
        num_instances=1,
    )
    session.add(series)
    await session.flush()

    # Create instance
    instance = ImageInstance(
        series_id=series.id,
        sop_instance_uid=sop_uid,
        instance_number=meta.get("instance_number"),
        file_path=file_path,
        file_size_bytes=len(file_bytes),
        pixel_data_hash=parsed["pixel_hash"],
    )
    session.add(instance)
    await session.flush()

    return study


async def _process_image_upload(
    session, storage, file_bytes, filename, user_id,
    patient_id, modality, body_part, clinical_history, priority,
) -> ImageStudy:
    """Process a standard image file upload (PNG, JPEG, etc.)."""
    parsed = parse_standard_image(file_bytes, filename)
    meta = parsed["metadata"]

    study_uid = meta["study_instance_uid"]
    series_uid = meta["series_instance_uid"]
    sop_uid = meta["sop_instance_uid"]

    # Store image
    ext = Path(filename).suffix.lower()
    file_path = f"{study_uid}/{series_uid}/{sop_uid}{ext}"
    await storage.save(file_path, file_bytes)

    # Generate thumbnail
    thumb = generate_thumbnail(parsed["image"])
    thumb_bytes = image_to_bytes(thumb)
    thumbnail_path = f"{study_uid}/thumbnails/{sop_uid}.png"
    await storage.save(thumbnail_path, thumb_bytes)

    study = ImageStudy(
        patient_id=patient_id,
        study_instance_uid=study_uid,
        modality=modality or Modality.OT,
        body_part=body_part,
        clinical_history=clinical_history,
        uploaded_by=user_id,
        priority=priority,
        file_path=file_path,
        thumbnail_path=thumbnail_path,
        metadata_json={"filename": filename, "width": meta["columns"], "height": meta["rows"]},
    )
    session.add(study)
    await session.flush()

    series = ImageSeries(
        study_id=study.id,
        series_instance_uid=series_uid,
        num_instances=1,
    )
    session.add(series)
    await session.flush()

    instance = ImageInstance(
        series_id=series.id,
        sop_instance_uid=sop_uid,
        file_path=file_path,
        file_size_bytes=len(file_bytes),
        pixel_data_hash=parsed["pixel_hash"],
    )
    session.add(instance)
    await session.flush()

    return study


def _parse_date(date_str: str | None):
    """Parse DICOM date format (YYYYMMDD)."""
    if not date_str:
        return None
    try:
        from datetime import date
        return date(int(date_str[:4]), int(date_str[4:6]), int(date_str[6:8]))
    except (ValueError, IndexError):
        return None
