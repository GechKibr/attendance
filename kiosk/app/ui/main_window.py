import hmac
import logging
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.camera.camera_manager import CameraManager
from app.config import Settings
from app.services.api_client import ApiClient
from app.services.attendance import AttendanceWorker
from app.services.device_auth import DeviceAuth
from app.services.heartbeat import HeartbeatWorker
from app.services.sync import SyncWorker
from app.storage.offline_queue import OfflineQueue
from app.ui.settings_dialog import SettingsDialog
from app.utils.exceptions import DeviceCredentialError
from app.utils.session import current_session_state

logger = logging.getLogger(__name__)

PROMPT = "Position your face in the camera and select an action."
SEVERITY_COLORS = {
    "success": "#15803d",
    "info": "#334155",
    "warning": "#b45309",
    "error": "#b91c1c",
}
BUTTON_STYLE = (
    "QPushButton {{ font-size: 26px; font-weight: 600; padding: 24px; color: white;"
    " border-radius: 10px; background: {color}; }}"
    "QPushButton:disabled {{ background: #94a3b8; }}"
)
_SETTINGS_BUTTON_STYLE = (
    "QPushButton { font-size: 14px; padding: 6px 14px; color: #64748b;"
    " border: 1px solid #cbd5e1; border-radius: 6px; background: #f1f5f9; }"
    "QPushButton:hover { background: #e2e8f0; }"
)


