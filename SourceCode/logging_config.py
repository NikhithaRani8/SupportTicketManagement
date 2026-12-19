"""File + console logging to logs/application.log."""
import logging
import os
from pathlib import Path


def setup_logging():
    logger = logging.getLogger("support")
    if logger.handlers:
        return logger
    path = Path(os.getenv("LOG_FILE", str(Path(__file__).parent / "logs" / "application.log")))
    path.parent.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s")
    for handler in (logging.FileHandler(path, encoding="utf-8"), logging.StreamHandler()):
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger


logger = setup_logging()
