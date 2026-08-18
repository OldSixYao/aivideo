from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from app.image_processing import preprocess_garment


def test_preprocess_composites_transparency_crops_and_writes_thumbnail(tmp_path: Path) -> None:
    source = tmp_path / "transparent.png"
    image = Image.new("RGBA", (300, 500), (255, 255, 255, 0))
    ImageDraw.Draw(image).rectangle((80, 80, 220, 420), fill=(35, 120, 210, 255))
    image.save(source)

    result = preprocess_garment(source, tmp_path / "processed", tmp_path / "thumbs", stem="asset-001")

    assert result.width == result.height == 2048
    assert result.processed_path.is_file()
    assert result.thumbnail_path.is_file()
    with Image.open(result.processed_path) as processed, Image.open(result.thumbnail_path) as thumbnail:
        assert processed.size == (2048, 2048)
        assert processed.mode == "RGB"
        assert thumbnail.size == (320, 320)
        assert processed.getpixel((0, 0)) == (255, 255, 255)
        assert processed.getpixel((1024, 1024)) != (255, 255, 255)


def test_preprocess_applies_exif_orientation(tmp_path: Path) -> None:
    source = tmp_path / "oriented.jpg"
    image = Image.new("RGB", (100, 200), (255, 255, 255))
    ImageDraw.Draw(image).rectangle((20, 20, 80, 80), fill=(220, 40, 40))
    exif = image.getexif()
    exif[274] = 6
    image.save(source, exif=exif)

    result = preprocess_garment(source, tmp_path / "processed", tmp_path / "thumbs", stem="oriented")

    with Image.open(result.processed_path) as processed:
        assert processed.size == (2048, 2048)
        assert processed.getbbox() is not None


def test_preprocess_rejects_blank_images_and_path_traversal(tmp_path: Path) -> None:
    source = tmp_path / "blank.png"
    Image.new("RGB", (100, 100), (255, 255, 255)).save(source)

    with pytest.raises(ValueError, match="no visible garment"):
        preprocess_garment(source, tmp_path / "processed", tmp_path / "thumbs", stem="blank")
    with pytest.raises(ValueError, match="simple file name"):
        preprocess_garment(source, tmp_path / "processed", tmp_path / "thumbs", stem="..\\escape")
