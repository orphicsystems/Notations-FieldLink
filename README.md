# Notation FieldLink

**Connect field measurements to spatial assets.**

FieldLink is the spatial-acquisition member of the **Notation Link** retrofit-instrument family: keep useful equipment, own your data, add capability. It connects declared positions, dimensions and image references to an identified spatial asset without silently choosing a datum, inventing survey accuracy, or turning a capture into a legal boundary.

## Working v0 foundation

This branch provides an offline Python library and CLI:

- Ingest a JSON manifest and retain the exact original manifest and supporting file bytes
- Preserve two horizontal coordinates, declared CRS identifier, axis order and units
- Keep altitude separate, with ellipsoidal/orthometric/unknown reference, vertical CRS and geoid-model declarations
- Keep receiver-native time separate from acquisition timestamps and the acquisition clock
- Preserve declared receiver quality, distances and opaque image references
- Inspect the resulting capture for structural and manifest consistency
- Optionally ask a separately installed, compatible NET build to retain the capture

The included files are entirely synthetic. No device is connected, no receiver format is decoded, and no image is analyzed. Observations are caller-supplied declarations associated with source files, not values independently extracted from those files. Retaining them does not verify their truth.

## Run it

Python 3.11+ and Git are required for installation. The shared `notation-link-core` dependency is pinned to a public MachineLink commit; this is a prototype dependency, not a published PyPI release.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m unittest discover -s tests -v

fieldlink ingest examples/field_manifest.json --output output/capture.json
fieldlink inspect output/capture.json
```

Output files are create-only: use a new filename for another run. The API is `notation_fieldlink.ingest(path)` and `notation_fieldlink.validate(capture)`; both return the validated capture. Malformed declarations raise `ValueError`; filesystem problems can raise `OSError`. CLI refusal returns exit code 2 and a JSON reason, without an output capture.

See the [manifest contract](docs/manifest-contract.md), [architecture and roadmap](docs/architecture.md), and [optional NET handoff](docs/net-handoff.md).

## One family, one evidence substrate

| Project | Responsibility |
| --- | --- |
| GaugeLink | Gauge → QC/metrology inspection record; private implementation remains separate |
| [MachineLink](https://github.com/atomtrapping/Notations-MachineLink) | Instrument or machine → synchronized data record; hosts the shared acquisition SDK |
| [ThermalLink](https://github.com/atomtrapping/Notations-ThermalLink) | Thermal instrument → asset inspection |
| FieldLink | Measurement/location → spatial asset |
| [Notation Engineering Terminal (NET)](https://github.com/atomtrapping/Notations-Engineering-Terminal) | Computational and evidence substrate: native artifact identities, retention, validation and downstream workspaces |

FieldLink does not create a competing evidence store, hashing authority, solver, proof engine or control plane. ConditionLink is a future family direction, not an implemented product.

The intended company/product home is `notations.io`; `notation.systems` is intended for NET and Dashplate operations. This repository does not imply that either service has been deployed.

## Honest instrument states

Connection, data availability and procedure qualification are independent. Offline captures always report `connected=false`, `procedure_qualified=false` and `physical_hardware_verified=false`. `data_available` says only whether declared observations are present. Calibration, uncertainty and procedure declarations may remain `null` when unknown. Receiver-reported accuracy is not verified measurement uncertainty.

There is no CRS lookup or transformation, geoid correction, GPS/UTC conversion, CAD/GIS exporter, boundary certification, hardware driver, durable device buffer, wire protocol, dashboard, firmware or gateware in v0. See the roadmap before treating product direction as shipped capability.

## Development boundaries

Only newly authored public code and synthetic fixtures belong here. Keep customer captures, private instrument profiles, credentials and GaugeLink implementation details out. No software license has been selected; public visibility alone is not a license grant. NET remains a separately maintained project with its own terms.


## Shared durable offline delivery

This adapter now pins shared `notation-link-core` 0.2.0 at an immutable public commit. Its `link-runtime` CLI queues the existing capture without changing domain evidence, prepares one NET-native artifact, and acknowledges delivery only after durable NET workspace persistence and actual source readback. Crash retries retain one accepted source. Firmware/gateware/configuration and clock declarations remain unverified; unknown calibration is preserved.

Use `link-runtime enqueue CAPTURE.json --outbox output/outbox.sqlite --key YOUR_CAPTURE_KEY --enqueued-at 2026-10-05T12:00:00Z`, then follow the [shared runtime workflow and limits](https://github.com/atomtrapping/Notations-MachineLink/blob/beffe01fc4c92b1c762b0e72905da81437ec9a4d/docs/offline-runtime.md). NET synchronization requires a compatible NET installation and an exclusively used local POSIX workspace. No telemetry, external sharing, live hardware, or device control is added here.
