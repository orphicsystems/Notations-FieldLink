# Optional NET handoff

FieldLink runs offline without NET. Its shared adapter depends only on a separately installed NET build exposing:

- `ciw.control_contracts.artifact(payload, media_type=..., producer=..., experiment_id=..., metadata=...)`
- `ciw.control_contracts.validate_artifact(native, payload)`
- `ciw.data_sources.retain_record(native, dataset_id=..., revision=..., parent_source_id=..., recorded_at=..., data_family="artifact")`

The interface reference is public [NET commit bbbfd9b](https://github.com/atomtrapping/Notations-Engineering-Terminal/commit/bbbfd9b01c1f398ff4513330c8d858d2fbb0a241), on [draft PR 200](https://github.com/atomtrapping/Notations-Engineering-Terminal/pull/200). This is a draft integration dependency. An installation without the required public API is intentionally refused with a helpful error; no fake receipt is produced. NET is not bundled, copied or automatically installed, and retains its own license and installation requirements.

```sh
fieldlink net-export output/capture.json \
  --dataset-id synthetic-field-run \
  --recorded-at 2026-01-01T12:02:00Z \
  --output output/net-source.json
```

The shared adapter asks NET to create and validate a native artifact over `notation_link.io.json_bytes(capture)`, then to retain that artifact. `metadata.link_capture` preserves the full capture including original source bytes, allowing the payload to be reconstructed with the same serialization. The default retained revision is 1. NET supplies the identities and validation contract; FieldLink does not implement competing hashes, evidence authority or state admission.

`recorded_at` is retention time, distinct from the acquisition timestamp and receiver-native time. A successful retention contract does not establish correct measurements, authentic instrument origin, traceable calibration, legal boundary accuracy, procedure acceptance or safe control authority.

The offline tests check missing-NET refusal. A separate real-NET smoke check is necessary before claiming compatibility with any particular NET build.

## Verified prototype checkpoint

The initial FieldLink build was checked with the actual public NET implementation at the reference commit above. The synthetic capture was retained through `artifact`, `validate_artifact` and `retain_record`, reopened using `native_record`, compared byte-for-byte under the shared JSON serialization, and validated again. NET's descriptor reported `native_contract_checked`, `physical_validation=not_performed` and `state_admission=not_performed`. The installed FieldLink CLI also completed `net-export` against that NET source tree.

To repeat after independently installing a compatible NET build, run `python tests/net_smoke.py`. This optional smoke check uses real NET functions and is deliberately separate from the offline test suite. A source-level check at one commit does not establish compatibility with every NET installation or verify a physical instrument.
