"""Unit tests for PII redaction, synthetic data generation, and DB persistence."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sqlalchemy import func, select

from src.data.synthetic_generator import generate_synthetic_grievances, persist_grievances
from src.data.taxonomy import PLANTED_PATTERNS
from src.db.models import Grievance
from src.db.session import build_engine, create_session_factory, init_db
from src.privacy.redactor import (
    AADHAAR_TOKEN,
    ADDRESS_TOKEN,
    EMAIL_TOKEN,
    ID_TOKEN,
    NAME_TOKEN,
    PHONE_TOKEN,
    contains_unredacted_numeric_pii,
    redact_text,
)


class TestPIIRedactor(unittest.TestCase):
    """Verify phone, Aadhaar, name, and address redaction across EN/HI/Hinglish."""

    def test_phone_numbers_redacted(self) -> None:
        cases = [
            "Call me on +91 98765 43210 regarding water.",
            "Mera number 09876543210 aur landline 0755-2441234 hai.",
            "मोबाइल नंबर ९८७६५४३२१० पर संपर्क करें।",
        ]
        for raw in cases:
            res = redact_text(raw)
            self.assertIn(PHONE_TOKEN, res.redacted_text)
            self.assertGreaterEqual(res.counts["phone"], 1)
            self.assertFalse(contains_unredacted_numeric_pii(res.redacted_text))

    def test_aadhaar_redacted_without_touching_ticket_id(self) -> None:
        raw = "Ticket CM181-2026-000123 Aadhaar 4321 8765 1098 and 9988-7766-5544"
        res = redact_text(raw)
        self.assertIn("CM181-2026-000123", res.redacted_text)
        self.assertEqual(res.counts["aadhaar"], 2)
        self.assertNotIn("4321", res.redacted_text)
        self.assertNotIn("9988", res.redacted_text)
        self.assertIn(AADHAAR_TOKEN, res.redacted_text)

    def test_names_redacted_multilingual(self) -> None:
        en = redact_text("My name is Ramesh Sharma and officer Shri Suresh Verma visited.")
        self.assertIn(NAME_TOKEN, en.redacted_text)
        self.assertNotIn("Ramesh Sharma", en.redacted_text)
        self.assertNotIn("Suresh Verma", en.redacted_text)

        hinglish = redact_text("mera naam Anita Tiwari hai aur S/o Mahesh Dubey")
        self.assertNotIn("Anita Tiwari", hinglish.redacted_text)
        self.assertNotIn("Mahesh Dubey", hinglish.redacted_text)
        self.assertGreaterEqual(hinglish.counts["name"], 2)

        hindi = redact_text("मेरा नाम कविता यादव है, शिकायतकर्ता श्री राजेंद्र पटेल")
        self.assertNotIn("कविता यादव", hindi.redacted_text)
        self.assertNotIn("राजेंद्र पटेल", hindi.redacted_text)
        self.assertGreaterEqual(hindi.counts["name"], 2)

    def test_addresses_redacted_while_preserving_ward_block(self) -> None:
        raw = "H.No. 45, Shivaji Nagar, PIN 462016 in Berasia Block, Bhopal"
        res = redact_text(raw)
        self.assertIn(ADDRESS_TOKEN, res.redacted_text)
        self.assertNotIn("45", res.redacted_text)
        self.assertNotIn("Shivaji Nagar", res.redacted_text)
        self.assertNotIn("462016", res.redacted_text)
        self.assertIn("Berasia Block", res.redacted_text)
        self.assertIn("Bhopal", res.redacted_text)

    def test_email_samagra_lowercase_colony_and_filed_by_redacted(self) -> None:
        raw = (
            "Complaint filed by Ramesh Kumar in shivaji nagar, "
            "Samagra ID 123456789, email ramesh.kumar@example.in, Berasia Block"
        )
        res = redact_text(raw)
        self.assertIn(NAME_TOKEN, res.redacted_text)
        self.assertIn(ADDRESS_TOKEN, res.redacted_text)
        self.assertIn(ID_TOKEN, res.redacted_text)
        self.assertIn(EMAIL_TOKEN, res.redacted_text)
        self.assertNotIn("Ramesh Kumar", res.redacted_text)
        self.assertNotIn("123456789", res.redacted_text)
        self.assertNotIn("ramesh.kumar@example.in", res.redacted_text)
        self.assertIn("Berasia Block", res.redacted_text)
        self.assertFalse(contains_unredacted_numeric_pii(res.redacted_text))

        hi = redact_text("रमेश यादव द्वारा शिकायत दर्ज की गई।")
        self.assertIn(NAME_TOKEN, hi.redacted_text)
        self.assertNotIn("रमेश यादव", hi.redacted_text)

    def test_hash_deterministic(self) -> None:
        r1 = redact_text("Same input text +91 9876543210")
        r2 = redact_text("Same input text +91 9876543210")
        self.assertEqual(r1.inputs_hash, r2.inputs_hash)
        self.assertEqual(len(r1.inputs_hash), 64)


class TestSyntheticDataAndSchema(unittest.TestCase):
    """Verify synthetic generator scale, planted patterns, zero PII leak, and DB storage."""

    def test_generate_20k_and_zero_numeric_pii(self) -> None:
        records = generate_synthetic_grievances(total_count=20000, seed=42)
        self.assertEqual(len(records), 20000)

        planted_ids = {r.planted_pattern_id for r in records if r.planted_pattern_id}
        expected_ids = {p.pattern_id for p in PLANTED_PATTERNS}
        self.assertEqual(planted_ids, expected_ids)

        languages = {r.language for r in records}
        self.assertEqual(languages, {"en", "hi", "hinglish"})

        # Ensure zero unredacted phone/Aadhaar numbers across all 20,000 generated texts
        leaks = [r.id for r in records if contains_unredacted_numeric_pii(r.redacted_text)]
        self.assertEqual(leaks, [])

    def test_sqlite_persistence(self) -> None:
        records = generate_synthetic_grievances(total_count=300, seed=7)
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            engine = build_engine(f"sqlite:///{db_path.as_posix()}")
            init_db(engine)
            SessionLocal = create_session_factory(engine)
            with SessionLocal() as session:
                inserted = persist_grievances(session, records)
                session.commit()
                self.assertEqual(inserted, 300)
                count = session.scalar(select(func.count(Grievance.id)))
                self.assertEqual(count, 300)
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
