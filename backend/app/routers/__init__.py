"""API router aggregation."""

from fastapi import APIRouter

from . import auth, content, health

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(content.router)

__all__ = ["api_router", "auth", "content", "health"]
