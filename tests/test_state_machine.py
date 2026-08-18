import pytest

from app.models import GenerationJob, JobStatus, Product
from app.state_machine import InvalidTransition, transition_job


def test_valid_transition_writes_event(db):
    product = Product(sku="SKU-001", name="Test shirt", selling_points=[])
    job = GenerationJob(product=product)
    db.add(job)
    db.flush()

    event = transition_job(db, job, JobStatus.PREPROCESSING, reason="start", actor="test")
    db.commit()

    assert job.status == JobStatus.PREPROCESSING.value
    assert event.from_status == JobStatus.CREATED.value
    assert event.to_status == JobStatus.PREPROCESSING.value
    assert job.events[0].reason == "start"


def test_invalid_transition_is_rejected(db):
    product = Product(sku="SKU-002", name="Test shirt", selling_points=[])
    job = GenerationJob(product=product, status=JobStatus.COMPLETED.value)
    db.add(job)
    db.flush()

    with pytest.raises(InvalidTransition):
        transition_job(db, job, JobStatus.PREPROCESSING)

