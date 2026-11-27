import logging
import threading

from PySide6.QtCore import QThread, Signal

from app.services.api_client import ApiClient
from app.storage.offline_queue import OfflineQueue
from app.utils.exceptions import ApiError

logger = logging.getLogger(__name__)


class SyncWorker(QThread):
    """Drains the offline queue, oldest first, once the backend is reachable."""

    progress = Signal(int)  # events still queued

    def __init__(self, client: ApiClient, queue: OfflineQueue) -> None:
        super().__init__()
        self.client = client
        self.queue = queue
        self._stop_event = threading.Event()

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        self.queue.purge_expired()
        for event in self.queue.iter_events():
            if self._stop_event.is_set():
                break
            try:
                result = self.client.scan(
                    event.frames, action=event.action, client_event_id=event.event_id
                )
            except ApiError as exc:
                if exc.retryable or exc.is_auth_error:
                    # Keep the event; try again after the next successful heartbeat.
                    logger.info("Sync paused: %s", exc)
                    break
                logger.warning("Dropping queued event %s: %s", event.event_id, exc)
                self.queue.remove(event.event_id)
            except Exception:
                logger.exception("Unexpected error while syncing %s", event.event_id)
                break
            else:
                logger.info(
                    "Synced event=%s result=%s", event.event_id, result.result.value
                )
                self.queue.remove(event.event_id)
            self.progress.emit(self.queue.count())
