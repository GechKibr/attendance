from datetime import datetime

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from app.camera.camera_manager import CameraManager
from app.config import Settings
from app.services.api_client import ApiClient
from app.services.attendance import AttendanceWorker
from app.services.device_auth import DeviceAuth
from app.services.heartbeat import HeartbeatWorker
from app.utils.exceptions import ApiError, DeviceCredentialError


class MainWindow(QMainWindow):
    """Main attendance workflow and service status window."""

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.setWindowTitle(f"{settings.organization_name} Attendance Kiosk")
        self.setMinimumSize(900, 600)
        if settings.fullscreen:
            self.showFullScreen()

        self._clock_label = QLabel()
        self._clock_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._clock_label.setStyleSheet("font-size: 16px; color: #64748b;")

        title = QLabel(settings.organization_name)
        title.setStyleSheet("font-size: 30px; font-weight: 700; color: #0f172a;")

        self._status_label = QLabel("Device status: starting...")
        self._status_label.setStyleSheet("font-size: 18px; color: #b45309;")
        self._camera_label = QLabel("Starting camera...")
        self._camera_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._camera_label.setMinimumSize(640, 360)
        self._camera_label.setStyleSheet(
            "background: #0f172a; color: #cbd5e1; font-size: 22px; border-radius: 8px;"
        )
        self._result_label = QLabel("Position your face in the camera and select an action.")
        self._result_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._result_label.setStyleSheet("font-size: 20px; color: #334155;")
        self._check_in_button = QPushButton("Check in")
        self._check_out_button = QPushButton("Check out")
        self._check_in_button.clicked.connect(lambda: self._submit_scan("check_in"))
        self._check_out_button.clicked.connect(lambda: self._submit_scan("check_out"))
        self._set_action_buttons_enabled(False)

        layout = QVBoxLayout()
        layout.setContentsMargins(40, 30, 40, 30)
        layout.addWidget(title)
        layout.addWidget(self._clock_label)
        layout.addWidget(self._status_label)
        layout.addStretch()
        layout.addWidget(self._camera_label, stretch=1)
        layout.addWidget(self._result_label)
        buttons = QHBoxLayout()
        buttons.addWidget(self._check_in_button)
        buttons.addWidget(self._check_out_button)
        layout.addLayout(buttons)
        layout.addStretch()

        central_widget = QWidget()
        central_widget.setLayout(layout)
        central_widget.setStyleSheet("background: #f8fafc;")
        self.setCentralWidget(central_widget)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

        self._camera = CameraManager(
            settings.camera_index, settings.camera_width, settings.camera_height
        )
        self._camera.frame_ready.connect(self._display_frame)
        self._camera.error.connect(self._camera_error)
        self._camera.start()

        self._api_client: ApiClient | None = None
        self._heartbeat: HeartbeatWorker | None = None
        self._attendance: AttendanceWorker | None = None
        self._connect_backend()

    def _update_clock(self) -> None:
        self._clock_label.setText(datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S"))

    def _connect_backend(self) -> None:
        try:
            key = DeviceAuth(self.settings.device_id).api_key()
            self._api_client = ApiClient(
                self.settings.api_base_url,
                key,
                self.settings.request_timeout_seconds,
                self.settings.upload_timeout_seconds,
            )
        except DeviceCredentialError as exc:
            self._set_status(f"Device status: {exc}", False)
            return

        self._heartbeat = HeartbeatWorker(
            self._api_client, self.settings.heartbeat_interval_seconds
        )
        self._heartbeat.succeeded.connect(self._heartbeat_succeeded)
        self._heartbeat.failed.connect(self._heartbeat_failed)
        self._heartbeat.start()

    def _heartbeat_succeeded(self, received_at: str) -> None:
        self._set_status(f"Device online · last heartbeat {received_at}", True)
        self._set_action_buttons_enabled(True)

    def _heartbeat_failed(self, message: str) -> None:
        self._set_status(f"Device offline · {message}", False)
        self._set_action_buttons_enabled(False)

    def _display_frame(self, image) -> None:
        pixmap = QPixmap.fromImage(image)
        self._camera_label.setPixmap(
            pixmap.scaled(
                self._camera_label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _camera_error(self, message: str) -> None:
        self._camera_label.setText(message)
        self._result_label.setText("Connect a USB webcam and restart the kiosk.")
        self._set_action_buttons_enabled(False)

    def _submit_scan(self, action: str) -> None:
        if self._attendance is not None and self._attendance.isRunning():
            return
        if self._api_client is None:
            self._result_label.setText("Device is not authenticated.")
            return
        frames = self._camera.recent_frames()
        if len(frames) < 3:
            self._result_label.setText("Camera is warming up. Please try again in a moment.")
            return
        self._set_action_buttons_enabled(False)
        self._result_label.setText("Processing attendance...")
        self._attendance = AttendanceWorker(self._api_client, frames, action)
        self._attendance.succeeded.connect(self._attendance_succeeded)
        self._attendance.failed.connect(self._attendance_failed)
        self._attendance.finished.connect(lambda: self._set_action_buttons_enabled(True))
        self._attendance.start()

    def _attendance_succeeded(self, result) -> None:
        message = result.message or result.result.value.replace("_", " ").capitalize()
        employee = f"Employee #{result.employee_id}: " if result.employee_id else ""
        self._result_label.setText(f"{employee}{message}")

    def _attendance_failed(self, message: str) -> None:
        self._result_label.setText(message)

    def _set_status(self, message: str, online: bool) -> None:
        color = "#15803d" if online else "#b45309"
        self._status_label.setStyleSheet(f"font-size: 18px; color: {color};")
        self._status_label.setText(message)

    def _set_action_buttons_enabled(self, enabled: bool) -> None:
        self._check_in_button.setEnabled(enabled)
        self._check_out_button.setEnabled(enabled)

    def closeEvent(self, event) -> None:
        if self._heartbeat is not None:
            self._heartbeat.stop()
            self._heartbeat.wait(3000)
        self._camera.stop()
        if self._attendance is not None and self._attendance.isRunning():
            self._attendance.wait(3000)
        if self._api_client is not None:
            self._api_client.close()
        super().closeEvent(event)
