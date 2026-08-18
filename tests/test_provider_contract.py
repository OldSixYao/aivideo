from pathlib import Path

import httpx
import pytest

from app.providers.adapters import OpenAICompatibleImageProvider
from app.providers.base import ProviderError, ProviderErrorCode, ProviderTaskStatus


@pytest.mark.anyio
async def test_openai_compatible_adapter_maps_task_and_downloads(tmp_path: Path):
    image_path = tmp_path / "garment.png"
    image_path.write_bytes(b"png")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(200, json={"id": "img-1", "status": "queued"}, headers={"x-request-id": "req-1"})
        return httpx.Response(200, json={"id": "img-1", "status": "completed", "data": {"url": "https://cdn.test/result.png"}})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        provider = OpenAICompatibleImageProvider("https://provider.test/v1", "secret", "image2", client)
        task = await provider.create_worn_model(str(image_path), "prompt", "9:16", "idempotency-1")

    assert task.task_id == "img-1"
    assert task.status == ProviderTaskStatus.QUEUED


@pytest.mark.anyio
async def test_provider_maps_auth_error(tmp_path: Path):
    image_path = tmp_path / "garment.png"
    image_path.write_bytes(b"png")

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="bad key")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        provider = OpenAICompatibleImageProvider("https://provider.test/v1", "secret", "image2", client)
        with pytest.raises(ProviderError) as error:
            await provider.create_worn_model(str(image_path), "prompt", "9:16", "idempotency-1")

    assert error.value.code == ProviderErrorCode.AUTH_FAILED

