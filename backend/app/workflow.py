from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BatchStatus, GenerationJob, JobEvent, JobStatus, Shot, ShotStatus, utc_now
from app.providers.base import ProviderErrorCode, RETRYABLE_ERRORS
from app.state_machine import InvalidTransition, STAGE_BY_STATUS, transition_job
from app.templates import VIDEO_TEMPLATE_V1


def transition_workflow_job(
    db: Session,
    job: GenerationJob,
    target: JobStatus,
    *,
    reason: str | None = None,
    actor: str = "system",
    stage: str | None = None,
):
    """Move a job and keep its active stage synchronized with the state event."""
    event = transition_job(db, job, target, reason=reason, actor=actor, stage=stage)
    job.current_stage = event.stage
    return event


def record_job_created(db: Session, job: GenerationJob, *, actor: str = "user") -> JobEvent:
    if JobStatus(job.status) != JobStatus.CREATED:
        raise ValueError("initial job event requires CREATED status")
    event = JobEvent(
        job=job,
        from_status=None,
        to_status=JobStatus.CREATED.value,
        stage=None,
        reason="job created",
        actor=actor,
        created_at=utc_now(),
    )
    db.add(event)
    return event


def start_image_generation(db: Session, job: GenerationJob):
    if job.batch is not None and BatchStatus(job.batch.status) != BatchStatus.RUNNING:
        raise ValueError("batch is not dispatchable")
    return transition_workflow_job(db, job, JobStatus.IMAGE_GENERATING, reason="image generation started")


def complete_image_generation(db: Session, job: GenerationJob):
    return transition_workflow_job(db, job, JobStatus.IMAGE_REVIEW, reason="image generation complete")


def prepare_storyboard(db: Session, job: GenerationJob) -> list[Shot]:
    """Create the deterministic three-shot plan once image review is approved."""
    shots = list(db.scalars(select(Shot).where(Shot.job_id == job.id).order_by(Shot.shot_no)).all())
    if shots:
        if len(shots) != 3 or [shot.shot_no for shot in shots] != [1, 2, 3]:
            raise ValueError("job storyboard is incomplete")
        return shots

    product = job.product
    selling_points = ", ".join(product.selling_points)
    voice_text = f"{product.name}. {'. '.join(product.selling_points)}."
    shot_specs = (
        (1, "Hook", "Show the complete front outfit with subtle movement."),
        (2, "Detail", "Show the front neckline, sleeves, fabric, and visible details."),
        (3, "CTA", "Hold a clear front-facing pose for the product name and call to action."),
    )
    storyboard_context = f"Verified selling points: {selling_points}."
    created = [
        Shot(
            job_id=job.id,
            shot_no=shot_no,
            template_version=VIDEO_TEMPLATE_V1.version,
            duration_ms=5000,
            prompt=f"{VIDEO_TEMPLATE_V1.body} {storyboard_context} {action}",
            voice_text=voice_text,
            status=ShotStatus.PENDING.value,
        )
        for shot_no, _name, action in shot_specs
    ]
    db.add_all(created)
    db.flush()
    return created


def queue_video_generation(db: Session, job: GenerationJob):
    if job.batch is not None and BatchStatus(job.batch.status) != BatchStatus.RUNNING:
        raise ValueError("batch is not dispatchable")
    shots = list(db.scalars(select(Shot).where(Shot.job_id == job.id)).all())
    if len(shots) != 3:
        raise ValueError("three storyboard shots are required before video generation")
    return transition_workflow_job(db, job, JobStatus.VIDEO_QUEUED, reason="storyboard ready")


def start_video_generation(db: Session, job: GenerationJob):
    if job.batch is not None and BatchStatus(job.batch.status) != BatchStatus.RUNNING:
        raise ValueError("batch is not dispatchable")
    return transition_workflow_job(db, job, JobStatus.VIDEO_GENERATING, reason="video generation started")


def complete_video_generation(db: Session, job: GenerationJob):
    shots = list(db.scalars(select(Shot).where(Shot.job_id == job.id)).all())
    if len(shots) != 3 or any(shot.status != ShotStatus.SUCCEEDED.value for shot in shots):
        raise ValueError("all three shots must succeed before assembly")
    return transition_workflow_job(db, job, JobStatus.ASSEMBLING, reason="all video shots complete")


def complete_assembly(db: Session, job: GenerationJob):
    return transition_workflow_job(db, job, JobStatus.FINAL_REVIEW, reason="assembly complete")


