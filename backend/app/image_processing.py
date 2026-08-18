from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageOps


WHITE = (255, 255, 255)
DEFAULT_BACKGROUND_THRESHOLD = 12


@dataclass(frozen=True)
class PreprocessedImage:
    processed_path: Path
    thumbnail_path: Path
    sha256: str
    width: int
    height: int


def preprocess_garment(
    source_path: Path,
    processed_root: Path,
    thumbnail_root: Path,
    *,
    stem: str,
    target_size: int = 2048,
    thumbnail_size: int = 320,
    background_threshold: int = DEFAULT_BACKGROUND_THRESHOLD,
) -> PreprocessedImage:
    """Normalize one garment image into a white square and a thumbnail."""
    _validate_dimensions(target_size, thumbnail_size)
    _validate_stem(stem)
    if not source_path.is_file():
        raise ValueError("source image does not exist")

    with Image.open(source_path) as source:
        oriented = ImageOps.exif_transpose(source)
        rgba = oriented.convert("RGBA")
        white_layer = Image.new("RGBA", rgba.size, WHITE + (255,))
        composited = Image.alpha_composite(white_layer, rgba).convert("RGB")
        bbox = _foreground_bbox(composited, background_threshold)
        if bbox is None:
            raise ValueError("image has no visible garment foreground")
        cropped = composited.crop(_padded_box(bbox, composited.size, 0.06))

    output = Image.new("RGB", (target_size, target_size), WHITE)
    contained = ImageOps.contain(cropped, (int(target_size * 0.88), int(target_size * 0.88)))
    offset = ((target_size - contained.width) // 2, (target_size - contained.height) // 2)
    output.paste(contained, offset)

    processed_root.mkdir(parents=True, exist_ok=True)
    thumbnail_root.mkdir(parents=True, exist_ok=True)
    processed_path = processed_root / f"{stem}.png"
    thumbnail_path = thumbnail_root / f"{stem}.png"
    _save_atomic(output, processed_path)
    _save_atomic(output.resize((thumbnail_size, thumbnail_size), Image.Resampling.LANCZOS), thumbnail_path)
    digest = hashlib.sha256(processed_path.read_bytes()).hexdigest()
    return PreprocessedImage(processed_path, thumbnail_path, digest, target_size, target_size)


def _foreground_bbox(image: Image.Image, threshold: int) -> tuple[int, int, int, int] | None:
    if not 0 <= threshold <= 255:
        raise ValueError("background threshold must be between 0 and 255")
    background = Image.new("RGB", image.size, WHITE)
    difference = ImageChops.difference(image, background).convert("L")
    mask = difference.point(lambda pixel: 255 if pixel > threshold else 0)
    return mask.getbbox()


def _padded_box(
    bbox: tuple[int, int, int, int], size: tuple[int, int], ratio: float
) -> tuple[int, int, int, int]:
    left, top, right, bottom = bbox
    width, height = right - left, bottom - top
    horizontal = int(width * ratio)
    vertical = int(height * ratio)
    return (
        max(0, left - horizontal),
        max(0, top - vertical),
        min(size[0], right + horizontal),
        min(size[1], bottom + vertical),
    )


def _save_atomic(image: Image.Image, destination: Path) -> None:
    temporary = destination.with_name(f".{destination.name}.tmp")
    image.save(temporary, format="PNG", optimize=True)
    os.replace(temporary, destination)


def _validate_dimensions(target_size: int, thumbnail_size: int) -> None:
    if target_size < 1 or thumbnail_size < 1:
        raise ValueError("output dimensions must be positive")
    if thumbnail_size > target_size:
        raise ValueError("thumbnail cannot be larger than the processed image")


def _validate_stem(stem: str) -> None:
    if not stem or Path(stem).name != stem or stem in {".", ".."}:
        raise ValueError("output stem must be a simple file name")
