from collections.abc import Sequence

from PySide6.QtCore import QObject, QThread, Signal

from app.camera.camera_worker import CameraWorker


class CameraManager(QObject):
    stop_requested = Signal()

    def __init__(
        self,
        camera_index: int,
        width: int,
        height: int,
        mirror: bool = True,
        sample_interval: float = 0.3,
    ) -> None:
        super().__init__()
        self.thread = QThread()
        self.worker = CameraWorker(camera_index, width, height, mirror, sample_interval)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.start)
        self.worker.stopped.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.frame_ready = self.worker.frame_ready
        self.error = self.worker.error
        self.connected = self.worker.connected
        self.stop_requested.connect(self.worker.stop)

    def start(self) -> None:
        if not self.thread.isRunning():
            self.thread.start()

    def recent_frames(self) -> Sequence[bytes]:
        return self.worker.recent_frames()

    def stop(self) -> None:
        if self.thread.isRunning():
            self.stop_requested.emit()
            self.thread.wait(3000)
