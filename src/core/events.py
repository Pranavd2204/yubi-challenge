import asyncio
import json
from collections import deque
from contextlib import suppress
from datetime import UTC, datetime
from threading import Lock
from typing import Any


class LiveEventBus:
    """Thread-safe + async SSE event bus for real-time voice-call monitoring."""

    def __init__(self, history_limit: int = 100):
        self._lock = Lock()
        self._subscribers: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue[str]]] = set()
        self._history: deque[dict[str, Any]] = deque(maxlen=history_limit)

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        event = {
            "event_type": event_type,
            "timestamp": datetime.now(UTC).isoformat(),
            **payload,
        }
        serialized = json.dumps(event)
        with self._lock:
            self._history.append(event)
            subs = list(self._subscribers)

        for loop, q in subs:
            if not loop.is_closed():
                loop.call_soon_threadsafe(self._put_nowait_safe, q, serialized)

    @staticmethod
    def _put_nowait_safe(q: asyncio.Queue[str], item: str) -> None:
        if q.full():
            with suppress(asyncio.QueueEmpty):
                q.get_nowait()
        with suppress(asyncio.QueueFull):
            q.put_nowait(item)

    def recent_history(self, org_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._history)
        if org_id:
            items = [i for i in items if i.get("org_id") in (None, org_id)]
        return items

    def subscribe(self) -> tuple[asyncio.AbstractEventLoop, asyncio.Queue[str]]:
        loop = asyncio.get_running_loop()
        q: asyncio.Queue[str] = asyncio.Queue(maxsize=200)
        with self._lock:
            self._subscribers.add((loop, q))
        return loop, q

    def unsubscribe(self, sub: tuple[asyncio.AbstractEventLoop, asyncio.Queue[str]]) -> None:
        with self._lock:
            self._subscribers.discard(sub)


live_event_bus = LiveEventBus()
