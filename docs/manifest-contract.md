# FieldLink v0 manifest and capture contract

Start with [`examples/field_manifest.json`](../examples/field_manifest.json). All positions, instruments, files and asset identifiers in that example are synthetic. The 2 × 2 text PPM is a synthetic image artifact, not a real photograph.

## Manifest

The top-level object has exactly `capture_id`, `captured_at`, `context`, `sources`, and `observations`.

- `capture_id`: nonempty caller-declared identity, not a NET evidence identity.
- `captured_at`: ISO 8601 timestamp with explicit UTC offset, identifying envelope capture time.
- `context.instrument`: an object with an `id`.
- `context.clock`: an object with an `id` and `time_scale`.
- `context.procedure`, `context.calibration`, `context.uncertainty`: declaration objects or `null` for unknown. They do not cause qualification.
- `context.source_kind`: `simulated`, `recorded_observation`, or `reference`.
- `context.spatial_asset`: an object with an `id`. Asset points are caller-owned references; the adapter does not resolve them against CAD/GIS.

Additional context fields may carry JSON declarations. Context, observation and capture identity must match the retained original manifest during inspection.

### Sources

Declare 1–31 supporting sources. Each has exactly `source_id`, `path`, `media_type`, and `role`.

- Source identities and paths must be unique. `manifest` is reserved for the original declaration.
- Paths are relative to the manifest directory. Absolute paths, parent or dot segments, empty segments, backslashes, colons, control characters and symbolic-link sources are refused.
- Roles are `receiver_recording`, `measurement_recording`, or `photograph`.
- `media_type` is a caller declaration, not content-sniffing or format validation.
- Each input must be a regular, nonempty file no larger than 1 MiB. The manifest has the same 1 MiB limit. Combined retained source bytes, including the manifest, cannot exceed 4 MiB.

Source bytes are retained exactly as base64 with a checked byte count. A source file can support more than one observation; additional unobserved files can be retained for context. Byte retention provides reproducibility of this record, not authenticity, a signed chain of custody, or proof that the source contains the declared observation. Source files are opaque and never executed. Do not treat retained SVG, HTML or other active formats as safe to render.

### Observations

Declare 0–10,000 observations. Every observation requires unique `observation_id`, existing `source_id`, `observed_at` with explicit UTC offset, `clock_id` matching the context acquisition clock, and `kind`. Zero observations is a retention-only envelope with `data_available=false`.

`position` adds:

- `coordinates`: exactly two finite numeric horizontal values, ordered according to `crs.axis_order`. Booleans are not numeric observations.
- `crs`: exactly `id`, `axis_order` and `horizontal_unit`. The two axis labels are nonempty and distinct; horizontal unit is `m` or `degree`. For degree axes named `latitude` or `longitude`, ranges are checked against ±90 and ±180 respectively. Other labels remain declarations; no axis meaning is inferred.
- `altitude`: `null` when unknown, otherwise exactly `value`, `unit`, `reference`, `vertical_crs`, `geoid_model`. Unit is `m`; reference is `ellipsoidal`, `orthometric` or `unknown`. Vertical CRS and geoid model are nonempty text or `null`. Ellipsoidal height cannot declare an applied geoid model. No height is converted or corrected.
- `receiver_quality`: exactly `fix_type`, `satellites`, `hdop`, `reported_horizontal_accuracy_m`, `correction_age_s`. Fix type is a nonempty declaration. Satellites is an integer 0–1024 or `null`; the other metrics are nonnegative finite numbers or `null`. These are unverified receiver-reported values, not a pass/fail rule or an uncertainty budget.
- `source_time`: exactly `value` and `scale`, both nonempty text. This preserves the receiver's native representation, including non-ISO formats. It is not parsed, normalized or converted to the acquisition clock. Use explicit text such as `unknown` if a native time or scale is unknown; do not invent one.
- The retained source role must be `receiver_recording`.

`distance` adds nonnegative finite `value`, `unit` (`m`, `cm` or `mm`), and nonempty `from_asset_point` and `to_asset_point`. Its source must have role `measurement_recording`. No unit conversion or endpoint geometry is inferred.

`photo_reference` adds nonempty `caption`. Its source must have role `photograph` and declared media type beginning `image/`. The adapter does not inspect pixels, read EXIF, geolocate the image or calculate dimensions.

No extra fields are accepted in observations or their fixed nested objects. Unknown kinds and requested transformation fields are refused.

## Capture envelope and inspection

The shared `notation.link.capture.v1` envelope contains product `FieldLink`, adapter `fieldlink.recorded-manifest` version `0.1.0`, the retained sources, context and observations. Authority is always `acquisition_record_only`.

`inspect` validates source encoding and byte counts, all declared metadata and original-manifest consistency without reopening external files. It detects a mismatch between extracted observations and retained manifest; it cannot authenticate a coordinated edit of both. A later NET retention record provides NET's own native contract and identities, not retroactive physical verification.

Strict JSON refuses duplicate object keys, NaN, Infinity, invalid UTF-8, excessive nesting and unsupported object types. The shared envelope JSON limit is 8 MiB. Outputs are atomically created without overwriting existing paths, including existing symlinks. File-path checks are intended for a trusted local working directory; they are not a sandbox against hostile concurrent changes to ancestor directories.
