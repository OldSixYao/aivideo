"""Create a reproducible POC-005 image-model validation plan.

This command does not call a provider. It freezes the ten input records,
prompt text, attempt limits, and manual review fields so a later live run can
be compared without changing the test definition.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "docs" / "poc" / "sku-validation-set.json"
DEFAULT_OUTPUT = ROOT / "docs" / "poc" / "image-model-validation.json"
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings  # noqa: E402


PROMPT_VERSION = "image-poc.v1"
MAX_ROUNDS = 2
CANDIDATES_PER_ROUND = 2
MIN_APPROVED_SKUS = 8

BASE_PROMPT = (
    "Create a realistic vertical fashion product image using the uploaded garment "
    "as the only garment reference. Show one adult model wearing the exact garment. "
    "Keep the visible front silhouette, color, neckline, sleeves, hem, fabric appearance, "
    "prints, seams, buttons, zippers, and logo placement unchanged. Do not redesign the "
    "garment, add details, invent a back view, or add text. Keep the front clearly visible "
    "and avoid large occlusions. Vertical 9:16, natural fashion UGC style."
)


def load_manifest(path: Path = MANIFEST) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build_prompt(product: dict) -> str:
    selling_points = "; ".join(product["selling_points"])
    must_keep = "; ".join(product["must_keep_features"])
    return (
        f"{BASE_PROMPT} Verified product selling points, use only as visible context: "
        f"{selling_points}. Must keep these front features exactly: {must_keep}."
    )


def build_plan(manifest: dict, settings: Settings | None = None) -> dict:
    products = manifest["products"]
    if len(products) != 10:
        raise ValueError("POC-005 requires exactly 10 manifest products")
    settings = settings or Settings()
    return {
        "schema_version": "poc.image-model-validation.v1",
        "task_id": "POC-005",
        "status": "not_run",
        "configuration": {
            "provider_code": "openai_compatible",
            "base_url": settings.image_base_url,
            "model_name": settings.image_model_name,
            "api_key_configured": bool(settings.image_api_key),
        },
        "prompt": {"version": PROMPT_VERSION, "base": BASE_PROMPT},
        "limits": {
            "max_rounds_per_sku": MAX_ROUNDS,
            "candidates_per_round": CANDIDATES_PER_ROUND,
            "min_approved_skus_for_go": MIN_APPROVED_SKUS,
        },
        "review_fields": [
            "decision",
            "color_preserved",
            "silhouette_preserved",
            "primary_pattern_preserved",
            "front_design_visible",
            "major_occlusion",
            "notes",
        ],
        "runs": [
            {
                "sku": product["sku"],
                "name": product["name"],
                "input_image": product["image"],
                "prompt": build_prompt(product),
                "status": "not_run",
                "rounds": [],
                "manual_review": {
                    "decision": None,
                    "color_preserved": None,
                    "silhouette_preserved": None,
                    "primary_pattern_preserved": None,
                    "front_design_visible": None,
                    "major_occlusion": None,
                    "notes": "",
                },
            }
            for product in products
        ],
    }


def write_plan(output: Path = DEFAULT_OUTPUT) -> dict:
    plan = build_plan(load_manifest())
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return plan


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    plan = write_plan(args.output)
    print(f"POC-005 plan written: {len(plan['runs'])} SKU records")
    print(f"Provider API key configured: {plan['configuration']['api_key_configured']}")
    print("Provider calls made: 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
