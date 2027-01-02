"""Publish and update official scholarship notices."""

import re
from datetime import date

from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import Group, Message, OfficeRecord, Scholarship, User
from app.services.messages import _next_message_id, sync_notes


def _next_scholarship_code(session: Session, college_id: str) -> str:
    largest = 0
    for code in session.exec(select(Scholarship.code).where(Scholarship.college_id == college_id)).all():
        match = re.fullmatch(r"S(\d+)", code)
        if match:
            largest = max(largest, int(match.group(1)))
    return f"S{largest + 1}"


def publish_notice(
    session: Session,
    college_id: str,
    admin: User,
    scholarship_name: str,
    fee: int,
    deadline: date,
    group_ids: list[str],
) -> Scholarship:
    group_ids = list(dict.fromkeys(group_ids))
    groups = session.exec(
        select(Group).where(Group.college_id == college_id, Group.id.in_(group_ids))
    ).all()
    if len(groups) != len(group_ids):
        raise HTTPException(status_code=422, detail="Choose one or more groups from your college.")
    scholarship = Scholarship(
        college_id=college_id,
        code=_next_scholarship_code(session, college_id),
        name=scholarship_name.strip(),
    )
    session.add(scholarship)
    session.flush()
    session.add(
        OfficeRecord(
            scholarship_id=scholarship.id,
            version=1,
            fee=fee,
            deadline=deadline,
        )
    )
    root_id = _next_message_id(session, college_id)
    session.add(
        Message(
            college_id=college_id,
            message_id=root_id,
            scholarship_id=scholarship.id,
            kind="official",
            sender_id=admin.id,
            edits={"fee": fee, "deadline": deadline.isoformat()},
            text=f"{scholarship.name}: fee ₹{fee}; last date {deadline.isoformat()}.",
            source="notice",
        )
    )
    session.flush()
    for group in sorted(groups, key=lambda item: item.code):
        session.add(
            Message(
                college_id=college_id,
                message_id=_next_message_id(session, college_id),
                parent_id=root_id,
                scholarship_id=scholarship.id,
                group_id=group.id,
                sender_id=admin.id,
                kind="copy",
                edits={},
                text=f"{scholarship.name}: fee ₹{fee}; last date {deadline.isoformat()}.",
                source="notice",
            )
        )
        session.flush()
    sync_notes(session, college_id, scholarship)
    session.flush()
    return scholarship


def update_notice(
    session: Session,
    college_id: str,
    scholarship: Scholarship,
    admin: User,
    fee: int | None,
    deadline: date | None,
) -> None:
    previous = session.exec(
        select(OfficeRecord)
        .where(OfficeRecord.scholarship_id == scholarship.id)
        .order_by(OfficeRecord.version.desc())
        .limit(1)
    ).first()
    if previous is None:
        raise HTTPException(status_code=409, detail="This scholarship has no office record to update.")
    new_fee = previous.fee if fee is None else fee
    new_deadline = previous.deadline if deadline is None else deadline
    groups = session.exec(
        select(Group)
        .join(Message, Message.group_id == Group.id)
        .where(
            Group.college_id == college_id,
            Message.college_id == college_id,
            Message.scholarship_id == scholarship.id,
            Message.kind == "copy",
            Message.excluded.is_(False),
        )
    ).all()
    unique_groups = {group.id: group for group in groups}
    session.add(
        OfficeRecord(
            scholarship_id=scholarship.id,
            version=previous.version + 1,
            fee=new_fee,
            deadline=new_deadline,
        )
    )
    root_id = _next_message_id(session, college_id)
    session.add(
        Message(
            college_id=college_id,
            message_id=root_id,
            scholarship_id=scholarship.id,
            kind="official",
            sender_id=admin.id,
            edits={"fee": new_fee, "deadline": new_deadline.isoformat()},
            text=f"{scholarship.name}: fee ₹{new_fee}; last date {new_deadline.isoformat()}.",
            source="notice",
        )
    )
    session.flush()
    for group in sorted(unique_groups.values(), key=lambda item: item.code):
        session.add(
            Message(
                college_id=college_id,
                message_id=_next_message_id(session, college_id),
                parent_id=root_id,
                scholarship_id=scholarship.id,
                group_id=group.id,
                sender_id=admin.id,
                kind="copy",
                edits={},
                text=f"{scholarship.name}: fee ₹{new_fee}; last date {new_deadline.isoformat()}.",
                source="notice",
            )
        )
        session.flush()
    sync_notes(session, college_id, scholarship)
    session.flush()
