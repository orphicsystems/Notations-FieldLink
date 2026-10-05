"""Retain declared field observations and their original supporting files.

Observations are declarations supplied by the caller, not values parsed from the
opaque receiver, distance or image files. Validation cannot establish accuracy.
"""
from __future__ import annotations

import base64
from pathlib import Path

from notation_link.capture import exact_keys, make_capture, number, source, text, timestamp, validate_capture
from notation_link.io import json_bytes, local_source, parse_json, read_file, validate_json_tree

ADAPTER = {"id": "fieldlink.recorded-manifest", "version": "0.1.0"}
BASE = {"observation_id", "source_id", "observed_at", "clock_id", "kind"}
ROLES = {"receiver_recording", "measurement_recording", "photograph"}


def _choice(value, choices, name):
    if type(value) is not str or value not in choices:
        raise ValueError("Unsupported " + name)


def _finite(value, name):
    try:
        return number(value, name)
    except OverflowError as exc:
        raise ValueError("Invalid finite " + name) from exc


def _optional_text(value):
    if value is not None:
        text(value)


def _nonnegative(value, name):
    if value is not None and _finite(value, name) < 0:
        raise ValueError(name + " cannot be negative")


def _relative_path(value):
    text(value, "source path")
    # Reject lexical aliases before pathlib normalizes them. The same rule is
    # checked during offline inspection, without opening the original files.
    if "\\" in value or ":" in value or any(ord(c) < 32 for c in value):
        raise ValueError("Require a portable relative source path")
    if any(part in {"", ".", ".."} for part in value.split("/")):
        raise ValueError("Source path must be relative without empty, dot or parent segments")


def _validate_manifest(manifest):
    validate_json_tree(manifest)
    exact_keys(manifest, {"capture_id", "captured_at", "context", "sources", "observations"})
    text(manifest["capture_id"], "capture identity")
    timestamp(manifest["captured_at"])
    context = manifest["context"]
    if type(context) is not dict or type(context.get("spatial_asset")) is not dict:
        raise ValueError("Require spatial asset identity")
    text(context["spatial_asset"].get("id"), "spatial asset identity")
    sources = manifest["sources"]
    if type(sources) is not list or not 1 <= len(sources) <= 31:
        raise ValueError("Require 1..31 supporting sources")
    by_id, paths = {}, set()
    for row in sources:
        exact_keys(row, {"source_id", "path", "media_type", "role"})
        for value in row.values():
            text(value)
        _relative_path(row["path"])
        if row["source_id"] in by_id or row["source_id"] == "manifest":
            raise ValueError("Duplicate or reserved source identity")
        if row["path"] in paths:
            raise ValueError("Duplicate supporting source path")
        _choice(row["role"], ROLES, "field source role")
        by_id[row["source_id"]] = row
        paths.add(row["path"])
    observations = manifest["observations"]
    if type(observations) is not list or len(observations) > 10000:
        raise ValueError("Require 0..10000 declared field observations")
    for row in observations:
        if type(row) is not dict:
            raise ValueError("Require observation objects")
        kind = row.get("kind")
        if kind == "position":
            exact_keys(row, BASE | {"coordinates", "crs", "altitude", "receiver_quality", "source_time"})
            _position(row)
            role = "receiver_recording"
        elif kind == "distance":
            exact_keys(row, BASE | {"value", "unit", "from_asset_point", "to_asset_point"})
            if _finite(row["value"], "distance") < 0:
                raise ValueError("Distance cannot be negative")
            _choice(row["unit"], {"m", "cm", "mm"}, "distance unit; use m/cm/mm")
            text(row["from_asset_point"])
            text(row["to_asset_point"])
            role = "measurement_recording"
        elif kind == "photo_reference":
            exact_keys(row, BASE | {"caption"})
            text(row["caption"])
            role = "photograph"
        else:
            raise ValueError("Unsupported observation kind")
        for name in BASE - {"kind"}:
            text(row[name])
        timestamp(row["observed_at"])
        if row["source_id"] not in by_id or by_id[row["source_id"]]["role"] != role:
            raise ValueError("Observation needs a retained source with matching role")
        if kind == "photo_reference" and not by_id[row["source_id"]]["media_type"].startswith("image/"):
            raise ValueError("Photo reference requires declared image media type")
    return by_id


