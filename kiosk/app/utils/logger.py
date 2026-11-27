import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
_MARK = "_kiosk_handler"


class _RedactFilter(logging.Filter):
    """Last line of defence: mask anything that looks like a credential."""

    _PATTERN = re.compile(
        r"(?i)(x-device-key|api[_-]?key|authorization|admin[_-]?pin)(['\"]?\s*[:=]\s*)['\"]?[^\s,'\"}]+"
    )

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = self._PATTERN.sub(r"\1\2***", record.getMessage())
        record.args = ()
        return True


def configure_logging(level: str = "INFO", log_dir: Path | None = None) -> None:
    """Configure console + rotating file logging without credentials.

    Safe to call more than once; handlers installed earlier are replaced.
    """
    root = logging.getLogger()
    for handler in list(root.handlers):
        if getattr(handler, _MARK, False):
            root.removeHandler(handler)

    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handlers: list[logging.Handler] = [logging.StreamHandler()]

    file_error: OSError | None = None
    if log_dir is not None:
        try:
            log_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            handlers.append(
                RotatingFileHandler(
                    log_dir / "kiosk.log",
                    maxBytes=1_000_000,
                    backupCount=3,
                    encoding="utf-8",
                )
            )
        except OSError as exc:
            file_error = exc

    for handler in handlers:
        handler.setFormatter(logging.Formatter(_FORMAT))
        handler.addFilter(_RedactFilter())
        setattr(handler, _MARK, True)
        root.addHandler(handler)

    # httpx logs every request at INFO; heartbeats would flood the log.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if file_error is not None:
        logging.getLogger(__name__).warning("File logging disabled: %s", file_error)
