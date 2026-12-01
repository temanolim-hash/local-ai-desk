import logging
from pathlib import Path
import tempfile
import unittest

from app_logging import configure_logging


class AppLoggingTests(unittest.TestCase):
    def test_writes_timestamped_records_to_application_log(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            log_path = configure_logging(root)
            logger = logging.getLogger("local_assistant.test")
            logger.error("test diagnostic entry")

            content = log_path.read_text(encoding="utf-8")
            root_logger = logging.getLogger()
            for handler in root_logger.handlers[:]:
                if hasattr(handler, "_assistant_log_path"):
                    root_logger.removeHandler(handler)
                    handler.close()

        self.assertEqual(log_path.parent, root / "logs")
        self.assertRegex(content, r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")
        self.assertIn("| ERROR | local_assistant.test | test diagnostic entry", content)


if __name__ == "__main__":
    unittest.main()
