import hashlib
import io
import json
import uuid
from datetime import date, datetime
from pathlib import Path

import numpy as np
from PIL import Image

from app.images.models import Modality


def parse_dicom_file(file_bytes: bytes) -> dict:
    """Parse a DICOM file and extract metadata + pixel data."""
    import pydicom
    from pydicom.errors import InvalidDicomError

    try:
        ds = pydicom.dcmread(io.BytesIO(file_bytes))
    except InvalidDicomError:
        raise ValueError("Invalid DICOM file")

    metadata = extract_metadata(ds)
    pixel_array = extract_pixel_data(ds)
    pixel_hash = hashlib.sha256(pixel_array.tobytes()).hexdigest() if pixel_array is not None else None

    return {
        "metadata": metadata,
        "pixel_array": pixel_array,
        "pixel_hash": pixel_hash,
        "dataset": ds,
    }


def extract_metadata(ds) -> dict:
    """Extract all relevant DICOM metadata tags into a dict."""
    meta = {}

    tag_map = {
        "PatientID": "patient_id",
        "PatientName": "patient_name",
        "StudyInstanceUID": "study_instance_uid",
        "SeriesInstanceUID": "series_instance_uid",
        "SOPInstanceUID": "sop_instance_uid",
        "StudyDate": "study_date",
        "Modality": "modality",
        "BodyPartExamined": "body_part",
        "StudyDescription": "study_description",
        "SeriesDescription": "series_description",
        "SeriesNumber": "series_number",
        "InstanceNumber": "instance_number",
        "ReferringPhysicianName": "referring_physician",
        "InstitutionName": "institution",
        "Rows": "rows",
        "Columns": "columns",
        "BitsAllocated": "bits_allocated",
        "BitsStored": "bits_stored",
        "WindowCenter": "window_center",
        "WindowWidth": "window_width",
        "RescaleIntercept": "rescale_intercept",
        "RescaleSlope": "rescale_slope",
        "PhotometricInterpretation": "photometric_interpretation",
        "PixelSpacing": "pixel_spacing",
        "SliceThickness": "slice_thickness",
    }

    for dicom_tag, key in tag_map.items():
        if hasattr(ds, dicom_tag):
            value = getattr(ds, dicom_tag)
            if hasattr(value, "original_string"):
                meta[key] = str(value)
            elif isinstance(value, (list, tuple)):
                meta[key] = [float(v) for v in value]
            elif isinstance(value, (int, float)):
                meta[key] = value
            else:
                meta[key] = str(value)

    # Store full header as JSON-safe dict
    full_header = {}
    for elem in ds:
        if elem.tag.group == 0x7FE0:  # Skip pixel data
            continue
        try:
            full_header[str(elem.tag)] = {
                "keyword": elem.keyword,
                "VR": elem.VR,
                "value": str(elem.value)[:500],  # Truncate long values
            }
        except Exception:
            pass

    meta["full_header"] = full_header
    return meta


def extract_pixel_data(ds) -> np.ndarray | None:
    """Extract pixel data as numpy array, applying rescale if present."""
    if not hasattr(ds, "pixel_array"):
        return None

    try:
        pixels = ds.pixel_array.astype(np.float64)
    except Exception:
        return None

    # Apply rescale slope/intercept (e.g., for CT Hounsfield units)
    slope = getattr(ds, "RescaleSlope", 1.0)
    intercept = getattr(ds, "RescaleIntercept", 0.0)
    pixels = pixels * float(slope) + float(intercept)

    return pixels


def apply_windowing(pixels: np.ndarray, window_center: float, window_width: float) -> np.ndarray:
    """Apply DICOM windowing to pixel data for display."""
    lower = window_center - window_width / 2
    upper = window_center + window_width / 2
    windowed = np.clip(pixels, lower, upper)
    windowed = ((windowed - lower) / (upper - lower) * 255).astype(np.uint8)
    return windowed


def pixel_array_to_image(
    pixels: np.ndarray,
    window_center: float | None = None,
    window_width: float | None = None,
) -> Image.Image:
    """Convert pixel array to PIL Image with optional windowing."""
    if window_center is not None and window_width is not None:
        display = apply_windowing(pixels, window_center, window_width)
    else:
        # Auto-window: use full range
        pmin, pmax = pixels.min(), pixels.max()
        if pmax > pmin:
            display = ((pixels - pmin) / (pmax - pmin) * 255).astype(np.uint8)
        else:
            display = np.zeros_like(pixels, dtype=np.uint8)

    # Handle multi-frame or 3D data - take middle slice
    if display.ndim == 3:
        mid = display.shape[0] // 2
        display = display[mid]

    return Image.fromarray(display, mode="L")


def generate_thumbnail(image: Image.Image, size: tuple[int, int] = (256, 256)) -> Image.Image:
    """Generate a thumbnail from a PIL Image."""
    thumb = image.copy()
    thumb.thumbnail(size, Image.Resampling.LANCZOS)
    return thumb


def map_dicom_modality(modality_str: str) -> Modality:
    """Map DICOM modality code to our Modality enum."""
    mapping = {
        "CR": Modality.CR,
        "DX": Modality.CR,  # Digital X-ray maps to CR
        "CT": Modality.CT,
        "MR": Modality.MR,
        "US": Modality.US,
        "XA": Modality.XA,
        "RF": Modality.RF,
        "MG": Modality.MG,
        "PT": Modality.PT,
        "OP": Modality.RET,  # Ophthalmic Photography
        "OPT": Modality.RET,  # Optical Coherence Tomography
    }
    return mapping.get(modality_str, Modality.OT)


def image_to_bytes(image: Image.Image, format: str = "PNG") -> bytes:
    """Convert PIL Image to bytes."""
    buffer = io.BytesIO()
    image.save(buffer, format=format)
    return buffer.getvalue()


def parse_standard_image(file_bytes: bytes, filename: str) -> dict:
    """Parse a standard image file (PNG, JPEG, etc.) for non-DICOM uploads."""
    image = Image.open(io.BytesIO(file_bytes))
    pixel_hash = hashlib.sha256(file_bytes).hexdigest()

    return {
        "metadata": {
            "study_instance_uid": str(uuid.uuid4()),
            "series_instance_uid": str(uuid.uuid4()),
            "sop_instance_uid": str(uuid.uuid4()),
            "rows": image.height,
            "columns": image.width,
            "filename": filename,
        },
        "image": image,
        "pixel_hash": pixel_hash,
    }
