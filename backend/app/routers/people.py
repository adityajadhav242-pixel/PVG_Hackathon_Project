"""Admin-only student, group, and membership management."""

import secrets
import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.config import settings
from app.db import get_session
from app.dependencies import require_admin
from app.models import Group, Membership, User
from app.schemas import GroupCreate, MemberChange, StudentCreate
from app.security import hash_secret

router = APIRouter(tags=["people"])


def _next_code(session: Session, college_id: str, prefix: str, pattern: str) -> str:
    largest = 0
    for code in session.exec(
        select(Group.code if prefix.endswith("-G") else User.login_id).where(
            (Group.college_id == college_id)
            if prefix.endswith("-G")
            else (User.college_id == college_id)
        )
    ).all():
        match = re.fullmatch(pattern, code)
        if match:
            largest = max(largest, int(match.group(1)))
    return f"{prefix}{largest + 1:03d}"


@router.get("/api/students")
def list_students(
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> list[dict[str, str]]:
    students = session.exec(
        select(User).where(User.college_id == admin.college_id, User.role == "student")
    ).all()
    return [
        {"id": student.id, "login_id": student.login_id, "name": student.name}
        for student in students
    ]


@router.post("/api/students", status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreate,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, str]:
    login_id = _next_code(
        session,
        admin.college_id,
        f"{settings.college_code}-S",
        re.escape(settings.college_code) + r"-S(\d+)",
    )
    pin = f"{secrets.randbelow(1_000_000):06d}"
    student = User(
        college_id=admin.college_id,
        role="student",
        login_id=login_id,
        name=payload.name.strip(),
        secret_hash=hash_secret(pin),
    )
    session.add(student)
    session.commit()
    return {"id": student.id, "login_id": student.login_id, "name": student.name, "pin": pin}


@router.get("/api/groups")
def list_groups(
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> list[dict[str, object]]:
    groups = session.exec(select(Group).where(Group.college_id == admin.college_id)).all()
    members = session.exec(
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(
            User.college_id == admin.college_id,
            Membership.group_id.in_([group.id for group in groups] or [""]),
        )
    ).all()
    members_by_group: dict[str, list[dict[str, str]]] = {}
    for membership, student in members:
        members_by_group.setdefault(membership.group_id, []).append(
            {"id": student.id, "login_id": student.login_id, "name": student.name}
        )
    return [
        {
            "id": group.id,
            "code": group.code,
            "name": group.name,
            "members": members_by_group.get(group.id, []),
        }
        for group in groups
    ]


@router.post("/api/groups", status_code=status.HTTP_201_CREATED)
def create_group(
    payload: GroupCreate,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, str]:
    code = _next_code(
        session,
        admin.college_id,
        f"{settings.college_code}-G",
        re.escape(settings.college_code) + r"-G(\d+)",
    )
    group = Group(college_id=admin.college_id, code=code, name=payload.name.strip())
    session.add(group)
    session.commit()
    return {"id": group.id, "code": group.code, "name": group.name}


@router.post("/api/groups/{group_id}/members", status_code=status.HTTP_201_CREATED)
def add_member(
    group_id: str,
    payload: MemberChange,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, str]:
    group = session.exec(
        select(Group).where(Group.id == group_id, Group.college_id == admin.college_id)
    ).first()
    student = session.exec(
        select(User).where(
            User.login_id == payload.student_id,
            User.college_id == admin.college_id,
            User.role == "student",
        )
    ).first()
    if group is None or student is None:
        raise HTTPException(status_code=404, detail="The group or student was not found.")
    if session.get(Membership, (student.id, group.id)) is not None:
        raise HTTPException(status_code=409, detail="The student is already in this group.")
    session.add(Membership(user_id=student.id, group_id=group.id))
    session.commit()
    return {"detail": f"{student.login_id} added to {group.code}."}


@router.delete("/api/groups/{group_id}/members")
def remove_member(
    group_id: str,
    payload: MemberChange,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> dict[str, str]:
    group = session.exec(
        select(Group).where(Group.id == group_id, Group.college_id == admin.college_id)
    ).first()
    student = session.exec(
        select(User).where(
            User.login_id == payload.student_id,
            User.college_id == admin.college_id,
            User.role == "student",
        )
    ).first()
    if group is None or student is None:
        raise HTTPException(status_code=404, detail="The group or student was not found.")
    membership = session.get(Membership, (student.id, group.id))
    if membership is None:
        raise HTTPException(status_code=404, detail="The student is not a member of this group.")
    session.delete(membership)
    session.commit()
    return {"detail": f"{student.login_id} removed from {group.code}."}
