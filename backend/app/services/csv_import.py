"""CSV preview and row-wise scholarship-forward import."""

import csv
from datetime import date
from io import StringIO

from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import Group, Membership, Message, User
from app.services.messages import add_forward

REQUIRED_COLUMNS = {
    "message_id",
    "parent_id",
    "group_id",
    "student_id",
    "fee",
    "deadline",
    "text",
}


def _read_rows(content: bytes) -> list[dict[str, str]]:
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HTTPException(status_code=422, detail="Upload a UTF-8 encoded CSV file.") from error
    reader = csv.DictReader(StringIO(decoded))
    if reader.fieldnames is None or not REQUIRED_COLUMNS.issubset(reader.fieldnames):
        missing = sorted(REQUIRED_COLUMNS - set(reader.fieldnames or []))
        raise HTTPException(status_code=422, detail=f"CSV is missing columns: {', '.join(missing)}.")
    return [
        {key: (value or "").strip() for key, value in row.items() if key is not None}
        for row in reader
    ]


def _group(session: Session, college_id: str, value: str) -> Group | None:
    return session.exec(
        select(Group).where(
            Group.college_id == college_id,
            (Group.id == value) | (Group.code == value),
        )
    ).first()


def _student(session: Session, college_id: str, value: str) -> User | None:
    return session.exec(
        select(User).where(
            User.college_id == college_id,
            User.role == "student",
            User.login_id == value,
        )
    ).first()


def _parse_row(
    session: Session,
    college_id: str,
    row: dict[str, str],
    row_number: int,
) -> dict[str, object]:
    errors: list[str] = []
    target_group = _group(session, college_id, row.get("group_id", ""))
    student = _student(session, college_id, row.get("student_id", ""))
    if target_group is None:
        errors.append("Unknown target group.")
    if student is None:
        errors.append("Unknown student.")
    if target_group is not None and student is not None:
        if session.get(Membership, (student.id, target_group.id)) is None:
            errors.append("Student is not a member of the target group.")

    parent_id = row.get("parent_id", "")
    if parent_id:
        parent = session.exec(
            select(Message).where(
                Message.college_id == college_id,
                Message.message_id == parent_id,
                Message.excluded.is_(False),
            )
        ).all()
        if len(parent) > 1:
            errors.append("Parent message ID is ambiguous.")
        elif len(parent) == 1 and student is not None and parent[0].group_id is not None:
            if session.get(Membership, (student.id, parent[0].group_id)) is None:
                errors.append("Student is not a member of the source group.")

    edits: dict[str, int | str | None] = {}
    fee = row.get("fee", "")
    if fee:
        if fee.upper() == "DELETE":
            edits["fee"] = None
        else:
            try:
                parsed_fee = int(fee)
                if parsed_fee < 0:
                    raise ValueError
                edits["fee"] = parsed_fee
            except ValueError:
                errors.append("Fee must be a non-negative whole number or DELETE.")
    deadline = row.get("deadline", "")
    if deadline:
        if deadline.upper() == "DELETE":
            edits["deadline"] = None
        else:
            try:
                edits["deadline"] = date.fromisoformat(deadline).isoformat()
            except ValueError:
                errors.append("Deadline must use YYYY-MM-DD or DELETE.")

    return {
        "row_number": row_number,
        "message_id": row.get("message_id", ""),
        "parent_id": parent_id,
        "group": target_group.code if target_group else row.get("group_id", ""),
        "student": student.login_id if student else row.get("student_id", ""),
        "edits": edits,
        "text": row.get("text", ""),
        "error": "; ".join(errors) if errors else None,
    }


def preview_csv(session: Session, college_id: str, content: bytes) -> list[dict[str, object]]:
    rows = _read_rows(content)
    return [
        _parse_row(session, college_id, row, row_number)
        for row_number, row in enumerate(rows, start=2)
    ]


def import_csv(session: Session, college_id: str, content: bytes) -> dict[str, object]:
    preview = preview_csv(session, college_id, content)
    row_by_message_id = {
        row["message_id"]: row
        for row in preview
        if row["message_id"] and row["error"] is None
    }
    imported_ids: set[str] = set()
    rejected: list[dict[str, str | int]] = []
    imported_count = 0
    pending = [row for row in preview if row["error"] is None]

    while pending:
        progress = False
        for row in pending[:]:
            parent_id = str(row["parent_id"])
            parent_is_pending = parent_id in row_by_message_id and parent_id not in imported_ids
            if parent_is_pending:
                continue
            target = _group(session, college_id, str(row["group"]))
            if target is None:
                rejected.append({"row": int(row["row_number"]), "reason": "Unknown target group."})
                pending.remove(row)
                progress = True
                continue
            try:
                add_forward(
                    session,
                    college_id,
                    parent_id=parent_id,
                    target_group_id=target.id,
                    student_login_id=str(row["student"]),
                    edits=row["edits"],  # validated by _parse_row
                    text=str(row["text"]),
                    source="csv",
                    accept_missing_parent=True,
                    message_id=str(row["message_id"]) or None,
                )
            except HTTPException as error:
                rejected.append(
                    {
                        "row": int(row["row_number"]),
                        "reason": str(error.detail),
                    }
                )
            else:
                imported_count += 1
                if row["message_id"]:
                    imported_ids.add(str(row["message_id"]))
            pending.remove(row)
            progress = True
        if progress:
            continue
        for row in pending:
            rejected.append(
                {"row": int(row["row_number"]), "reason": "Forward rows contain a circular parent chain."}
            )
        break

    for row in preview:
        if row["error"]:
            rejected.append(
                {"row": int(row["row_number"]), "reason": str(row["error"])}
            )
    return {"imported": imported_count, "rejected": rejected}
