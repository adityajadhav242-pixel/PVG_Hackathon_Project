from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from app.config import settings
from app.main import create_app
from app.models import (
    ChatTurn,
    College,
    Group,
    Membership,
    OfficeRecord,
    Scholarship,
    Setting,
    User,
)
from app.security import hash_secret
from app.services.messages import add_forward
from app.services.notices import publish_notice


@pytest.fixture
def api() -> Iterator[tuple[TestClient, dict[str, str]]]:
    database_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    client = TestClient(create_app(database_engine))
    with client:
        with Session(database_engine) as session:
            college = College(code=settings.college_code, name="Test College")
            other_college = College(code="OTHER", name="Other College")
            session.add_all([college, other_college])
            session.flush()
            admin = User(
                college_id=college.id,
                role="admin",
                login_id=settings.admin_username,
                name="Admin",
                secret_hash=hash_secret(settings.admin_password),
            )
            student = User(
                college_id=college.id,
                role="student",
                login_id=f"{settings.college_code}-S001",
                name="Student",
                secret_hash=hash_secret(settings.seed_student_pin),
            )
            other_user = User(
                college_id=other_college.id,
                role="admin",
                login_id="other-admin",
                name="Other Admin",
                secret_hash=hash_secret("other-password"),
            )
            group_one = Group(
                college_id=college.id,
                code=f"{settings.college_code}-G01",
                name="Class A",
            )
            group_two = Group(
                college_id=college.id,
                code=f"{settings.college_code}-G02",
                name="Class B",
            )
            session.add_all([admin, student, other_user, group_one, group_two])
            session.flush()
            session.add_all(
                [
                    Membership(user_id=student.id, group_id=group_one.id),
                    Membership(user_id=student.id, group_id=group_two.id),
                    Setting(college_id=college.id),
                    ChatTurn(
                        college_id=college.id,
                        user_id=admin.id,
                        session_id="admins-private-session",
                        user_text="Private admin question",
                        reply_text="Private admin answer",
                    ),
                ]
            )
            scholarship = publish_notice(
                session,
                college.id,
                admin,
                "Test Scholarship",
                500,
                date(2027, 1, 10),
                [group_one.id],
            )
            add_forward(
                session,
                college.id,
                parent_id="M2",
                target_group_id=group_two.id,
                student_login_id=student.login_id,
                edits={"fee": 750},
                text="",
                message_id="M3",
            )
            other_scholarship = Scholarship(
                college_id=other_college.id,
                code="S1",
                name="Private Other Scholarship",
            )
            session.add(other_scholarship)
            session.flush()
            session.add(
                OfficeRecord(
                    scholarship_id=other_scholarship.id,
                    version=1,
                    fee=10,
                    deadline=date(2027, 1, 1),
                )
            )
            session.commit()
            identifiers = {
                "college_id": college.id,
                "other_college_id": other_college.id,
                "admin_login": admin.login_id,
                "student_login": student.login_id,
                "scholarship_id": scholarship.id,
                "other_scholarship_id": other_scholarship.id,
                "group_one_id": group_one.id,
            }
        yield client, identifiers
    database_engine.dispose()


def sign_in(client: TestClient, login_id: str, secret: str, role: str):
    response = client.post(
        "/api/auth/login",
        json={"login_id": login_id, "secret": secret, "role": role},
    )
    assert response.status_code == 200, response.text
    return response


def test_authentication_and_role_permissions(api: tuple[TestClient, dict[str, str]]) -> None:
    client, ids = api
    assert client.get("/api/students").status_code == 401
    login_response = sign_in(client, ids["admin_login"], settings.admin_password, "admin")
    assert "httponly" in login_response.headers.get("set-cookie", "").lower()
    assert "secret_hash" not in client.get("/api/auth/me").json()
    assert client.get("/api/students").status_code == 200
    assert client.get(f"/api/tree/{ids['scholarship_id']}").status_code == 200

    sign_in(client, ids["student_login"], settings.seed_student_pin, "student")
    assert client.get("/api/students").status_code == 403
    assert client.get(f"/api/tree/{ids['scholarship_id']}").status_code == 403
    assert client.put("/api/settings/offline", json={"offline_mode": True}).status_code == 403
    visible_ids = {row["message_id"] for row in client.get("/api/messages/mine").json()}
    assert visible_ids == {"M2", "M3"}


