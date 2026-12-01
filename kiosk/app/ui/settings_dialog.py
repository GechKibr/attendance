import logging

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.config import Settings
from app.storage.preferences import KioskPreferences

logger = logging.getLogger(__name__)

_LABEL_STYLE = "font-size: 14px; color: #64748b;"
_VALUE_STYLE = "font-size: 14px; color: #0f172a; font-weight: 600;"
_INPUT_STYLE = (
    "font-size: 14px; padding: 6px 10px; border: 1px solid #cbd5e1;"
    " border-radius: 6px; background: #ffffff; color: #0f172a;"
)
_INFO_STYLE = "font-size: 13px; color: #64748b; font-style: italic;"


class SettingsDialog(QDialog):
    """Admin-only settings dialog.  PIN check is performed by the caller."""

    settings_changed = Signal()

    def __init__(self, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self.setWindowTitle("Kiosk Settings")
        self.setMinimumWidth(500)
        self.setStyleSheet("background: #f8fafc;")

        # --- editable fields ---
        self._url_edit = QLineEdit(settings.api_base_url)
        self._url_edit.setStyleSheet(_INPUT_STYLE)
        self._url_edit.setPlaceholderText("https://your-server/")

        self._camera_spin = QSpinBox()
        self._camera_spin.setRange(0, 9)
        self._camera_spin.setValue(settings.camera_index)
        self._camera_spin.setStyleSheet(_INPUT_STYLE)

        self._heartbeat_spin = QSpinBox()
        self._heartbeat_spin.setRange(5, 3600)
        self._heartbeat_spin.setSuffix(" s")
        self._heartbeat_spin.setValue(settings.heartbeat_interval_seconds)
        self._heartbeat_spin.setStyleSheet(_INPUT_STYLE)

        # --- read-only info ---
        device_name_label = QLabel(settings.device_name or "—")
        device_name_label.setStyleSheet(_VALUE_STYLE)

        device_id_label = QLabel(settings.device_id or "—")
        device_id_label.setStyleSheet(_VALUE_STYLE)

        org_label = QLabel(settings.organization_name or "—")
        org_label.setStyleSheet(_VALUE_STYLE)

        # --- form ---
        form = QFormLayout()
        form.setSpacing(12)
        form.setContentsMargins(0, 0, 0, 0)

        def _make_field_label(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setStyleSheet(_LABEL_STYLE)
            return lbl

        form.addRow(_make_field_label("Backend URL:"), self._url_edit)
        form.addRow(_make_field_label("Camera index:"), self._camera_spin)
        form.addRow(_make_field_label("Heartbeat interval:"), self._heartbeat_spin)
        form.addRow(_make_field_label("Organization:"), org_label)
        form.addRow(_make_field_label("Device name:"), device_name_label)
        form.addRow(_make_field_label("Device ID:"), device_id_label)

        restart_note = QLabel(
            "Changes take effect after restarting the kiosk."
        )
        restart_note.setStyleSheet(_INFO_STYLE)
        restart_note.setWordWrap(True)

        # --- buttons ---
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        buttons.setStyleSheet(
            "QPushButton { font-size: 14px; padding: 8px 20px;"
            " border-radius: 6px; }"
            "QPushButton[text='Save'] { background: #15803d; color: white; }"
            "QPushButton[text='Cancel'] { background: #64748b; color: white; }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)

        title = QLabel("Kiosk Settings")
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #0f172a;")
        layout.addWidget(title)
        layout.addLayout(form)
        layout.addWidget(restart_note)
        layout.addSpacing(8)
        layout.addWidget(buttons)

    def _save(self) -> None:
        prefs = KioskPreferences()
        new_url = self._url_edit.text().strip()
        if new_url and new_url != self._settings.api_base_url:
            prefs.set_value("api_base_url", new_url)
            logger.info("Settings saved: api_base_url=%s", new_url)

        new_camera = self._camera_spin.value()
        if new_camera != self._settings.camera_index:
            prefs.set_value("camera_index", new_camera)
            logger.info("Settings saved: camera_index=%d", new_camera)

        new_heartbeat = self._heartbeat_spin.value()
        if new_heartbeat != self._settings.heartbeat_interval_seconds:
            prefs.set_value("heartbeat_interval_seconds", new_heartbeat)
            logger.info("Settings saved: heartbeat_interval_seconds=%d", new_heartbeat)

        self.settings_changed.emit()
        self.accept()
