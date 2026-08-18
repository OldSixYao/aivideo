from __future__ import annotations

import base64
import logging
import mimetypes
from pathlib import Path
from typing import Any

import httpx

from app.providers.base import ProviderError, ProviderErrorCode, ProviderResult, ProviderTask, ProviderTaskStatus
from app.observability import redact_url

logger = logging.getLogger(__name__)


def _error_code(status_code: int) -> ProviderErrorCode:
    if status_code in (401, 403):
        return ProviderErrorCode.AUTH_FAILED
    if status_code == 408 or status_code == 504:
        return ProviderErrorCode.PROVIDER_TIMEOUT
    if status_code == 409 or status_code == 423 or status_code >= 500:
        return ProviderErrorCode.PROVIDER_BUSY
    if status_code == 429:
        return ProviderErrorCode.RATE_LIMITED
    if status_code in (400, 422):
        return ProviderErrorCode.INVALID_INPUT
    return ProviderErrorCode.PROVIDER_BUSY


class _HttpProvider:
    def __init__(self, base_url: str, api_key: str, model_name: str, client: httpx.AsyncClient | None = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model_name = model_name
        self.client = client or httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0))

    def _headers(self, idempotency_key: str | None = None) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            response = await self.client.request(method, f"{self.base_url}/{path.lstrip('/')}", **kwargs)
            response.raise_for_status()
            logger.info("provider_request method=%s url=%s status=%s request_id=%s", method, redact_url(str(response.url)), response.status_code, response.headers.get("x-request-id"))
            return response
        except httpx.TimeoutException as exc:
            raise ProviderError(ProviderErrorCode.PROVIDER_TIMEOUT, "provider request timed out") from exc
        except httpx.HTTPStatusError as exc:
            response = exc.response
            retry_after = response.headers.get("Retry-After")
            detail = response.text[:500]
            raise ProviderError(_error_code(response.status_code), detail or "provider request failed", retry_after=float(retry_after) if retry_after and retry_after.isdigit() else None, request_id=response.headers.get("x-request-id")) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(ProviderErrorCode.PROVIDER_BUSY, "provider connection failed") from exc

    @staticmethod
    def _task(data: dict, *, default_id: str | None = None, request_id: str | None = None) -> ProviderTask:
        task_id = str(data.get("id") or data.get("task_id") or default_id or "")
        raw_status = str(data.get("status") or data.get("state") or "QUEUED").upper()
        status_map = {"PENDING": ProviderTaskStatus.QUEUED, "PROCESSING": ProviderTaskStatus.RUNNING, "SUCCESS": ProviderTaskStatus.SUCCEEDED, "COMPLETED": ProviderTaskStatus.SUCCEEDED, "ERROR": ProviderTaskStatus.FAILED}
        status = status_map.get(raw_status, ProviderTaskStatus(raw_status) if raw_status in ProviderTaskStatus._value2member_map_ else ProviderTaskStatus.QUEUED)
        result = data.get("data") if isinstance(data.get("data"), dict) else data
        urls = result.get("url") or result.get("video_url") or result.get("download_url")
        encoded = result.get("b64_json") or result.get("base64")
        return ProviderTask(task_id=task_id, status=status, result_url=urls, result_base64=encoded, error_code=result.get("error_code"), error_message=result.get("error"), provider_request_id=request_id or data.get("request_id"), cost=result.get("cost"), raw=data)

    async def _download(self, task: ProviderTask) -> bytes:
        if task.result_base64:
            return base64.b64decode(task.result_base64)
        if not task.result_url:
            raise ProviderError(ProviderErrorCode.DOWNLOAD_FAILED, "provider did not return a result URL", request_id=task.provider_request_id)
        try:
            response = await self.client.get(task.result_url, headers=self._headers())
            response.raise_for_status()
            logger.info("provider_download url=%s status=%s request_id=%s", redact_url(str(response.url)), response.status_code, task.provider_request_id)
            return response.content
        except httpx.HTTPError as exc:
            raise ProviderError(ProviderErrorCode.DOWNLOAD_FAILED, "failed to download provider result", request_id=task.provider_request_id) from exc


class OpenAICompatibleImageProvider(_HttpProvider):
    async def create_worn_model(self, garment_image_path: str, prompt: str, aspect_ratio: str, idempotency_key: str) -> ProviderTask:
        path = Path(garment_image_path)
        if not path.is_file():
            raise ProviderError(ProviderErrorCode.INVALID_INPUT, "garment image does not exist")
        response = await self._request("POST", "/images/generations", headers=self._headers(idempotency_key), json={"model": self.model_name, "prompt": prompt, "size": "1024x1792", "aspect_ratio": aspect_ratio, "n": 1})
        data = response.json()
        return self._task(data, request_id=response.headers.get("x-request-id"))

    async def get_task(self, task_id: str) -> ProviderTask:
        response = await self._request("GET", f"/images/generations/{task_id}", headers=self._headers())
        return self._task(response.json(), default_id=task_id, request_id=response.headers.get("x-request-id"))

    async def download_result(self, task_id: str) -> bytes:
        return await self._download(await self.get_task(task_id))


class MiniMaxVideoProvider(_HttpProvider):
    async def create_video(self, reference_image_path: str, prompt: str, duration_seconds: int, aspect_ratio: str, idempotency_key: str) -> ProviderTask:
        path = Path(reference_image_path)
        if not path.is_file():
            raise ProviderError(ProviderErrorCode.INVALID_INPUT, "reference image does not exist")
        response = await self._request("POST", "/video_generation", headers=self._headers(idempotency_key), json={"model": self.model_name, "prompt": prompt, "duration": duration_seconds, "aspect_ratio": aspect_ratio, "first_frame_image": str(path)})
        return self._task(response.json(), request_id=response.headers.get("x-request-id"))

    async def get_task(self, task_id: str) -> ProviderTask:
        response = await self._request("GET", "/query/video_generation", params={"task_id": task_id}, headers=self._headers())
        return self._task(response.json(), default_id=task_id, request_id=response.headers.get("x-request-id"))

    async def download_result(self, task_id: str) -> bytes:
        return await self._download(await self.get_task(task_id))


class OpenSourceVoiceApiProvider(_HttpProvider):
    async def synthesize(self, text: str, voice: str, language: str, idempotency_key: str) -> ProviderResult:
        response = await self._request("POST", "/audio/speech", headers={**self._headers(idempotency_key), "Content-Type": "application/json"}, json={"model": self.model_name, "input": text, "voice": voice, "language": language, "response_format": "mp3"})
        return ProviderResult(response.content, response.headers.get("content-type", "audio/mpeg"), response.headers.get("x-request-id"))


class OpenSourceVoiceLocalProvider(OpenSourceVoiceApiProvider):
    pass
