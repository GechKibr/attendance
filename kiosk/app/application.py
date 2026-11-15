import sys

from PySide6.QtWidgets import QApplication

from app.config import Settings, get_settings
from app.ui.main_window import MainWindow
from app.utils.logger import configure_logging


def create_application(
    settings: Settings | None = None,
) -> tuple[QApplication, MainWindow]:
    """Create the Qt application and its top-level window."""
    configure_logging()
    qt_application = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow(settings or get_settings())
    return qt_application, window


def run() -> int:
    qt_application, window = create_application()
    window.show()
    return qt_application.exec()
