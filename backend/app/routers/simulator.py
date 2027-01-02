"""Admin-only simulator controls."""

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import require_admin
from app.models import User
from app.services import simulator

router = APIRouter(tags=["simulator"])


def is_running(college_id: str) -> bool:
    return simulator.is_running(college_id)


@router.post("/api/simulator/start")
async def start_simulator(admin: User = Depends(require_admin)) -> dict[str, str]:
    try:
        simulator.start(admin.college_id)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"detail": "Simulator started."}


@router.post("/api/simulator/pause")
async def pause_simulator(admin: User = Depends(require_admin)) -> dict[str, str]:
    await simulator.pause(admin.college_id)
    return {"detail": "Simulator paused."}


@router.post("/api/simulator/reset")
async def reset_simulator(admin: User = Depends(require_admin)) -> dict[str, object]:
    removed = await simulator.reset(admin.college_id)
    return {"detail": "Simulator messages reset.", "removed": removed}
