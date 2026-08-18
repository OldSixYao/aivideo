from __future__ import annotations

import shutil
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

import redis
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.batch import batch_summary, cancel_batch, create_batch, get_batch, transition_batch
from app.cleanup import cleanup_files
from app.bulk_import import CsvImportError, import_products_csv
from app.db import get_db
from app.models import Asset, BatchStatus, GenerationBatch, GenerationJob, JobEvent, JobStatus, Product, ProviderProfile, Review, ReviewDecision
from app.providers.registry import ProviderRegistry
from app.schemas import BatchCreate, BatchOut, EventOut, HealthOut, JobCreate, JobOut, ProductCreate, ProductOut, ProviderProfileCreate, ProviderProfileOut, ProviderTestRequest, ReviewCreate, ShotOut
from app.state_machine import InvalidTransition
from app.storage import save_image_upload
from app.workflow import cancel_workflow_job, prepare_storyboard, record_job_created, retry_job, retry_shot, transition_workflow_job

router = APIRouter(prefix="/api/v1")
settings = get_settings()


def _get_product(db: Session, product_id: UUID) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="product not found")
    return product


def _get_job(db: Session, job_id: UUID) -> GenerationJob:
    job = db.get(GenerationJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return job


def _daily_reserved_cost(db: Session) -> Decimal:
    start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    excluded_statuses = (JobStatus.CANCELLED.value, JobStatus.FAILED.value)
    total = db.scalar(
        select(func.coalesce(func.sum(func.coalesce(GenerationJob.actual_cost, GenerationJob.estimated_cost, 0)), 0)).where(
            GenerationJob.created_at >= start_of_day,
            GenerationJob.status.not_in(excluded_statuses),
        )
    )
    return Decimal(str(total or 0))


def _profile_out(profile: ProviderProfile) -> ProviderProfileOut:
    return ProviderProfileOut(
        id=profile.id,
        capability=profile.capability,
        provider_code=profile.provider_code,
        display_name=profile.display_name,
        protocol=profile.protocol,
        mode=profile.mode,
        base_url=profile.base_url,
        model_name=profile.model_name,
        enabled=profile.enabled,
        has_secret=bool(profile.secret_ref),
        config=profile.config_json,
    )


@router.get("/system/health", response_model=HealthOut)
def system_health(db: Session = Depends(get_db)) -> HealthOut:
    components = {"api": "ok", "ffmpeg": "ok" if shutil.which("ffmpeg") else "unavailable"}
    try:
        db.execute(text("SELECT 1"))
        components["postgres"] = "ok"
    except Exception:
        components["postgres"] = "unavailable"
    try:
        client = redis.from_url(settings.redis_url, socket_connect_timeout=1)
        client.ping()
        client.close()
        components["redis"] = "ok"
    except Exception:
        components["redis"] = "unavailable"
    root = settings.asset_root
    root.mkdir(parents=True, exist_ok=True)
    disk_free = shutil.disk_usage(root).free
    status_value = "ok" if all(value == "ok" for value in components.values()) else "degraded"
    return HealthOut(status=status_value, components=components, disk_free_bytes=disk_free)


@router.get("/products", response_model=list[ProductOut])
def list_products(db: Session = Depends(get_db)) -> list[Product]:
    return list(db.scalars(select(Product).order_by(Product.created_at.desc())).all())


@router.post("/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)) -> Product:
    product = Product(**payload.model_dump())
    db.add(product)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="SKU already exists") from exc
    db.refresh(product)
    return product


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: UUID, db: Session = Depends(get_db)) -> Product:
    return _get_product(db, product_id)


@router.patch("/products/{product_id}", response_model=ProductOut)
def update_product(product_id: UUID, payload: ProductCreate, db: Session = Depends(get_db)) -> Product:
    product = _get_product(db, product_id)
    for key, value in payload.model_dump().items():
        setattr(product, key, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="SKU already exists") from exc
    db.refresh(product)
    return product


@router.post("/products/import")
async def import_products(file: UploadFile = File(...), db: Session = Depends(get_db)) -> dict:
    content = await file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV is too large")
    try:
        return import_products_csv(db, content, settings)
    except CsvImportError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/products/{product_id}/garment-image", response_model=dict, status_code=status.HTTP_201_CREATED)
