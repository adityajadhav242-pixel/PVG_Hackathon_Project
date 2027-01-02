"""Message tree loading, note recalculation, and forward creation."""

import re
from datetime import date

from fastapi import HTTPException, status
from sqlmodel import Session, select

from app.engine.evaluate import (
    Evaluation,
    Message as EngineMessage,
    OfficeRecord as EngineOfficeRecord,
    evaluate_messages,
)
from app.models import Group, Membership, Message, Note, OfficeRecord, Scholarship, User, utc_now


def _next_message_id(session: Session, college_id: str) -> str:
    largest = 0
    for existing in session.exec(select(Message.message_id).where(Message.college_id == college_id)).all():
        match = re.fullmatch(r"M(\d+)", existing)
        if match:
            largest = max(largest, int(match.group(1)))
    return f"M{largest + 1}"


def _engine_messages(rows: list[Message]) -> list[EngineMessage]:
    return [
        EngineMessage(
            pk=row.pk,
            message_id=row.message_id,
            parent_id=row.parent_id,
            scholarship_id=row.scholarship_id,
            kind=row.kind,
            edits=row.edits,
            group_id=row.group_id,
            sender_id=row.sender_id,
            text=row.text,
            source=row.source,
            excluded=row.excluded,
        )
        for row in rows
    ]


def evaluate_scholarship(
    session: Session,
    college_id: str,
    scholarship: Scholarship,
) -> Evaluation:
    rows = session.exec(
        select(Message).where(
            Message.college_id == college_id,
            (Message.scholarship_id == scholarship.id) | (Message.scholarship_id.is_(None)),
        )
    ).all()
    latest_record = session.exec(
        select(OfficeRecord)
        .where(OfficeRecord.scholarship_id == scholarship.id)
        .order_by(OfficeRecord.version.desc())
        .limit(1)
    ).first()
    if latest_record is None:
        raise ValueError(f"Scholarship {scholarship.id} has no office record.")
    office = EngineOfficeRecord(
        name=scholarship.name,
        fee=latest_record.fee,
        deadline=latest_record.deadline,
    )
    return evaluate_messages(_engine_messages(rows), {scholarship.id: office})


def sync_notes(session: Session, college_id: str, scholarship: Scholarship) -> Evaluation:
    evaluation = evaluate_scholarship(session, college_id, scholarship)
    existing = session.exec(
        select(Note).where(
            Note.college_id == college_id,
            Note.scholarship_id == scholarship.id,
        )
    ).all()
    existing_by_key = {
        (note.field, note.origin_id, note.status): note
        for note in existing
    }
    desired_by_key = {
        (note.field, note.origin_id, note.status): note
        for note in evaluation.notes
    }

    for key, desired in desired_by_key.items():
        current = existing_by_key.get(key)
        if current is None:
            session.add(
                Note(
                    college_id=college_id,
                    scholarship_id=scholarship.id,
                    field=desired.field,
                    origin_id=desired.origin_id,
                    status=desired.status,
                    affected=list(desired.affected),
                    text=desired.text,
                    state="draft",
                    change="new",
                )
            )
        elif (
            current.state != "withdrawn"
            and current.text == desired.text
            and current.affected == list(desired.affected)
        ):
            current.change = "unchanged"
        else:
            current.text = desired.text
            current.affected = list(desired.affected)
            current.state = "draft"
            current.change = "changed"
            current.updated_at = utc_now()

    for key, current in existing_by_key.items():
        if key not in desired_by_key and current.state != "withdrawn":
            current.state = "withdrawn"
            current.change = "withdrawn"
            current.updated_at = utc_now()
    session.flush()
    return evaluation


def add_forward(
    session: Session,
    college_id: str,
    parent_id: str,
    target_group_id: str,
    student_login_id: str,
    edits: dict[str, int | date | str | None],
    text: str,
    *,
    source: str = "manual",
    accept_missing_parent: bool = False,
    message_id: str | None = None,
) -> Message:
    unknown_fields = set(edits) - {"fee", "deadline"}
    if unknown_fields:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported field(s): {', '.join(sorted(unknown_fields))}.",
        )
    target_group = session.exec(
        select(Group).where(Group.id == target_group_id, Group.college_id == college_id)
    ).first()
    if target_group is None:
        raise HTTPException(status_code=404, detail="The target group was not found.")
    student = session.exec(
        select(User).where(
            User.college_id == college_id,
            User.login_id == student_login_id,
            User.role == "student",
        )
    ).first()
    if student is None:
        raise HTTPException(status_code=404, detail="The student was not found.")
    target_membership = session.get(Membership, (student.id, target_group_id))
    if target_membership is None:
        raise HTTPException(status_code=422, detail="The student is not a member of the target group.")

    parent = session.exec(
        select(Message).where(
            Message.college_id == college_id,
            Message.message_id == parent_id,
            Message.excluded.is_(False),
        )
    ).all()
    if not parent:
        if not accept_missing_parent:
            raise HTTPException(status_code=404, detail="The source message was not found.")
        parent_message = None
    elif len(parent) != 1:
        raise HTTPException(status_code=409, detail="The source message ID is ambiguous and needs review.")
    else:
        parent_message = parent[0]
        if parent_message.group_id is not None:
            source_membership = session.get(Membership, (student.id, parent_message.group_id))
            if source_membership is None:
                raise HTTPException(
                    status_code=422,
                    detail="The student must belong to both the source and target groups.",
                )

    normalized_edits = {
        field_name: value.isoformat() if isinstance(value, date) else value
        for field_name, value in edits.items()
    }
    message = Message(
        college_id=college_id,
        message_id=message_id or _next_message_id(session, college_id),
        parent_id=parent_id,
        scholarship_id=parent_message.scholarship_id if parent_message else None,
        group_id=target_group.id,
        sender_id=student.id,
        kind="forward",
        edits=normalized_edits,
        text=text,
        source=source,
    )
    session.add(message)
    session.flush()
    for scholarship in session.exec(select(Scholarship).where(Scholarship.college_id == college_id)).all():
        evaluation = sync_notes(session, college_id, scholarship)
        if not message.text and scholarship.id == message.scholarship_id:
            evaluated = next(
                (node for node in evaluation.messages if node.message_id == message.message_id),
                None,
            )
            if evaluated is not None and evaluated.review_reason is None:
                message.text = (
                    f"{scholarship.name}: fee ₹{evaluated.values['fee']}; "
                    f"last date {evaluated.values['deadline']}."
                )
    session.flush()
    return message
