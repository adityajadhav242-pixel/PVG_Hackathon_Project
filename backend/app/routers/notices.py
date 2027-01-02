"""Scholarship publication and update routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.db import get_session
from app.dependencies import get_current_user, require_admin
from app.models import OfficeRecord, Scholarship, User
from app.schemas import NoticeCreate, NoticeUpdate
from app.services.events import publish_tree_changed
from app.services.notices import publish_notice, update_notice

router = APIRouter(tags=["notices"])


@router.get("/api/scholarships")
def list_scholarships(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[dict[str, object]]:
    scholarships = session.exec(
        select(Scholarship).where(Scholarship.college_id == user.college_id)
    ).all()
    result: list[dict[str, object]] = []
    for scholarship in scholarships:
        latest = session.exec(
            select(OfficeRecord)
            .where(OfficeRecord.scholarship_id == scholarship.id)
            .order_by(OfficeRecord.version.desc())
            .limit(1)
        ).first()
        result.append(
            {
                "id": scholarship.id,
                "code": scholarship.code,
                "name": scholarship.name,
                "version": latest.version if latest else None,
                "fee": latest.fee if latest else None,
                "deadline": latest.deadline if latest else None,
            }
        )
    return result


@router.post("/api/notices", status_code=status.HTTP_201_CREATED)
def create_notice(
    payload: NoticeCreate,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, str]:
    scholarship = publish_notice(
        session,
        admin.college_id,
        admin,
        payload.scholarship_name,
        payload.fee,
        payload.deadline,
        payload.group_ids,
    )
    session.commit()
    publish_tree_changed(admin.college_id)
    return {"id": scholarship.id, "code": scholarship.code, "name": scholarship.name}


@router.post("/api/notices/{scholarship_id}/update")
def update_scholarship_notice(
    scholarship_id: str,
    payload: NoticeUpdate,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    scholarship = session.exec(
        select(Scholarship).where(
            Scholarship.id == scholarship_id,
            Scholarship.college_id == admin.college_id,
        )
    ).first()
    if scholarship is None:
        raise HTTPException(status_code=404, detail="The scholarship was not found.")
    update_notice(
        session,
        admin.college_id,
        scholarship,
        admin,
        payload.fee,
        payload.deadline,
    )
    session.commit()
    publish_tree_changed(admin.college_id)
    return {"detail": "Notice updated.", "scholarship_id": scholarship.id}
