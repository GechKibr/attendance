from collections import deque
from collections.abc import Sequence
import threading

import cv2
from PySide6.QtCore import QObject, QTimer, Signal, Slot
from PySide6.QtGui import QImage

from app.utils.exceptions import CameraError


class CameraWorker(QObject):
    frame_ready = Signal(QImage)
    error = Signal(str)
    stopped = Signal()

    def __init__(self, camera_index: int, width: int, height: int) -> None:
        super().__init__()
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.capture: cv2.VideoCapture | None = None
        self.timer: QTimer | None = None
        self._recent_frames: deque[bytes] = deque(maxlen=3)
        self._lock = threading.Lock()

    @Slot()
    def start(self) -> None:
        self.capture = cv2.VideoCapture(self.camera_index, cv2.CAP_V4L2)
        if not self.capture.isOpened():
            self.error.emit(f"Unable to open camera {self.camera_index}.")
            return
        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.read_frame)
        self.timer.start(33)

    @Slot()
    def read_frame(self) -> None:
        if self.capture is None:
            return
        ok, frame = self.capture.read()
        if not ok:
            self.error.emit("Camera read failed.")
            return
        ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not ok:
            self.error.emit("Camera frame encoding failed.")
            return
        jpeg = encoded.tobytes()
        with self._lock:
            self._recent_frames.append(jpeg)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = QImage(
            rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0], QImage.Format.Format_RGB888
        ).copy()
        self.frame_ready.emit(image)

    def recent_frames(self) -> Sequence[bytes]:
        with self._lock:
            return tuple(self._recent_frames)

    @Slot()
    def stop(self) -> None:
        if self.timer is not None:
            self.timer.stop()
            self.timer.deleteLater()
            self.timer = None
        if self.capture is not None:
            self.capture.release()
            self.capture = None
        self.stopped.emit()
