import base64
from copy import deepcopy
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from notation_link.io import MAX_RAW_BYTES, json_bytes, parse_json
from notation_fieldlink import ingest, validate
from notation_fieldlink.cli import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


class FieldLinkTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for path in EXAMPLES.iterdir():
            shutil.copyfile(path, self.root / path.name)
        self.path = self.root / "field_manifest.json"
        self.manifest = json.loads(self.path.read_text())
        self.capture = ingest(self.path)

    def ingest_changed(self, edit):
        value = deepcopy(self.manifest)
        edit(value)
        self.path.write_text(json.dumps(value, allow_nan=True))
        return ingest(self.path)

    def assert_refused(self, edit):
        with self.assertRaises(ValueError):
            self.ingest_changed(edit)

    def test_exact_original_manifest_and_supporting_bytes(self):
        for retained in self.capture["sources"]:
            self.assertEqual(base64.b64decode(retained["bytes_b64"]),
                             (self.root / retained["filename"]).read_bytes())
        self.assertEqual(validate(parse_json(json_bytes(self.capture))), self.capture)

    def test_declared_source_kind_and_unknowns_remain_unknown(self):
        self.assertEqual(self.capture["context"]["source_kind"], "simulated")
        for key in ("procedure", "calibration", "uncertainty"):
            self.assertIsNone(self.capture["context"][key])
        second = self.capture["observations"][1]
        self.assertIsNone(second["altitude"])
        for key in ("satellites", "hdop", "reported_horizontal_accuracy_m", "correction_age_s"):
            self.assertIsNone(second["receiver_quality"][key])

    def test_axis_order_and_units_are_preserved_without_conversion(self):
        def edit(m):
            m["observations"][0]["coordinates"] = [120.2, 40.1]
            m["observations"][0]["crs"]["axis_order"] = ["longitude", "latitude"]
        result = self.ingest_changed(edit)
        self.assertEqual(result["observations"][0]["coordinates"], [120.2, 40.1])
        self.assertEqual(result["observations"][0]["crs"]["axis_order"], ["longitude", "latitude"])
        self.assertEqual(result["observations"][2]["value"], 1250)
        self.assertEqual(result["observations"][2]["unit"], "mm")

    def test_declared_projected_coordinates_are_not_crs_lookup(self):
        def edit(m):
            m["observations"][0].update(coordinates=[123.5, -456.5], crs={"id":"local:synthetic-grid", "axis_order":["easting", "northing"], "horizontal_unit":"m"})
        result = self.ingest_changed(edit)
        self.assertEqual(result["observations"][0]["coordinates"], [123.5, -456.5])
        self.assertEqual(result["observations"][0]["crs"]["id"], "local:synthetic-grid")

    def test_height_reference_vertical_crs_and_geoid_are_declarations(self):
        for reference, crs, geoid in (("ellipsoidal", None, None), ("orthometric", "local:synthetic-vertical", "synthetic-geoid"), ("unknown", None, None)):
            with self.subTest(reference=reference):
                height = {"value":-2.5, "unit":"m", "reference":reference, "vertical_crs":crs, "geoid_model":geoid}
                result = self.ingest_changed(lambda m: m["observations"][0].update(altitude=height))
                self.assertEqual(result["observations"][0]["altitude"], height)

    def test_native_receiver_time_is_separate_from_acquisition_timestamp(self):
        first = self.capture["observations"][0]
        self.assertEqual(first["source_time"], {"value":"GPS-week:2399;seconds:388818", "scale":"GPS"})
        self.assertEqual(first["observed_at"], "2026-01-01T12:00:00+00:00")
        self.assertEqual(self.capture["context"]["clock"]["time_scale"], "UTC")
        self.assertEqual(self.capture["captured_at"], "2026-01-01T12:01:00Z")

    def test_quality_metrics_are_retained_without_qualification(self):
        quality = {"fix_type":"rtk_fixed_declared", "satellites":12, "hdop":0.6, "reported_horizontal_accuracy_m":0.02, "correction_age_s":0.5}
        result = self.ingest_changed(lambda m: m["observations"][0].update(receiver_quality=quality))
        self.assertEqual(result["observations"][0]["receiver_quality"], quality)
        self.assertFalse(result["states"]["procedure_qualified"])
        self.assertIsNone(result["context"]["uncertainty"])

    def test_independent_offline_states(self):
        self.assertEqual(self.capture["states"], {"connected":False, "data_available":True, "procedure_qualified":False, "physical_hardware_verified":False})
        self.assertEqual(self.capture["authority"], "acquisition_record_only")
        for field in self.capture["states"]:
            changed = deepcopy(self.capture)
            changed["states"][field] = not changed["states"][field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(changed)

    def test_retention_without_observations_has_no_data_available(self):
        result = self.ingest_changed(lambda m: m.update(observations=[]))
        self.assertFalse(result["states"]["data_available"])
        self.assertEqual(len(result["sources"]), 4)

    def test_observation_metadata_and_context_must_match_original(self):
        edits = [lambda c: c["observations"][0]["coordinates"].__setitem__(0, 1.5),
                 lambda c: c["observations"][0]["crs"].update(id="other"),
                 lambda c: c["context"].update(calibration={"status":"declared"}),
                 lambda c: c.update(capture_id="other"),
                 lambda c: c.update(captured_at="2026-01-01T12:00:00Z")]
        for edit in edits:
            changed = deepcopy(self.capture)
            edit(changed)
            with self.assertRaises(ValueError):
                validate(changed)

    def test_missing_added_or_mismatched_sources_refuse(self):
        edits = [lambda c: c["sources"].pop(0),
                 lambda c: c["sources"].append({**c["sources"][1], "source_id":"extra"}),
                 lambda c: c["sources"][1].update(role="measurement_recording"),
                 lambda c: c["sources"][1].update(media_type="application/json"),
                 lambda c: c["sources"][1].update(filename="other.txt"),
                 lambda c: c["sources"][0].update(role="photograph"),
                 lambda c: c["sources"][0].update(media_type="text/plain")]
        for edit in edits:
            changed = deepcopy(self.capture)
            edit(changed)
            with self.assertRaises(ValueError):
                validate(changed)

    def test_forged_boolean_alias_not_equal_to_numeric_declaration(self):
        changed = deepcopy(self.capture)
        changed["observations"][0]["coordinates"][0] = False
        with self.assertRaises(ValueError):
            validate(changed)

    def test_nonfinite_boolean_and_huge_coordinates_refuse(self):
        for number in (True, False, float("nan"), float("inf"), -float("inf"), 10**400, "0", None):
            with self.subTest(number=str(number)[:20]):
                self.assert_refused(lambda m: m["observations"][0]["coordinates"].__setitem__(0, number))

    def test_coordinate_angular_ranges_follow_declared_axis_order(self):
        for coordinates in ([91, 0], [-91, 0], [0, 181], [0, -181]):
            self.assert_refused(lambda m: m["observations"][0].update(coordinates=coordinates))
        for coordinates in ([90,180], [-90,-180]):
            result = self.ingest_changed(lambda m: m["observations"][0].update(coordinates=coordinates))
            self.assertEqual(result["observations"][0]["coordinates"], coordinates)

    def test_invalid_crs_axes_and_units_refuse_with_value_error(self):
        for axes in (None, "latitude,longitude", [], ["latitude"], ["x","x"], [[], "x"], [True,"x"], ["", "x"]):
            self.assert_refused(lambda m: m["observations"][0]["crs"].update(axis_order=axes))
        for unit in ("feet", "rad", None, [], True):
            self.assert_refused(lambda m: m["observations"][0]["crs"].update(horizontal_unit=unit))
        for coordinates in (None, {}, [0], [0,0,0]):
            self.assert_refused(lambda m: m["observations"][0].update(coordinates=coordinates))
        self.assert_refused(lambda m: m["observations"][0]["crs"].update(id=""))

    def test_invalid_altitude_or_implicit_geoid_refuses(self):
        for key, value in (("value",True), ("value",10**400), ("unit","ft"), ("reference",[]), ("reference","sea-level"), ("geoid_model","model"), ("vertical_crs", False)):
            self.assert_refused(lambda m: m["observations"][0]["altitude"].update({key:value}))
        self.assert_refused(lambda m: m["observations"][0].update(altitude={"value":12}))

    def test_invalid_receiver_quality_refuses(self):
        for value in (True, -1, 1025, 1.5, "12"):
            self.assert_refused(lambda m: m["observations"][0]["receiver_quality"].update(satellites=value))
        for key in ("hdop", "reported_horizontal_accuracy_m", "correction_age_s"):
            for value in (-0.1, True, float("nan"), 10**400):
                self.assert_refused(lambda m: m["observations"][0]["receiver_quality"].update({key:value}))
        self.assert_refused(lambda m: m["observations"][0]["receiver_quality"].update(fix_type=None))

    def test_invalid_distance_and_unit_refuse(self):
        for value in (True, -1, None, "1250", float("inf"), 10**400):
            self.assert_refused(lambda m: m["observations"][2].update(value=value))
        for unit in ("ft", "unknown", [], True):
            self.assert_refused(lambda m: m["observations"][2].update(unit=unit))
        self.assert_refused(lambda m: m["observations"][2].update(to_asset_point=""))

    def test_photo_is_opaque_but_role_and_media_are_required(self):
        result = self.capture["sources"][3]
        self.assertEqual(result["media_type"], "image/x-portable-pixmap")
        self.assertNotIn("image_analysis", self.capture)
        self.assert_refused(lambda m: m["sources"][2].update(media_type="text/plain"))
        self.assert_refused(lambda m: m["sources"][2].update(role="receiver_recording"))
        self.assert_refused(lambda m: m["observations"][3].update(caption=""))

    def test_unknown_and_missing_fields_refuse(self):
        self.assert_refused(lambda m: m.update(transform_to="EPSG:3857"))
        self.assert_refused(lambda m: m["observations"][0].update(accuracy_verified=True))
        self.assert_refused(lambda m: m["observations"][0].pop("source_time"))
        self.assert_refused(lambda m: m["sources"][0].update(derived=True))
        self.assert_refused(lambda m: m["observations"][0].update(kind="boundary"))

    def test_malformed_object_types_refuse_with_value_error(self):
        for key in ("context", "sources", "observations"):
            for value in (True, 1, "x", None):
                self.assert_refused(lambda m: m.update({key:value}))
        for key in ("instrument", "clock", "spatial_asset"):
            self.assert_refused(lambda m: m["context"].update({key:[]}))
        for key in ("procedure", "calibration", "uncertainty", "source_kind"):
            self.assert_refused(lambda m: m["context"].update({key:[]}))
        for key in ("product", "context"):
            changed = deepcopy(self.capture)
            changed[key] = []
            with self.assertRaises(ValueError):
                validate(changed)
        self.assert_refused(lambda m: m["observations"].__setitem__(0, []))
        self.assert_refused(lambda m: m["sources"].__setitem__(0, []))

    def test_missing_duplicate_or_reserved_identity_refuses(self):
        edits = [lambda m: m["sources"][0].update(source_id="manifest"),
                 lambda m: m["sources"][1].update(source_id="receiver"),
                 lambda m: m["sources"][1].update(path="receiver.txt"),
                 lambda m: m["observations"][0].update(source_id="absent"),
                 lambda m: m["observations"][0].update(source_id="distance"),
                 lambda m: m["observations"][1].update(observation_id="position-a"),
                 lambda m: m["context"]["spatial_asset"].pop("id")]
        for edit in edits:
            self.assert_refused(edit)

    def test_clock_mismatch_naive_time_and_missing_scale_refuse(self):
        edits = [lambda m: m.update(captured_at="2026-01-01T12:00:00"),
                 lambda m: m["observations"][0].update(observed_at="2026-01-01"),
                 lambda m: m["observations"][0].update(clock_id="receiver-clock"),
                 lambda m: m["context"]["clock"].pop("time_scale"),
                 lambda m: m["observations"][0]["source_time"].update(scale=""),
                 lambda m: m["observations"][0]["source_time"].update(value=None)]
        for edit in edits:
            self.assert_refused(edit)

    def test_path_escape_aliases_and_nonportable_paths_refuse(self):
        for path in ("../secret", "/etc/passwd", "a/../receiver.txt", "./receiver.txt", "a//b", "a/./b", "a\\b", "C:receiver.txt", "a\x00b", ""):
            with self.subTest(path=path):
                self.assert_refused(lambda m: m["sources"][0].update(path=path))

    def test_inspect_rejects_manifest_path_escape_without_filesystem_access(self):
        changed = deepcopy(self.capture)
        manifest = deepcopy(self.manifest)
        manifest["sources"][0]["path"] = "../receiver.txt"
        raw = json_bytes(manifest)
        changed["sources"][0].update(bytes_b64=base64.b64encode(raw).decode(), byte_count=len(raw))
        changed["sources"][1]["filename"] = "../receiver.txt"
        with self.assertRaises(ValueError):
            validate(changed)

    def test_symlink_file_directory_and_manifest_refuse(self):
        alias = self.root / "alias.txt"
        try:
            alias.symlink_to(self.root / "receiver.txt")
        except OSError:
            self.skipTest("Symlinks not available")
        self.assert_refused(lambda m: m["sources"][0].update(path="alias.txt"))
        (self.root / "alias-dir").symlink_to(self.root, target_is_directory=True)
        self.assert_refused(lambda m: m["sources"][0].update(path="alias-dir/receiver.txt"))
        manifest_alias = self.root / "manifest-alias.json"
        manifest_alias.symlink_to(self.path)
        with self.assertRaises(ValueError):
            ingest(manifest_alias)

    def test_empty_large_and_directory_sources_refuse(self):
        for raw in (b"", b"x" * (MAX_RAW_BYTES + 1)):
            (self.root / "receiver.txt").write_bytes(raw)
            with self.assertRaises(ValueError):
                ingest(self.path)
        (self.root / "receiver.txt").unlink()
        (self.root / "receiver.txt").mkdir()
        with self.assertRaises((ValueError, OSError)):
            ingest(self.path)

    def test_total_source_limit_and_count_refuse(self):
        for name in ("receiver.txt", "distance.txt", "synthetic-image.ppm"):
            (self.root / name).write_bytes(b"x" * MAX_RAW_BYTES)
        for name in ("extra1", "extra2"):
            (self.root / name).write_bytes(b"x" * MAX_RAW_BYTES)
        def edit(m):
            for name in ("extra1", "extra2"):
                m["sources"].append({"source_id":name,"path":name,"media_type":"text/plain","role":"receiver_recording"})
        self.assert_refused(edit)
        self.assert_refused(lambda m: m.update(sources=[]))
        self.assert_refused(lambda m: m.update(sources=m["sources"] * 11))
        self.assert_refused(lambda m: m.update(observations=m["observations"] * 2501))

    def test_malformed_json_duplicate_keys_nonfinite_and_bad_utf8_refuse(self):
        for raw in (b"{", b"[]", b"null", b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}', b"\xff", b""):
            self.path.write_bytes(raw)
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                ingest(self.path)

    def test_bad_base64_boolean_byte_count_and_authority_refuse(self):
        edits = [lambda c: c["sources"][1].update(bytes_b64="?"),
                 lambda c: c["sources"][1].update(byte_count=True),
                 lambda c: c.update(authority="boundary_certified"),
                 lambda c: c["adapter"].update(version="999"),
                 lambda c: c["sources"].append(deepcopy(c["sources"][1]))]
        for edit in edits:
            changed = deepcopy(self.capture)
            edit(changed)
            with self.assertRaises(ValueError):
                validate(changed)

    def test_cli_ingest_inspect_and_create_only_output(self):
        output = self.root / "output/capture.json"
        args = ["ingest", str(self.path), "--output", str(output)]
        with patch("sys.stdout", new_callable=io.StringIO) as stdout:
            self.assertEqual(main(args), 0)
            self.assertEqual(json.loads(stdout.getvalue())["status"], "recorded")
        original = output.read_bytes()
        with patch("sys.stdout", new_callable=io.StringIO) as stdout:
            self.assertEqual(main(["inspect", str(output)]), 0)
            self.assertEqual(json.loads(stdout.getvalue())["observation_count"], 4)
        with patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(main(args), 2)
        self.assertEqual(output.read_bytes(), original)

    def test_cli_refusals_leave_no_output(self):
        self.path.write_bytes(b'{"malformed":NaN}')
        output = self.root / "capture.json"
        with patch("sys.stdout", new_callable=io.StringIO) as stdout:
            self.assertEqual(main(["ingest", str(self.path), "--output", str(output)]), 2)
            self.assertEqual(json.loads(stdout.getvalue())["status"], "refused")
        self.assertFalse(output.exists())

    def test_optional_net_missing_refuses_without_fake_receipt(self):
        capture_file = self.root / "capture.json"
        capture_file.write_bytes(json_bytes(self.capture))
        output = self.root / "retained.json"
        with patch.dict(sys.modules, {"ciw":None, "ciw.control_contracts":None, "ciw.data_sources":None}), patch("sys.stdout", new_callable=io.StringIO) as stdout:
            self.assertEqual(main(["net-export", str(capture_file), "--dataset-id", "synthetic-field", "--recorded-at", "2026-01-01T12:02:00Z", "--output", str(output)]), 2)
            self.assertIn("optional and unavailable", json.loads(stdout.getvalue())["reason"])
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
