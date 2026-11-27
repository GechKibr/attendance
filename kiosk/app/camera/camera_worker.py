import logging
import threading
import time
from collections import deque
from collections.abc import Sequence

import cv2
from PySide6.QtCore import QObject, QTimer, Signal, Slot
from PySide6.QtGui import QImage

logger = logging.getLogger(__name__)

FRAME_INTERVAL_MS = 33
MAX_CONSECUTIVE_FAILURES = 30  # ~1 second of failed reads
RECONNECT_INTERVAL_MS = 2000
FRAME_MAX_AGE_SECONDS = 3.0


class CameraWorker(QObject):
    """Captures frames, keeps a few spaced JPEG samples and reconnects on failure."""

    frame_ready = Signal(QImage)
    error = Signal(str)  # emitted once per outage
    connected = Signal()  # emitted when frames start (or resume) flowing
    stopped = Signal()

    def __init__(
        self,
        camera_index: int,
        width: int,
        height: int,
        mirror: bool = True,
        sample_interval: float = 0.3,
        frame_count: int = 3,
    ) -> None:
        super().__init__()
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.mirror = mirror
        self.sample_interval = sample_interval
        self.capture: cv2.VideoCapture | None = None
        self._read_timer: QTimer | None = None
        self._reconnect_timer: QTimer | None = None
        self._samples: deque[tuple[float, bytes]] = deque(maxlen=frame_count)
        self._lock = threading.Lock()
        self._last_sample = 0.0
        self._failures = 0
        self._streaming = False
        self._outage_reported = False
        self._stopping = False

    @Slot()
    def start(self) -> None:
        self._stopping = False
        self._read_timer = QTimer(self)
        self._read_timer.timeout.connect(self.read_frame)
        self._reconnect_timer = QTimer(self)
        self._reconnect_timer.setSingleShot(True)
        self._reconnect_timer.timeout.connect(self._open)
        self._open()

    def _open(self) -> None:
        if self._stopping:
            return
        self._release()
        capture = cv2.VideoCapture(self.camera_index, cv2.CAP_V4L2)
        if not capture.isOpened():
            capture.release()
            self._report_outage(f"Unable to open camera {self.camera_index}. Retrying...")
            self._reconnect_timer.start(RECONNECT_INTERVAL_MS)
            return
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self.capture = capture
        self._failures = 0
        self._read_timer.start(FRAME_INTERVAL_MS)

    @Slot()
    def read_frame(self) -> None:
        capture = self.capture
        if capture is None:
            return
        ok, frame = capture.read()
        if not ok:
            self._failures += 1
            if self._failures >= MAX_CONSECUTIVE_FAILURES:
                logger.warning("Camera %s stopped delivering frames", self.camera_index)
                self._read_timer.stop()
                self._release()
                self._report_outage("Camera disconnected. Reconnecting...")
                self._reconnect_timer.start(RECONNECT_INTERVAL_MS)
            return

        self._failures = 0
        if not self._streaming:
            self._streaming = True
            self._outage_reported = False
            logger.info("Camera %s streaming", self.camera_index)
            self.connected.emit()

        # Only a few spaced frames are ever uploaded, so encode at the sample
        # rate (a few per second) rather than at the full 30 fps.
        now = time.monotonic()
        if now - self._last_sample >= self.sample_interval:
            encoded_ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if encoded_ok:
                self._last_sample = now
                with self._lock:
                    self._samples.append((now, encoded.tobytes()))
            else:
                logger.warning("Camera frame encoding failed")

        preview = cv2.flip(frame, 1) if self.mirror else frame  # preview only
        rgb = cv2.cvtColor(preview, cv2.COLOR_BGR2RGB)
        image = QImage(
            rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0], QImage.Format.Format_RGB888
        ).copy()
        self.frame_ready.emit(image)

    def recent_frames(self) -> Sequence[bytes]:
        """Fresh JPEG samples, oldest first. Stale frames are never returned."""
        cutoff = time.monotonic() - FRAME_MAX_AGE_SECONDS
        with self._lock:
            return [jpeg for taken, jpeg in self._samples if taken >= cutoff]

    @Slot()
    def stop(self) -> None:
        self._stopping = True
        for timer in (self._read_timer, self._reconnect_timer):
            if timer is not None:
                timer.stop()
        self._release()
        self._clear_samples()
        self.stopped.emit()

    def _report_outage(self, message: str) -> None:
        self._streaming = False
        self._clear_samples()
        if not self._outage_reported:
            self._outage_reported = True
            self.error.emit(message)

    def _clear_samples(self) -> None:
        with self._lock:
            self._samples.clear()

    def _release(self) -> None:
        if self.capture is not None:
            self.capture.release()
            self.capture = None
