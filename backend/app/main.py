"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import db
from .config import settings
from .routers import auth, content, health


def _cors_origins() -> list[str]:
    origins = [settings.frontend_origin]
    parsed = urlparse(settings.frontend_origin)
    if parsed.scheme and parsed.hostname:
        port_part = f":{parsed.port}" if parsed.port else ""
        if parsed.hostname == "localhost":
            origins.append(f"{parsed.scheme}://127.0.0.1{port_part}")
        elif parsed.hostname == "127.0.0.1":
            origins.append(f"{parsed.scheme}://localhost{port_part}")
    return list(dict.fromkeys(origins))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="新媒体自动化内容管理平台",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(content.router, prefix="/api")
