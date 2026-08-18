from pathlib import Path

from scripts.validate_poc_dataset import validate_dataset


def test_poc_001_validation_set_is_complete() -> None:
    manifest = Path(__file__).parents[1] / "docs" / "poc" / "sku-validation-set.json"
    assert validate_dataset(manifest) == []
