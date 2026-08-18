from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.api as api_module
from app.config import Settings
from app.db import get_db
from app.main import app
from app.models import Asset, GenerationJob, JobEvent, JobStatus, Product, Shot, ShotStatus
from app.providers.base import ProviderErrorCode
from app.workflow import handle_job_error


@pytest.fixture
def job_client(db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    settings = Settings(
        asset_root=tmp_path / "assets",
        output_root=tmp_path / "outputs",
        secret_root=tmp_path / "secrets",
        max_daily_cost_usd=10,
    )
    monkeypatch.setattr(api_module, "settings", settings)
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def make_ready_product(db, tmp_path: Path) -> Product:
    product = Product(sku="SKU-JOB-001", name="Job garment", category="shirt", selling_points=["front buttons"])
    db.add(product)
    db.flush()
    source = tmp_path / "garment.png"
    source.write_bytes(b"png")
    db.add(
        Asset(
            product=product,
            type="GARMENT_ORIGINAL",
            path=str(source),
            sha256="a" * 64,
            mime_type="image/png",
            metadata_json={},
        )
    )
    db.commit()
    return product


def test_job_creation_accepts_budget_and_does_not_queue(job_client: TestClient, db, tmp_path: Path) -> None:
    product = make_ready_product(db, tmp_path)
    response = job_client.post(
        "/api/v1/jobs",
        json={"product_id": str(product.id), "estimated_cost": "4.50"},
    )

    assert response.status_code == 201
    assert response.json()["status"] == "CREATED"
    assert db.query(GenerationJob).count() == 1
    event = db.query(JobEvent).one()
    assert event.from_status is None
    assert event.to_status == JobStatus.CREATED.value
    assert event.reason == "job created"


def test_job_events_endpoint_returns_creation_event(job_client: TestClient, db, tmp_path: Path) -> None:
    product = make_ready_product(db, tmp_path)
    response = job_client.post("/api/v1/jobs", json={"product_id": str(product.id)})
    job_id = response.json()["id"]

    events_response = job_client.get(f"/api/v1/jobs/{job_id}/events")

    assert events_response.status_code == 200
    assert events_response.json()[0]["from_status"] is None
    assert events_response.json()[0]["to_status"] == JobStatus.CREATED.value
    assert events_response.json()[0]["stage"] is None


def test_job_creation_rejects_missing_image_without_creating_job(job_client: TestClient, db) -> None:
    product = Product(sku="SKU-JOB-002", name="No image", category="shirt", selling_points=["buttons"])
    db.add(product)
    db.commit()

    response = job_client.post("/api/v1/jobs", json={"product_id": str(product.id)})

    assert response.status_code == 422
    assert response.json()["detail"] == "product needs an active garment image"
    assert db.query(GenerationJob).count() == 0


def test_job_creation_rejects_daily_budget_overrun(job_client: TestClient, db, tmp_path: Path) -> None:
    product = make_ready_product(db, tmp_path)
    existing = GenerationJob(product=product, estimated_cost=8)
    db.add(existing)
    db.commit()

    response = job_client.post(
        "/api/v1/jobs",
        json={"product_id": str(product.id), "estimated_cost": "3"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "estimated cost exceeds daily budget"
    assert db.query(GenerationJob).count() == 1


def test_job_creation_rejects_blank_workflow_version(job_client: TestClient, db, tmp_path: Path) -> None:
    product = make_ready_product(db, tmp_path)

    response = job_client.post(
        "/api/v1/jobs",
        json={"product_id": str(product.id), "workflow_version": ""},
    )

    assert response.status_code == 422
    assert db.query(GenerationJob).count() == 0


def test_retry_and_cancel_routes(job_client: TestClient, db, tmp_path: Path) -> None:
    product = make_ready_product(db, tmp_path)
    job = GenerationJob(product=product, status=JobStatus.IMAGE_GENERATING.value)
    db.add(job)
    db.commit()
    handle_job_error(db, job, ProviderErrorCode.PROVIDER_TIMEOUT, "temporary timeout")
    db.commit()

    retry_response = job_client.post(f"/api/v1/jobs/{job.id}/retry")
    assert retry_response.status_code == 200
    assert retry_response.json()["status"] == JobStatus.IMAGE_GENERATING.value
    assert retry_response.json()["retry_count"] == 1

    job.status = JobStatus.FINAL_REVIEW.value
    db.add_all(
        [
            Shot(
                job_id=job.id,
                shot_no=shot_no,
                template_version="video.v1",
                duration_ms=5000,
                prompt=f"shot {shot_no}",
                status=ShotStatus.SUCCEEDED.value,
            )
            for shot_no in (1, 2, 3)
        ]
    )
    db.commit()
    shot_retry_response = job_client.post(f"/api/v1/jobs/{job.id}/shots/2/retry")
    assert shot_retry_response.status_code == 200
    assert shot_retry_response.json()["shot_no"] == 2
    assert shot_retry_response.json()["status"] == ShotStatus.QUEUED.value
    assert shot_retry_response.json()["attempt_count"] == 1

    job.status = JobStatus.VIDEO_GENERATING.value
    db.commit()
    cancel_response = job_client.post(f"/api/v1/jobs/{job.id}/cancel")
    assert cancel_response.status_code == 200
    assert cancel_response.json()["status"] == JobStatus.CANCELLED.value
    assert [shot.status for shot in db.query(Shot).order_by(Shot.shot_no).all()] == [
        ShotStatus.SUCCEEDED.value,
        ShotStatus.CANCELLED.value,
        ShotStatus.SUCCEEDED.value,
    ]
