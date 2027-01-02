"""Evaluate scholarship message trees without database, network, or AI dependencies."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Literal, Mapping, Sequence

FieldName = Literal["fee", "deadline"]
FieldValue = date | int | str | None
FieldStatus = Literal["correct", "incorrect", "unknown"]


@dataclass(frozen=True)
class Message:
    pk: int | str
    message_id: str
    parent_id: str | None
    scholarship_id: str | None
    kind: str
    edits: Mapping[str, FieldValue] = field(default_factory=dict)
    group_id: str | None = None
    sender_id: str | None = None
    text: str = ""
    source: str = "manual"
    excluded: bool = False


@dataclass(frozen=True)
class OfficeRecord:
    name: str
    fee: int | None
    deadline: date | str | None


@dataclass(frozen=True)
class EvaluatedMessage:
    message_id: str
    parent_id: str | None
    scholarship_id: str | None
    path: tuple[str, ...]
    values: Mapping[FieldName, FieldValue]
    origins: Mapping[FieldName, str]
    statuses: Mapping[FieldName, FieldStatus]
    review_reason: str | None = None


@dataclass(frozen=True)
class CorrectionNote:
    scholarship_id: str
    field: FieldName
    origin_id: str
    status: Literal["incorrect", "unknown"]
    affected: tuple[str, ...]
    text: str


@dataclass(frozen=True)
class Evaluation:
    messages: tuple[EvaluatedMessage, ...]
    notes: tuple[CorrectionNote, ...]

    @property
    def review(self) -> tuple[EvaluatedMessage, ...]:
        return tuple(message for message in self.messages if message.review_reason)


def natural_id_key(message_id: str) -> tuple[tuple[int, int | str], ...]:
    """Sort numbered IDs naturally, so M2 precedes M10."""
    parts: list[tuple[int, int | str]] = []
    current = ""
    is_digit: bool | None = None
    for char in message_id:
        char_is_digit = char.isdigit()
        if is_digit is not None and char_is_digit != is_digit:
            parts.append((0 if is_digit else 1, int(current) if is_digit else current.casefold()))
            current = ""
        current += char
        is_digit = char_is_digit
    if current:
        parts.append((0 if is_digit else 1, int(current) if is_digit else current.casefold()))
    return tuple(parts)


def _record_field(record: OfficeRecord | Mapping[str, object], name: str) -> object:
    if isinstance(record, OfficeRecord):
        return getattr(record, name)
    return record.get(name)


def _content_key(message: Message) -> tuple[object, ...]:
    return (
        message.parent_id,
        message.scholarship_id,
        message.kind,
        tuple(sorted(message.edits.items())),
        message.group_id,
        message.sender_id,
        message.text,
        message.source,
    )


def _pk_key(pk: int | str) -> tuple[str, str]:
    return type(pk).__name__, str(pk)


def _find_cycles(messages: Mapping[str, Message], ambiguous_ids: set[str]) -> set[str]:
    cycles: set[str] = set()
    complete: set[str] = set()

    def visit(message_id: str, path: list[str], positions: dict[str, int]) -> None:
        if message_id in positions:
            cycles.update(path[positions[message_id] :])
            return
        if message_id in complete or message_id in ambiguous_ids:
            return
        positions[message_id] = len(path)
        path.append(message_id)
        parent_id = messages[message_id].parent_id
        if parent_id in messages:
            visit(parent_id, path, positions)
        path.pop()
        positions.pop(message_id)
        complete.add(message_id)

    for message_id in sorted(messages, key=natural_id_key):
        visit(message_id, [], {})
    return cycles


def _normalized_value(field_name: FieldName, value: object) -> object:
    if field_name == "deadline" and isinstance(value, date):
        return value.isoformat()
    return value


def _display_value(value: object) -> str:
    return value.isoformat() if isinstance(value, date) else str(value)


def _field_status(
    field_name: FieldName,
    value: FieldValue,
    official_value: object,
) -> FieldStatus:
    if value is None:
        return "unknown"
    if _normalized_value(field_name, value) != _normalized_value(field_name, official_value):
        return "incorrect"
    return "correct"


def _note_text(
    field_name: FieldName,
    status: Literal["incorrect", "unknown"],
    scholarship_name: str,
    official_value: object,
) -> str:
    if status == "unknown":
        label = "fee" if field_name == "fee" else "deadline"
        value = "not recorded" if official_value is None else _display_value(official_value)
        return f"Missing detail: the {label} for {scholarship_name} was left out. It is {value}."
    if field_name == "fee":
        return (
            f"Correction: the fee for {scholarship_name} is "
            f"₹{_display_value(official_value)}. Ignore any other amount."
        )
    return f"Correction: the last date for {scholarship_name} is {_display_value(official_value)}."


def evaluate_messages(
    messages: Sequence[Message],
    office_records: Mapping[str, OfficeRecord | Mapping[str, object]],
) -> Evaluation:
    """Return each unique message's tree state and the minimal grouped correction notes.

    ``office_records`` is keyed by scholarship ID and contains its latest official
    ``name``, ``fee``, and ``deadline`` values.
    """
    active_by_id: dict[str, list[Message]] = {}
    seen_pks: set[int | str] = set()
    for message in messages:
        if message.pk in seen_pks:
            raise ValueError(f"Duplicate database primary key: {message.pk}")
        seen_pks.add(message.pk)
        if message.excluded:
            continue
        unknown_fields = set(message.edits) - {"fee", "deadline"}
        if unknown_fields:
            raise ValueError(f"Unsupported edited field(s): {', '.join(sorted(unknown_fields))}")
        active_by_id.setdefault(message.message_id, []).append(message)

    canonical: dict[str, Message] = {}
    ambiguous_ids: set[str] = set()
    for message_id, versions in active_by_id.items():
        by_content: dict[tuple[object, ...], list[Message]] = {}
        for version in versions:
            by_content.setdefault(_content_key(version), []).append(version)
        if len(by_content) > 1:
            ambiguous_ids.add(message_id)
            canonical[message_id] = min(versions, key=lambda version: _pk_key(version.pk))
            continue
        identical_versions = next(iter(by_content.values()))
        canonical[message_id] = min(identical_versions, key=lambda version: _pk_key(version.pk))

    cycles = _find_cycles(canonical, ambiguous_ids)
    results: dict[str, EvaluatedMessage] = {}
    evaluating: set[str] = set()

    def review_result(message: Message, reason: str, parent: EvaluatedMessage | None = None) -> EvaluatedMessage:
        path = (parent.path if parent else ()) + (message.message_id,)
        result = EvaluatedMessage(
            message_id=message.message_id,
            parent_id=message.parent_id,
            scholarship_id=parent.scholarship_id if parent else message.scholarship_id,
            path=path,
            values={"fee": None, "deadline": None},
            origins={},
            statuses={},
            review_reason=reason,
        )
        results[message.message_id] = result
        return result

    def evaluate_one(message_id: str) -> EvaluatedMessage:
        if message_id in results:
            return results[message_id]
        message = canonical[message_id]
        if message_id in ambiguous_ids:
            return review_result(message, "clashing_id")
        if message_id in cycles:
            return review_result(message, "loop")
        if message_id in evaluating:
            return review_result(message, "loop")

        evaluating.add(message_id)
        parent: EvaluatedMessage | None = None
        if message.parent_id is not None:
            if message.parent_id in ambiguous_ids:
                evaluating.remove(message_id)
                return review_result(message, "parent_id_clash")
            if message.parent_id not in canonical:
                evaluating.remove(message_id)
                return review_result(message, "missing_parent")
            parent = evaluate_one(message.parent_id)
            if parent.review_reason is not None:
                evaluating.remove(message_id)
                return review_result(message, "ancestor_in_review", parent)
            values = dict(parent.values)
            origins = dict(parent.origins)
            scholarship_id = parent.scholarship_id
            path = parent.path + (message_id,)
            for field_name in ("fee", "deadline"):
                if field_name in message.edits and message.edits[field_name] != values[field_name]:
                    values[field_name] = message.edits[field_name]
                    origins[field_name] = message_id
        else:
            if message.kind != "official":
                evaluating.remove(message_id)
                return review_result(message, "parentless_non_official")
            if message.scholarship_id is None:
                evaluating.remove(message_id)
                return review_result(message, "missing_scholarship")
            values = {
                "fee": message.edits.get("fee"),
                "deadline": message.edits.get("deadline"),
            }
            origins = {"fee": message_id, "deadline": message_id}
            scholarship_id = message.scholarship_id
            path = (message_id,)

        if scholarship_id is None or scholarship_id not in office_records:
            evaluating.remove(message_id)
            return review_result(message, "missing_office_record", parent)

        official = office_records[scholarship_id]
        statuses: dict[FieldName, FieldStatus] = {
            "fee": _field_status("fee", values["fee"], _record_field(official, "fee")),
            "deadline": _field_status(
                "deadline", values["deadline"], _record_field(official, "deadline")
            ),
        }
        result = EvaluatedMessage(
            message_id=message_id,
            parent_id=message.parent_id,
            scholarship_id=scholarship_id,
            path=path,
            values=values,
            origins=origins,
            statuses=statuses,
        )
        evaluating.remove(message_id)
        results[message_id] = result
        return result

    for message_id in sorted(canonical, key=natural_id_key):
        evaluate_one(message_id)

    grouped: dict[tuple[str, FieldName, str, Literal["incorrect", "unknown"]], set[str]] = {}
    for result in results.values():
        if result.review_reason or result.scholarship_id is None:
            continue
        for field_name in ("fee", "deadline"):
            status = result.statuses[field_name]
            if status == "correct":
                continue
            origin_id = result.origins[field_name]
            key = (result.scholarship_id, field_name, origin_id, status)
            grouped.setdefault(key, set()).add(result.message_id)

    notes: list[CorrectionNote] = []
    for (scholarship_id, field_name, origin_id, status), affected in grouped.items():
        official = office_records[scholarship_id]
        notes.append(
            CorrectionNote(
                scholarship_id=scholarship_id,
                field=field_name,
                origin_id=origin_id,
                status=status,
                affected=tuple(sorted(affected, key=natural_id_key)),
                text=_note_text(
                    field_name,
                    status,
                    str(_record_field(official, "name")),
                    _record_field(official, field_name),
                ),
            )
        )
    notes.sort(key=lambda note: (
        natural_id_key(note.scholarship_id),
        note.field,
        natural_id_key(note.origin_id),
        note.status,
    ))
    ordered_messages = tuple(results[message_id] for message_id in sorted(results, key=natural_id_key))
    return Evaluation(messages=ordered_messages, notes=tuple(notes))
