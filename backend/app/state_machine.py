from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import GenerationJob, JobEvent, JobStatus, utc_now


class InvalidTransition(ValueError):
    """Raised when a job attempts a state transition outside the workflow contract."""


STAGE_BY_STATUS: dict[JobStatus, str | None] = {
    JobStatus.CREATED: None,
    JobStatus.PREPROCESSING: "preprocessing",
    JobStatus.IMAGE_QUEUED: "image",
    JobStatus.IMAGE_GENERATING: "image",
    JobStatus.IMAGE_REVIEW: "image_review",
    JobStatus.STORYBOARD_READY: "storyboard",
    JobStatus.VIDEO_QUEUED: "video",
    JobStatus.VIDEO_GENERATING: "video",
    JobStatus.ASSEMBLING: "assembly",
    JobStatus.FINAL_REVIEW: "final_review",
    JobStatus.RETRY_WAIT: "retry",
    JobStatus.COMPLETED: "completed",
    JobStatus.REJECTED: "rejected",
    JobStatus.FAILED: "failed",
    JobStatus.CANCELLED: "cancelled",
}


ALLOWED_TRANSITIONS: dict[JobStatus, set[JobStatus]] = {
    JobStatus.CREATED: {JobStatus.PREPROCESSING, JobStatus.CANCELLED},
    JobStatus.PREPROCESSING: {JobStatus.IMAGE_QUEUED, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.IMAGE_QUEUED: {JobStatus.IMAGE_GENERATING, JobStatus.CANCELLED},
    JobStatus.IMAGE_GENERATING: {JobStatus.IMAGE_REVIEW, JobStatus.RETRY_WAIT, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.IMAGE_REVIEW: {JobStatus.STORYBOARD_READY, JobStatus.IMAGE_QUEUED, JobStatus.REJECTED, JobStatus.CANCELLED},
    JobStatus.STORYBOARD_READY: {JobStatus.VIDEO_QUEUED, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.VIDEO_QUEUED: {JobStatus.VIDEO_GENERATING, JobStatus.CANCELLED},
    JobStatus.VIDEO_GENERATING: {JobStatus.ASSEMBLING, JobStatus.RETRY_WAIT, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.ASSEMBLING: {JobStatus.FINAL_REVIEW, JobStatus.RETRY_WAIT, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.FINAL_REVIEW: {JobStatus.COMPLETED, JobStatus.VIDEO_QUEUED, JobStatus.REJECTED, JobStatus.CANCELLED},
    JobStatus.RETRY_WAIT: {
        JobStatus.IMAGE_QUEUED,
        JobStatus.IMAGE_GENERATING,
        JobStatus.VIDEO_QUEUED,
        JobStatus.VIDEO_GENERATING,
        JobStatus.ASSEMBLING,
        JobStatus.FAILED,
        JobStatus.CANCELLED,
    },
    JobStatus.COMPLETED: set(),
    JobStatus.REJECTED: set(),
    JobStatus.FAILED: {JobStatus.PREPROCESSING, JobStatus.IMAGE_QUEUED, JobStatus.IMAGE_GENERATING, JobStatus.VIDEO_QUEUED, JobStatus.VIDEO_GENERATING, JobStatus.ASSEMBLING, JobStatus.CANCELLED},
    JobStatus.CANCELLED: set(),
}


@dataclass(frozen=True)
class Transition:
    from_status: JobStatus
    to_status: JobStatus
    reason: str | None = None
    actor: str = "system"


def transition_job(
    db: Session,
    job: GenerationJob,
    target: JobStatus,
    *,
    reason: str | None = None,
    actor: str = "system",
    stage: str | None = None,
) -> JobEvent:
    current = JobStatus(job.status)
    if target not in ALLOWED_TRANSITIONS[current]:
        raise InvalidTransition(f"{current.value} -> {target.value} is not allowed")
    event = JobEvent(
        job=job,
        from_status=current.value,
        to_status=target.value,
        stage=stage if stage is not None else STAGE_BY_STATUS[target],
        reason=reason,
        actor=actor,
        created_at=utc_now(),
    )
    job.status = target.value
    job.updated_at = utc_now()
    db.add(event)
    return event