def test_checker_reports_and_approved_note_visibility(
    api: tuple[TestClient, dict[str, str]],
) -> None:
    client, ids = api
    sign_in(client, ids["admin_login"], settings.admin_password, "admin")
    descendant = client.post(
        "/api/forwards",
        json={
            "parent_id": "M3",
            "target_group_id": ids["group_one_id"],
            "student_id": ids["student_login"],
            "edits": {},
            "text": "A child inheriting M3's fee",
        },
    )
    assert descendant.status_code == 201
    assert descendant.json()["message_id"] == "M4"

    sign_in(client, ids["student_login"], settings.seed_student_pin, "student")
    check = client.post(
        "/api/check",
        json={
            "scholarship_code": "S1",
            "fee": 750,
            "deadline": "2027-01-10",
            "message_id": "M3",
        },
    )
    assert check.status_code == 200
    assert check.json()["message_match"] is True
    assert check.json()["fields"]["fee"]["status"] == "incorrect"
    assert check.json()["fields"]["fee"]["origin"] == "M3"
    report = client.post(
        "/api/reports",
        json={"message_id": "M3", "fields": ["fee"], "comment": "This looks wrong."},
    )
    assert report.status_code == 201
    assert client.post(
        "/api/reports",
        json={"message_id": "M1", "fields": ["fee"]},
    ).status_code == 404
    assert len(client.get("/api/reports").json()) == 1

    sign_in(client, ids["admin_login"], settings.admin_password, "admin")
    notes = client.get("/api/notes").json()
    assert len(notes) == 1
    assert notes[0]["affected"] == ["M3", "M4"]
    approved = client.post(f"/api/notes/{notes[0]['id']}/approve")
    assert approved.status_code == 200
    assert "source message corrected" in approved.json()["detail"]
    tree = client.get(f"/api/tree/{ids['scholarship_id']}").json()
    corrected = next(node for node in tree["nodes"] if node["message_id"] == "M3")
    assert corrected["values"]["fee"] == 500
    assert corrected["status"]["fee"] == "correct"
    assert corrected["edits"]["fee"] == 500
    assert "fee 500" in corrected["text"]
    corrected_descendant = next(node for node in tree["nodes"] if node["message_id"] == "M4")
    assert corrected_descendant["values"]["fee"] == 500
    assert corrected_descendant["status"]["fee"] == "correct"

    sign_in(client, ids["student_login"], settings.seed_student_pin, "student")
    visible_notes = client.get("/api/notes").json()
    assert [item["id"] for item in visible_notes] == [notes[0]["id"]]
    assert visible_notes[0]["state"] == "approved"
    student_message = next(
        row for row in client.get("/api/messages/mine").json()
        if row["message_id"] == "M3"
    )
    assert student_message["values"]["fee"] == 500
    assert student_message["status"]["fee"] == "correct"
    assert "fee 500" in student_message["text"]
    student_descendant = next(
        row for row in client.get("/api/messages/mine").json()
        if row["message_id"] == "M4"
    )
    assert student_descendant["values"]["fee"] == 500
    assert student_descendant["status"]["fee"] == "correct"
    corrected_check = client.post(
        "/api/check",
        json={"scholarship_code": "S1", "fee": 500, "deadline": "2027-01-10", "message_id": "M3"},
    )
    assert corrected_check.json()["message_match"] is True
    assert corrected_check.json()["fields"]["fee"]["status"] == "correct"
    descendant_check = client.post(
        "/api/check",
        json={"scholarship_code": "S1", "fee": 500, "deadline": "2027-01-10", "message_id": "M4"},
    )
    assert descendant_check.json()["message_match"] is True
    assert descendant_check.json()["fields"]["fee"]["status"] == "correct"
    mismatch = client.post(
        "/api/check",
        json={"scholarship_code": "S1", "fee": 750, "deadline": "2027-01-10", "message_id": "M3"},
    )
    assert mismatch.json()["message_match"] is False
    assert "origin" not in mismatch.json()["fields"]["fee"]


def test_rejecting_note_does_not_change_message_tree(
    api: tuple[TestClient, dict[str, str]],
) -> None:
    client, ids = api
    sign_in(client, ids["admin_login"], settings.admin_password, "admin")
    before = client.get(f"/api/tree/{ids['scholarship_id']}").json()
    notes = client.get("/api/notes").json()
    assert len(notes) == 1

    rejected = client.post(f"/api/notes/{notes[0]['id']}/reject")
    assert rejected.status_code == 200
    assert rejected.json()["detail"] == "Note rejected; the message tree was not changed."
    assert client.get(f"/api/tree/{ids['scholarship_id']}").json() == before

    sign_in(client, ids["student_login"], settings.seed_student_pin, "student")
    student_message = next(
        row for row in client.get("/api/messages/mine").json()
        if row["message_id"] == "M3"
    )
    assert student_message["values"]["fee"] == 750
    assert student_message["status"]["fee"] == "incorrect"
    assert student_message["notes"] == []


