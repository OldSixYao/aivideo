from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from app.models import BatchStatus, JobStatus, ReviewDecision, ShotStatus


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=100)
    description: str | None = None
    selling_points: list[str] = Field(min_length=1, max_length=10)
    color_name: str | None = None
    material: str | None = None
    price: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)

    @field_validator("sku", "name", "category", "description", "color_name", "material", mode="before")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        normalized = value.strip()
        if not normalized:
            raise ValueError("text fields cannot be blank")
        return normalized

    @field_validator("selling_points", mode="before")
    @classmethod
    def normalize_selling_points(cls, value: list[str]) -> list[str]:
        if not isinstance(value, list):
            raise ValueError("selling_points must be a list")
        normalized = [item.strip() if isinstance(item, str) else item for item in value]
        if any(not isinstance(item, str) or not item for item in normalized):
            raise ValueError("selling_points cannot contain blank values")
        return normalized

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        normalized = value.strip().upper()
        if len(normalized) != 3 or not normalized.isalpha():
            raise ValueError("currency must be a three-letter code")
        return normalized


class ProductOut(ProductCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    status: str
    created_at: datetime
    updated_at: datetime


class JobCreate(BaseModel):
    product_id: UUID
    workflow_version: str = Field(default="workflow.v1", min_length=1, max_length=40)
    estimated_cost: Decimal | None = Field(default=None, ge=0)


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    batch_id: UUID | None
    workflow_version: str
    status: JobStatus
    current_stage: str | None
    retry_count: int
    estimated_cost: Decimal | None
    actual_cost: Decimal | None
    error_code: str | None
    error_message: str | None
    lease_until: datetime | None
    created_at: datetime
    updated_at: datetime


class ShotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    job_id: UUID
    shot_no: int
    status: ShotStatus
    attempt_count: int
    provider_job_id: str | None
    output_asset_id: UUID | None


class BatchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    job_ids: list[UUID] = Field(min_length=1, max_length=1000)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("batch name cannot be blank")
        return value

    @field_validator("job_ids")
    @classmethod
    def unique_job_ids(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("job_ids must be unique")
        return value


class BatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    status: BatchStatus
    created_at: datetime
    updated_at: datetime
    summary: dict


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    from_status: str | None
    to_status: str
    stage: str | None
    reason: str | None
    actor: str
    created_at: datetime


class ReviewCreate(BaseModel):
    decision: ReviewDecision
    comment: str | None = Field(default=None, max_length=2000)
    asset_id: UUID | None = None

    @field_validator("comment")
    @classmethod
    def normalize_comment(cls, value: str | None) -> str | None:
        return value.strip() if value else value


class ProviderProfileCreate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    capability: str
    provider_code: str
    display_name: str = Field(min_length=1, max_length=100)
    protocol: str = Field(min_length=1, max_length=50)
    mode: str = "api"
    base_url: str = Field(min_length=1, max_length=500)
    model_name: str = Field(min_length=1, max_length=200)
    api_key: str = ""
    enabled: bool = False
    config: dict = Field(default_factory=dict)

    @field_validator("capability")
    @classmethod
    def validate_capability(cls, value: str) -> str:
        if value not in {"image", "video", "voice"}:
            raise ValueError("capability must be image, video, or voice")
        return value

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, value: str) -> str:
        if value not in {"api", "local"}:
            raise ValueError("mode must be api or local")
        return value


class ProviderProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())
    id: UUID
    capability: str
    provider_code: str
    display_name: str
    protocol: str
    mode: str
    base_url: str
    model_name: str
    enabled: bool
    has_secret: bool
    config: dict


class ProviderTestRequest(BaseModel):
    profile_id: UUID | None = None
    capability: str | None = None


class HealthOut(BaseModel):
    status: str
    components: dict[str, str]
    disk_free_bytes: int
