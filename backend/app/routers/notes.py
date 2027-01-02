"""Correction-note visibility and admin decisions."""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.db import get_session
from app.dependencies import get_current_user, require_admin
from app.models import Decision, Membership, Message, Note, OfficeRecord, Scholarship, User, utc_now
from app.services.events import publish_tree_changed
from app.services.messages import evaluate_scholarship, sync_notes

router = APIRouter(tags=["notes"])


@router.get("/api/notes")
def list_notes(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[dict[str, object]]:
    statement = select(Note).where(Note.college_id == user.college_id)
    if user.role == "student":
        group_ids = session.exec(
            select(Membership.group_id).where(Membership.user_id == user.id)
        ).all()
        statement = statement.where(Note.state == "approved")
        notes = session.exec(statement).all()
        visible: list[Note] = []
        for note in notes:
            affected = session.exec(
                select(Message.message_id).where(
                    Message.college_id == user.college_id,
                    Message.message_id.in_(note.affected or [""]),
                    Message.group_id.in_(group_ids or [""]),
                )
            ).all()
            if affected:
                visible.append(note)
        notes = visible
    else:
        notes = session.exec(statement).all()

    note_ids = [note.id for note in notes]
    decisions = session.exec(
        select(Decision).where(Decision.note_id.in_(note_ids or [""]))
    ).all()
    history: dict[str, list[dict[str, object]]] = {}
    for decision in decisions:
        history.setdefault(decision.note_id, []).append(
            {
                "action": decision.action,
                "snapshot": decision.snapshot,
                "created_at": decision.created_at,
            }
        )
    return [
        {
            "id": note.id,
            "scholarship_id": note.scholarship_id,
            "field": note.field,
            "origin_id": note.origin_id,
            "status": note.status,
            "affected": note.affected,
            "text": note.text,
            "state": note.state,
            "change": note.change,
            "updated_at": note.updated_at,
            "decisions": history.get(note.id, []),
        }
        for note in notes
    ]


@router.post("/api/notes/{note_id}/{action}")
def decide_note(
    note_id: str,
    action: str,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, str]:
    if action not in {"approve", "reject"}:
        raise HTTPException(status_code=404, detail="Choose approve or reject.")
    note = session.exec(
        select(Note).where(Note.id == note_id, Note.college_id == admin.college_id)
    ).first()
    if note is None:
        raise HTTPException(status_code=404, detail="The correction note was not found.")
    if note.state in {"approved", "rejected", "withdrawn"}:
        raise HTTPException(status_code=409, detail="This correction note has already been resolved.")

    if action == "approve":
        scholarship = session.exec(
            select(Scholarship).where(
                Scholarship.id == note.scholarship_id,
                Scholarship.college_id == admin.college_id,
            )
        ).first()
        if scholarship is None:
            raise HTTPException(status_code=409, detail="The scholarship for this note was not found.")
        record = session.exec(
            select(OfficeRecord)
            .where(OfficeRecord.scholarship_id == scholarship.id)
            .order_by(OfficeRecord.version.desc())
        ).first()
        if record is None:
            raise HTTPException(status_code=409, detail="This scholarship has no office record to correct to.")
        source_messages = session.exec(
            select(Message).where(
                Message.college_id == admin.college_id,
                Message.scholarship_id == scholarship.id,
                Message.message_id == note.origin_id,
                Message.excluded.is_(False),
            )
        ).all()
        if len(source_messages) != 1:
            raise HTTPException(
                status_code=409,
                detail="The source message is missing or ambiguous; the note was not applied.",
            )
        source_message = source_messages[0]
        source_node = next(
            (
                node
                for node in evaluate_scholarship(session, admin.college_id, scholarship).messages
                if node.message_id == note.origin_id
            ),
            None,
        )
        if source_node is None:
            raise HTTPException(status_code=409, detail="The source message is not in this scholarship tree.")

        if note.field == "fee":
            corrected_value: int | str = record.fee
            fee_value: int | str | None = record.fee
            deadline_value = source_node.values.get("deadline")
        elif note.field == "deadline":
            corrected_value = record.deadline.isoformat()
            fee_value = source_node.values.get("fee")
            deadline_value = corrected_value
        else:
            raise HTTPException(status_code=409, detail="This note has an unsupported field.")

        source_message.edits = {**source_message.edits, note.field: corrected_value}
        source_message.text = (
            f"{scholarship.name}: fee {fee_value if fee_value is not None else 'unknown'}; "
            f"last date {deadline_value if deadline_value is not None else 'unknown'}."
        )
        session.flush()
        sync_notes(session, admin.college_id, scholarship)
        note.state = "approved"
        note.change = "corrected"
    else:
        note.state = "rejected"
        note.change = "unchanged"

    note.updated_at = utc_now()
    session.add(
        Decision(
            note_id=note.id,
            admin_id=admin.id,
            action=action,
            snapshot={
                "state": note.state,
                "text": note.text,
                "affected": note.affected,
            },
        )
    )
    session.commit()
    if action == "approve":
        publish_tree_changed(admin.college_id)
        return {"detail": "Note approved and source message corrected."}
    return {"detail": "Note rejected; the message tree was not changed."}
