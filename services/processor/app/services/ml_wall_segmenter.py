"""ML-based wall segmentation using CubiCasa5K.

Core wall detection module for the processor. Returns a binary mask
(uint8, 0 or 255) where 255 = wall pixel, at the same resolution as
the input image.

Requires PyTorch and the CubiCasa5K model weights. Will attempt to
auto-download weights on first use.

Environment variables:
  PLANPOP_MODEL_DIR   - Directory for cached model weights
                        (default: ~/.cache/planpop/models)
  CUBICASA_WEIGHTS_URL - URL to download pretrained weights from
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)

DEFAULT_MODEL_DIR = Path.home() / ".cache" / "planpop" / "models"
WEIGHTS_FILENAME = "model_best_val_loss_var.pkl"

# Google Drive file ID for the pretrained weights
_GDRIVE_FILE_ID = "1gRB7ez1e4H7a9Y09lLqRuna0luZO5VRK"

_model = None  # Singleton: loaded model
_model_load_attempted = False  # Prevent repeated failed load attempts


def get_wall_mask_ml(image_bgr: np.ndarray) -> np.ndarray:
    """Generate a wall segmentation mask using the CubiCasa5K model.

    Args:
        image_bgr: Input image in BGR format (OpenCV convention), any resolution.

    Returns:
        Binary mask (uint8, 0 or 255) where 255 = wall pixel,
        at the same resolution as the input image.

    Raises:
        RuntimeError: If the ML model cannot be loaded or inference fails.
    """
    import torch
    import torch.nn.functional as F

    model = _get_model()

    original_h, original_w = image_bgr.shape[:2]

    # Preprocess: BGR → RGB, normalize to [-1, 1], to tensor
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    tensor = (
        torch.from_numpy(image_rgb).float().permute(2, 0, 1).unsqueeze(0)
    )
    tensor = tensor / 255.0 * 2 - 1.0

    # Inference
    with torch.no_grad():
        output = model(tensor)  # [1, 44, H, W]

    # Extract room segmentation (channels 21:33, 12 room classes)
    room_logits = output[0, 21:33]  # [12, H, W]
    room_probs = F.softmax(room_logits, dim=0)  # [12, H, W]
    room_classes = torch.argmax(room_probs, dim=0).cpu().numpy()  # [H, W]

    # Wall = class index 2 in room segmentation
    from app.services.cubicasa.network import WALL_CLASS_INDEX

    wall_mask_small = (room_classes == WALL_CLASS_INDEX).astype(np.uint8) * 255

    # Resize to original image dimensions
    if wall_mask_small.shape != (original_h, original_w):
        wall_mask = cv2.resize(
            wall_mask_small,
            (original_w, original_h),
            interpolation=cv2.INTER_NEAREST,
        )
    else:
        wall_mask = wall_mask_small

    logger.info(
        "ML wall segmentation: %d wall pixels (%.1f%% of image)",
        int(np.count_nonzero(wall_mask)),
        np.count_nonzero(wall_mask) / wall_mask.size * 100,
    )

    return wall_mask


def get_wall_mask_ml_with_semantic(
    image_bgr: np.ndarray,
    semantic_image: Optional[np.ndarray] = None,
    semantic_wall_mask: Optional[np.ndarray] = None,
    combination_mode: str = "semantic_priority",
) -> np.ndarray:
    """Generate enhanced wall mask using CubiCasa5K guided by semantic preprocessing.

    This hybrid approach uses the semantic analysis from Gemini to improve
    CubiCasa5K's wall detection:
    - semantic_image: Feed color-coded image to CubiCasa5K (cleaner input)
    - semantic_wall_mask: Combine CubiCasa5K output with semantic wall mask
    - combination_mode: How to combine the two masks

    Args:
        image_bgr: Original floor plan image in BGR format
        semantic_image: Color-coded semantic image from Gemini (optional)
        semantic_wall_mask: Pre-extracted wall mask from semantic image (optional)
        combination_mode: How to combine masks:
            - "semantic_priority": Use semantic as base, fill gaps with CubiCasa5K
            - "intersection": Only keep pixels both methods agree on
            - "union": Keep pixels from either method
            - "cubicasa_only": Ignore semantic (fallback)

    Returns:
        Binary mask (uint8, 0 or 255) where 255 = wall pixel
    """
    # Decide which image to feed to CubiCasa5K
    if semantic_image is not None:
        # Use the semantic image - CubiCasa5K will have cleaner input
        # with walls clearly colored red, openings blue, etc.
        logger.info("Running CubiCasa5K on semantic-preprocessed image")
        cubicasa_mask = get_wall_mask_ml(semantic_image)
    else:
        # Use original image
        logger.info("Running CubiCasa5K on original image")
        cubicasa_mask = get_wall_mask_ml(image_bgr)

    # If no semantic wall mask provided, just return CubiCasa5K output
    if semantic_wall_mask is None:
        return cubicasa_mask

    # Combine the two masks based on mode
    from app.services.semantic_wall_extractor import combine_semantic_with_cubicasa_mask

    if combination_mode == "cubicasa_only":
        return cubicasa_mask

    combined = combine_semantic_with_cubicasa_mask(
        semantic_wall_mask,
        cubicasa_mask,
        mode=combination_mode,
    )

    # Log statistics
    semantic_pixels = np.count_nonzero(semantic_wall_mask)
    cubicasa_pixels = np.count_nonzero(cubicasa_mask)
    combined_pixels = np.count_nonzero(combined)

    logger.info(
        "Wall mask combination (%s): semantic=%d, cubicasa=%d, combined=%d pixels",
        combination_mode,
        semantic_pixels,
        cubicasa_pixels,
        combined_pixels,
    )

    return combined


def is_ml_available() -> bool:
    """Check whether the ML model can be loaded."""
    try:
        _get_model()
        return True
    except RuntimeError:
        return False


def _get_model():
    """Lazy-load the CubiCasa5K model (singleton).

    Raises:
        RuntimeError: If the model cannot be loaded.
    """
    global _model, _model_load_attempted

    if _model is not None:
        return _model

    if _model_load_attempted:
        raise RuntimeError("CubiCasa5K model failed to load on previous attempt")

    _model_load_attempted = True

    import torch

    from app.services.cubicasa import build_model

    weights_path = _ensure_weights()
    if weights_path is None:
        raise RuntimeError(
            "CubiCasa5K weights not found. Download them to "
            "~/.cache/planpop/models/model_best_val_loss_var.pkl"
        )

    model = build_model()
    checkpoint = torch.load(
        weights_path, map_location="cpu", weights_only=False
    )
    model.load_state_dict(checkpoint["model_state"])
    model.eval()

    _model = model
    logger.info("CubiCasa5K model loaded from %s", weights_path)
    return _model


def _ensure_weights() -> Optional[Path]:
    """Return path to model weights, downloading if necessary."""
    model_dir = Path(
        os.environ.get("PLANPOP_MODEL_DIR", str(DEFAULT_MODEL_DIR))
    )
    model_dir.mkdir(parents=True, exist_ok=True)
    weights_path = model_dir / WEIGHTS_FILENAME

    if weights_path.exists():
        return weights_path

    # Try custom URL first
    custom_url = os.environ.get("CUBICASA_WEIGHTS_URL")
    if custom_url:
        if _download_url(custom_url, weights_path):
            return weights_path

    # Try Google Drive download
    if _download_from_gdrive(_GDRIVE_FILE_ID, weights_path):
        return weights_path

    logger.warning(
        "Could not download model weights. To use ML segmentation, "
        "manually download the CubiCasa5K weights to %s",
        weights_path,
    )
    return None


def _download_url(url: str, dest: Path) -> bool:
    """Download a file from a URL."""
    try:
        import urllib.request

        logger.info("Downloading CubiCasa5K weights from %s ...", url)
        urllib.request.urlretrieve(url, str(dest))
        logger.info("Download complete: %s", dest)
        return True
    except Exception as exc:
        logger.warning("Failed to download from %s: %s", url, exc)
        if dest.exists():
            dest.unlink()
        return False


def _download_from_gdrive(file_id: str, dest: Path) -> bool:
    """Download a file from Google Drive using the confirm-token flow."""
    try:
        import urllib.request
        import http.cookiejar

        logger.info("Downloading CubiCasa5K weights from Google Drive ...")

        url = f"https://drive.google.com/uc?export=download&id={file_id}"

        # Google Drive uses a confirmation page for large files
        cj = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(cj)
        )

        # First request to get confirmation token
        response = opener.open(url)
        content = response.read()

        # Check if we got the file or a confirmation page
        if len(content) > 1_000_000:
            # Got the file directly
            dest.write_bytes(content)
            logger.info("Download complete: %s (%d bytes)", dest, len(content))
            return True

        # Look for confirmation token in the response
        html = content.decode("utf-8", errors="ignore")
        import re

        match = re.search(r'confirm=([0-9A-Za-z_-]+)', html)
        if match:
            confirm_url = f"{url}&confirm={match.group(1)}"
            response = opener.open(confirm_url)
            content = response.read()
            dest.write_bytes(content)
            logger.info(
                "Download complete (confirmed): %s (%d bytes)",
                dest,
                len(content),
            )
            return True

        # Try the uuid-based download
        match = re.search(r'id="downloadForm".*?action="(.*?)"', html, re.DOTALL)
        if match:
            download_url = match.group(1).replace("&amp;", "&")
            # Also look for uuid
            uuid_match = re.search(r'name="uuid" value="(.*?)"', html)
            if uuid_match:
                download_url += f"&uuid={uuid_match.group(1)}"
            response = opener.open(download_url)
            content = response.read()
            dest.write_bytes(content)
            logger.info(
                "Download complete (form): %s (%d bytes)",
                dest,
                len(content),
            )
            return True

        logger.warning("Could not parse Google Drive download page")
        return False

    except Exception as exc:
        logger.warning("Failed to download from Google Drive: %s", exc)
        if dest.exists():
            dest.unlink()
        return False
