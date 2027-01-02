"""SQLModel tables for the college-scoped application data."""

from datetime import date, datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, UniqueConstraint
from sqlmodel import Field, SQLModel


def new_id() -> str:
    return str(uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class College(SQLModel, table=True):
    __tablename__ = "college"

    id: str = Field(default_factory=new_id, primary_key=True)
    code: str = Field(index=True, unique=True)
    name: str
    assistance_contact: str | None = None


class User(SQLModel, table=True):
    __tablename__ = "user"
    __table_args__ = (UniqueConstraint("college_id", "login_id"),)

    id: str = Field(default_factory=new_id, primary_key=True)
    college_id: str = Field(foreign_key="college.id", index=True)
    role: str
    login_id: str
    name: str
    secret_hash: str


class Group(SQLModel, table=True):
    __tablename__ = "group"
    __table_args__ = (UniqueConstraint("college_id", "code"),)

    id: str = Field(default_factory=new_id, primary_key=True)
    college_id: str = Field(foreign_key="college.id", index=True)
    code: str
    name: str


class Membership(SQLModel, table=True):
    __tablename__ = "membership"

    user_id: str = Field(foreign_key="user.id", primary_key=True)
    group_id: str = Field(foreign_key="group.id", primary_key=True)


class Scholarship(SQLModel, table=True):
    __tablename__ = "scholarship"
    __table_args__ = (UniqueConstraint("college_id", "code"),)

    id: str = Field(default_factory=new_id, primary_key=True)
    college_id: str = Field(foreign_key="college.id", index=True)
    code: str
    name: str


class OfficeRecord(SQLModel, table=True):
    __tablename__ = "office_record"
    __table_args__ = (UniqueConstraint("scholarship_id", "version"),)

    id: str = Field(default_factory=new_id, primary_key=True)
    scholarship_id: str = Field(foreign_key="scholarship.id", index=True)
    version: int
    fee: int
    deadline: date
    created_at: datetime = Field(default_factory=utc_now)


class Message(SQLModel, table=True):
    __tablename__ = "message"

    pk: str = Field(default_factory=new_id, primary_key=True)
    college_id: str = Field(foreign_key="college.id", index=True)
    message_id: str = Field(index=True)
    parent_id: str | None = Field(default=None, index=True)
    scholarship_id: str | None = Field(default=None, foreign_key="scholarship.id", index=True)
    group_id: str | None = Field(default=None, foreign_key="group.id", index=True)
    sender_id: str | None = Field(default=None, foreign_key="user.id", index=True)
    kind: str
    edits: dict[str, Any] = Field(default_factory=dict, sa_type=JSON)
    text: str = ""
    source: str = "manual"
    excluded: bool = False
    created_at: datetime = Field(default_factory=utc_now, index=True)


class Note(SQLModel, table=True):
    __tablename__ = "note"
    __table_args__ = (
        UniqueConstraint("college_id", "scholarship_id", "field", "origin_id", "status"),
    )

    id: str = Field(default_factory=new_id, primary_key=True)
    college_id: str = Field(foreign_key="college.id", index=True)
    scholarship_id: str = Field(foreign_key="scholarship.id", index=True)
    field: str
    origin_id: str
    status: str
    affected: list[str] = Field(default_factory=list, sa_type=JSON)
    text: str
    state: str = "draft"
    change: str = "new"
    updated_at: datetime = Field(default_factory=utc_now)


class Decision(SQLModel, table=True):
    __tablename__ = "decision"

    id: str = Field(default_factory=new_id, primary_key=True)
    note_id: str = Field(foreign_key="note.id", index=True)
    admin_id: str = Field(foreign_key="user.id", index=True)
    action: str
    snapshot: dict[str, Any] = Field(default_factory=dict, sa_type=JSON)
    created_at: datetime = Field(default_factory=utc_now)


class Report(SQLModel, table=True):
    __tablename__ = "report"

    id: str = Field(default_factory=new_id, primary_key=True)
    college_id: str = Field(foreign_key="college.id", index=True)
    student_id: str = Field(foreign_key="user.id", index=True)
    message_id: str
    fields: list[str] = Field(default_factory=list, sa_type=JSON)
    comment: str = ""
    state: str = "open"
    created_at: datetime = Field(default_factory=utc_now)


class ChatTurn(SQLModel, table=True):
    __tablename__ = "chat_turn"

    id: str = Field(default_factory=new_id, primary_key=True)
    college_id: str = Field(foreign_key="college.id", index=True)
    user_id: str = Field(foreign_key="user.id", index=True)
    session_id: str = Field(index=True)
    user_text: str
    reply_text: str
    tools_used: list[str] = Field(default_factory=list, sa_type=JSON)
    created_at: datetime = Field(default_factory=utc_now)


class Document(SQLModel, table=True):
    __tablename__ = "document"

    id: str = Field(default_factory=new_id, primary_key=True)
    college_id: str = Field(foreign_key="college.id", index=True)
    scholarship_id: str = Field(foreign_key="scholarship.id", index=True)
    filename: str
    path: str
    mime: str
    file_uri: str | None = None
    file_name: str | None = None
    expires_at: datetime | None = None
    warning: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class Setting(SQLModel, table=True):
    __tablename__ = "setting"

    college_id: str = Field(foreign_key="college.id", primary_key=True)
    offline_mode: bool = False
