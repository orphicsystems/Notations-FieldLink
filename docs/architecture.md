# One Link architecture

## Implemented here

The current path is deliberately small:

`local manifest + opaque source files → FieldLink recorded-manifest adapter → shared Link capture envelope → optional NET retention adapter`

The FieldLink layer owns spatial declaration validation and retention consistency. `notation-link-core`, currently hosted in the public MachineLink repository and pinned by commit, owns the common envelope, bounded IO, create-only output and optional calls into NET. NET owns native artifact identities, sealing, retention contracts, validation and downstream evidence workspaces. No NET implementation is copied into this repository.

This version has no networking or outbound control, no device claims, and no automatic escalation from available data to qualified procedure. It does not implement an alternate evidence chain or computation engine.

## Product layers and roadmap

The longer-term family remains one layered architecture:

1. **DeviceRuntime**: instrument-facing adapters, capability/identity discovery and explicit device state. This may run on different Link hardware classes.
2. **LinkProtocol**: a common acquisition and capability contract across transports, with durable buffering, acknowledgement and idempotent synchronization planned.
3. **NETGateway**: admission into NET's native evidence and workspace contracts, with Dashplate as a future presentation surface where appropriate.

Only a file-based capture envelope and optional NET export are implemented in v0. These layer names organize future work; they do not describe running services here. Device runtime, firmware, gateware, live wire protocol, durable buffering/ACK/idempotent sync and deployment are not implemented.

Planned roles distinguish `READ`, `CONFIGURE`, `CALIBRATE`, `UPDATE`, and `CONTROL`; none is implemented or granted by a v0 capture. Reading a file never authorizes instrument configuration, calibration, updates, motion or equipment control.

Time will need explicit clock stages and synchronization evidence before cross-device timelines can be trusted. Today the file adapter preserves acquisition time, declared acquisition clock and receiver-native time separately. It does not implement full device/transport/gateway clock stages, uncertainty propagation, time conversion, or derived/inferred observation stages.

## Hardware direction, not verified hardware

- **Linkµ**: microcontroller-class instrument interfaces.
- **LinkI/O**: microcontroller plus optional Lattice FPGA for deterministic acquisition or interface timing when justified.
- **LinkCompute**: application-processor class for more demanding local acquisition and processing.

An FPGA is not a substitute for the necessary transceivers, electrical isolation, ADCs, signal conditioning or protection. None of these boards, physical interfaces, firmware or gateware has been built or verified by this offline prototype.

## Spatial next steps

Future work should select a real instrument and document its public format and interface, preserve original recordings, map units/axes/time explicitly, and test adapter behavior against known records before any hardware verification claim. Coordinate transformations and geoid corrections require explicit models, provenance and validation; they must never be silently inserted by an acquisition adapter. Legal boundaries, survey certification, traceable uncertainty and procedural acceptance require separate qualified processes.

The intended public company/product presence is `notations.io`. The intended NET/Dashplate operational presence is `notation.systems`. No hosting or deployment is established by these names.

## Interface direction

A retro-digital instrument character, clear hierarchy, restrained color, readable units and visible uncertainty. A display must distinguish missing, declared, derived and verified information before adding visual polish. A dashboard is not required to prove the acquisition contract.
