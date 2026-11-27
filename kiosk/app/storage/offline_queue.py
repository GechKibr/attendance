"""Durable queue of attendance scans captured while the backend is unreachable.

Privacy note: queued events contain face images. They are written with 0600
permissions in a 0700 directory, expire after ``ttl_seconds`` and are deleted
as soon as the backend has processed them.
"""

import base64
import json
import logging
import os
import threading
import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class QueuedEvent:
    event_id: str
    action: str | None
    frames: list[bytes]
    created_at: float


class OfflineQueue:
    def __init__(
        self, directory: Path, max_events: int = 100, ttl_seconds: int = 86400
    ) -> None:
        self.directory = Path(directory)
        self.max_events = max_events
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self.directory, 0o700)

    def count(self) -> int:
        return len(self._paths())

    def put(self, event_id: str, action: str | None, frames: Sequence[bytes]) -> bool:
        """Persist an event. Returns False when the queue is full."""
        with self._lock:
            if len(self._paths()) >= self.max_events:
                logger.warning("Offline queue is full (%d events)", self.max_events)
                return False
            created = time.time()
            name = f"{int(created * 1e9):020d}_{event_id}"
            payload = {
                "client_event_id": event_id,
                "action": action,
                "created_at": created,
                "frames": [base64.b64encode(f).decode("ascii") for f in frames],
            }
            tmp = self.directory / f"{name}.json.tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle)
            os.replace(tmp, self.directory / f"{name}.json")
        logger.info("Queued offline event %s", event_id)
        return True

    def iter_events(self) -> Iterator[QueuedEvent]:
        """Yield events oldest first, loading one at a time to bound memory."""
        for path in self._paths():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                event = QueuedEvent(
                    event_id=str(data["client_event_id"]),
                    action=data.get("action"),
                    frames=[base64.b64decode(f) for f in data["frames"]],
                    created_at=float(data["created_at"]),
                )
            except FileNotFoundError:
                continue
            except (OSError, ValueError, KeyError, TypeError):
                logger.warning("Discarding unreadable queued event %s", path.name)
                path.unlink(missing_ok=True)
                continue
            yield event

    def remove(self, event_id: str) -> None:
        with self._lock:
            for path in self.directory.glob(f"*_{event_id}.json"):
                path.unlink(missing_ok=True)

    def purge_expired(self) -> int:
        cutoff = time.time() - self.ttl_seconds
        removed = 0
        with self._lock:
            for path in self._paths():
                try:
                    created = int(path.name.split("_", 1)[0]) / 1e9
                except ValueError:
                    created = 0.0
                if created < cutoff:
                    path.unlink(missing_ok=True)
                    removed += 1
        if removed:
            logger.info("Discarded %d expired offline event(s)", removed)
        return removed

    def _paths(self) -> list[Path]:
        return sorted(self.directory.glob("*.json"))
