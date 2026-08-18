from fastapi import FastAPI

from app.api import router
from app.config import get_settings
from app.observability import configure_logging

settings = get_settings()
settings.ensure_directories()
configure_logging()

app = FastAPI(title="AI Fashion Video Studio API", version="0.1.0")
app.include_router(router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