async def upload_garment_image(product_id: UUID, file: UploadFile = File(...), replace: bool = Query(False), db: Session = Depends(get_db)) -> dict:
    product = _get_product(db, product_id)
    current = db.scalar(select(Asset).where(Asset.product_id == product.id, Asset.type == "GARMENT_ORIGINAL", Asset.is_active.is_(True)))
    if current is not None and not replace:
        raise HTTPException(status_code=409, detail="garment image already exists; set replace=true")
    settings.ensure_directories()
    path, digest, mime_type = await save_image_upload(file, settings)
    if current is not None:
        current.is_active = False
    asset = Asset(product_id=product.id, type="GARMENT_ORIGINAL", path=path, sha256=digest, mime_type=mime_type, metadata_json={})
    db.add(asset)
    product.status = "READY"
    db.commit()
    db.refresh(asset)
    return {"id": asset.id, "path": asset.path, "sha256": asset.sha256, "mime_type": asset.mime_type}


@router.delete("/products/{product_id}/garment-image", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_garment_image(product_id: UUID, db: Session = Depends(get_db)) -> Response:
    product = _get_product(db, product_id)
    if db.scalar(select(GenerationJob.id).where(GenerationJob.product_id == product.id).limit(1)) is not None:
        raise HTTPException(status_code=409, detail="cannot delete garment image after a job exists")
    asset = db.scalar(select(Asset).where(Asset.product_id == product.id, Asset.type == "GARMENT_ORIGINAL", Asset.is_active.is_(True)))
    if asset is None:
        raise HTTPException(status_code=404, detail="garment image not found")
    asset.is_active = False
    product.status = "DRAFT"
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/jobs", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreate, db: Session = Depends(get_db)) -> GenerationJob:
    product = _get_product(db, payload.product_id)
    original = db.scalar(select(Asset).where(Asset.product_id == product.id, Asset.type == "GARMENT_ORIGINAL", Asset.is_active.is_(True)))
    if original is None:
        raise HTTPException(status_code=422, detail="product needs an active garment image")
    if payload.estimated_cost is not None:
        daily_budget = Decimal(str(settings.max_daily_cost_usd))
        if _daily_reserved_cost(db) + payload.estimated_cost > daily_budget:
            raise HTTPException(status_code=422, detail="estimated cost exceeds daily budget")
    job = GenerationJob(**payload.model_dump())
    db.add(job)
    db.flush()
    record_job_created(db, job)
    db.commit()
    db.refresh(job)
    return job


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(db: Session = Depends(get_db)) -> list[GenerationJob]:
    return list(db.scalars(select(GenerationJob).order_by(GenerationJob.created_at.desc())).all())


@router.post("/batches", response_model=BatchOut, status_code=status.HTTP_201_CREATED)
def create_batch_route(payload: BatchCreate, db: Session = Depends(get_db)) -> BatchOut:
    try:
        batch = create_batch(db, payload.name, payload.job_ids)
        db.commit()
        db.refresh(batch)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return BatchOut(
        id=batch.id,
        name=batch.name,
        status=batch.status,
        created_at=batch.created_at,
        updated_at=batch.updated_at,
        summary=batch_summary(db, batch),
    )


@router.get("/batches", response_model=list[BatchOut])
def list_batches(db: Session = Depends(get_db)) -> list[BatchOut]:
    batches = db.scalars(select(GenerationBatch).order_by(GenerationBatch.created_at.desc())).all()
    return [
        BatchOut(
            id=batch.id,
            name=batch.name,
            status=batch.status,
            created_at=batch.created_at,
            updated_at=batch.updated_at,
            summary=batch_summary(db, batch),
        )
        for batch in batches
    ]


@router.get("/batches/{batch_id}", response_model=BatchOut)
def get_batch_route(batch_id: UUID, db: Session = Depends(get_db)) -> BatchOut:
    try:
        batch = get_batch(db, batch_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return BatchOut(
        id=batch.id,
        name=batch.name,
        status=batch.status,
        created_at=batch.created_at,
        updated_at=batch.updated_at,
        summary=batch_summary(db, batch),
    )


@router.post("/batches/{batch_id}/start", response_model=BatchOut)
def start_batch_route(batch_id: UUID, db: Session = Depends(get_db)) -> BatchOut:
    return _change_batch_status(db, batch_id, BatchStatus.RUNNING)


@router.post("/batches/{batch_id}/pause", response_model=BatchOut)
def pause_batch_route(batch_id: UUID, db: Session = Depends(get_db)) -> BatchOut:
    return _change_batch_status(db, batch_id, BatchStatus.PAUSED)


@router.post("/batches/{batch_id}/resume", response_model=BatchOut)
def resume_batch_route(batch_id: UUID, db: Session = Depends(get_db)) -> BatchOut:
    return _change_batch_status(db, batch_id, BatchStatus.RUNNING)


@router.post("/batches/{batch_id}/cancel", response_model=BatchOut)
def cancel_batch_route(batch_id: UUID, db: Session = Depends(get_db)) -> BatchOut:
    try:
        batch = get_batch(db, batch_id)
        cancel_batch(db, batch)
        db.commit()
        db.refresh(batch)
    except (InvalidTransition, ValueError) as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return BatchOut(id=batch.id, name=batch.name, status=batch.status, created_at=batch.created_at, updated_at=batch.updated_at, summary=batch_summary(db, batch))


def _change_batch_status(db: Session, batch_id: UUID, target: BatchStatus) -> BatchOut:
    try:
        batch = get_batch(db, batch_id)
        transition_batch(db, batch, target)
        db.commit()
        db.refresh(batch)
    except (InvalidTransition, ValueError) as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return BatchOut(id=batch.id, name=batch.name, status=batch.status, created_at=batch.created_at, updated_at=batch.updated_at, summary=batch_summary(db, batch))


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: UUID, db: Session = Depends(get_db)) -> GenerationJob:
    return _get_job(db, job_id)


@router.post("/jobs/{job_id}/start", response_model=JobOut)
def start_job(job_id: UUID, db: Session = Depends(get_db)) -> GenerationJob:
    job = _get_job(db, job_id)
    try:
        transition_workflow_job(db, job, JobStatus.PREPROCESSING, reason="job started", actor="user")
    except InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(job)
    try:
        queue_client = redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
        queue_client.ping()
        queue_client.close()
        from worker.tasks import process_job

        process_job.apply_async(args=[str(job.id)], retry=False)
    except Exception:
        pass
    return job


@router.post("/jobs/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: UUID, db: Session = Depends(get_db)) -> GenerationJob:
    job = _get_job(db, job_id)
    try:
        cancel_workflow_job(db, job)
    except InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(job)
    return job


@router.post("/jobs/{job_id}/retry", response_model=JobOut)
def retry_job_route(job_id: UUID, db: Session = Depends(get_db)) -> GenerationJob:
    job = _get_job(db, job_id)
    try:
        retry_job(db, job)
    except (InvalidTransition, ValueError) as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(job)
    return job


@router.post("/jobs/{job_id}/shots/{shot_no}/retry", response_model=ShotOut)
def retry_job_shot(job_id: UUID, shot_no: int, db: Session = Depends(get_db)) -> ShotOut:
    job = _get_job(db, job_id)
    try:
        shot = retry_shot(db, job, shot_no)
    except (InvalidTransition, ValueError) as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(shot)
    return ShotOut.model_validate(shot)


def _apply_review(db: Session, job: GenerationJob, payload: ReviewCreate, review_type: str) -> GenerationJob:
    if payload.decision in {ReviewDecision.REGENERATE, ReviewDecision.REGENERATE_SHOT, ReviewDecision.REJECTED} and not payload.comment:
        raise HTTPException(status_code=422, detail="comment is required for rejection or regeneration")
    transitions = {
        ("image", ReviewDecision.APPROVED): JobStatus.STORYBOARD_READY,
        ("image", ReviewDecision.REGENERATE): JobStatus.IMAGE_QUEUED,
        ("image", ReviewDecision.REJECTED): JobStatus.REJECTED,
        ("final", ReviewDecision.APPROVED): JobStatus.COMPLETED,
        ("final", ReviewDecision.REGENERATE_SHOT): JobStatus.VIDEO_QUEUED,
        ("final", ReviewDecision.REJECTED): JobStatus.REJECTED,
    }
    target = transitions.get((review_type, payload.decision))
    if target is None:
        raise HTTPException(status_code=422, detail="decision is not valid for this review type")
    if review_type == "image" and payload.decision == ReviewDecision.APPROVED:
        try:
            prepare_storyboard(db, job)
        except ValueError as exc:
            db.rollback()
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if payload.asset_id is not None:
            job.approved_image_asset_id = payload.asset_id
    db.add(Review(job_id=job.id, asset_id=payload.asset_id, review_type=review_type, decision=payload.decision.value, comment=payload.comment))
    try:
        transition_workflow_job(db, job, target, reason=payload.comment, actor="user")
    except InvalidTransition as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(job)
    return job


@router.post("/jobs/{job_id}/image-review", response_model=JobOut)
def image_review(job_id: UUID, payload: ReviewCreate, db: Session = Depends(get_db)) -> GenerationJob:
    return _apply_review(db, _get_job(db, job_id), payload, "image")


@router.post("/jobs/{job_id}/final-review", response_model=JobOut)
def final_review(job_id: UUID, payload: ReviewCreate, db: Session = Depends(get_db)) -> GenerationJob:
    return _apply_review(db, _get_job(db, job_id), payload, "final")


@router.get("/jobs/{job_id}/events", response_model=list[EventOut])
def job_events(job_id: UUID, db: Session = Depends(get_db)) -> list[JobEvent]:
    _get_job(db, job_id)
    return list(
        db.scalars(
            select(JobEvent)
            .where(JobEvent.job_id == job_id)
            .order_by(JobEvent.created_at, JobEvent.id)
        ).all()
    )


@router.get("/settings/providers", response_model=list[ProviderProfileOut])
def list_provider_profiles(db: Session = Depends(get_db)) -> list[ProviderProfileOut]:
    profiles = db.scalars(select(ProviderProfile).order_by(ProviderProfile.capability, ProviderProfile.display_name)).all()
    return [_profile_out(profile) for profile in profiles]


@router.post("/settings/providers", response_model=ProviderProfileOut, status_code=status.HTTP_201_CREATED)
def save_provider_profile(payload: ProviderProfileCreate, db: Session = Depends(get_db)) -> ProviderProfileOut:
    if payload.mode == "api" and not payload.api_key:
        raise HTTPException(status_code=422, detail="API profiles require an API key")
    values = payload.model_dump(exclude={"api_key"})
    values["config_json"] = values.pop("config")
    profile = ProviderProfile(**values)
    if payload.api_key:
        profile.secret_ref = ProviderRegistry(settings).secrets.put(payload.api_key)
    if payload.enabled:
        db.query(ProviderProfile).filter(ProviderProfile.capability == payload.capability).update({"enabled": False})
    db.add(profile)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="provider profile name already exists") from exc
    db.refresh(profile)
    return _profile_out(profile)


@router.post("/settings/providers/test")
def test_provider(payload: ProviderTestRequest, db: Session = Depends(get_db)) -> dict:
    profile = db.get(ProviderProfile, payload.profile_id) if payload.profile_id else None
    capability = profile.capability if profile else payload.capability
    if capability not in {"image", "video", "voice"}:
        raise HTTPException(status_code=422, detail="profile_id or capability is required")
    provider = ProviderRegistry(settings).from_profile(profile) if profile else ProviderRegistry(settings).defaults(capability)
    return {"configured": bool(provider.base_url and provider.model_name), "provider": provider.__class__.__name__}


@router.get("/system/costs")
def system_costs(db: Session = Depends(get_db)) -> dict:
    total = db.scalar(select(func.coalesce(func.sum(GenerationJob.actual_cost), 0))) or 0
    return {"total_cost": total, "currency": "USD"}


@router.post("/system/cleanup")
def system_cleanup(dry_run: bool = Query(True), db: Session = Depends(get_db)) -> dict:
    protected_paths: list[str] = []
    for asset in db.scalars(select(Asset)).all():
        protected_paths.append(asset.path)
        thumbnail_path = asset.metadata_json.get("thumbnail_path")
        if thumbnail_path:
            protected_paths.append(thumbnail_path)
    return cleanup_files(
        settings.asset_root,
        settings.output_root,
        temp_days=settings.temp_retention_days,
        failed_days=settings.failed_asset_retention_days,
        dry_run=dry_run,
        protected_paths=protected_paths,
    )
