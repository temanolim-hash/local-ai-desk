"""Shared rotating file logging for launcher and assistant diagnostics."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import time


APP_LOGGER_NAME = "local_assistant"
LOG_FILENAME = "assistant.log"
MAX_LOG_BYTES = 5 * 1024 * 1024
LOG_BACKUP_COUNT = 5
LOG_RETENTION_DAYS = 90


def _prune_expired_logs(log_directory: Path, *, now: float | None = None) -> None:
    cutoff = (time.time() if now is None else now) - LOG_RETENTION_DAYS * 24 * 60 * 60
    log_path = log_directory / LOG_FILENAME
    for path in (log_path, *log_directory.glob(f"{LOG_FILENAME}.[0-9]*")):
        if path == log_path or path.name.removeprefix(f"{LOG_FILENAME}.").isdigit():
            try:
                modified_at = path.stat().st_mtime
            except FileNotFoundError:
                continue
            if modified_at < cutoff:
                path.unlink()


def configure_logging(application_root: Path) -> Path:
    """Configure one shared UTF-8 log file under the writable app directory."""
    log_directory = application_root / "logs"
    log_directory.mkdir(parents=True, exist_ok=True)
    log_path = log_directory / LOG_FILENAME
    app_logger = logging.getLogger(APP_LOGGER_NAME)
    app_logger.setLevel(logging.INFO)
    app_logger.propagate = True
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    resolved_path = str(log_path.resolve())
    for handler in root_logger.handlers[:]:
        if hasattr(handler, "_assistant_log_path"):
            root_logger.removeHandler(handler)
            handler.close()

    _prune_expired_logs(log_directory)
    handler = RotatingFileHandler(
        log_path,
        maxBytes=MAX_LOG_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    setattr(handler, "_assistant_log_path", resolved_path)
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root_logger.addHandler(handler)
    app_logger.info("Диагностический журнал запущен: %s", log_path)
    return log_path
