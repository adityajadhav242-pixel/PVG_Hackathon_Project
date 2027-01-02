"""College-scoped offline-mode settings."""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.db import get_session
from app.dependencies import get_current_user, require_admin
from app.models import Setting, User
from app.schemas import OfflineUpdate
from app.services.simulator import is_running

router = APIRouter(tags=["settings"])


@router.get("/api/settings")
def get_settings(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> dict[str, bool]:
    setting = session.exec(
        select(Setting).where(Setting.college_id == user.college_id)
    ).first()
    if setting is None:
        raise HTTPException(status_code=409, detail="College settings have not been initialized.")
    return {"offline_mode": setting.offline_mode, "simulator_running": is_running(user.college_id)}


@router.put("/api/settings/offline")
def set_offline_mode(
    payload: OfflineUpdate,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, bool]:
    setting = session.exec(
        select(Setting).where(Setting.college_id == admin.college_id)
    ).first()
    if setting is None:
        raise HTTPException(status_code=409, detail="College settings have not been initialized.")
    setting.offline_mode = payload.offline_mode
    session.commit()
    return {"offline_mode": setting.offline_mode}
