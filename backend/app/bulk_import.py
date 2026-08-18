from __future__ import annotations

import csv
import hashlib
import io
import json
import mimetypes
import secrets
import shutil
from pathlib import Path

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Asset, Product
from app.schemas import ProductCreate
from app.storage import safe_child


REQUIRED_COLUMNS = {"sku", "name", "category", "selling_points", "image_path"}
MAX_IMPORT_ROWS = 1000


class CsvImportError(ValueError):
    pass


def _selling_points(value: str) -> list[str]:
    value = value.strip()
    if value.startswith("["):
        parsed = json.loads(value)
        if not isinstance(parsed, list):
            raise ValueError("selling_points JSON must be an array")
        return [str(item) for item in parsed]
    return [item.strip() for item in value.replace(";", "|").split("|")]


def _source_path(value: str, settings: Settings) -> Path:
    raw = Path(value.strip())
    root = settings.csv_import_root.resolve()
    managed_root = (settings.asset_root / "original").resolve()
    source = (raw if raw.is_absolute() else root / raw).resolve()
    if not (source == root or root in source.parents or source == managed_root or managed_root in source.parents):
        raise ValueError("image_path is outside CSV_IMPORT_ROOT")
    if not source.is_file():
        raise ValueError("image file does not exist")
    return source


def _copy_image(source: Path, settings: Settings) -> tuple[str, str, str, int, int]:
    try:
        with Image.open(source) as image:
            image.verify()
            width, height = image.size
            image_format = (image.format or "").lower()
    except Exception as exc:
        raise ValueError("image file is invalid") from exc
    mime_type = Image.MIME.get(image_format.upper(), mimetypes.guess_type(source.name)[0] or "")
    if mime_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise ValueError("image must be JPG, PNG, or WebP")
    content_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    target = safe_child(settings.asset_root / "original", f"{secrets.token_hex(16)}{source.suffix.lower()}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    return str(target), content_hash, mime_type, width, height


def import_products_csv(db: Session, content: bytes, settings: Settings) -> dict:
    try:
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
    except (UnicodeDecodeError, csv.Error) as exc:
        raise CsvImportError("CSV must be UTF-8 encoded") from exc
    if not reader.fieldnames:
        raise CsvImportError("CSV header is required")
    columns = {column.strip() for column in reader.fieldnames if column}
    missing = sorted(REQUIRED_COLUMNS - columns)
    if missing:
        raise CsvImportError(f"missing required columns: {', '.join(missing)}")

    created: list[dict] = []
    errors: list[dict] = []
    for row_number, row in enumerate(reader, start=2):
        if row_number > MAX_IMPORT_ROWS + 1:
            errors.append({"row": row_number, "sku": (row.get("sku") or "").strip(), "errors": [f"maximum {MAX_IMPORT_ROWS} rows"]})
            continue
        sku = (row.get("sku") or "").strip()
        row_errors: list[str] = []
        try:
            payload = ProductCreate.model_validate(
                {
                    "sku": sku,
                    "name": row.get("name"),
                    "category": row.get("category"),
                    "description": row.get("description") or None,
                    "selling_points": _selling_points(row.get("selling_points") or ""),
                    "color_name": row.get("color_name") or None,
                    "material": row.get("material") or None,
                    "price": row.get("price") or None,
                    "currency": row.get("currency") or "USD",
                }
            )
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            row_errors.append(str(exc))
            payload = None

        source = None
        try:
            source = _source_path(row.get("image_path") or "", settings)
        except ValueError as exc:
            row_errors.append(str(exc))
        if payload is not None and db.scalar(select(Product.id).where(Product.sku == payload.sku)) is not None:
            row_errors.append("SKU already exists")
        if row_errors:
            errors.append({"row": row_number, "sku": sku, "errors": row_errors})
            continue

        copied_path = None
        try:
            copied_path, digest, mime_type, width, height = _copy_image(source, settings)
            with db.begin_nested():
                product = Product(**payload.model_dump(), status="READY")
                db.add(product)
                db.flush()
                asset = Asset(
                    product_id=product.id,
                    type="GARMENT_ORIGINAL",
                    path=copied_path,
                    sha256=digest,
                    mime_type=mime_type,
                    width=width,
                    height=height,
                    metadata_json={"source": "csv_import", "source_path": str(source)},
                )
                db.add(asset)
                db.flush()
            created.append({"row": row_number, "sku": product.sku, "product_id": str(product.id), "asset_id": str(asset.id)})
        except Exception as exc:
            if copied_path:
                Path(copied_path).unlink(missing_ok=True)
            errors.append({"row": row_number, "sku": sku, "errors": [str(exc)]})
    db.commit()
    return {"status": "ok" if not errors else "partial", "total_rows": len(created) + len(errors), "created": created, "errors": errors}
