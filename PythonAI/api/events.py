"""Live event ring: TCP frames from the EA's DBLogger (port 9876).

The EA sends newline-delimited frames:  {"type": <int>, "data": "<text>"}
`type` maps to MQL5 LogEventType (Core/Types/Types.mqh).
"""

from __future__ import annotations

import asyncio
import json
import time
from collections import deque
from typing import Any, Callable

EVENT_NAMES: dict[int, str] = {
    0: "SIGNAL_DETECTED",
    1: "ORDER_PLACED",
    2: "ORDER_FILLED",
    3: "SL_HIT",
    4: "TP_HIT",
    5: "TRAIL_MOVED",
    6: "BREAKEVEN",
    7: "PARTIAL_CLOSE",
    8: "RISK_BLOCK",
    9: "FILTER_BLOCK",
    10: "STRUCTURE_BLOCK",
    11: "EMERGENCY_SHUTDOWN",
    12: "ERROR",
    13: "HEARTBEAT",
    14: "AI_GATE",
}


class EventRing:
    def __init__(self, maxlen: int = 500) -> None:
        self._events: deque[dict[str, Any]] = deque(maxlen=maxlen)
        self._subscribers: set[asyncio.Queue] = set()
        self._lock = asyncio.Lock()

    def add_sync(self, event: dict[str, Any]) -> None:
        """Thread-safe append (called from the TCP reader thread)."""
        self._events.append(event)
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                pass

    def recent(self, limit: int = 100, event_type: str | None = None) -> list[dict[str, Any]]:
        items = list(self._events)
        if event_type:
            items = [e for e in items if e.get("type") == event_type]
        return items[-limit:]

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=200)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._subscribers.discard(queue)


def parse_frame(line: str) -> dict[str, Any] | None:
    """Parse one DBLogger frame; tolerant of unescaped payload text."""
    line = line.strip()
    if not line:
        return None
    try:
        raw = json.loads(line)
    except json.JSONDecodeError:
        return {
            "type": "RAW",
            "typeName": "RAW",
            "data": line,
            "ts": time.time(),
        }
    if not isinstance(raw, dict):
        return None
    type_id = raw.get("type")
    name = EVENT_NAMES.get(type_id, str(type_id)) if isinstance(type_id, int) else str(type_id)
    return {
        "type": type_id,
        "typeName": name,
        "data": raw.get("data", ""),
        "ts": time.time(),
    }


async def tcp_event_server(
    port: int, ring: EventRing, host: str = "127.0.0.1"
) -> None:
    """Accept EA DBLogger connections and feed the ring."""

    def _factory() -> asyncio.Protocol:
        return _LineProtocol(ring)

    loop = asyncio.get_running_loop()
    server = await loop.create_server(_factory, host, port)
    print(f"[events] TCP listener on {host}:{port}")
    try:
        await server.serve_forever()
    finally:
        server.close()


class _LineProtocol(asyncio.Protocol):
    def __init__(self, ring: EventRing) -> None:
        self._ring = ring
        self._buffer = b""

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self._transport = transport

    def data_received(self, data: bytes) -> None:
        self._buffer += data
        while b"\n" in self._buffer:
            line, self._buffer = self._buffer.split(b"\n", 1)
            try:
                text = line.decode("utf-8", errors="replace")
            except Exception:
                continue
            event = parse_frame(text)
            if event:
                self._ring.add_sync(event)

    def connection_lost(self, exc: Exception | None) -> None:
        self._buffer = b""
