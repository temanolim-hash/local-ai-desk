import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.regulatory_collector import CollectionError, collect_url, discover_publications
from backend.regulatory_repository import RegulatoryRepository


class FakeHeaders(dict):
    def get_content_type(self):
        return self.get("Content-Type", "application/octet-stream").split(";", 1)[0]


class FakeResponse:
    def __init__(self, body, url, content_type="text/html; charset=utf-8"):
        self.body = body
        self.url = url
        self.headers = FakeHeaders({"Content-Type": content_type, "Content-Length": str(len(body))})

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def geturl(self):
        return self.url

    def read(self, size=-1):
        if not self.body:
            return b""
        if size < 0:
            size = len(self.body)
        result, self.body = self.body[:size], self.body[size:]
        return result


class FakeOpener:
    def __init__(self, response):
        self.response = response

    def open(self, request, timeout=0):
        return self.response


class RegulatoryCollectorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = RegulatoryRepository(Path(tmp.name) / "regulatory")
        self.source = self.repo.add_source(
            "ФНС России",
            "https://www.nalog.gov.ru/rn77/related_activities/el_doc/el_bus_entities/approved_formats/",
        )

    @patch("backend.regulatory_collector.socket.getaddrinfo")
    @patch("backend.regulatory_collector.urllib.request.build_opener")
    def test_manual_html_collection_saves_original_and_extracts_text(self, build_opener, getaddrinfo):
        getaddrinfo.return_value = [(None, None, None, None, ("8.8.8.8", 443))]
        body = b"<html><head><title>Formats list</title></head><body><h1>UPD</h1><script>ignore()</script><p>Official text</p></body></html>"
        build_opener.return_value = FakeOpener(FakeResponse(body, "https://www.nalog.gov.ru/docs/page.html"))
        document = collect_url(self.repo, self.source["source_id"], "https://www.nalog.gov.ru/docs/page.html")
        self.assertEqual(document["status"], "pending_review")
        self.assertEqual(document["title"], "Formats list")
        self.assertIn("Official text", self.repo.list_versions(document["document_id"])[0]["extracted_text"])
        self.assertNotIn("ignore()", self.repo.list_versions(document["document_id"])[0]["extracted_text"])
        self.assertEqual(self.repo.read_original(document["document_id"]), body)

    @patch("backend.regulatory_collector.socket.getaddrinfo")
    @patch("backend.regulatory_collector.urllib.request.build_opener")
    def test_discovers_only_same_source_host_from_sitemap(self, build_opener, getaddrinfo):
        getaddrinfo.return_value = [(None, None, None, None, ("8.8.8.8", 443))]
        xml = b"""<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://www.nalog.gov.ru/docs/a.pdf</loc></url><url><loc>https://evil.example/steal</loc></url><url><loc>https://www.nalog.gov.ru/docs/b.pdf</loc></url></urlset>"""
        build_opener.return_value = FakeOpener(FakeResponse(xml, "https://www.nalog.gov.ru/sitemap.xml", "application/xml"))
        candidates = discover_publications(self.repo, self.source["source_id"], "https://www.nalog.gov.ru/sitemap.xml")
        self.assertEqual([item["url"] for item in candidates], ["https://www.nalog.gov.ru/docs/a.pdf", "https://www.nalog.gov.ru/docs/b.pdf"])

    @patch("backend.regulatory_collector.socket.getaddrinfo")
    @patch("backend.regulatory_collector.urllib.request.build_opener")
    def test_discovers_atom_links(self, build_opener, getaddrinfo):
        getaddrinfo.return_value = [(None, None, None, None, ("8.8.8.8", 443))]
        xml = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Act</title><link href="https://www.nalog.gov.ru/act/1"/></entry></feed>'
        build_opener.return_value = FakeOpener(FakeResponse(xml, "https://www.nalog.gov.ru/feed.xml", "application/atom+xml"))
        candidates = discover_publications(self.repo, self.source["source_id"], "https://www.nalog.gov.ru/feed.xml")
        self.assertEqual(candidates[0]["url"], "https://www.nalog.gov.ru/act/1")

    def test_rejects_non_https_and_foreign_host_before_network(self):
        with self.assertRaises(CollectionError):
            collect_url(self.repo, self.source["source_id"], "http://www.nalog.gov.ru/file.pdf")
        with self.assertRaises(CollectionError):
            collect_url(self.repo, self.source["source_id"], "https://example.com/file.pdf")

    @patch("backend.regulatory_collector.socket.getaddrinfo")
    def test_rejects_private_ip(self, getaddrinfo):
        getaddrinfo.return_value = [(None, None, None, None, ("127.0.0.1", 443))]
        with self.assertRaises(CollectionError):
            collect_url(self.repo, self.source["source_id"], "https://www.nalog.gov.ru/file.pdf")

    def test_disabled_source_cannot_be_collected(self):
        self.repo.add_source("Disabled", "https://example.gov", enabled=False)
        disabled = self.repo.list_sources()[-1]
        with self.assertRaises(CollectionError):
            collect_url(self.repo, disabled["source_id"], "https://example.gov/doc.pdf")


if __name__ == "__main__":
    unittest.main()
