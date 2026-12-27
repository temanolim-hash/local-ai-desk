import logging
import os
from contextlib import contextmanager
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from app_logging import (
    LOG_RETENTION_DAYS,
    configure_logging,
)


def remove_app_logging_handlers():
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        if hasattr(handler, "_assistant_log_path"):
            root_logger.removeHandler(handler)
            handler.close()


@contextmanager
def managed_temporary_directory():
    with tempfile.TemporaryDirectory() as directory:
        try:
            yield directory
        finally:
            remove_app_logging_handlers()


class AppLoggingTests(unittest.TestCase):
    def test_writes_timestamped_records_to_application_log(self):
        with managed_temporary_directory() as directory:
            root = Path(directory)
            log_path = configure_logging(root)
            logger = logging.getLogger("local_assistant.test")
            logger.error("test diagnostic entry")

            content = log_path.read_text(encoding="utf-8")

        self.assertEqual(log_path.parent, root / "logs")
        self.assertRegex(content, r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")
        self.assertIn("| ERROR | local_assistant.test | test diagnostic entry", content)

    def test_removes_logs_older_than_retention_period(self):
        with managed_temporary_directory() as directory:
            log_directory = Path(directory) / "logs"
            log_directory.mkdir()
            log_path = log_directory / "assistant.log"
            old_backup = log_directory / "assistant.log.1"
            recent_backup = log_directory / "assistant.log.2"
            log_path.write_text("expired current log", encoding="utf-8")
            old_backup.write_text("expired backup", encoding="utf-8")
            recent_backup.write_text("recent backup", encoding="utf-8")
            now = time.time()
            expired_time = now - (LOG_RETENTION_DAYS + 1) * 24 * 60 * 60
            os.utime(log_path, (expired_time, expired_time))
            os.utime(old_backup, (expired_time, expired_time))
            os.utime(recent_backup, (now, now))

            active_log = configure_logging(Path(directory))

            self.assertEqual(active_log, log_path)
            self.assertNotIn("expired current log", log_path.read_text(encoding="utf-8"))
            self.assertFalse(old_backup.exists())
            self.assertTrue(recent_backup.exists())

    def test_size_rotation_keeps_only_configured_number_of_bounded_files(self):
        with managed_temporary_directory() as directory:
            with (
                patch("app_logging.MAX_LOG_BYTES", 100),
                patch("app_logging.LOG_BACKUP_COUNT", 2),
            ):
                log_path = configure_logging(Path(directory))
            logger = logging.getLogger("local_assistant.rotation_test")
            for index in range(20):
                logger.info("record-%s %s", index, "x" * 25)
            for handler in logging.getLogger().handlers:
                if getattr(handler, "_assistant_log_path", None):
                    handler.flush()

            log_files = list(log_path.parent.glob("assistant.log*"))

            self.assertLessEqual(len(log_files), 3)
            self.assertTrue(all(path.stat().st_size <= 100 for path in log_files))


if __name__ == "__main__":
    unittest.main()
