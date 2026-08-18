from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.api as api_module
from app.config import Settings
from app.db import get_db
from app.main import app


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\nfixture"


@pytest.fixture
def upload_client(db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    settings = Settings(
        asset_root=tmp_path / "assets",
        output_root=tmp_path / "outputs",
        secret_root=tmp_path / "secrets",
    )
    monkeypatch.setattr(api_module, "settings", settings)
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def create_product(client: TestClient) -> str:
    response = client.post(
        "/api/v1/products",
        json={
            "sku": "SKU-UPLOAD-001",
            "name": "Upload Test Garment",
            "category": "shirt",
            "selling_points": ["front buttons"],
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def upload(client: TestClient, product_id: str, content: bytes = PNG_SIGNATURE, content_type: str = "image/png"):
    return client.post(
        f"/api/v1/products/{product_id}/garment-image",
        files={"file": ("garment.png", content, content_type)},
    )


def test_upload_saves_single_garment_image_and_rejects_second(upload_client: TestClient) -> None:
    product_id = create_product(upload_client)

    first = upload(upload_client, product_id)
    assert first.status_code == 201
    saved_path = Path(first.json()["path"])
    assert saved_path.is_file()
    assert saved_path.read_bytes() == PNG_SIGNATURE

    second = upload(upload_client, product_id)
    assert second.status_code == 409
    assert second.json()["detail"] == "garment image already exists; set replace=true"


@pytest.mark.parametrize(
    ("content", "content_type", "expected_status"),
    [
        (b"not-an-image", "image/png", 422),
        (PNG_SIGNATURE, "text/plain", 415),
    ],
)
def test_upload_validates_file_signature_and_mime(
    upload_client: TestClient,
    content: bytes,
    content_type: str,
    expected_status: int,
) -> None:
    product_id = create_product(upload_client)
    response = upload(upload_client, product_id, content, content_type)
    assert response.status_code == expected_status
