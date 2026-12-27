import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.regulatory_monitor import RegulatoryMonitor
from backend.regulatory_repository import RegulatoryRepository


class RegulatoryMonitorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = RegulatoryRepository(Path(temp.name) / "regulatory")
        self.source = self.repo.add_source("Test source", "https://example.gov/")
        self.monitor = RegulatoryMonitor(self.repo)

    @patch("backend.regulatory_collector.socket.getaddrinfo")
    def test_configure_persists_feed_and_interval(self, dns):
        dns.return_value = [(None, None, None, None, ("8.8.8.8", 443))]
        config = self.monitor.configure(self.source["source_id"], "https://example.gov/feed.xml", 3600)
        self.assertEqual(config["feed_url"], "https://example.gov/feed.xml")
        self.assertEqual(config["interval_seconds"], 3600)
        self.assertTrue(config["enabled"])

    @patch("backend.regulatory_collector.socket.getaddrinfo")
    def test_rejects_foreign_host_and_too_short_interval(self, dns):
        dns.return_value = [(None, None, None, None, ("8.8.8.8", 443))]
        with self.assertRaises(ValueError):
            self.monitor.configure(self.source["source_id"], "https://other.example/feed.xml", 3600)
        with self.assertRaises(ValueError):
            self.monitor.configure(self.source["source_id"], "https://example.gov/feed.xml", 60)

    @patch("backend.regulatory_monitor.collect_url")
    @patch("backend.regulatory_monitor.discover_publications")
    def test_run_once_collects_new_items_and_records_event(self, discover, collect):
        self.monitor.configure = lambda *args, **kwargs: None
        with patch.object(self.monitor, "list_configs", return_value=[{
            "source_id": self.source["source_id"], "feed_url": "https://example.gov/feed.xml",
            "interval_seconds": 3600, "enabled": 1, "source_enabled": 1, "last_checked_at": None,
        }]):
            discover.return_value = [{"url": "https://example.gov/doc.pdf", "title": "Act"}]
            collect.return_value = {"document_id": "doc-id"}
            result = self.monitor.run_once()
        self.assertEqual(result["new_documents"], 1)
        events = self.monitor.events()
        self.assertEqual(events[0]["document_id"], "doc-id")
        self.assertEqual(events[0]["status"], "pending_review")

    @patch("backend.regulatory_monitor.discover_publications")
    def test_repeated_discovery_does_not_duplicate_notifications(self, discover):
        config = {"source_id": self.source["source_id"], "feed_url": "https://example.gov/feed.xml",
                  "interval_seconds": 3600, "enabled": 1, "source_enabled": 1, "last_checked_at": None}
        with patch.object(self.monitor, "list_configs", return_value=[config]):
            discover.return_value = [{"url": "https://example.gov/doc.pdf", "title": "Act"}]
            with patch("backend.regulatory_monitor.collect_url", return_value={"document_id": "id"}):
                self.monitor.run_once()
                self.monitor.run_once()
        self.assertEqual(len([e for e in self.monitor.events() if e["status"] == "pending_review"]), 1)


if __name__ == "__main__":
    unittest.main()
