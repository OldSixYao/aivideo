import pytest
from sqlalchemy import select

from app.api import _apply_review
from app.models import GenerationJob, JobEvent, JobStatus, Product, Shot, ShotStatus
from app.schemas import ReviewCreate
from app.state_machine import InvalidTransition
from app.workflow import (
    complete_assembly,
    complete_image_generation,
    complete_video_generation,
    queue_video_generation,
    start_image_generation,
    start_video_generation,
    transition_workflow_job,
)


def make_job(db) -> GenerationJob:
    product = Product(
        sku="SKU-WORKFLOW-001",
        name="Workflow shirt",
        category="shirt",
        selling_points=["front buttons", "soft blue fabric"],
    )
    job = GenerationJob(product=product)
    db.add(job)
    db.commit()
    return job


def test_workflow_reaches_final_review_and_completed_with_auditable_stages(db) -> None:
    job = make_job(db)

    transition_workflow_job(db, job, JobStatus.PREPROCESSING, reason="job started", actor="user")
    transition_workflow_job(db, job, JobStatus.IMAGE_QUEUED, reason="preprocessing complete")
    start_image_generation(db, job)
    complete_image_generation(db, job)
    db.commit()

    _apply_review(db, job, ReviewCreate(decision="APPROVED"), "image")
    assert job.status == JobStatus.STORYBOARD_READY.value
    assert job.current_stage == "storyboard"
    shots = list(db.scalars(select(Shot).where(Shot.job_id == job.id).order_by(Shot.shot_no)).all())
    assert [(shot.shot_no, shot.duration_ms, shot.status) for shot in shots] == [
        (1, 5000, ShotStatus.PENDING.value),
        (2, 5000, ShotStatus.PENDING.value),
        (3, 5000, ShotStatus.PENDING.value),
    ]

    queue_video_generation(db, job)
    start_video_generation(db, job)
    for shot in shots:
        shot.status = ShotStatus.SUCCEEDED.value
    complete_video_generation(db, job)
    complete_assembly(db, job)
    db.commit()

    _apply_review(db, job, ReviewCreate(decision="APPROVED"), "final")
    events = list(db.scalars(select(JobEvent).where(JobEvent.job_id == job.id).order_by(JobEvent.created_at)).all())

    assert job.status == JobStatus.COMPLETED.value
    assert job.current_stage == "completed"
    assert [event.to_status for event in events] == [
        JobStatus.PREPROCESSING.value,
        JobStatus.IMAGE_QUEUED.value,
        JobStatus.IMAGE_GENERATING.value,
        JobStatus.IMAGE_REVIEW.value,
        JobStatus.STORYBOARD_READY.value,
        JobStatus.VIDEO_QUEUED.value,
        JobStatus.VIDEO_GENERATING.value,
        JobStatus.ASSEMBLING.value,
        JobStatus.FINAL_REVIEW.value,
        JobStatus.COMPLETED.value,
    ]
    assert [event.stage for event in events] == [
        "preprocessing",
        "image",
        "image",
        "image_review",
        "storyboard",
        "video",
        "video",
        "assembly",
        "final_review",
        "completed",
    ]


def test_video_cannot_advance_before_the_three_shots_succeed(db) -> None:
    job = make_job(db)
    transition_workflow_job(db, job, JobStatus.PREPROCESSING)
    transition_workflow_job(db, job, JobStatus.IMAGE_QUEUED)
    start_image_generation(db, job)
    complete_image_generation(db, job)
    db.commit()
    _apply_review(db, job, ReviewCreate(decision="APPROVED"), "image")
    queue_video_generation(db, job)
    start_video_generation(db, job)

    with pytest.raises(ValueError, match="all three shots must succeed"):
        complete_video_generation(db, job)

    assert job.status == JobStatus.VIDEO_GENERATING.value
    with pytest.raises(InvalidTransition, match="VIDEO_GENERATING -> VIDEO_GENERATING"):
        start_video_generation(db, job)
