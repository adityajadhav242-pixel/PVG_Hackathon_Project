"""In-memory, college-scoped Server-Sent Event channels."""

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator


_subscribers: dict[str, set[asyncio.Queue[str]]] = defaultdict(set)


def publish_event(college_id: str, event: str) -> None:
    for queue in tuple(_subscribers[college_id]):
        queue.put_nowait(event)


def publish_tree_changed(college_id: str) -> None:
    publish_event(college_id, "tree_changed")


async def subscribe(college_id: str) -> AsyncIterator[str]:
    queue: asyncio.Queue[str] = asyncio.Queue()
    _subscribers[college_id].add(queue)
    try:
        while True:
            yield await queue.get()
    finally:
        _subscribers[college_id].discard(queue)
        if not _subscribers[college_id]:
            _subscribers.pop(college_id, None)
