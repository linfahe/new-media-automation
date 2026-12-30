"""Pydantic request and response models."""

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


class UserResponse(BaseModel):
    id: int
    email: str
    display_name: str


class LoginResponse(BaseModel):
    token: str
    user: UserResponse


class ContentSummary(BaseModel):
    total: int
    drafts: int
    published: int


class ContentOverviewResponse(BaseModel):
    summary: ContentSummary
    modules: list[dict[str, str]]


class ContentItemResponse(BaseModel):
    id: int
    title: str
    status: str
    created_at: str


class ContentListResponse(BaseModel):
    items: list[ContentItemResponse]
    total: int