def test_tenant_scoping_and_notice_updates(api: tuple[TestClient, dict[str, str]]) -> None:
    client, ids = api
    sign_in(client, ids["admin_login"], settings.admin_password, "admin")
    scholarships = client.get("/api/scholarships").json()
    assert {item["id"] for item in scholarships} == {ids["scholarship_id"]}
    assert client.get(f"/api/tree/{ids['other_scholarship_id']}").status_code == 404

    update = client.post(
        f"/api/notices/{ids['scholarship_id']}/update",
        json={"deadline": "2027-01-15"},
    )
    assert update.status_code == 200, update.text
    notes = client.get("/api/notes").json()
    assert any(note["field"] == "deadline" and note["origin_id"] == "M1" for note in notes)
    assert any(note["field"] == "fee" and note["origin_id"] == "M3" for note in notes)

    published = client.post(
        "/api/notices",
        json={
            "scholarship_name": "Second Scholarship",
            "fee": 1200,
            "deadline": "2027-02-01",
            "group_ids": [ids["group_one_id"]],
        },
    )
    assert published.status_code == 201, published.text
    assert len(client.get("/api/scholarships").json()) == 2


def test_people_management_and_csv_import_are_scoped_and_order_independent(
    api: tuple[TestClient, dict[str, str]],
) -> None:
    client, ids = api
    sign_in(client, ids["admin_login"], settings.admin_password, "admin")
    student = client.post("/api/students", json={"name": "New Student"})
    assert student.status_code == 201
    assert len(student.json()["pin"]) == 6
    assert "secret_hash" not in student.json()
    group = client.post("/api/groups", json={"name": "New Group"})
    assert group.status_code == 201
    assert group.json()["code"] == f"{settings.college_code}-G003"
    member = client.post(
        f"/api/groups/{group.json()['id']}/members",
        json={"student_id": student.json()["login_id"]},
    )
    assert member.status_code == 201
    assert client.request(
        "DELETE",
        f"/api/groups/{group.json()['id']}/members",
        json={"student_id": student.json()["login_id"]},
    ).status_code == 200

    content = (
        "message_id,parent_id,group_id,student_id,fee,deadline,text\n"
        "M11,M10,PVG-G02,PVG-S001,700,,Child arrives first\n"
        "M10,M2,PVG-G01,PVG-S001,600,,Parent arrives second\n"
        "M12,M2,PVG-G02,PVG-S999,900,,Unknown student\n"
        "M14,M99,PVG-G02,PVG-S001,1200,,Missing parent enters review\n"
    ).encode()
    preview = client.post(
        "/api/forwards/csv/preview",
        files={"file": ("forwards.csv", content, "text/csv")},
    )
    assert preview.status_code == 200
    assert preview.json()["rows"][0]["error"] is None
    assert "Unknown student" in preview.json()["rows"][2]["error"]

    imported = client.post(
        "/api/forwards/csv/import",
        files={"file": ("forwards.csv", content, "text/csv")},
    )
    assert imported.status_code == 200
    assert imported.json()["imported"] == 3
    assert imported.json()["rejected"] == [{"row": 4, "reason": "Unknown student."}]
    tree = client.get(f"/api/tree/{ids['scholarship_id']}").json()
    assert next(node for node in tree["nodes"] if node["message_id"] == "M14")["review_reason"] == "missing_parent"


def test_csv_import_with_generated_ids_reports_all_forwards(
    api: tuple[TestClient, dict[str, str]],
) -> None:
    client, ids = api
    sign_in(client, ids["admin_login"], settings.admin_password, "admin")
    college_code = settings.college_code
    content = (
        "message_id,parent_id,group_id,student_id,fee,deadline,text\n"
        f",M1,{college_code}-G01,{college_code}-S001,600,,Sample fee forward\n"
        f",M1,{college_code}-G02,{college_code}-S001,,2027-01-15,Sample deadline forward\n"
    ).encode()

    imported = client.post(
        "/api/forwards/csv/import",
        files={"file": ("sample.csv", content, "text/csv")},
    )
    assert imported.status_code == 200
    assert imported.json() == {"imported": 2, "rejected": []}

    tree = client.get(f"/api/tree/{ids['scholarship_id']}").json()
    assert {node["message_id"] for node in tree["nodes"]} >= {"M4", "M5"}


