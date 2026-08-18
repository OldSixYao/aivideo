from datetime import timedelta

from app.idempotency import claim_job_lease, claim_stage, make_idempotency_key, mark_stage_succeeded, renew_job_lease
from app.models import GenerationJob, Product, StageStatus
from app.models import utc_now


def test_duplicate_stage_claim_does_not_execute_twice(db):
    job = GenerationJob(product=Product(sku="SKU-003", name="Test shirt", selling_points=[]))
    db.add(job)
    db.flush()

    first = claim_stage(db, job.id, "image", "candidate-1", 1)
    mark_stage_succeeded(db, first.execution, provider_request_id="request-1")
    db.commit()
    second = claim_stage(db, job.id, "image", "candidate-1", 1)

    assert first.execution.idempotency_key == make_idempotency_key(job.id, "image", "candidate-1", 1)
    assert second.should_execute is False
    assert second.execution.status == StageStatus.SUCCEEDED.value


def test_lease_can_be_claimed_renewed_and_recovered(db):
    job = GenerationJob(product=Product(sku="SKU-004", name="Test shirt", selling_points=[]))
    db.add(job)
    db.flush()

    assert claim_job_lease(db, job, 120) is True
    assert claim_job_lease(db, job, 120) is False
    assert renew_job_lease(db, job, 120) is True
    job.lease_until = utc_now() - timedelta(seconds=1)
    assert claim_job_lease(db, job, 120) is True

