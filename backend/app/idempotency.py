from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import GenerationJob, StageExecution, StageStatus, utc_now


def make_idempotency_key(job_id: UUID, stage: str, resource_key: str, attempt: int) -> str:
    return f"{job_id}:{stage}:{resource_key}:{attempt}"


@dataclass(frozen=True)
class StageClaim:
    execution: StageExecution
    should_execute: bool


def claim_stage(db: Session, job_id: UUID, stage: str, resource_key: str, attempt: int) -> StageClaim:
    key = make_idempotency_key(job_id, stage, resource_key, attempt)
    existing = db.scalar(select(StageExecution).where(StageExecution.idempotency_key == key))
    if existing is not None:
        return StageClaim(existing, existing.status != StageStatus.SUCCEEDED.value)
    execution = StageExecution(
        job_id=job_id,
        stage=stage,
        resource_key=resource_key,
        attempt=attempt,
        idempotency_key=key,
        status=StageStatus.RUNNING.value,
        started_at=utc_now(),
    )
    db.add(execution)
    db.flush()
    return StageClaim(execution, True)


def mark_stage_succeeded(db: Session, execution: StageExecution, *, provider_request_id: str | None = None) -> None:
    execution.status = StageStatus.SUCCEEDED.value
    execution.provider_request_id = provider_request_id
    execution.finished_at = utc_now()


def mark_stage_failed(db: Session, execution: StageExecution, error_detail: dict) -> None:
    execution.status = StageStatus.FAILED.value
    execution.error_detail = error_detail
    execution.finished_at = utc_now()


def claim_job_lease(db: Session, job: GenerationJob, lease_seconds: int) -> bool:
    now = utc_now()
    if job.lease_until is not None and job.lease_until > now:
        return False
    job.lease_until = now + timedelta(seconds=lease_seconds)
    job.updated_at = now
    db.flush()
    return True


def renew_job_lease(db: Session, job: GenerationJob, lease_seconds: int) -> bool:
    if job.lease_until is None or job.lease_until <= utc_now():
        return False
    job.lease_until = utc_now() + timedelta(seconds=lease_seconds)
    job.updated_at = utc_now()
    db.flush()
    return True


def release_job_lease(db: Session, job: GenerationJob) -> None:
    job.lease_until = None
    job.updated_at = utc_now()

