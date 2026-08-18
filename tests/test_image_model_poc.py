from pathlib import Path

from scripts.run_image_model_poc import (
    CANDIDATES_PER_ROUND,
    MAX_ROUNDS,
    MIN_APPROVED_SKUS,
    build_plan,
    load_manifest,
)


def test_image_model_poc_freezes_ten_sku_plan() -> None:
    plan = build_plan(load_manifest(Path(__file__).parents[1] / "docs" / "poc" / "sku-validation-set.json"))

    assert len(plan["runs"]) == 10
    assert plan["limits"] == {
        "max_rounds_per_sku": MAX_ROUNDS,
        "candidates_per_round": CANDIDATES_PER_ROUND,
        "min_approved_skus_for_go": MIN_APPROVED_SKUS,
    }
    for run in plan["runs"]:
        assert run["status"] == "not_run"
        assert run["input_image"].startswith("images/")
        assert run["prompt"]
        assert set(run["manual_review"]) == {
            "decision",
            "color_preserved",
            "silhouette_preserved",
            "primary_pattern_preserved",
            "front_design_visible",
            "major_occlusion",
            "notes",
        }
        assert run["manual_review"]["decision"] is None
