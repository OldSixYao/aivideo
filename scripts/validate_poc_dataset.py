"""Validate the POC-001 manifest and its image contract."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "docs" / "poc" / "sku-validation-set.json"
REQUIRED_PRODUCT_FIELDS = {"sku", "name", "category", "selling_points", "must_keep_features", "coverage_tags", "image"}
EXPECTED_COUNT = 10


def validate_dataset(manifest_path: Path = DEFAULT_MANIFEST) -> list[str]:
    errors: list[str] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"manifest cannot be read: {exc}"]

    products = manifest.get("products")
    if not isinstance(products, list) or len(products) != EXPECTED_COUNT:
        errors.append(f"expected exactly {EXPECTED_COUNT} products")
        products = products if isinstance(products, list) else []

    skus = [product.get("sku") for product in products if isinstance(product, dict)]
    if len(skus) != len(set(skus)):
        errors.append("SKU values must be unique")

    image_contract = manifest.get("image_contract", {})
    minimum_short_edge = image_contract.get("minimum_short_edge")
    maximum_file_bytes = image_contract.get("maximum_file_bytes")
    minimum_background_channel = image_contract.get("minimum_background_channel")
    coverage_requirements = manifest.get("coverage_requirements", {})
    required_categories = set(coverage_requirements.get("categories", []))
    required_visual_tags = set(coverage_requirements.get("visual_tags", []))
    actual_categories: set[str] = set()
    actual_visual_tags: set[str] = set()
    for index, product in enumerate(products, start=1):
        if not isinstance(product, dict):
            errors.append(f"product {index} must be an object")
            continue
        missing = REQUIRED_PRODUCT_FIELDS - product.keys()
        if missing:
            errors.append(f"product {index} missing fields: {sorted(missing)}")
        if not product.get("selling_points"):
            errors.append(f"product {index} must have at least one selling point")
        if not 3 <= len(product.get("must_keep_features", [])) <= 5:
            errors.append(f"product {index} must have 3-5 must_keep_features")
        actual_categories.add(product.get("category"))
        actual_visual_tags.update(product.get("coverage_tags", []))
        image_ref = product.get("image")
        if not isinstance(image_ref, str):
            continue
        image_path = manifest_path.parent / image_ref
        if not image_path.is_file():
            errors.append(f"{product.get('sku', index)} image is missing: {image_ref}")
            continue
        source = product.get("source")
        if isinstance(source, dict) and source.get("sha256"):
            actual_sha256 = hashlib.sha256(image_path.read_bytes()).hexdigest()
            if actual_sha256 != source["sha256"]:
                errors.append(f"{image_ref} does not match its recorded SHA-256")
        if maximum_file_bytes is not None and image_path.stat().st_size > maximum_file_bytes:
            errors.append(f"{image_ref} exceeds the maximum file size")
        try:
            with Image.open(image_path) as image:
                if image.format != image_contract.get("format"):
                    errors.append(f"{image_ref} must be {image_contract.get('format')}")
                if minimum_short_edge is not None and min(image.size) < minimum_short_edge:
                    errors.append(f"{image_ref} must have a short edge of at least {minimum_short_edge}px")
                if image.mode != "RGB":
                    errors.append(f"{image_ref} must use RGB color mode")
                corners = (
                    (0, 0),
                    (image.width - 1, 0),
                    (0, image.height - 1),
                    (image.width - 1, image.height - 1),
                )
                if minimum_background_channel is not None and any(
                    min(image.getpixel(corner)) < minimum_background_channel for corner in corners
                ):
                    errors.append(f"{image_ref} must have near-white image corners")
        except OSError as exc:
            errors.append(f"{image_ref} is not a readable image: {exc}")
    missing_categories = required_categories - actual_categories
    if missing_categories:
        errors.append(f"missing category coverage: {sorted(missing_categories)}")
    missing_visual_tags = required_visual_tags - actual_visual_tags
    if missing_visual_tags:
        errors.append(f"missing visual coverage: {sorted(missing_visual_tags)}")
    return errors


def main() -> int:
    errors = validate_dataset()
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(f"POC-001 validation passed: {EXPECTED_COUNT} SKU records and images")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
