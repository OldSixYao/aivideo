from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class ProviderErrorCode(str, Enum):
    AUTH_FAILED = "AUTH_FAILED"
    INVALID_INPUT = "INVALID_INPUT"
    POLICY_REJECTED = "POLICY_REJECTED"
    RATE_LIMITED = "RATE_LIMITED"
    PROVIDER_BUSY = "PROVIDER_BUSY"
    PROVIDER_TIMEOUT = "PROVIDER_TIMEOUT"
    DOWNLOAD_FAILED = "DOWNLOAD_FAILED"
    INVALID_OUTPUT = "INVALID_OUTPUT"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"


RETRYABLE_ERRORS = {
    ProviderErrorCode.RATE_LIMITED,
    ProviderErrorCode.PROVIDER_BUSY,
    ProviderErrorCode.PROVIDER_TIMEOUT,
    ProviderErrorCode.DOWNLOAD_FAILED,
    ProviderErrorCode.INVALID_OUTPUT,
}


class ProviderError(RuntimeError):
    def __init__(self, code: ProviderErrorCode, message: str, *, retry_after: float | None = None, request_id: str | None = None):
        super().__init__(message)
        self.code = code
        self.retry_after = retry_after
        self.request_id = request_id


class ProviderTaskStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


@dataclass(frozen=True)
class ProviderTask:
    task_id: str
    status: ProviderTaskStatus
    result_url: str | None = None
    result_base64: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    provider_request_id: str | None = None
    cost: float | None = None
    raw: dict = field(default_factory=dict, repr=False)


@dataclass(frozen=True)
class ProviderResult:
    content: bytes
    mime_type: str
    provider_request_id: str | None = None
    cost: float | None = None


class ImageProvider(Protocol):
    async def create_worn_model(self, garment_image_path: str, prompt: str, aspect_ratio: str, idempotency_key: str) -> ProviderTask: ...
    async def get_task(self, task_id: str) -> ProviderTask: ...
    async def download_result(self, task_id: str) -> bytes: ...


class VideoProvider(Protocol):
    async def create_video(self, reference_image_path: str, prompt: str, duration_seconds: int, aspect_ratio: str, idempotency_key: str) -> ProviderTask: ...
    async def get_task(self, task_id: str) -> ProviderTask: ...
    async def download_result(self, task_id: str) -> bytes: ...


class VoiceProvider(Protocol):
    async def synthesize(self, text: str, voice: str, language: str, idempotency_key: str) -> ProviderResult: ...

