import logging


def configure_logging() -> None:
    """Configure safe application logging without including credentials."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
