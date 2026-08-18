from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from app.config import Settings
from app.models import Asset, GenerationJob, Product
from worker.tasks import preprocess_job


def make_source(path: Path) -> None:
    image = Image.new("RGBA", (240, 320), (255, 255, 255, 0))
    ImageDraw.Draw(image).rectangle((60, 45, 180, 270), fill=(35, 120, 210, 255))
    image.save(path)


def test_worker_preprocessing_persists_processed_asset_and_is_idempotent(db, tmp_path: Path) -> None:
    source = tmp_path / "original.png"
    make_source(source)
    product = Product(sku="SKU-PREPROCESS-001", name="Preprocess garment", selling_points=["blue color"])
    db.add(product)
    db.flush()
    job = GenerationJob(product=product)
    db.add(job)
    db.flush()
    db.add(
        Asset(
            product=product,
            type="GARMENT_ORIGINAL",
            path=str(source),
            mime_type="image/png",
            metadata_json={},
        )
    )
    db.commit()
    settings = Settings(asset_root=tmp_path / "assets", output_root=tmp_path / "outputs", secret_root=tmp_path / "secrets")

    first = preprocess_job(db, job, settings)
    db.commit()
    second = preprocess_job(db, job, settings)

    assert first.processed_path == second.processed_path
    assert first.thumbnail_path == second.thumbnail_path
    processed_assets = db.query(Asset).filter(Asset.type == "GARMENT_PROCESSED").all()
    assert len(processed_assets) == 1
    assert Path(processed_assets[0].metadata_json["thumbnail_path"]).is_file()


def test_worker_preprocessing_requires_active_original(db, tmp_path: Path) -> None:
    product = Product(sku="SKU-PREPROCESS-002", name="Missing garment", selling_points=["blue color"])
    db.add(product)
    db.flush()
    job = GenerationJob(product=product)
    db.add(job)
    db.commit()
    settings = Settings(asset_root=tmp_path / "assets", output_root=tmp_path / "outputs", secret_root=tmp_path / "secrets")

    with pytest.raises(ValueError, match="no active garment image"):
        preprocess_job(db, job, settings)
