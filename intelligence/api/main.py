import asyncio
import os
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from intelligence.api.dashboard import error, install
from intelligence.api.snapshot import prepare
from intelligence.core.config import Settings
from intelligence.observability.events import log_probe

settings = Settings.load()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
public_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "")
build = Path("frontend/build")


@app.get("/health")
async def health() -> dict[str, str]:
    log_probe("health", settings.log_level)
    return {"status": "ok"}


@app.get("/ready", response_model=None)
def ready() -> dict[str, str] | Response:
    # Never trust the cached presentation object for disk integrity.
    try:
        prepare()
        if os.getenv("NEXUS_PUBLIC") and not (build / "index.html").is_file():
            return error(503)
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return error(503)
    return {"status": "ready", "provider": "mock"}


install(app)
if build.is_dir():
    app.mount("/", StaticFiles(directory=build, html=True))
app.add_middleware(GZipMiddleware, minimum_size=1024)
hosts = [public_host] if public_host else ["localhost", "127.0.0.1"]
if not os.getenv("NEXUS_PUBLIC"):
    hosts.append("test")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts, www_redirect=False)


@app.middleware("http")
async def protect(request: Request, call_next: RequestResponseEndpoint) -> Response:
    try:
        async with asyncio.timeout(10):
            if len(request.scope["query_string"]) > 256 or len(request.url.path) > 256:
                return error(414)
            if public_host:
                # Render terminates TLS and redirects HTTP at its public edge.
                request.scope["scheme"] = "https"
            response = await call_next(request)
    except TimeoutError:
        return error(504)
    except Exception:  # noqa: BLE001 - never expose exception payloads at the public boundary
        return error(503)
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; "
        "base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if public_host:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    response.headers.setdefault(
        "Cache-Control",
        "public, max-age=31536000, immutable"
        if request.url.path.startswith("/assets/") and response.status_code == 200
        else "no-store",
    )
    return response
