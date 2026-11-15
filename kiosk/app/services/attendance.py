import uuid
from collections.abc import Sequence

from PySide6.QtCore import QThread, Signal

from app.models.api import ScanResponse
from app.services.api_client import ApiClient
from app.utils.exceptions import ApiError


class AttendanceWorker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(
        self, client: ApiClient, frames: Sequence[bytes], action: str | None = None
    ) -> None:
        super().__init__()
        self.client = client
        self.frames = frames
        self.action = action

    def run(self) -> None:
        try:
            result: ScanResponse = self.client.scan(
                self.frames,
                action=self.action,
                client_event_id=str(uuid.uuid4()),
            )
            self.succeeded.emit(result)
        except ApiError as exc:
            self.failed.emit(str(exc))
