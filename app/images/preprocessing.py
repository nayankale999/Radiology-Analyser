import base64
import io

import numpy as np
from PIL import Image

# Standard CT window presets
CT_WINDOWS = {
    "lung": {"center": -600, "width": 1500},
    "soft_tissue": {"center": 40, "width": 400},
    "bone": {"center": 400, "width": 1800},
    "brain": {"center": 40, "width": 80},
    "liver": {"center": 60, "width": 160},
}


def preprocess_for_ai(
    image: Image.Image,
    modality: str,
    target_size: tuple[int, int] = (512, 512),
) -> Image.Image:
    """Preprocess image for AI model consumption based on modality."""
    if modality in ("CR", "DX"):
        image = preprocess_xray(image)
    elif modality == "RET":
        image = preprocess_retina(image)
    elif modality == "MR":
        image = preprocess_mri(image)
    # CT preprocessing is handled at the windowing stage

    # Resize to target dimensions
    image = image.resize(target_size, Image.Resampling.LANCZOS)
    return image


def preprocess_xray(image: Image.Image) -> Image.Image:
    """X-ray specific preprocessing: ensure proper contrast."""
    if image.mode != "L":
        image = image.convert("L")

    arr = np.array(image, dtype=np.float64)

    # Auto-contrast: clip top/bottom 1% and stretch
    p1, p99 = np.percentile(arr, [1, 99])
    arr = np.clip(arr, p1, p99)
    arr = ((arr - p1) / max(p99 - p1, 1) * 255).astype(np.uint8)

    return Image.fromarray(arr, mode="L")


def preprocess_retina(image: Image.Image) -> Image.Image:
    """Retina scan preprocessing: color normalization, circular crop."""
    if image.mode != "RGB":
        image = image.convert("RGB")

    arr = np.array(image, dtype=np.float64)

    # Per-channel normalization
    for c in range(3):
        channel = arr[:, :, c]
        cmin, cmax = channel.min(), channel.max()
        if cmax > cmin:
            arr[:, :, c] = (channel - cmin) / (cmax - cmin) * 255

    return Image.fromarray(arr.astype(np.uint8), mode="RGB")


def preprocess_mri(image: Image.Image) -> Image.Image:
    """MRI preprocessing: intensity normalization."""
    if image.mode != "L":
        image = image.convert("L")

    arr = np.array(image, dtype=np.float64)

    # Z-score normalization then rescale to 0-255
    mean_val = arr.mean()
    std_val = arr.std()
    if std_val > 0:
        arr = (arr - mean_val) / std_val
        arr = np.clip(arr, -3, 3)  # Clip at 3 std devs
        arr = ((arr + 3) / 6 * 255).astype(np.uint8)
    else:
        arr = np.zeros_like(arr, dtype=np.uint8)

    return Image.fromarray(arr, mode="L")


def image_to_base64(image: Image.Image, format: str = "PNG") -> str:
    """Convert PIL Image to base64 string for API providers."""
    buffer = io.BytesIO()
    # Convert to RGB if saving as JPEG and image has alpha channel
    if format.upper() == "JPEG" and image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGB")
    image.save(buffer, format=format)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def select_key_slices(pixel_arrays: list[np.ndarray], max_slices: int = 5) -> list[int]:
    """For multi-slice studies (CT/MRI), select the most informative slices.

    Uses variance as a proxy for information content.
    """
    if len(pixel_arrays) <= max_slices:
        return list(range(len(pixel_arrays)))

    # Compute variance per slice
    variances = [arr.var() for arr in pixel_arrays]

    # Get indices of slices with highest variance
    sorted_indices = sorted(range(len(variances)), key=lambda i: variances[i], reverse=True)

    # Return top slices, sorted by position for anatomical order
    selected = sorted(sorted_indices[:max_slices])
    return selected
