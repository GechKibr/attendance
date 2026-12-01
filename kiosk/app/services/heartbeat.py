import logging
import threading
import time
from collections.abc import Callable

from PySide6.QtCore import QThread, Signal

from app.services.api_client import ApiClient
from app.utils.exceptions import ApiError

logger = logging.getLogger(__name__)


class HeartbeatWorker(QThread):
    succeeded = Signal(str)
    failed = Signal(str)
    auth_failed = Signal()

    def __init__(
        self,
        client: ApiClient,
        interval_seconds: int,
        queued_events: Callable[[], int] | None = None,
    ) -> None:
        super().__init__()
        self.client = client
        self.interval_seconds = interval_seconds
        self._queued_events = queued_events or (lambda: 0)
        self._stop_event = threading.Event()
        self._latency_ms: float | None = None

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        backoff = 1
        online: bool | None = None  # log only on state transitions
        while not self._stop_event.is_set():
            started = time.monotonic()
            try:
                result = self.client.heartbeat(
                    {
                        "queued_offline_events": self._queued_events(),
                        "avg_latency_ms": None
                        if self._latency_ms is None
                        else int(self._latency_ms),
                    }
                )
            except ApiError as exc:
                if online is not False:
                    logger.warning("Heartbeat failed: %s", exc)
                online = False
                if exc.is_auth_error:
                    self.auth_failed.emit()
                self.failed.emit(str(exc))
                wait_seconds = min(backoff, self.interval_seconds)
                backoff = min(backoff * 2, self.interval_seconds)
            except Exception:
                logger.exception("Unexpected heartbeat error")
                online = False
                self.failed.emit("Unexpected heartbeat error.")
                wait_seconds = min(backoff, self.interval_seconds)
                backoff = min(backoff * 2, self.interval_seconds)
            else:
                elapsed_ms = (time.monotonic() - started) * 1000
                self._latency_ms = (
                    elapsed_ms
                    if self._latency_ms is None
                    else 0.7 * self._latency_ms + 0.3 * elapsed_ms
                )
                if online is not True:
                    logger.info("Heartbeat OK, device online")
                online = True
                self.succeeded.emit(result.received_at)
                backoff = 1
                wait_seconds = self.interval_seconds
            # Event.wait returns True as soon as stop() is called.
            if self._stop_event.wait(wait_seconds):
                return
