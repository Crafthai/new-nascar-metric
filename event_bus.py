import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List


class EventBus:
    def __init__(self) -> None:
        self._subscribers: List[asyncio.Queue] = []
        self._handlers: Dict[str, List[Callable[[Dict[str, Any]], None]]] = {}
        self.event_history: List[Dict[str, Any]] = []

    def subscribe_handler(self, event_type: str, handler: Callable[[Dict[str, Any]], None]) -> None:
        self._handlers.setdefault(event_type, []).append(handler)

    async def publish(self, event_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        event = {
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        self.event_history.append(event)
        if len(self.event_history) > 50:
            self.event_history.pop(0)

        # Notify internal Python subscribers
        for handler in self._handlers.get(event_type, []):
            handler(event)

        # Broadcast to live SSE stream subscribers
        for queue in list(self._subscribers):
            await queue.put(event)

        return event

    async def stream(self):
        queue: asyncio.Queue = asyncio.Queue()
        self._subscribers.append(queue)
        try:
            while True:
                event = await queue.get()
                yield f"event: {event['event_type']}\ndata: {json.dumps(event)}\n\n"
        finally:
            self._subscribers.remove(queue)


event_bus = EventBus()