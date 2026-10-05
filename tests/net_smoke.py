"""Explicit optional smoke check against an independently available real NET build.

Run: python tests/net_smoke.py
The required NET interface is documented in docs/net-handoff.md.
This is not collected by the offline unittest suite and does not use a double.
"""
import json
from pathlib import Path

from ciw.control_contracts import validate_artifact
from ciw.data_sources import descriptor, native_record
from notation_link.io import json_bytes
from notation_link.net import retain_capture
from notation_fieldlink import ingest


def main():
    root = Path(__file__).resolve().parents[1]
    capture = ingest(root / "examples/field_manifest.json")
    retained = retain_capture(capture, dataset_id="synthetic-field-smoke",
                              recorded_at="2026-01-01T12:02:00Z")
    native = native_record(retained)
    if json_bytes(native["metadata"]["link_capture"]) != json_bytes(capture):
        raise AssertionError("Native NET artifact did not retain the exact capture")
    validate_artifact(native, json_bytes(capture))
    details = descriptor(retained)
    for field, expected in {"integrity":"native_contract_checked",
                            "physical_validation":"not_performed",
                            "state_admission":"not_performed"}.items():
        if details[field] != expected:
            raise AssertionError("Unexpected NET retention boundary: " + field)
    print(json.dumps({"status":"real_net_roundtrip_checked", "descriptor":details}, indent=2))


if __name__ == "__main__":
    main()
