# Notation FieldLink

**Connect field measurements to spatial assets.**

FieldLink brings heterogeneous field observations into one traceable record: GNSS positions, laser measurements, photographs, timestamps, coordinate reference declarations, receiver-quality metadata, and asset identity.

The product preserves how a coordinate or dimension entered a CAD/GIS workflow. It does not silently choose a datum, infer survey accuracy, or turn a field capture into a legal boundary.

## Where this fits

**Notation Link** is one retrofit-instrument connectivity family. Keep useful equipment, own your data, add capability.

| Product | Connection |
| --- | --- |
| GaugeLink | Gauge → QC/metrology inspection record |
| [MachineLink](https://github.com/atomtrapping/Notation-MachineLink) | Instrument or machine → synchronized data record |
| [ThermalLink](https://github.com/atomtrapping/Notations-ThermalLink) | Thermal instrument → asset inspection |
| [FieldLink](https://github.com/atomtrapping/Notations-FieldLink) | Measurement/location → spatial asset |

[Notation Engineering Terminal (NET)](https://github.com/atomtrapping/Notations-Engineering-Terminal) is the common computational and evidence substrate. Link adapters preserve acquisition context; NET owns evidence identities, retention, validation, and downstream workspaces. These projects do not introduce another computation engine, evidence store, or proof authority. ConditionLink is a future family direction, not an implemented product here.

## First build

- Retain measurements, photographs, source files, and spatial asset context
- Preserve CRS identifiers, axis order, horizontal units, time scale, and receiver quality
- Keep ellipsoidal and orthometric height and geoid-model declarations distinct
- Refuse unsupported coordinate transformations rather than inventing them

An offline Python core and CLI are being developed in the initial draft pull request. This main-branch landing page establishes the product and safety boundaries; it does not claim a shipped hardware integration.

## Honest instrument states

Connection, data availability, and procedure qualification are independent. A file that parses successfully does not establish a physical connection, trustworthy calibration, sufficient uncertainty, procedural fitness, or permission to control equipment. Physical hardware is unverified in the first build. Synthetic examples must remain labelled synthetic.

## Interface direction

A retro-digital instrument character with clear hierarchy, restrained colour, readable units, and visible uncertainty. Dashplate is the future presentation surface where it earns its place; no decorative dashboard is required to establish the acquisition contract.

## Development boundaries

Only newly authored public code and synthetic fixtures belong in this repository. Private instrument profiles, customer captures, credentials, and GaugeLink implementation details must stay out. No software license has been selected yet; public visibility alone is not a license grant.
