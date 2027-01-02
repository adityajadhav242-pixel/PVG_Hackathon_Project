"""Validated API request and response models."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LoginRequest(BaseModel):
    login_id: str = Field(min_length=1, max_length=100)
    secret: str = Field(min_length=1, max_length=128)
    role: Literal["admin", "student"]


class UserSummary(BaseModel):
    id: str
    role: str
    login_id: str
    name: str


class StudentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class StudentCreated(UserSummary):
    pin: str


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class MemberChange(BaseModel):
    student_id: str = Field(min_length=1, max_length=100)


class NoticeCreate(BaseModel):
    scholarship_name: str = Field(min_length=1, max_length=200)
    fee: int = Field(ge=0)
    deadline: date
    group_ids: list[str] = Field(min_length=1)


class NoticeUpdate(BaseModel):
    fee: int | None = Field(default=None, ge=0)
    deadline: date | None = None

    @model_validator(mode="after")
    def require_a_change(self) -> "NoticeUpdate":
        if self.fee is None and self.deadline is None:
            raise ValueError("Provide a new fee, a new deadline, or both.")
        return self


class ForwardCreate(BaseModel):
    parent_id: str
    target_group_id: str
    student_id: str
    edits: dict[str, int | date | None] = Field(default_factory=dict)
    text: str = Field(default="", max_length=2000)


class CheckRequest(BaseModel):
    scholarship_code: str
    fee: int | None = Field(default=None, ge=0)
    deadline: date | None = None
    message_id: str | None = None


class ReportCreate(BaseModel):
    message_id: str = Field(min_length=1, max_length=100)
    fields: list[Literal["fee", "deadline"]] = Field(min_length=1)
    comment: str = Field(default="", max_length=2000)


class OfflineUpdate(BaseModel):
    offline_mode: bool


class ChatRequest(BaseModel):
    session_id: str | None = Field(default=None, max_length=100)
    message: str = Field(min_length=1, max_length=4000)


class ExtractRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)


class CsvImportResult(BaseModel):
    imported: int
    rejected: list[dict[str, str | int]]


class ApiMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    detail: str
