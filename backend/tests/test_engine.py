from __future__ import annotations

from dataclasses import replace

import pytest

from app.engine.evaluate import Evaluation, Message, OfficeRecord, evaluate_messages


OFFICE = {"S1": OfficeRecord(name="Scholarship S1", fee=500, deadline="2027-01-10")}


def message(
    pk: int,
    message_id: str,
    parent_id: str | None,
    edits: dict[str, int | str | None] | None = None,
    *,
    kind: str = "forward",
    scholarship_id: str | None = "S1",
) -> Message:
    return Message(
        pk=pk,
        message_id=message_id,
        parent_id=parent_id,
        scholarship_id=scholarship_id,
        kind=kind,
        edits=edits or {},
    )


def required_messages() -> list[Message]:
    return [
        message(1, "M1", None, {"fee": 500, "deadline": "2027-01-10"}, kind="official"),
        message(2, "M2", "M1", {"fee": 750}),
        message(3, "M3", "M2", {"deadline": "2027-01-15"}),
        message(4, "M4", "M3", {"fee": 500}),
        message(5, "M5", "M1", {"deadline": None}),
        message(6, "M6", "M2"),
        message(7, "M7", "M99"),
    ]


def note_map(result: Evaluation) -> dict[tuple[str, str], tuple[str, ...]]:
    return {
        (note.field, note.origin_id): note.affected
        for note in result.notes
    }


def test_required_groups_and_review_item() -> None:
    result = evaluate_messages(required_messages(), OFFICE)

    assert note_map(result) == {
        ("fee", "M2"): ("M2", "M3", "M6"),
        ("deadline", "M3"): ("M3", "M4"),
        ("deadline", "M5"): ("M5",),
    }
    assert [(item.message_id, item.review_reason) for item in result.review] == [
        ("M7", "missing_parent")
    ]


def test_office_update_withdraws_old_note_and_changes_unknown_text() -> None:
    before = evaluate_messages(required_messages(), OFFICE)
    after = evaluate_messages(
        required_messages(),
        {"S1": OfficeRecord(name="Scholarship S1", fee=500, deadline="2027-01-15")},
    )

    assert ("deadline", "M3") not in note_map(after)
    assert note_map(after)[("deadline", "M1")] == ("M1", "M2", "M6")
    old_unknown = next(note for note in before.notes if note.status == "unknown")
    new_unknown = next(note for note in after.notes if note.status == "unknown")
    assert old_unknown.affected == new_unknown.affected == ("M5",)
    assert old_unknown.text != new_unknown.text


def test_shuffled_input_has_identical_output() -> None:
    messages = required_messages()
    forward = evaluate_messages(messages, OFFICE)
    shuffled = evaluate_messages(list(reversed(messages)), OFFICE)

    assert shuffled == forward


def test_loop_is_reviewed_without_recursion_hang() -> None:
    messages = [
        message(1, "M1", "M2"),
        message(2, "M2", "M1"),
        message(3, "M3", "M2"),
    ]

    result = evaluate_messages(messages, OFFICE)

    assert {item.message_id: item.review_reason for item in result.review} == {
        "M1": "loop",
        "M2": "loop",
        "M3": "ancestor_in_review",
    }


def test_identical_duplicate_counts_once_and_conflicting_duplicate_is_reviewed() -> None:
    root = message(1, "M1", None, {"fee": 500, "deadline": "2027-01-10"}, kind="official")
    duplicate = replace(root, pk=2)
    same_result = evaluate_messages([root, duplicate], OFFICE)
    assert [item.message_id for item in same_result.messages] == ["M1"]

    conflicting = replace(root, pk=3, edits={"fee": 501, "deadline": "2027-01-10"})
    clash_result = evaluate_messages([root, conflicting], OFFICE)
    assert [(item.message_id, item.review_reason) for item in clash_result.review] == [
        ("M1", "clashing_id")
    ]


def test_unknown_parentless_copy_and_missing_office_record_are_reviewed() -> None:
    result = evaluate_messages(
        [
            message(1, "M1", None, kind="copy"),
            message(2, "M2", None, {"fee": 20, "deadline": "2027-01-10"}, kind="official", scholarship_id="S2"),
        ],
        OFFICE,
    )
    assert {item.message_id: item.review_reason for item in result.review} == {
        "M1": "parentless_non_official",
        "M2": "missing_office_record",
    }


def test_excluded_conflicting_version_does_not_keep_id_in_review() -> None:
    kept = message(1, "M1", None, {"fee": 500, "deadline": "2027-01-10"}, kind="official")
    excluded = replace(kept, pk=2, edits={"fee": 1000, "deadline": "2027-01-10"}, excluded=True)

    result = evaluate_messages([kept, excluded], OFFICE)

    assert [item.message_id for item in result.messages] == ["M1"]
    assert result.review == ()


def test_invalid_fields_and_duplicate_primary_keys_fail_explicitly() -> None:
    with pytest.raises(ValueError, match="Unsupported edited field"):
        evaluate_messages([message(1, "M1", None, {"amount": 1}, kind="official")], OFFICE)

    root = message(1, "M1", None, {"fee": 500}, kind="official")
    with pytest.raises(ValueError, match="Duplicate database primary key"):
        evaluate_messages([root, replace(root, message_id="M2")], OFFICE)