def test_ai_routes_fail_closed_without_key_for_both_roles(
    api: tuple[TestClient, dict[str, str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, ids = api
    monkeypatch.setattr(settings, "google_api_key", "")
    sign_in(client, ids["admin_login"], settings.admin_password, "admin")
    chat_response = client.post(
        "/api/ai/chat",
        json={"message": "What is the official fee and deadline for Scholarship S1?"},
    )
    assert chat_response.status_code == 200
    assert "₹500" in chat_response.json()["reply"]
    assert chat_response.json()["tools_used"] == ["hardcoded-demo"]
    status = client.get("/api/ai/status")
    assert status.json()["available"] is False
    assert "GOOGLE_API_KEY" in status.json()["reason"]
    assert client.post("/api/ai/extract", json={"text": "Scholarship fee is 500"}).status_code == 503
    assert client.put("/api/settings/offline", json={"offline_mode": True}).status_code == 200
    offline_chat = client.post(
        "/api/ai/chat",
        json={"message": "Which demo messages have changed scholarship details?"},
    )
    assert offline_chat.status_code == 200
    assert "M3" in offline_chat.json()["reply"]
    offline = client.post("/api/ai/extract", json={"text": "Scholarship fee is 500"})
    assert offline.status_code == 503
    assert "offline mode" in offline.json()["detail"]
    assert client.put("/api/settings/offline", json={"offline_mode": False}).status_code == 200

    sign_in(client, ids["student_login"], settings.seed_student_pin, "student")
    student_chat = client.post(
        "/api/ai/chat",
        json={"message": "Is message M3's fee correct?"},
    )
    assert student_chat.status_code == 200
    assert "message M3 says ₹750" in student_chat.json()["reply"]
    assert client.get("/api/ai/chat/not-owned").json() == []
    assert client.get("/api/ai/chat/admins-private-session").json() == []


def test_demo_chat_prompts_and_answers_are_role_specific(
    api: tuple[TestClient, dict[str, str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, ids = api
    sign_in(client, ids["admin_login"], settings.admin_password, "admin")
    admin_response = client.post(
        "/api/ai/chat",
        json={"session_id": "admin-demo", "message": "  WHAT IS THE OFFICIAL FEE AND DEADLINE FOR SCHOLARSHIP S1?  "},
    )
    assert admin_response.status_code == 200
    assert "10 January 2027" in admin_response.json()["reply"]
    assert client.get("/api/ai/chat/admin-demo").json()[0]["user_text"].startswith("  WHAT")
    for question, expected in (
        ("Which demo messages have changed scholarship details?", "M3"),
        ("How many students and groups are in the demo data?", "5 students"),
    ):
        response = client.post("/api/ai/chat", json={"message": question})
        assert response.status_code == 200
        assert expected in response.json()["reply"]

    sign_in(client, ids["student_login"], settings.seed_student_pin, "student")
    for question, expected in (
        ("What is the official fee and deadline for Scholarship S1?", "10 January 2027"),
        ("Is message M3's fee correct?", "message M3 says ₹750"),
        ("What should I do if a forwarded message looks wrong?", "Report a wrong message"),
    ):
        response = client.post("/api/ai/chat", json={"message": question})
        assert response.status_code == 200
        assert expected in response.json()["reply"]
    unsupported = client.post("/api/ai/chat", json={"message": "List every college user"})
    assert unsupported.status_code == 200
    assert "fixed answers" in unsupported.json()["reply"]


def test_admin_can_start_and_pause_simulator(api: tuple[TestClient, dict[str, str]]) -> None:
    client, ids = api
    sign_in(client, ids["admin_login"], settings.admin_password, "admin")
    started = client.post("/api/simulator/start")
    assert started.status_code == 200, started.text
    assert started.json()["detail"] == "Simulator started."
    assert client.post("/api/simulator/start").status_code == 409
    paused = client.post("/api/simulator/pause")
    assert paused.status_code == 200, paused.text
    assert paused.json()["detail"] == "Simulator paused."

    sign_in(client, ids["student_login"], settings.seed_student_pin, "student")
    assert client.post("/api/simulator/start").status_code == 403


def test_document_upload_is_local_offline_and_admin_only(
    api: tuple[TestClient, dict[str, str]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    client, ids = api
    monkeypatch.setattr(settings, "google_api_key", "")
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    sign_in(client, ids["admin_login"], settings.admin_password, "admin")
    response = client.post(
        "/api/documents",
        data={"scholarship_id": ids["scholarship_id"]},
        files={"file": ("guidance.txt", b"Fee: 500\nDeadline: 2027-01-10", "text/plain")},
    )
    assert response.status_code == 201, response.text
    assert "Saved locally" in response.json()["warning"]
    assert "path" not in response.json()
    assert len(list(tmp_path.iterdir())) == 1
    assert client.get("/api/documents").status_code == 200
    assert client.post(
        "/api/documents",
        data={"scholarship_id": ids["other_scholarship_id"]},
        files={"file": ("bad.pdf", b"not a PDF", "application/pdf")},
    ).status_code == 404
    assert client.post(
        "/api/documents",
        data={"scholarship_id": ids["scholarship_id"]},
        files={"file": ("bad.pdf", b"not a PDF", "application/pdf")},
    ).status_code == 415

    sign_in(client, ids["student_login"], settings.seed_student_pin, "student")
    assert client.get("/api/documents").status_code == 403
    assert client.post(
        "/api/documents",
        data={"scholarship_id": ids["scholarship_id"]},
        files={"file": ("policy.txt", b"test", "text/plain")},
    ).status_code == 403
