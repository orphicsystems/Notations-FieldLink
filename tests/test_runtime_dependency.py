"""Exercise this adapter through the single shared offline queue implementation."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from notation_link.outbox import Outbox
from notation_fieldlink import ingest

ROOT = Path(__file__).resolve().parents[1]
AT = "2026-10-05T12:00:00Z"


class SharedRuntimeTests(unittest.TestCase):
    def test_offline_queue_retains_original_capture_and_unknown_declarations(self):
        capture = ingest(ROOT / "examples/field_manifest.json")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.sqlite"
            box = Outbox(path)
            item = box.enqueue(capture, idempotency_key="synthetic-capture", enqueued_at=AT)
            retained = Outbox(path, create=False).delivery(item["delivery_id"])
            self.assertEqual(retained["capture"], capture)
            self.assertEqual(retained["runtime_declaration"]["verification"], "UNVERIFIED")
            self.assertIsNone(retained["runtime_declaration"]["device"]["device_id"])
            self.assertFalse(retained["capture"]["states"]["physical_hardware_verified"])
            self.assertEqual(box.status(item["delivery_id"])["state"], "queued")

    def test_idempotency_rejects_changed_evidence_without_duplicate_queue(self):
        capture = ingest(ROOT / "examples/field_manifest.json")
        with tempfile.TemporaryDirectory() as directory:
            box = Outbox(Path(directory) / "outbox.sqlite")
            first = box.enqueue(capture, idempotency_key="same-key", enqueued_at=AT)
            self.assertEqual(box.enqueue(capture, idempotency_key="same-key", enqueued_at=AT), first)
            changed = deepcopy(capture)
            changed["capture_id"] = "different-occurrence"
            with self.assertRaises(ValueError):
                box.enqueue(changed, idempotency_key="same-key", enqueued_at=AT)
            self.assertEqual(len(box.status()), 1)
            self.assertEqual(box.delivery(first["delivery_id"])["capture"], capture)
