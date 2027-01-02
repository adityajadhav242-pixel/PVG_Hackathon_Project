from collections.abc import Iterator

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine, select

from app import db as db_module
from app import seed as seed_module
from app.config import settings
from app.models import College, Group, Message, User


@pytest.fixture
def temporary_seed_database(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    database_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    monkeypatch.setattr(db_module, "engine", database_engine)
    monkeypatch.setattr(seed_module, "engine", database_engine)
    monkeypatch.setattr(settings, "admin_password", "temporary-test-password")
    monkeypatch.setattr(settings, "seed_student_pin", "123456")
    yield
    database_engine.dispose()


def test_seed_is_idempotent_by_default_and_reset_replaces_one_college(
    temporary_seed_database: None,
) -> None:
    assert temporary_seed_database is None
    seed_module.seed()
    seed_module.seed()
    with Session(db_module.engine) as session:
        assert len(session.exec(select(College)).all()) == 1
        assert len(session.exec(select(User).where(User.role == "student")).all()) == 5
        assert len(session.exec(select(Group)).all()) == 5
        assert len(session.exec(select(Message)).all()) == 8

    seed_module.seed(reset=True)
    with Session(db_module.engine) as session:
        assert len(session.exec(select(College)).all()) == 1
        assert len(session.exec(select(User).where(User.role == "student")).all()) == 5
        assert len(session.exec(select(Message)).all()) == 8
