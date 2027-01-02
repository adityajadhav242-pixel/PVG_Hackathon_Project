"""Student message reports and admin review actions."""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.db import get_session
from app.dependencies import get_current_user, require_admin
from app.models import Membership, Message, Report, User
from app.schemas import ReportCreate
from app.services.events import publish_tree_changed

router = APIRouter(tags=["reports"])


def _report_payload(report: Report) -> dict[str, object]:
    return {
        "id": report.id,
        "student_id": report.student_id,
        "message_id": report.message_id,
        "fields": report.fields,
        "comment": report.comment,
        "state": report.state,
        "created_at": report.created_at,
    }


@router.get("/api/reports")
def list_reports(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[dict[str, object]]:
    statement = select(Report).where(Report.college_id == user.college_id)
    if user.role != "admin":
        statement = statement.where(Report.student_id == user.id)
    return [_report_payload(report) for report in session.exec(statement).all()]


@router.post("/api/reports", status_code=201)
def create_report(
    payload: ReportCreate,
    student: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    if student.role != "student":
        raise HTTPException(status_code=403, detail="Only students can report messages.")
    group_ids = session.exec(
        select(Membership.group_id).where(Membership.user_id == student.id)
    ).all()
    message = session.exec(
        select(Message).where(
            Message.college_id == student.college_id,
            Message.message_id == payload.message_id,
            Message.group_id.in_(group_ids or [""]),
            Message.excluded.is_(False),
        )
    ).first()
    if message is None:
        raise HTTPException(status_code=404, detail="The message was not found in your groups.")
    report = Report(
        college_id=student.college_id,
        student_id=student.id,
        message_id=payload.message_id,
        fields=payload.fields,
        comment=payload.comment,
    )
    session.add(report)
    session.commit()
    return _report_payload(report)


@router.post("/api/reports/{report_id}/{action}")
def update_report(
    report_id: str,
    action: str,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    if action not in {"accept", "dismiss"}:
        raise HTTPException(status_code=404, detail="Choose accept or dismiss.")
    report = session.exec(
        select(Report).where(
            Report.id == report_id,
            Report.college_id == admin.college_id,
        )
    ).first()
    if report is None:
        raise HTTPException(status_code=404, detail="The report was not found.")
    if report.state != "open":
        raise HTTPException(status_code=409, detail="This report has already been reviewed.")
    report.state = "accepted" if action == "accept" else "dismissed"
    session.commit()
    publish_tree_changed(admin.college_id)
    return _report_payload(report)
