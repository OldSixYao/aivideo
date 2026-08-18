from pathlib import Path

import pytest

from app.storage import safe_child


def test_safe_child_rejects_path_escape(tmp_path: Path):
    with pytest.raises(ValueError):
        safe_child(tmp_path, "..\\outside.txt")


def test_safe_child_allows_nested_path(tmp_path: Path):
    assert safe_child(tmp_path, "original/image.png") == (tmp_path / "original/image.png").resolve()