def handle_job_error(db: Session, job: GenerationJob, code: ProviderErrorCode | str, message: str):
    """Classify a stage error without contacting a Provider or changing its retry policy."""
    error_code = code.value if isinstance(code, ProviderErrorCode) else str(code)
    try:
        is_retryable = ProviderErrorCode(error_code) in RETRYABLE_ERRORS
    except ValueError:
        is_retryable = False
    current = JobStatus(job.status)
    target = JobStatus.RETRY_WAIT if is_retryable else JobStatus.FAILED
    stage = STAGE_BY_STATUS[current] if target == JobStatus.RETRY_WAIT else None
    event = transition_workflow_job(db, job, target, reason=message[:500], stage=stage)
    job.error_code = error_code[:40]
    job.error_message = message[:2000]
    return event


def _last_event_to(db: Session, job: GenerationJob, status: JobStatus) -> JobEvent:
    event = db.scalar(
        select(JobEvent)
        .where(JobEvent.job_id == job.id, JobEvent.to_status == status.value)
        .order_by(JobEvent.created_at.desc())
    )
    if event is None or event.from_status is None:
        raise ValueError("job has no recoverable stage")
    return event


def retry_job(db: Session, job: GenerationJob):
    """Return a failed or waiting job to the precise stage that produced its error."""
    current = JobStatus(job.status)
    if current not in {JobStatus.RETRY_WAIT, JobStatus.FAILED}:
        raise InvalidTransition(f"{current.value} cannot be retried")
    failed_event = _last_event_to(db, job, current)
    previous = JobStatus(failed_event.from_status)
    recoverable_targets = {
        JobStatus.PREPROCESSING: JobStatus.PREPROCESSING,
        JobStatus.IMAGE_QUEUED: JobStatus.IMAGE_QUEUED,
        JobStatus.IMAGE_GENERATING: JobStatus.IMAGE_GENERATING,
        JobStatus.VIDEO_QUEUED: JobStatus.VIDEO_QUEUED,
        JobStatus.VIDEO_GENERATING: JobStatus.VIDEO_GENERATING,
        JobStatus.ASSEMBLING: JobStatus.ASSEMBLING,
    }
    target = recoverable_targets.get(previous)
    if target is None:
        raise ValueError(f"{previous.value} is not a recoverable stage")
    event = transition_workflow_job(db, job, target, reason="retry requested", actor="user")
    job.retry_count += 1
    job.error_code = None
    job.error_message = None
    return event


def retry_shot(db: Session, job: GenerationJob, shot_no: int) -> Shot:
    shot = db.scalar(select(Shot).where(Shot.job_id == job.id, Shot.shot_no == shot_no))
    if shot is None:
        raise ValueError("shot not found")
    current = JobStatus(job.status)
    if current in {JobStatus.CANCELLED, JobStatus.COMPLETED, JobStatus.REJECTED}:
        raise InvalidTransition(f"{current.value} cannot be retried")
    can_retry = shot.status in {ShotStatus.FAILED.value, ShotStatus.RETRY_WAIT.value}
    can_regenerate_after_review = current == JobStatus.FINAL_REVIEW and shot.status == ShotStatus.SUCCEEDED.value
    if not can_retry and not can_regenerate_after_review:
        raise ValueError("shot is not eligible for retry")

    shot.status = ShotStatus.QUEUED.value
    shot.attempt_count += 1
    shot.provider_job_id = None
    shot.output_asset_id = None

    if current in {JobStatus.RETRY_WAIT, JobStatus.FAILED, JobStatus.FINAL_REVIEW}:
        transition_workflow_job(db, job, JobStatus.VIDEO_QUEUED, reason=f"shot {shot_no} retry requested", actor="user")
    return shot


def cancel_workflow_job(db: Session, job: GenerationJob, *, reason: str = "cancelled by user", actor: str = "user"):
    event = transition_workflow_job(db, job, JobStatus.CANCELLED, reason=reason, actor=actor)
    shots = list(
        db.scalars(
            select(Shot).where(
                Shot.job_id == job.id,
                Shot.status.in_(
                    [
                        ShotStatus.PENDING.value,
                        ShotStatus.QUEUED.value,
                        ShotStatus.GENERATING.value,
                        ShotStatus.DOWNLOADING.value,
                        ShotStatus.VALIDATING.value,
                        ShotStatus.RETRY_WAIT.value,
                    ]
                ),
            )
        ).all()
    )
    for shot in shots:
        shot.status = ShotStatus.CANCELLED.value
    return event


__all__ = [
    "InvalidTransition",
    "complete_assembly",
    "complete_image_generation",
    "complete_video_generation",
    "cancel_workflow_job",
    "handle_job_error",
    "prepare_storyboard",
    "record_job_created",
    "queue_video_generation",
    "retry_job",
    "retry_shot",
    "start_image_generation",
    "start_video_generation",
    "transition_workflow_job",
]