class MainWindow(QMainWindow):
    """Main attendance workflow and service status window."""

    def __init__(self, settings: Settings, queue: OfflineQueue | None = None) -> None:
        super().__init__()
        self.settings = settings
        self.setWindowTitle(f"{settings.organization_name} Attendance Kiosk")
        self.setMinimumSize(900, 600)

        if queue is None and settings.auto_sync_enabled:
            queue = OfflineQueue(
                settings.config_directory / "queue",
                settings.offline_queue_max_events,
                settings.offline_queue_ttl_seconds,
            )
        self._queue = queue
        self._queued_count = queue.count() if queue else 0

        # Button/state flags.
        self._online = False
        self._camera_ok = False
        self._camera_failed = False
        self._busy = False
        self._allow_close = False
        self._device_deactivated = False

        # -- top bar: title + clock + settings button --
        self._clock_label = QLabel()
        self._clock_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._clock_label.setStyleSheet("font-size: 16px; color: #64748b;")

        title = QLabel(settings.organization_name)
        title.setStyleSheet("font-size: 30px; font-weight: 700; color: #0f172a;")

        self._settings_button = QPushButton("⚙ Settings")
        self._settings_button.setStyleSheet(_SETTINGS_BUTTON_STYLE)
        self._settings_button.clicked.connect(self._open_settings)

        top_row = QHBoxLayout()
        top_row.addWidget(title)
        top_row.addStretch()
        top_row.addWidget(self._clock_label)
        top_row.addWidget(self._settings_button)

        # -- status and session labels --
        self._status_message = "Device status: starting..."
        self._status_label = QLabel()
        self._set_status(self._status_message, False)

        self._session_label = QLabel()
        self._session_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self._session_label.setStyleSheet(
            "font-size: 20px; font-weight: 600; color: #b45309;"
        )

        # -- camera feed --
        self._camera_label = QLabel("Starting camera...")
        self._camera_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._camera_label.setMinimumSize(640, 360)
        self._camera_label.setStyleSheet(
            "background: #0f172a; color: #cbd5e1; font-size: 22px; border-radius: 8px;"
        )

        # -- result / feedback label --
        self._result_label = QLabel()
        self._result_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._result_label.setWordWrap(True)
        self._reset_result()

        # -- action buttons --
        self._check_in_button = QPushButton("Check In")
        self._check_out_button = QPushButton("Check Out")
        self._check_in_button.setStyleSheet(BUTTON_STYLE.format(color="#15803d"))
        self._check_out_button.setStyleSheet(BUTTON_STYLE.format(color="#1d4ed8"))
        self._check_in_button.clicked.connect(lambda: self._submit_scan("check_in"))
        self._check_out_button.clicked.connect(lambda: self._submit_scan("check_out"))

        layout = QVBoxLayout()
        layout.setContentsMargins(40, 30, 40, 30)
        layout.addLayout(top_row)
        layout.addWidget(self._status_label)
        layout.addWidget(self._session_label)
        layout.addStretch()
        layout.addWidget(self._camera_label, stretch=1)
        layout.addWidget(self._result_label)
        buttons = QHBoxLayout()
        buttons.setSpacing(24)
        buttons.addWidget(self._check_in_button)
        buttons.addWidget(self._check_out_button)
        layout.addLayout(buttons)
        layout.addStretch()

        central_widget = QWidget()
        central_widget.setLayout(layout)
        central_widget.setStyleSheet("background: #f8fafc;")
        self.setCentralWidget(central_widget)

        # -- timers --
        self._result_timer = QTimer(self)
        self._result_timer.setSingleShot(True)
        self._result_timer.timeout.connect(self._reset_result)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

        self._session_timer = QTimer(self)
        self._session_timer.timeout.connect(self._update_session)
        self._session_timer.start(30_000)
        self._update_session()

        # -- keyboard shortcuts --
        QShortcut(QKeySequence("Ctrl+Shift+Q"), self, activated=self._request_exit)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, activated=self._open_settings)

        # -- camera --
        self._camera = CameraManager(
            settings.camera_index,
            settings.camera_width,
            settings.camera_height,
            settings.camera_mirror,
            settings.frame_sample_interval_seconds,
        )
        self._camera.frame_ready.connect(self._display_frame)
        self._camera.error.connect(self._camera_error)
        self._camera.connected.connect(self._camera_connected)
        self._camera.start()

        # -- backend --
        self._api_client: ApiClient | None = None
        self._heartbeat: HeartbeatWorker | None = None
        self._attendance: AttendanceWorker | None = None
        self._sync: SyncWorker | None = None
        self._connect_backend()
        self._refresh_buttons()

    # -- backend ---------------------------------------------------------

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
            logger.error("Device credentials unavailable: %s", exc)
            self._set_status(f"Device status: {exc}", False)
            return

        self._heartbeat = HeartbeatWorker(
            self._api_client,
            self.settings.heartbeat_interval_seconds,
            self._queue.count if self._queue else None,
        )
        self._heartbeat.succeeded.connect(self._heartbeat_succeeded)
        self._heartbeat.failed.connect(self._heartbeat_failed)
        self._heartbeat.auth_failed.connect(self._device_auth_failed)
        self._heartbeat.start()

    def _heartbeat_succeeded(self, received_at: str) -> None:
        self._online = True
        self._set_status(f"Device online · last heartbeat {received_at}", True)
        self._refresh_buttons()
        self._start_sync()

    def _heartbeat_failed(self, message: str) -> None:
        self._online = False
        self._set_status(f"Device offline · {message}", False)
        self._refresh_buttons()

    def _device_auth_failed(self) -> None:
        self._device_deactivated = True
        self._show_result(
            "Device is deactivated or its key was revoked. Contact the administrator.",
            "error",
            persist=True,
        )
        self._refresh_buttons()

    def _start_sync(self) -> None:
        if self._queue is None or self._api_client is None:
            return
        if self._sync is not None and self._sync.isRunning():
            return
        if self._queue.count() == 0:
            return
        self._sync = SyncWorker(self._api_client, self._queue)
        self._sync.progress.connect(self._sync_progress)
        self._sync.finished.connect(self._sync_progress_refresh)
        self._sync.start()

    def _sync_progress(self, remaining: int) -> None:
        self._queued_count = remaining
        self._render_status()

    def _sync_progress_refresh(self) -> None:
        if self._queue is not None:
            self._sync_progress(self._queue.count())

    # -- camera ----------------------------------------------------------

    def _display_frame(self, image) -> None:
        if not self.settings.preview_enabled:
            return
        pixmap = QPixmap.fromImage(image)
        self._camera_label.setPixmap(
            pixmap.scaled(
                self._camera_label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _camera_connected(self) -> None:
        self._camera_ok = True
        self._camera_failed = False
        self._camera_label.setText("" if self.settings.preview_enabled else "Preview disabled")
        self._reset_result()
        self._refresh_buttons()

    def _camera_error(self, message: str) -> None:
        self._camera_ok = False
        self._camera_failed = True
        self._camera_label.setText(message)
        self._show_result(
            "Camera unavailable. Check the USB connection; the kiosk will reconnect.",
            "error",
            persist=True,
        )
        self._refresh_buttons()

    # -- attendance ------------------------------------------------------

    def _submit_scan(self, action: str) -> None:
        if self._busy:
            return
        if self._api_client is None:
            self._show_result("Device is not authenticated.", "error")
            return
        frames = self._camera.recent_frames()
        if len(frames) < 3:
            self._show_result("Camera is warming up. Please try again in a moment.", "warning")
            return
        session = current_session_state()
        session_type = session.session_type if session.session_type != "none" else None
        self._busy = True
        self._refresh_buttons()
        self._show_result("Processing attendance...", "info", persist=True)
        self._attendance = AttendanceWorker(
            self._api_client,
            frames,
            action,
            self._queue,
            session_type=session_type,
        )
        self._attendance.succeeded.connect(self._attendance_succeeded)
        self._attendance.failed.connect(self._attendance_failed)
        self._attendance.queued.connect(self._attendance_queued)
        self._attendance.finished.connect(self._attendance_finished)
        self._attendance.start()

    def _attendance_succeeded(self, result) -> None:
        message = result.message or result.result.default_message
        if self.settings.show_employee_id and result.employee_id:
            message = f"Employee #{result.employee_id}: {message}"
        if result.session_type:
            session_prefix = result.session_type.capitalize()
            message = f"{session_prefix}: {message}"
        self._show_result(message, result.result.severity)

    def _attendance_failed(self, message: str) -> None:
        self._show_result(message, "error")

    def _attendance_queued(self, message: str) -> None:
        if self._queue is not None:
            self._queued_count = self._queue.count()
            self._render_status()
        self._show_result(message, "warning")

    def _attendance_finished(self) -> None:
        self._busy = False
        self._refresh_buttons()

    # -- session display -------------------------------------------------

    def _update_session(self) -> None:
        state = current_session_state()
        if state.is_active:
            color = SEVERITY_COLORS["success"]
        elif state.session_type != "none":
            color = SEVERITY_COLORS["warning"]
        else:
            color = SEVERITY_COLORS["info"]
        self._session_label.setStyleSheet(
            f"font-size: 20px; font-weight: 600; color: {color};"
        )
        suffix = "" if state.is_active else (" (outside window)" if state.session_type != "none" else "")
        self._session_label.setText(state.label + suffix)

    # -- presentation ----------------------------------------------------

    def _show_result(self, message: str, severity: str, persist: bool = False) -> None:
        color = SEVERITY_COLORS.get(severity, SEVERITY_COLORS["info"])
        self._result_label.setStyleSheet(f"font-size: 22px; color: {color};")
        self._result_label.setText(message)
        self._result_timer.stop()
        if not persist and self.settings.result_display_seconds > 0:
            self._result_timer.start(self.settings.result_display_seconds * 1000)
        if severity != "info" and not persist and self.settings.sound_enabled:
            QApplication.beep()

    def _reset_result(self) -> None:
        if self._camera_failed:
            return  # keep the camera warning visible until the camera is back
        self._result_label.setStyleSheet(
            f"font-size: 20px; color: {SEVERITY_COLORS['info']};"
        )
        self._result_label.setText(PROMPT)

    def _set_status(self, message: str, online: bool) -> None:
        self._status_message = message
        color = "#15803d" if online else "#b45309"
        self._status_label.setStyleSheet(f"font-size: 18px; color: {color};")
        self._render_status()

    def _render_status(self) -> None:
        text = self._status_message
        if self._queued_count:
            text += f" · {self._queued_count} queued"
        self._status_label.setText(text)

    def _refresh_buttons(self) -> None:
        reachable = self._online or self._queue is not None
        enabled = (
            self._api_client is not None
            and self._camera_ok
            and reachable
            and not self._busy
            and not self._device_deactivated
        )
        self._check_in_button.setEnabled(enabled)
        self._check_out_button.setEnabled(enabled)

    def _update_clock(self) -> None:
        self._clock_label.setText(datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S"))

    # -- admin / settings ------------------------------------------------

    def _check_admin_pin(self) -> bool:
        """Prompt for PIN if one is set. Returns True when access is granted."""
        pin = self.settings.admin_pin
        if not pin:
            return True
        entered, ok = QInputDialog.getText(
            self, "Administrator", "Enter admin PIN:", QLineEdit.EchoMode.Password
        )
        if ok and hmac.compare_digest(entered.encode(), pin.encode()):
            return True
        if ok:
            logger.warning("Incorrect admin PIN entered")
            self._show_result("Incorrect PIN.", "error")
        return False

    def _open_settings(self) -> None:
        if not self._check_admin_pin():
            return
        dialog = SettingsDialog(self.settings, parent=self)
        dialog.settings_changed.connect(self._on_settings_changed)
        dialog.exec()

    def _on_settings_changed(self) -> None:
        self._show_result(
            "Settings saved. Restart the kiosk for changes to take effect.",
            "info",
            persist=True,
        )

    def _request_exit(self) -> None:
        pin = self.settings.admin_pin
        if not pin:
            self._allow_close = True
            self.close()
            return
        entered, ok = QInputDialog.getText(
            self, "Administrator", "Enter admin PIN:", QLineEdit.EchoMode.Password
        )
        if ok and hmac.compare_digest(entered.encode(), pin.encode()):
            logger.info("Kiosk closed by administrator")
            self._allow_close = True
            self.close()
        elif ok:
            logger.warning("Incorrect admin PIN entered")
            self._show_result("Incorrect PIN.", "error")

    def closeEvent(self, event) -> None:
        if self.settings.fullscreen and self.settings.admin_pin and not self._allow_close:
            event.ignore()
            return
        wait_ms = int((self.settings.request_timeout_seconds + 1) * 1000)
        if self._heartbeat is not None:
            self._heartbeat.stop()
            self._heartbeat.wait(wait_ms)
        if self._sync is not None and self._sync.isRunning():
            self._sync.stop()
            self._sync.wait(int((self.settings.upload_timeout_seconds + 1) * 1000))
        self._camera.stop()
        if self._attendance is not None and self._attendance.isRunning():
            self._attendance.wait(int((self.settings.upload_timeout_seconds + 1) * 1000))
        if self._api_client is not None:
            self._api_client.close()
        super().closeEvent(event)
