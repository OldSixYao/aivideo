from __future__ import annotations

from collections import Counter
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import BatchStatus, GenerationBatch, GenerationJob, JobStatus
from app.state_machine import InvalidTransition
from app.workflow import cancel_workflow_job


ALLOWED_BATCH_TRANSITIONS: dict[BatchStatus, set[BatchStatus]] = {
    BatchStatus.CREATED: {BatchStatus.RUNNING, BatchStatus.CANCELLED},
    BatchStatus.RUNNING: {BatchStatus.PAUSED, BatchStatus.CANCELLED, BatchStatus.COMPLETED},
    BatchStatus.PAUSED: {BatchStatus.RUNNING, BatchStatus.CANCELLED},
    BatchStatus.CANCELLED: set(),
    BatchStatus.COMPLETED: set(),
}


def transition_batch(db: Session, batch: GenerationBatch, target: BatchStatus) -> GenerationBatch:
    current = BatchStatus(batch.status)
    if target not in ALLOWED_BATCH_TRANSITIONS[current]:
        raise InvalidTransition(f"batch {current.value} -> {target.value} is not allowed")
    batch.status = target.value
    return batch


def get_batch(db: Session, batch_id: UUID) -> GenerationBatch:
    batch = db.get(GenerationBatch, batch_id)
    if batch is None:
        raise ValueError("batch not found")
    return batch


def create_batch(db: Session, name: str, job_ids: list[UUID]) -> GenerationBatch:
    if not job_ids:
        raise ValueError("batch requires at least one job")
    if len(set(job_ids)) != len(job_ids):
        raise ValueError("job_ids must be unique")
    jobs = list(db.scalars(select(GenerationJob).where(GenerationJob.id.in_(job_ids))).all())
    if len(jobs) != len(job_ids):
        raise ValueError("one or more jobs were not found")
    if any(job.batch_id is not None for job in jobs):
        raise ValueError("one or more jobs already belong to a batch")
    batch = GenerationBatch(name=name, status=BatchStatus.CREATED.value)
    db.add(batch)
    db.flush()
    for job in jobs:
        job.batch_id = batch.id
    return batch


def batch_summary(db: Session, batch: GenerationBatch) -> dict:
    jobs = list(db.scalars(select(GenerationJob).where(GenerationJob.batch_id == batch.id)).all())
    counts = Counter(job.status for job in jobs)
    estimated = sum((Decimal(str(job.estimated_cost or 0)) for job in jobs), Decimal("0"))
    actual = sum((Decimal(str(job.actual_cost or 0)) for job in jobs), Decimal("0"))
    return {
        "total_jobs": len(jobs),
        "by_status": dict(sorted(counts.items())),
        "estimated_cost": estimated,
        "actual_cost": actual,
    }


def cancel_batch(db: Session, batch: GenerationBatch) -> GenerationBatch:
    transition_batch(db, batch, BatchStatus.CANCELLED)
    jobs = db.scalars(select(GenerationJob).where(GenerationJob.batch_id == batch.id)).all()
    terminal = {JobStatus.COMPLETED, JobStatus.REJECTED, JobStatus.CANCELLED}
    for job in jobs:
        if JobStatus(job.status) not in terminal:
            cancel_workflow_job(db, job, reason="batch cancelled")
    return batch


def can_dispatch_job(job: GenerationJob) -> bool:
    return job.batch is None or BatchStatus(job.batch.status) == BatchStatus.RUNNING
