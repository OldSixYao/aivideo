from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

import app.api as api_module
from app.config import Settings
from app.db import get_db
from app.main import app
from app.models import BatchStatus, GenerationBatch, GenerationJob, JobStatus, Product
from app.workflow import start_image_generation


@pytest.fixture
def batch_client(db, tmp_path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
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


def make_jobs(db) -> list[GenerationJob]:
    product = Product(sku="SKU-BATCH-001", name="Batch garment", category="shirt", selling_points=["buttons"])
    db.add(product)
    db.flush()
    jobs = [
        GenerationJob(product=product, status=JobStatus.CREATED.value, estimated_cost=1),
        GenerationJob(product=product, status=JobStatus.IMAGE_QUEUED.value, estimated_cost=2),
        GenerationJob(product=product, status=JobStatus.COMPLETED.value, estimated_cost=3, actual_cost=2.5),
    ]
    db.add_all(jobs)
    db.commit()
    return jobs


def test_batch_lifecycle_and_summary(batch_client: TestClient, db) -> None:
    jobs = make_jobs(db)
    response = batch_client.post(
        "/api/v1/batches",
        json={"name": "  Spring batch  ", "job_ids": [str(job.id) for job in jobs]},
    )

    assert response.status_code == 201
    batch_id = response.json()["id"]
    assert response.json()["name"] == "Spring batch"
    assert response.json()["status"] == BatchStatus.CREATED.value
    assert response.json()["summary"]["total_jobs"] == 3
    assert response.json()["summary"]["by_status"] == {
        JobStatus.COMPLETED.value: 1,
        JobStatus.CREATED.value: 1,
        JobStatus.IMAGE_QUEUED.value: 1,
    }

    assert batch_client.post(f"/api/v1/batches/{batch_id}/start").json()["status"] == BatchStatus.RUNNING.value
    assert batch_client.post(f"/api/v1/batches/{batch_id}/pause").json()["status"] == BatchStatus.PAUSED.value
    jobs[0].status = JobStatus.IMAGE_QUEUED.value
    db.commit()
    with pytest.raises(ValueError, match="batch is not dispatchable"):
        start_image_generation(db, db.get(GenerationJob, jobs[0].id))
    assert batch_client.post(f"/api/v1/batches/{batch_id}/resume").json()["status"] == BatchStatus.RUNNING.value

    cancelled = batch_client.post(f"/api/v1/batches/{batch_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == BatchStatus.CANCELLED.value
    assert db.get(GenerationJob, jobs[0].id).status == JobStatus.CANCELLED.value
    assert db.get(GenerationJob, jobs[1].id).status == JobStatus.CANCELLED.value
    assert db.get(GenerationJob, jobs[2].id).status == JobStatus.COMPLETED.value


def test_batch_rejects_duplicate_or_assigned_jobs(batch_client: TestClient, db) -> None:
    jobs = make_jobs(db)
    duplicate = batch_client.post(
        "/api/v1/batches",
        json={"name": "Invalid", "job_ids": [str(jobs[0].id), str(jobs[0].id)]},
    )
    assert duplicate.status_code == 422

    first = batch_client.post(
        "/api/v1/batches",
        json={"name": "First", "job_ids": [str(jobs[0].id)]},
    )
    assert first.status_code == 201
    assigned = batch_client.post(
        "/api/v1/batches",
        json={"name": "Second", "job_ids": [str(jobs[0].id)]},
    )
    assert assigned.status_code == 422


def test_batch_list_returns_summary_for_each_batch(batch_client: TestClient, db) -> None:
    jobs = make_jobs(db)
    created = batch_client.post(
        "/api/v1/batches",
        json={"name": "List me", "job_ids": [str(jobs[0].id)]},
    )

    response = batch_client.get("/api/v1/batches")

    assert response.status_code == 200
    assert response.json()[0]["id"] == created.json()["id"]
    assert response.json()[0]["summary"]["total_jobs"] == 1
