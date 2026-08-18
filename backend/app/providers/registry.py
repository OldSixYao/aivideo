from __future__ import annotations

import json
import secrets
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import ProviderProfile
from app.providers.adapters import MiniMaxVideoProvider, OpenAICompatibleImageProvider, OpenSourceVoiceApiProvider, OpenSourceVoiceLocalProvider
from app.providers.base import ProviderError, ProviderErrorCode


class SecretStore:
    def __init__(self, root: Path):
        self.path = root / "providers.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def put(self, secret: str) -> str:
        data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        ref = f"provider_{secrets.token_hex(12)}"
        data[ref] = secret
        self.path.write_text(json.dumps(data), encoding="utf-8")
        return ref

    def get(self, ref: str | None) -> str:
        if not ref or not self.path.exists():
            return ""
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return str(data.get(ref, ""))


class ProviderRegistry:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.secrets = SecretStore(settings.secret_root)

    def from_profile(self, profile: ProviderProfile):
        api_key = self.secrets.get(profile.secret_ref)
        if profile.capability == "image" and profile.provider_code == "openai_compatible":
            return OpenAICompatibleImageProvider(profile.base_url, api_key, profile.model_name)
        if profile.capability == "video" and profile.provider_code == "minimax":
            return MiniMaxVideoProvider(profile.base_url, api_key, profile.model_name)
        if profile.capability == "voice" and profile.provider_code == "open_source_voice":
            provider = OpenSourceVoiceLocalProvider if profile.mode == "local" else OpenSourceVoiceApiProvider
            return provider(profile.base_url, api_key, profile.model_name)
        raise ProviderError(ProviderErrorCode.INVALID_INPUT, f"unsupported provider profile: {profile.provider_code}")

    def defaults(self, capability: str):
        if capability == "image":
            return OpenAICompatibleImageProvider(self.settings.image_base_url, self.settings.image_api_key, self.settings.image_model_name)
        if capability == "video":
            return MiniMaxVideoProvider(self.settings.video_base_url, self.settings.video_api_key, self.settings.video_model_name)
        if capability == "voice":
            provider = OpenSourceVoiceLocalProvider if self.settings.voice_mode == "local" else OpenSourceVoiceApiProvider
            return provider(self.settings.voice_base_url, self.settings.voice_api_key, self.settings.voice_model_name)
        raise ProviderError(ProviderErrorCode.INVALID_INPUT, f"unsupported provider capability: {capability}")

    def for_capability(self, db: Session, capability: str):
        profile = db.scalar(select(ProviderProfile).where(ProviderProfile.capability == capability, ProviderProfile.enabled.is_(True)))
        return self.from_profile(profile) if profile else self.defaults(capability)
