import sys

from pydantic import ValidationError
from PySide6.QtWidgets import QApplication

from app.config import Settings, get_settings
from app.ui.main_window import MainWindow
from app.utils.logger import configure_logging


def create_application(
    settings: Settings | None = None,
) -> tuple[QApplication, MainWindow]:
    """Create the Qt application and its top-level window."""
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.config_directory / "logs")
    qt_application = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow(settings)
    return qt_application, window


def run() -> int:
    try:
        settings = get_settings()
    except ValidationError as exc:
        print(f"Invalid kiosk configuration:\n{exc}", file=sys.stderr)
        return 2
    qt_application, window = create_application(settings)
    if settings.fullscreen:
        window.showFullScreen()
    else:
        window.show()
    return qt_application.exec()
