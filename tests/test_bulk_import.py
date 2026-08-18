from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image
from fastapi.testclient import TestClient

import app.api as api_module
from app.config import Settings
from app.db import get_db
from app.main import app


@pytest.fixture
def upload_client(db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    settings = Settings(
        asset_root=tmp_path / "assets",
        output_root=tmp_path / "outputs",
        secret_root=tmp_path / "secrets",
        csv_import_root=tmp_path,
    )
    monkeypatch.setattr(api_module, "settings", settings)
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def write_image(path: Path, color: str) -> None:
    Image.new("RGB", (32, 32), color).save(path)


def test_csv_import_creates_valid_rows_and_reports_invalid_rows(upload_client: TestClient, tmp_path: Path) -> None:
    first = tmp_path / "first.png"
    second = tmp_path / "second.png"
    write_image(first, "white")
    write_image(second, "blue")
    api_module.settings.csv_import_root = tmp_path

    csv_content = (
        "sku,name,category,selling_points,image_path,currency\n"
        f"SKU-CSV-001,First shirt,shirt,buttons|soft fabric,{first.name},USD\n"
        f"SKU-CSV-002,Second shirt,shirt,,{second.name},USD\n"
        f"SKU-CSV-003,Third shirt,shirt,front collar,missing.png,USD\n"
    )
    response = upload_client.post("/api/v1/products/import", files={"file": ("products.csv", csv_content, "text/csv")})

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "partial"
    assert result["total_rows"] == 3
    assert [row["sku"] for row in result["created"]] == ["SKU-CSV-001"]
    assert [error["row"] for error in result["errors"]] == [3, 4]
    assert result["created"][0]["asset_id"]


def test_csv_import_rejects_missing_columns(upload_client: TestClient) -> None:
    response = upload_client.post(
        "/api/v1/products/import",
        files={"file": ("products.csv", "sku,name\nSKU-1,Name\n", "text/csv")},
    )

    assert response.status_code == 422
    assert "missing required columns" in response.json()["detail"]
