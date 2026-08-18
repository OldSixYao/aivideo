import pytest
from sqlalchemy import select

from app.models import GenerationJob, JobEvent, JobStatus, Product, Shot, ShotStatus
from app.providers.base import ProviderErrorCode
from app.state_machine import InvalidTransition
from app.workflow import cancel_workflow_job, handle_job_error, retry_job, retry_shot, transition_workflow_job


def make_job(db, *, status: JobStatus = JobStatus.CREATED) -> GenerationJob:
    product = Product(
        sku=f"SKU-RETRY-{status.value}",
        name="Retry shirt",
        category="shirt",
        selling_points=["front buttons"],
    )
    job = GenerationJob(product=product, status=status.value)
    db.add(job)
    db.commit()
    return job


def add_shots(db, job: GenerationJob, status: ShotStatus = ShotStatus.SUCCEEDED) -> list[Shot]:
    shots = [
        Shot(
            job_id=job.id,
            shot_no=shot_no,
            template_version="video.v1",
            duration_ms=5000,
            prompt=f"shot {shot_no}",
            status=status.value,
        )
        for shot_no in (1, 2, 3)
    ]
    db.add_all(shots)
    db.commit()
    return shots


def test_retryable_error_preserves_stage_and_retry_restores_it(db) -> None:
    job = make_job(db)
    transition_workflow_job(db, job, JobStatus.PREPROCESSING)
    transition_workflow_job(db, job, JobStatus.IMAGE_QUEUED)
    transition_workflow_job(db, job, JobStatus.IMAGE_GENERATING)
    db.commit()

    error_event = handle_job_error(db, job, ProviderErrorCode.PROVIDER_TIMEOUT, "provider timed out")
    db.commit()

    assert error_event.to_status == JobStatus.RETRY_WAIT.value
    assert job.current_stage == "image"
    assert job.error_code == ProviderErrorCode.PROVIDER_TIMEOUT.value
    retry_job(db, job)
    db.commit()

    assert job.status == JobStatus.IMAGE_GENERATING.value
    assert job.retry_count == 1
    assert job.error_code is None
    assert job.error_message is None


def test_non_retryable_error_fails_and_manual_retry_uses_failure_event(db) -> None:
    job = make_job(db)
    transition_workflow_job(db, job, JobStatus.PREPROCESSING)
    db.commit()

    handle_job_error(db, job, ProviderErrorCode.INVALID_INPUT, "invalid image")
    db.commit()
    assert job.status == JobStatus.FAILED.value
    assert job.current_stage == "failed"

    retry_job(db, job)
    db.commit()
    assert job.status == JobStatus.PREPROCESSING.value
    assert job.retry_count == 1


def test_single_shot_retry_only_requeues_target_and_returns_video_to_queue(db) -> None:
    job = make_job(db, status=JobStatus.FINAL_REVIEW)
    shots = add_shots(db, job)

    selected = retry_shot(db, job, 2)
    db.commit()

    assert selected.shot_no == 2
    assert selected.status == ShotStatus.QUEUED.value
    assert selected.attempt_count == 1
    assert job.status == JobStatus.VIDEO_QUEUED.value
    assert [shot.status for shot in shots] == [
        ShotStatus.SUCCEEDED.value,
        ShotStatus.QUEUED.value,
        ShotStatus.SUCCEEDED.value,
    ]
    event = db.scalar(
        select(JobEvent)
        .where(JobEvent.job_id == job.id, JobEvent.to_status == JobStatus.VIDEO_QUEUED.value)
        .order_by(JobEvent.created_at.desc())
    )
    assert event is not None
    assert event.reason == "shot 2 retry requested"


def test_cancel_stops_job_and_marks_unfinished_shots_cancelled(db) -> None:
    job = make_job(db, status=JobStatus.VIDEO_GENERATING)
    shots = add_shots(db, job, status=ShotStatus.QUEUED)
    shots[0].status = ShotStatus.SUCCEEDED.value
    db.commit()

    cancel_workflow_job(db, job)
    db.commit()

    assert job.status == JobStatus.CANCELLED.value
    assert [shot.status for shot in shots] == [
        ShotStatus.SUCCEEDED.value,
        ShotStatus.CANCELLED.value,
        ShotStatus.CANCELLED.value,
    ]
    with pytest.raises(InvalidTransition, match="CANCELLED cannot be retried"):
        retry_shot(db, job, 2)
