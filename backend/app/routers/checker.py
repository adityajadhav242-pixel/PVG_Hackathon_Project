"""Offline field and message checker."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.db import get_session
from app.dependencies import get_current_user
from app.models import OfficeRecord, Scholarship, User
from app.schemas import CheckRequest
from app.services.messages import evaluate_scholarship

router = APIRouter(tags=["check"])


def _status(value: object, official: object) -> str:
    if value is None:
        return "unknown"
    if isinstance(value, date):
        value = value.isoformat()
    if isinstance(official, date):
        official = official.isoformat()
    return "correct" if value == official else "incorrect"


@router.post("/api/check")
def check_fields(
    payload: CheckRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    scholarship = session.exec(
        select(Scholarship).where(
            Scholarship.college_id == user.college_id,
            Scholarship.code == payload.scholarship_code,
        )
    ).first()
    if scholarship is None:
        raise HTTPException(status_code=404, detail="The scholarship was not found.")
    official = session.exec(
        select(OfficeRecord)
        .where(OfficeRecord.scholarship_id == scholarship.id)
        .order_by(OfficeRecord.version.desc())
        .limit(1)
    ).first()
    if official is None:
        raise HTTPException(status_code=409, detail="This scholarship has no office record.")

    fields = {
        "fee": {"provided": payload.fee, "office": official.fee},
        "deadline": {"provided": payload.deadline, "office": official.deadline},
    }
    if payload.message_id is None:
        for values in fields.values():
            values["status"] = _status(values["provided"], values["office"])
        return {"message_match": None, "fields": fields}

    evaluation = evaluate_scholarship(session, user.college_id, scholarship)
    matching = [node for node in evaluation.messages if node.message_id == payload.message_id]
    if not matching:
        raise HTTPException(status_code=404, detail="The message was not found in this scholarship.")
    node = matching[0]
    values_match = (
        payload.fee == node.values.get("fee")
        and (payload.deadline.isoformat() if payload.deadline else None)
        == node.values.get("deadline")
    )
    if values_match:
        return {
            "message_match": True,
            "fields": {
                field_name: {
                    **value,
                    "message": node.values[field_name],
                    "status": node.statuses.get(field_name, "review"),
                    "origin": node.origins.get(field_name),
                }
                for field_name, value in fields.items()
            },
            "path": node.path,
        }

    for values in fields.values():
        values["status"] = _status(values["provided"], values["office"])
    return {"message_match": False, "fields": fields}
