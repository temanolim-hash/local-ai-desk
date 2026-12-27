import hashlib
import tempfile
import unittest
from pathlib import Path
from backend.regulatory_repository import DOCUMENT_STATUSES, RegulatoryRepository


class RegulatoryRepositoryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo=RegulatoryRepository(Path(tmp.name)/"regulatory")
        self.source=self.repo.add_source("Official portal","https://example.gov/docs",
                                         source_type="official",check_interval_seconds=3600)

    def test_source_registration_validation_and_timestamp(self):
        self.assertEqual(self.repo.list_sources(enabled_only=True)[0]["name"],"Official portal")
        with self.assertRaises(ValueError): self.repo.add_source("bad","file:///etc/passwd")
        with self.assertRaises(ValueError): self.repo.add_source("dup","https://example.gov/docs")
        with self.assertRaises(ValueError): self.repo.add_source("fast","https://other.gov",check_interval_seconds=1)
        self.repo.mark_source_checked(self.source["source_id"])
        self.assertIsNotNone(self.repo.get_source(self.source["source_id"])["last_checked_at"])

    def test_new_document_pending_review_original_and_hash(self):
        data=b"%PDF-1.7 order"
        doc=self.repo.save_document(source_id=self.source["source_id"],external_id="42",
          title="Order 42",document_type="order",issuer="Agency",document_number="42",
          source_url="https://example.gov/order/42",original=data,original_filename="order.pdf",
          extracted_text="body")
        self.assertEqual(doc["status"],"pending_review")
        self.assertEqual(doc["version_number"],1)
        self.assertEqual(doc["content_hash"],hashlib.sha256(data).hexdigest())
        self.assertEqual(self.repo.read_original(doc["document_id"]),data)
        self.assertEqual(self.repo.list_documents(status="pending_review")[0]["title"],"Order 42")

    def test_unchanged_content_is_not_duplicated(self):
        args=dict(source_id=self.source["source_id"],external_id="x",title="X",
          source_url="https://example.gov/x",original=b"same",original_filename="x.txt")
        one=self.repo.save_document(**args); two=self.repo.save_document(**args)
        self.assertEqual(one["document_id"],two["document_id"])
        self.assertEqual(len(self.repo.list_versions(one["document_id"])),1)

    def test_changed_content_keeps_old_version_and_requires_review(self):
        args=dict(source_id=self.source["source_id"],external_id="y",title="Y",
          source_url="https://example.gov/y",original_filename="y.xml")
        one=self.repo.save_document(**args,original=b"<v>1</v>")
        self.repo.set_document_status(one["document_id"],"verified",reviewer="operator")
        two=self.repo.save_document(**args,original=b"<v>2</v>")
        self.assertEqual([v["version_number"] for v in self.repo.list_versions(one["document_id"])],[1,2])
        self.assertEqual(self.repo.read_original(one["document_id"],1),b"<v>1</v>")
        self.assertEqual(two["status"],"pending_review")

    def test_version_comparison_reports_added_and_removed_lines(self):
        args=dict(source_id=self.source["source_id"],external_id="diff-1",title="Diff test",
          source_url="https://example.gov/diff",original_filename="diff.txt")
        one=self.repo.save_document(**args,original=b"v1",extracted_text="line one\nold clause\nkeep")
        self.repo.save_document(**args,original=b"v2",extracted_text="line one\nnew clause\nkeep\nadded")
        comparisons=self.repo.compare_versions(one["document_id"])
        self.assertEqual(len(comparisons),1)
        diff=comparisons[0]
        self.assertEqual((diff["from_version"],diff["to_version"]),(1,2))
        self.assertEqual(diff["added_lines"],2)
        self.assertEqual(diff["removed_lines"],1)
        self.assertIn("+new clause",diff["diff"])
        self.assertIn("-old clause",diff["diff"])

    def test_first_version_has_no_comparison(self):
        doc=self.repo.save_document(source_id=self.source["source_id"],title="First",
          source_url="https://example.gov/first",original=b"v1",original_filename="first.txt")
        self.assertEqual(self.repo.compare_versions(doc["document_id"]),[])

    def test_review_requires_reviewer_and_writes_audit(self):
        doc=self.repo.save_document(source_id=self.source["source_id"],title="Schema",
          source_url="https://example.gov/schema.xsd",original=b"<schema/>",
          original_filename="schema.xsd",document_type="xsd")
        with self.assertRaises(ValueError):
            self.repo.set_document_status(doc["document_id"],"verified",reviewer=" ")
        self.repo.set_document_status(doc["document_id"],"verified",reviewer="operator",note="checked")
        events=self.repo.audit_events(entity_id=doc["document_id"])
        self.assertTrue(any(e["action"]=="status_changed" for e in events))
        self.assertEqual(DOCUMENT_STATUSES,{"discovered","pending_review","verified","in_force","repealed","attention_required"})

    def test_input_validation(self):
        with self.assertRaises(ValueError):
            self.repo.save_document(source_id=self.source["source_id"],title=" ",
              source_url="https://example.gov/x",original=b"x",original_filename="x.txt")
        with self.assertRaises(ValueError):
            self.repo.save_document(source_id=self.source["source_id"],title="X",
              source_url="https://example.gov/x",original=b"",original_filename="x.txt")
        with self.assertRaises(KeyError): self.repo.mark_source_checked("missing")


if __name__=="__main__": unittest.main()
