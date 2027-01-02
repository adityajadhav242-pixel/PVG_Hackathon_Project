"""Seed the configured college with the fictional demo data."""

import argparse
import json
from datetime import date

from sqlmodel import Session, delete, select

from app.config import PROJECT_ROOT, settings
from app.db import create_db_and_tables, engine
from app.models import (
    ChatTurn,
    College,
    Decision,
    Document,
    Group,
    Membership,
    Message,
    Note,
    OfficeRecord,
    Report,
    Scholarship,
    Setting,
    User,
)
from app.security import hash_secret
from app.services.messages import add_forward
from app.services.notices import publish_notice


def _seed_payload() -> dict[str, object]:
    with (PROJECT_ROOT / "samples" / "seed.json").open(encoding="utf-8") as seed_file:
        return json.load(seed_file)


def seed(*, reset: bool = False, empty: bool = False) -> None:
    if reset and empty:
        raise ValueError("Choose either --reset or --empty, not both.")
    if not settings.admin_password:
        raise ValueError("Set ADMIN_PASSWORD in the project .env before seeding.")

    create_db_and_tables()
    with Session(engine) as session:
        college = session.exec(
            select(College).where(College.code == settings.college_code)
        ).first()
        if college is not None and not reset:
            print("Seed skipped: this college already has data. Use --reset to reseed it.")
            return
        if college is not None:
            scholarship_ids = select(Scholarship.id).where(Scholarship.college_id == college.id)
            group_ids = select(Group.id).where(Group.college_id == college.id)
            user_ids = select(User.id).where(User.college_id == college.id)
            note_ids = select(Note.id).where(Note.college_id == college.id)
            session.exec(delete(ChatTurn).where(ChatTurn.college_id == college.id))
            session.exec(delete(Decision).where(Decision.note_id.in_(note_ids)))
            session.exec(delete(Document).where(Document.college_id == college.id))
            session.exec(delete(Report).where(Report.college_id == college.id))
            session.exec(delete(Note).where(Note.college_id == college.id))
            session.exec(delete(Message).where(Message.college_id == college.id))
            session.exec(delete(OfficeRecord).where(OfficeRecord.scholarship_id.in_(scholarship_ids)))
            session.exec(
                delete(Membership).where(
                    Membership.group_id.in_(group_ids) | Membership.user_id.in_(user_ids)
                )
            )
            session.exec(delete(Setting).where(Setting.college_id == college.id))
            session.exec(delete(Scholarship).where(Scholarship.college_id == college.id))
            session.exec(delete(Group).where(Group.college_id == college.id))
            session.exec(delete(User).where(User.college_id == college.id))
            session.delete(college)
            session.commit()

        college = College(code=settings.college_code, name=settings.college_name)
        session.add(college)
        session.flush()
        admin = User(
            college_id=college.id,
            role="admin",
            login_id=settings.admin_username,
            name="College administrator",
            secret_hash=hash_secret(settings.admin_password),
        )
        session.add(admin)
        session.add(Setting(college_id=college.id, offline_mode=settings.offline_mode))
        session.flush()
        if empty:
            session.commit()
            print("Created the college and admin account.")
            return

        data = _seed_payload()
        groups_by_suffix: dict[str, Group] = {}
        for item in data["groups"]:
            group_data = item
            group = Group(
                college_id=college.id,
                code=f"{settings.college_code}-{group_data['code']}",
                name=group_data["name"],
            )
            session.add(group)
            session.flush()
            groups_by_suffix[group_data["code"]] = group

        for item in data["students"]:
            student_data = item
            student = User(
                college_id=college.id,
                role="student",
                login_id=f"{settings.college_code}-{student_data['id']}",
                name=student_data["name"],
                secret_hash=hash_secret(settings.seed_student_pin),
            )
            session.add(student)
            session.flush()
            for group_suffix in student_data["groups"]:
                session.add(
                    Membership(
                        user_id=student.id,
                        group_id=groups_by_suffix[group_suffix].id,
                    )
                )
        session.flush()

        scholarship_data = data["scholarship"]
        publish_notice(
            session=session,
            college_id=college.id,
            admin=admin,
            scholarship_name=scholarship_data["name"],
            fee=scholarship_data["fee"],
            deadline=date.fromisoformat(scholarship_data["deadline"]),
            group_ids=[groups_by_suffix[code].id for code in scholarship_data["groups"]],
        )
        forwards = [
            ("M2", "G02", "S001", {"fee": 750}),
            ("M3", "G03", "S002", {"deadline": "2027-01-15"}),
            ("M4", "G03", "S003", {"fee": 500}),
            ("M2", "G04", "S004", {"deadline": None}),
            ("M3", "G05", "S005", {}),
        ]
        for index, (parent, group, student, edits) in enumerate(forwards, start=3):
            add_forward(
                session,
                college.id,
                parent_id=parent,
                target_group_id=groups_by_suffix[group].id,
                student_login_id=f"{settings.college_code}-{student}",
                edits=edits,
                text="",
                source="manual",
                message_id=f"M{index}",
            )

        session.add(
            Message(
                college_id=college.id,
                message_id="M8",
                parent_id="M99",
                scholarship_id=None,
                kind="forward",
                edits={},
                source="csv",
            )
        )
        session.commit()
        print("Seeded one admin, five students, five groups, scholarship S1, and its demo tree.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reset", action="store_true", help="Replace this college's data with demo data.")
    mode.add_argument("--empty", action="store_true", help="Create only the college and admin.")
    args = parser.parse_args()
    try:
        seed(reset=args.reset, empty=args.empty)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
