from fastapi import FastAPI

from intelligence.api.dashboard import install
from intelligence.core.config import Settings
from intelligence.observability.events import log_probe

settings = Settings.load()
app = FastAPI(title="Enterprise AI Intelligence")


@app.get("/health")
async def health() -> dict[str, str]:
    log_probe("health", settings.log_level)
    return {"status": "ok"}


@app.get("/ready")
async def ready() -> dict[str, str]:
    log_probe("ready", settings.log_level)
    return {"status": "ready", "provider": "mock"}


install(app)
