import logging
import uuid
from collections.abc import Sequence

from PySide6.QtCore import QThread, Signal

from app.models.api import ScanResponse
from app.services.api_client import ApiClient
from app.storage.offline_queue import OfflineQueue
from app.utils.exceptions import ApiError

logger = logging.getLogger(__name__)


class AttendanceWorker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)
    queued = Signal(str)

    def __init__(
        self,
        client: ApiClient,
        frames: Sequence[bytes],
        action: str | None = None,
        queue: OfflineQueue | None = None,
        session_type: str | None = None,
    ) -> None:
        super().__init__()
        self.client = client
        self.frames = frames
        self.action = action
        self.queue = queue
        self.session_type = session_type

    def run(self) -> None:
        event_id = str(uuid.uuid4())
        try:
            result: ScanResponse = self.client.scan(
                self.frames,
                action=self.action,
                client_event_id=event_id,
                session_type=self.session_type,
            )
        except ApiError as exc:
            if exc.retryable and self.queue is not None:
                self._queue_for_later(event_id)
            else:
                self.failed.emit(str(exc))
        except Exception:
            logger.exception("Unexpected error during attendance scan")
            self.failed.emit("Unexpected error. Please try again.")
        else:
            logger.info(
                "Scan event=%s action=%s result=%s",
                event_id,
                self.action,
                result.result.value,
            )
            self.succeeded.emit(result)

    def _queue_for_later(self, event_id: str) -> None:
        # The same client_event_id is reused when the queue is synced, so a
        # request that actually reached the server is not recorded twice.
        try:
            stored = self.queue.put(event_id, self.action, self.frames)
        except OSError:
            logger.exception("Could not write offline event")
            stored = False
        if stored:
            self.queued.emit(
                "Could not reach the server. Your scan was saved and will be sent automatically."
            )
        else:
            self.failed.emit("Could not reach the server and offline storage is full.")
