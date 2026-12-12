"""In-process fan-out of live events to visitors' SSE streams.

One process serves every stream (docs/SPEC.md, Hosting), so a dict of
queues per tour is enough. Events are never stored here: a phone that
reconnects gets `hello` with the current state from the database.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field


@dataclass
class Event:
    name: str
    data: dict
    seq: int | None = None  # cue and end carry an id; caption and alert do not

    def encode(self) -> str:
        lines = [f"event: {self.name}"]
        if self.seq is not None:
            lines.append(f"id: {self.seq}")
        lines.append("data: " + json.dumps(self.data, separators=(",", ":")))
        return "\n".join(lines) + "\n\n"


@dataclass
class Hub:
    # key: (business_id, tour_ref)
    listeners: dict[tuple[str, str], set[asyncio.Queue]] = field(default_factory=dict)
    # The format each stream said it follows (sign, audio, ...), "" when none.
    formats: dict[asyncio.Queue, str] = field(default_factory=dict)

    def subscribe(self, key: tuple[str, str], fmt: str = "") -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        self.listeners.setdefault(key, set()).add(queue)
        self.formats[queue] = fmt
        return queue

    def unsubscribe(self, key: tuple[str, str], queue: asyncio.Queue) -> None:
        queues = self.listeners.get(key)
        if queues is None:
            return
        queues.discard(queue)
        self.formats.pop(queue, None)
        if not queues:
            del self.listeners[key]

    def count(self, key: tuple[str, str]) -> int:
        return len(self.listeners.get(key, ()))

    def count_formats(self, key: tuple[str, str]) -> dict[str, int]:
        """Streams per format; a stream that named none is not counted here."""
        out: dict[str, int] = {}
        for queue in self.listeners.get(key, ()):
            fmt = self.formats.get(queue, "")
            if fmt:
                out[fmt] = out.get(fmt, 0) + 1
        return out

    def publish(self, key: tuple[str, str], event: Event) -> None:
        for queue in list(self.listeners.get(key, ())):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                # A phone this far behind reconnects and gets `hello`.
                self.unsubscribe(key, queue)
