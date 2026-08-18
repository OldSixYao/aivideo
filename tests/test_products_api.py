from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app


@pytest.fixture
def client(db) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def product_payload(sku: str = "SKU-CRUD-001") -> dict:
    return {
        "sku": sku,
        "name": "  Studio Blouse  ",
        "category": " blouse ",
        "selling_points": [" soft collar ", "front buttons"],
        "currency": "usd",
    }


def test_product_crud_normalizes_and_round_trips(client: TestClient) -> None:
    created = client.post("/api/v1/products", json=product_payload())
    assert created.status_code == 201
    product = created.json()
    assert product["name"] == "Studio Blouse"
    assert product["category"] == "blouse"
    assert product["selling_points"] == ["soft collar", "front buttons"]
    assert product["currency"] == "USD"

    product_id = product["id"]
    fetched = client.get(f"/api/v1/products/{product_id}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == product_id

    updated = client.patch(
        f"/api/v1/products/{product_id}",
        json={**product_payload(), "name": "Updated Blouse", "sku": "SKU-CRUD-002"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated Blouse"
    assert updated.json()["sku"] == "SKU-CRUD-002"

    listed = client.get("/api/v1/products")
    assert listed.status_code == 200
    assert [item["sku"] for item in listed.json()] == ["SKU-CRUD-002"]


def test_product_duplicate_sku_returns_conflict(client: TestClient) -> None:
    assert client.post("/api/v1/products", json=product_payload()).status_code == 201
    duplicate = client.post("/api/v1/products", json=product_payload())
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "SKU already exists"


@pytest.mark.parametrize(
    "changes",
    [
        {"category": ""},
        {"category": "   "},
        {"selling_points": []},
        {"selling_points": ["   "]},
        {"currency": "US"},
    ],
)
def test_product_validation_rejects_invalid_payload(client: TestClient, changes: dict) -> None:
    payload = product_payload()
    payload.update(changes)
    response = client.post("/api/v1/products", json=payload)
    assert response.status_code == 422
