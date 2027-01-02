"""ForwardTrace FastAPI application."""

from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel
from collections.abc import Generator

from app.config import settings
from app.db import create_db_and_tables, get_session
from app.routers import (
    ai,
    auth,
    checker,
    documents,
    messages,
    notices,
    notes,
    people,
    reports,
    settings as settings_router,
    simulator,
    stream,
)


def create_app(database_engine: Engine | None = None) -> FastAPI:
    @asynccontextmanager
    async def app_lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
        if database_engine is None:
            create_db_and_tables()
            settings.upload_path.mkdir(parents=True, exist_ok=True)
        else:
            SQLModel.metadata.create_all(database_engine)
        yield

    application = FastAPI(title="ForwardTrace", lifespan=app_lifespan)
    for router in (
        auth.router,
        ai.router,
        documents.router,
        people.router,
        notices.router,
        messages.router,
        checker.router,
        notes.router,
        reports.router,
        settings_router.router,
        simulator.router,
        stream.router,
    ):
        application.include_router(router)

    if database_engine is not None:
        def test_session() -> Generator[Session, None, None]:
            with Session(database_engine) as session:
                yield session

        application.dependency_overrides[get_session] = test_session
    return application


app = create_app()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
