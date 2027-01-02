"""Forward creation, tree inspection, and student message routes."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlmodel import Session, select

from app.db import get_session
from app.dependencies import get_current_user, require_admin
from app.models import (
    Group,
    Membership,
    Message,
    Note,
    Scholarship,
    User,
)
from app.schemas import ForwardCreate
from app.services.csv_import import import_csv, preview_csv
from app.services.events import publish_tree_changed
from app.services.messages import add_forward, evaluate_scholarship, sync_notes

router = APIRouter(tags=["messages"])


def _metadata(
    session: Session,
    college_id: str,
    message_ids: set[str],
) -> tuple[dict[str, Message], dict[str, str], dict[str, str]]:
    rows = session.exec(
        select(Message).where(
            Message.college_id == college_id,
            Message.message_id.in_(message_ids or {""}),
            Message.excluded.is_(False),
        )
    ).all()
    by_id: dict[str, Message] = {}
    for row in rows:
        by_id.setdefault(row.message_id, row)
    group_ids = {row.group_id for row in rows if row.group_id}
    sender_ids = {row.sender_id for row in rows if row.sender_id}
    groups = session.exec(
        select(Group).where(Group.college_id == college_id, Group.id.in_(group_ids or {""}))
    ).all()
    users = session.exec(
        select(User).where(User.college_id == college_id, User.id.in_(sender_ids or {""}))
    ).all()
    return (
        by_id,
        {group.id: group.code for group in groups},
        {user.id: user.login_id for user in users},
    )


def _node_payload(node: object, row: Message | None, groups: dict[str, str], users: dict[str, str]) -> dict[str, object]:
    message_id = node.message_id
    return {
        "id": message_id,
        "message_id": message_id,
        "parent_id": node.parent_id,
        "group": groups.get(row.group_id) if row else None,
        "sender": users.get(row.sender_id) if row else None,
        "kind": row.kind if row else "unknown",
        "edits": row.edits if row else {},
        "text": row.text if row else "",
        "values": node.values,
        "status": node.statuses,
        "origin": node.origins,
        "path": node.path,
        "review_reason": node.review_reason,
    }


@router.get("/api/tree/{scholarship_id}")
def get_tree(
    scholarship_id: str,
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
    evaluation = evaluate_scholarship(session, admin.college_id, scholarship)
    ids = {node.message_id for node in evaluation.messages}
    rows_by_id, groups, users = _metadata(session, admin.college_id, ids)
    nodes = [
        _node_payload(node, rows_by_id.get(node.message_id), groups, users)
        for node in evaluation.messages
    ]
    edges = [
        {"id": f"{node.parent_id}-{node.message_id}", "source": node.parent_id, "target": node.message_id}
        for node in evaluation.messages
        if node.parent_id is not None
    ]
    return {
        "scholarship": {
            "id": scholarship.id,
            "code": scholarship.code,
            "name": scholarship.name,
        },
        "nodes": nodes,
        "edges": edges,
        "review": [node.message_id for node in evaluation.review],
    }


@router.get("/api/messages/mine")
def my_messages(
    student: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[dict[str, object]]:
    if student.role != "student":
        raise HTTPException(status_code=403, detail="This endpoint is for students.")
    group_ids = session.exec(
        select(Membership.group_id).where(Membership.user_id == student.id)
    ).all()
    if not group_ids:
        return []
    rows = session.exec(
        select(Message).where(
            Message.college_id == student.college_id,
            Message.group_id.in_(group_ids),
            Message.excluded.is_(False),
        )
    ).all()
    scholarship_ids = {row.scholarship_id for row in rows if row.scholarship_id}
    scholarships = session.exec(
        select(Scholarship).where(
            Scholarship.college_id == student.college_id,
            Scholarship.id.in_(scholarship_ids or {""}),
        )
    ).all()
    evaluations = {
        scholarship.id: evaluate_scholarship(session, student.college_id, scholarship)
        for scholarship in scholarships
    }
    all_nodes = {
        node.message_id: node
        for evaluation in evaluations.values()
        for node in evaluation.messages
    }
    notes = session.exec(
        select(Note).where(
            Note.college_id == student.college_id,
            Note.state == "approved",
            Note.scholarship_id.in_(scholarship_ids or {""}),
        )
    ).all()
    notes_by_message: dict[str, list[dict[str, object]]] = {}
    for note in notes:
        for message_id in note.affected:
            notes_by_message.setdefault(message_id, []).append(
                {"id": note.id, "field": note.field, "text": note.text, "change": note.change}
            )
    group_map, sender_map = _metadata(
        session,
        student.college_id,
        {row.message_id for row in rows},
    )[1:]
    result: list[dict[str, object]] = []
    for row in rows:
        node = all_nodes.get(row.message_id)
        result.append(
            {
                "message_id": row.message_id,
                "parent_id": row.parent_id,
                "scholarship_id": row.scholarship_id,
                "group": group_map.get(row.group_id),
                "sender": sender_map.get(row.sender_id),
                "text": row.text,
                "values": node.values if node else {},
                "status": node.statuses if node else {},
                "notes": notes_by_message.get(row.message_id, []),
            }
        )
    return result


@router.post("/api/forwards", status_code=201)
def create_forward(
    payload: ForwardCreate,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, str]:
    message = add_forward(
        session,
        admin.college_id,
        parent_id=payload.parent_id,
        target_group_id=payload.target_group_id,
        student_login_id=payload.student_id,
        edits=payload.edits,
        text=payload.text,
    )
    session.commit()
    publish_tree_changed(admin.college_id)
    return {"message_id": message.message_id, "detail": "Forward added."}


@router.post("/api/forwards/csv/preview")
async def preview_forwards_csv(
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    content = await file.read()
    return {"rows": preview_csv(session, admin.college_id, content)}


@router.post("/api/forwards/csv/import")
async def import_forwards_csv(
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    content = await file.read()
    result = import_csv(session, admin.college_id, content)
    session.commit()
    if result["imported"]:
        publish_tree_changed(admin.college_id)
    return result


@router.post("/api/review/{message_pk}/keep")
def keep_message_version(
    message_pk: str,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, str]:
    chosen = session.exec(
        select(Message).where(
            Message.pk == message_pk,
            Message.college_id == admin.college_id,
        )
    ).first()
    if chosen is None:
        raise HTTPException(status_code=404, detail="The message version was not found.")
    versions = session.exec(
        select(Message).where(
            Message.college_id == admin.college_id,
            Message.message_id == chosen.message_id,
        )
    ).all()
    for version in versions:
        version.excluded = version.pk != chosen.pk
    for scholarship in session.exec(
        select(Scholarship).where(Scholarship.college_id == admin.college_id)
    ).all():
        sync_notes(session, admin.college_id, scholarship)
    session.commit()
    publish_tree_changed(admin.college_id)
    return {"detail": f"Kept {chosen.message_id}; other versions were excluded."}
