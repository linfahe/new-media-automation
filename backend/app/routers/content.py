from fastapi import APIRouter, Depends, Query

from ..db import content_summary, list_content_items
from ..dependencies import current_user
from ..schemas import ContentItemResponse, ContentListResponse, ContentOverviewResponse

router = APIRouter(prefix="/content", tags=["content"])


def _content_item(row) -> ContentItemResponse:
    return ContentItemResponse(
        id=row["id"],
        title=row["title"],
        status=row["status"],
        created_at=row["created_at"],
    )


@router.get("", response_model=ContentListResponse)
@router.get("/list", response_model=ContentListResponse)
def list_content(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _user=Depends(current_user),
) -> ContentListResponse:
    rows = list_content_items(limit=limit, offset=offset)
    return ContentListResponse(
        items=[_content_item(row) for row in rows],
        total=content_summary()["total"],
    )


@router.get("/overview", response_model=ContentOverviewResponse)
def overview(_user=Depends(current_user)) -> ContentOverviewResponse:
    return ContentOverviewResponse(
        summary=content_summary(),
        modules=[
            {"key": "library", "label": "内容库", "description": "统一管理内容资产"},
            {"key": "calendar", "label": "内容日历", "description": "规划后续发布节奏"},
            {"key": "channels", "label": "渠道配置", "description": "为后续渠道接入预留"},
        ],
    )
