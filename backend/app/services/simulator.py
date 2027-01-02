"""Single-worker async simulator lifecycle."""

import asyncio
import json
from typing import Any

from sqlmodel import Session, select

from app.config import PROJECT_ROOT, settings
from app.db import engine
from app.models import Group, Message, Scholarship
from app.services.events import publish_tree_changed
from app.services.messages import add_forward, sync_notes

_tasks: dict[str, asyncio.Task[None]] = {}


def is_running(college_id: str) -> bool:
    task = _tasks.get(college_id)
    return task is not None and not task.done()


async def _run(college_id: str) -> None:
    sample_path = PROJECT_ROOT / "samples" / "simulator.json"
    with sample_path.open(encoding="utf-8") as sample_file:
        rows: list[dict[str, Any]] = json.load(sample_file)
    try:
        while True:
            for row in rows:
                await asyncio.sleep(settings.sim_interval_seconds)
                with Session(engine) as session:
                    group = session.exec(
                        select(Group).where(
                            Group.college_id == college_id,
                            Group.code == f"{settings.college_code}-{row['target_group']}",
                        )
                    ).first()
                    if group is None:
                        raise ValueError(f"Simulator group {row['target_group']} was not found.")
                    add_forward(
                        session,
                        college_id,
                        parent_id=row["parent"],
                        target_group_id=group.id,
                        student_login_id=f"{settings.college_code}-{row['sender']}",
                        edits=row["edits"],
                        text="",
                        source="simulator",
                        accept_missing_parent=True,
                    )
                    session.commit()
                publish_tree_changed(college_id)
    finally:
        _tasks.pop(college_id, None)


def start(college_id: str) -> None:
    if is_running(college_id):
        raise ValueError("The simulator is already running.")
    _tasks[college_id] = asyncio.create_task(_run(college_id))


async def pause(college_id: str) -> None:
    task = _tasks.get(college_id)
    if task is None:
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


async def reset(college_id: str) -> int:
    await pause(college_id)
    with Session(engine) as session:
        simulator_messages = session.exec(
            select(Message).where(
                Message.college_id == college_id,
                Message.source == "simulator",
            )
        ).all()
        removed = len(simulator_messages)
        for message in simulator_messages:
            session.delete(message)
        for scholarship in session.exec(
            select(Scholarship).where(Scholarship.college_id == college_id)
        ).all():
            sync_notes(session, college_id, scholarship)
        session.commit()
    publish_tree_changed(college_id)
    return removed
