import time

from PySide6.QtCore import QThread, Signal

from app.services.api_client import ApiClient
from app.utils.exceptions import ApiError


class HeartbeatWorker(QThread):
    succeeded = Signal(str)
    failed = Signal(str)

    def __init__(self, client: ApiClient, interval_seconds: int) -> None:
        super().__init__()
        self.client = client
        self.interval_seconds = interval_seconds
        self._running = True

    def stop(self) -> None:
        self._running = False

    def run(self) -> None:
        backoff = 1
        while self._running:
            try:
                result = self.client.heartbeat(
                    {"queued_offline_events": 0, "avg_latency_ms": None}
                )
                self.succeeded.emit(result.received_at)
                backoff = 1
                wait_seconds = self.interval_seconds
            except ApiError as exc:
                self.failed.emit(str(exc))
                wait_seconds = min(backoff, self.interval_seconds)
                backoff = min(backoff * 2, self.interval_seconds)
            for _ in range(wait_seconds):
                if not self._running:
                    return
                time.sleep(1)
