from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials

from .. import db
from ..config import settings
from ..dependencies import bearer, current_user
from ..schemas import LoginRequest, LoginResponse, UserResponse
from ..security import create_session_token, session_expiry, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_response(row) -> UserResponse:
    return UserResponse(id=row["id"], email=row["email"], display_name=row["display_name"])


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest) -> LoginResponse:
    user = db.get_user_by_email(payload.email)
    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="邮箱或密码不正确"
        )
    token, token_hash = create_session_token()
    db.save_session(user["id"], token_hash, session_expiry(settings.session_ttl_hours))
    return LoginResponse(token=token, user=_user_response(user))


@router.get("/me", response_model=UserResponse)
def me(user=Depends(current_user)) -> UserResponse:
    return _user_response(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    _user=Depends(current_user),
) -> None:
    if credentials is not None:
        db.delete_session(hashlib.sha256(credentials.credentials.encode("utf-8")).hexdigest())