def _position(row):
    crs = row["crs"]
    exact_keys(crs, {"id", "axis_order", "horizontal_unit"})
    text(crs["id"], "CRS identifier")
    axes = crs["axis_order"]
    if type(axes) is not list or len(axes) != 2:
        raise ValueError("Declare two distinct horizontal axes")
    for axis in axes:
        text(axis)
    if len(set(axes)) != 2:
        raise ValueError("Declare two distinct horizontal axes")
    _choice(crs["horizontal_unit"], {"m", "degree"}, "horizontal unit; use m/degree")
    coordinates = row["coordinates"]
    if type(coordinates) is not list or len(coordinates) != 2:
        raise ValueError("Keep two horizontal coordinates separate from altitude")
    for axis, value in zip(axes, coordinates):
        _finite(value, "coordinate")
        if crs["horizontal_unit"] == "degree" and axis in {"latitude", "longitude"}:
            limit = 90 if axis == "latitude" else 180
            if not -limit <= value <= limit:
                raise ValueError("Coordinate outside declared angular axis range")
    altitude = row["altitude"]
    if altitude is not None:
        exact_keys(altitude, {"value", "unit", "reference", "vertical_crs", "geoid_model"})
        _finite(altitude["value"], "altitude")
        _choice(altitude["unit"], {"m"}, "altitude unit; use m")
        _choice(altitude["reference"], {"ellipsoidal", "orthometric", "unknown"}, "height reference")
        _optional_text(altitude["vertical_crs"])
        _optional_text(altitude["geoid_model"])
        if altitude["reference"] == "ellipsoidal" and altitude["geoid_model"] is not None:
            raise ValueError("Ellipsoidal height cannot imply an applied geoid model")
    quality = row["receiver_quality"]
    exact_keys(quality, {"fix_type", "satellites", "hdop", "reported_horizontal_accuracy_m", "correction_age_s"})
    text(quality["fix_type"])
    if quality["satellites"] is not None and (type(quality["satellites"]) is not int or not 0 <= quality["satellites"] <= 1024):
        raise ValueError("Satellite count must be an integer or null")
    for field in {"hdop", "reported_horizontal_accuracy_m", "correction_age_s"}:
        _nonnegative(quality[field], field)
    native_time = row["source_time"]
    exact_keys(native_time, {"value", "scale"})
    text(native_time["value"])
    text(native_time["scale"])


def ingest(manifest_path):
    """Read a bounded local declaration and retain its supporting file bytes."""
    path = Path(manifest_path)
    raw = read_file(path)
    manifest = parse_json(raw)
    _validate_manifest(manifest)
    retained = [source("manifest", raw, media_type="application/json", role="acquisition_declaration", filename=path.name)]
    for item in manifest["sources"]:
        payload = read_file(local_source(path.parent, item["path"]))
        retained.append(source(item["source_id"], payload, media_type=item["media_type"],
                               role=item["role"], filename=item["path"]))
    try:
        capture = make_capture(product="FieldLink", capture_id=manifest["capture_id"],
                               captured_at=manifest["captured_at"], adapter=ADAPTER,
                               context=manifest["context"], sources=retained,
                               observations=manifest["observations"])
    except (TypeError, OverflowError) as exc:
        raise ValueError("Invalid acquisition declaration type") from exc
    return validate(capture)


def validate(capture):
    """Validate an envelope and match declarations to its retained manifest.

    This checks consistency, not authenticity or physical truth: changing both
    the manifest and observations does not create a provenance guarantee.
    """
    try:
        validate_capture(capture)
    except (TypeError, OverflowError) as exc:
        raise ValueError("Invalid acquisition envelope type") from exc
    if capture["product"] != "FieldLink" or capture["adapter"] != ADAPTER:
        raise ValueError("Require FieldLink's recorded manifest adapter")
    sources = {row["source_id"]: row for row in capture["sources"]}
    if "manifest" not in sources:
        raise ValueError("Missing original manifest")
    manifest_source = sources["manifest"]
    if manifest_source["role"] != "acquisition_declaration" or manifest_source["media_type"] != "application/json":
        raise ValueError("Invalid retained manifest source")
    manifest = parse_json(base64.b64decode(manifest_source["bytes_b64"], validate=True))
    declared = _validate_manifest(manifest)
    if set(sources) != set(declared) | {"manifest"}:
        raise ValueError("Capture sources differ from the original manifest")
    for source_id, declaration in declared.items():
        retained = sources[source_id]
        if any(retained[field] != declaration[field] for field in {"role", "media_type"}) or retained["filename"] != declaration["path"]:
            raise ValueError("Source metadata differs from manifest")
    for key in {"capture_id", "captured_at", "context", "observations"}:
        if json_bytes(manifest[key]) != json_bytes(capture[key]):
            raise ValueError("Extracted " + key + " differs from retained manifest")
    return capture
