from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.image_processing import PreprocessedImage, preprocess_garment
from app.idempotency import claim_job_lease, release_job_lease
from app.models import Asset, GenerationJob, JobStatus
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
from worker.celery_app import celery_app


def preprocess_job(db, job: GenerationJob, settings) -> PreprocessedImage:
    original = db.scalar(
        select(Asset).where(
            Asset.product_id == job.product_id,
            Asset.type == "GARMENT_ORIGINAL",
            Asset.is_active.is_(True),
        )
    )
    if original is None:
        raise ValueError("product has no active garment image")

    processed = db.scalar(
        select(Asset).where(
            Asset.product_id == job.product_id,
            Asset.job_id == job.id,
            Asset.type == "GARMENT_PROCESSED",
        )
    )
    if processed is not None:
        thumbnail_path = processed.metadata_json.get("thumbnail_path")
        if thumbnail_path and Path(processed.path).is_file() and Path(thumbnail_path).is_file():
            return PreprocessedImage(
                processed_path=Path(processed.path),
                thumbnail_path=Path(thumbnail_path),
                sha256=processed.sha256 or "",
                width=processed.width or 0,
                height=processed.height or 0,
            )

    result = preprocess_garment(
        Path(original.path),
        settings.asset_root / "processed",
        settings.asset_root / "thumbnails",
        stem=str(job.id),
    )
    db.add(
        Asset(
            product_id=job.product_id,
            job_id=job.id,
            type="GARMENT_PROCESSED",
            path=str(result.processed_path),
            sha256=result.sha256,
            mime_type="image/png",
            width=result.width,
            height=result.height,
            metadata_json={"thumbnail_path": str(result.thumbnail_path)},
        )
    )
    return result


@celery_app.task(bind=True, name="worker.tasks.process_job")
def process_job(self, job_id: str) -> str:
    settings = get_settings()
    with SessionLocal() as db:
        job = db.get(GenerationJob, job_id)
        if job is None or not claim_job_lease(db, job, settings.job_lease_seconds):
            return "skipped"
        try:
            if job.status != JobStatus.PREPROCESSING.value:
                return "ignored"
            preprocess_job(db, job, settings)
            transition_workflow_job(db, job, JobStatus.IMAGE_QUEUED, reason="preprocessing complete")
            db.commit()
            return "queued"
        except (OSError, ValueError) as exc:
            transition_workflow_job(db, job, JobStatus.FAILED, reason="preprocessing failed")
            job.error_code = "INVALID_INPUT"
            job.error_message = str(exc)[:2000]
            db.commit()
            return "failed"
        except InvalidTransition:
            db.rollback()
            return "ignored"
        finally:
            release_job_lease(db, job)
            db.commit()


@celery_app.task(bind=True, name="worker.tasks.generate_video")
def generate_video(self, job_id: str) -> str:
    with SessionLocal() as db:
        job = db.get(GenerationJob, job_id)
        if job is None:
            return "missing"
        if job.status != JobStatus.VIDEO_QUEUED.value:
            return "ignored"
        try:
            start_video_generation(db, job)
        except InvalidTransition:
            db.rollback()
            return "ignored"
        db.commit()
        return "started"


def _advance_job(job_id: str, advance, success: str) -> str:
    with SessionLocal() as db:
        job = db.get(GenerationJob, job_id)
        if job is None:
            return "missing"
        try:
            advance(db, job)
            db.commit()
            return success
        except (InvalidTransition, ValueError):
            db.rollback()
            return "ignored"


@celery_app.task(bind=True, name="worker.tasks.start_image_generation")
def start_image_generation_task(self, job_id: str) -> str:
    return _advance_job(job_id, start_image_generation, "started")


@celery_app.task(bind=True, name="worker.tasks.complete_image_generation")
def complete_image_generation_task(self, job_id: str) -> str:
    return _advance_job(job_id, complete_image_generation, "review")


@celery_app.task(bind=True, name="worker.tasks.queue_video_generation")
def queue_video_generation_task(self, job_id: str) -> str:
    return _advance_job(job_id, queue_video_generation, "queued")


@celery_app.task(bind=True, name="worker.tasks.complete_video_generation")
def complete_video_generation_task(self, job_id: str) -> str:
    return _advance_job(job_id, complete_video_generation, "assembling")


@celery_app.task(bind=True, name="worker.tasks.complete_assembly")
def complete_assembly_task(self, job_id: str) -> str:
    return _advance_job(job_id, complete_assembly, "final_review")


@celery_app.task(bind=True, name="worker.tasks.synthesize_voice")
def synthesize_voice(self, job_id: str, text: str) -> str:
    return f"voice queued for {job_id}: {len(text)} chars"


@celery_app.task(bind=True, name="worker.tasks.assemble_video")
def assemble_video(self, job_id: str, input_paths: list[str], output_path: str) -> str:
    """Concatenate validated clips through a temporary file and atomically publish the output."""
    settings = get_settings()
    output_root = settings.output_root.resolve()
    destination = Path(output_path).resolve()
    if output_root not in destination.parents:
        raise ValueError("output path escapes OUTPUT_ROOT")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix="assemble-", suffix=".mp4", dir=destination.parent, delete=False) as temp:
        temporary = Path(temp.name)
    concat_file = temporary.with_suffix(".txt")
    try:
        concat_file.write_text("\n".join(f"file '{Path(path).resolve()}'" for path in input_paths), encoding="utf-8")
        subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(temporary)], check=True, capture_output=True)
        os.replace(temporary, destination)
        return str(destination)
    finally:
        temporary.unlink(missing_ok=True)
        concat_file.unlink(missing_ok=True)
