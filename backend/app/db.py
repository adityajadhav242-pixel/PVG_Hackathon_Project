"""SQLite engine and request-scoped database sessions."""

from collections.abc import Generator
from importlib import import_module

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.config import settings

connect_args = {"check_same_thread": False} if settings.database_url_from_project_root.startswith("sqlite") else {}
pool_options = {"poolclass": StaticPool} if settings.database_url_from_project_root == "sqlite://" else {}
engine = create_engine(
    settings.database_url_from_project_root,
    connect_args=connect_args,
    **pool_options,
)


def create_db_and_tables() -> None:
    import_module("app.models")
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
