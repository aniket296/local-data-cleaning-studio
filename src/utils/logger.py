"""Rotating file logger and thread-safe GUI status queue handler."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
import queue
from typing import Optional

from src.utils.config import StudioConfig, load_config

_STATUS_QUEUE: queue.Queue[str] = queue.Queue(maxsize=200)
_LOGGER_NAME = "local_data_cleaning_studio"


class StatusQueueHandler(logging.Handler):
    """Thread-safe logging handler that pushes concise status messages for GUI polling."""

    def __init__(self, target_queue: queue.Queue[str]) -> None:
        super().__init__()
        self._queue = target_queue

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            if self._queue.full():
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    pass
            self._queue.put_nowait(msg)
        except Exception:
            self.handleError(record)


def get_status_queue() -> queue.Queue[str]:
    """Return the shared thread-safe status queue for GUI status bar updates."""
    return _STATUS_QUEUE


def setup_logger(config: Optional[StudioConfig] = None) -> logging.Logger:
    """Configure and return the application rotating file logger + GUI queue handler."""
    cfg = config or load_config()
    logger = logging.getLogger(_LOGGER_NAME)
    level = getattr(logging, cfg.app_log_level, logging.INFO)
    logger.setLevel(level)

    if not logger.handlers:
        cfg.log_file.parent.mkdir(parents=True, exist_ok=True)

        file_handler = RotatingFileHandler(
            filename=str(cfg.log_file),
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
        )
        logger.addHandler(file_handler)

        queue_handler = StatusQueueHandler(_STATUS_QUEUE)
        queue_handler.setLevel(logging.INFO)
        queue_handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(queue_handler)

    return logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """Return the root studio logger or a child logger."""
    root = setup_logger()
    if name:
        return root.getChild(name)
    return root
