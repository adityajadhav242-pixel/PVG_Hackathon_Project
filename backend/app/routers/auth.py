"""Login, logout, and current-session routes."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlmodel import Session, select

from app.config import settings
from app.db import get_session
from app.dependencies import get_current_user
from app.models import College, User
from app.schemas import LoginRequest, UserSummary
from app.security import COOKIE_NAME, SESSION_HOURS, create_session_token, verify_secret

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=UserSummary)
def login(
    payload: LoginRequest,
    response: Response,
    session: Session = Depends(get_session),
) -> User:
    matches = session.exec(
        select(User)
        .join(College, User.college_id == College.id)
        .where(
            College.code == settings.college_code,
            User.login_id == payload.login_id,
            User.role == payload.role,
        )
    ).all()
    if len(matches) != 1 or not verify_secret(payload.secret, matches[0].secret_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The login ID or password/PIN is incorrect.",
        )
    user = matches[0]
    token = create_session_token(user.id, user.college_id)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=SESSION_HOURS * 60 * 60,
        path="/",
    )
    return user


@router.post("/logout")
def logout(response: Response) -> dict[str, str]:
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax")
    return {"detail": "Signed out."}


@router.get("/me", response_model=UserSummary)
def current_session(user: User = Depends(get_current_user)) -> User:
    return user
