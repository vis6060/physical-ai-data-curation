# Quality Gates

Quality gates separate hard integrity requirements from configurable quality and curation policies. A gate result is one of `PASS`, `WARN`, `FAIL`, `QUARANTINED`, or `SKIPPED`. `SKIPPED` requires a reason and is never counted as `PASS`. Thresholds marked provisional or deferred are not scientific validation.

| ID | Stage / entity | Rule and PASS condition | FAIL / handling | Evidence / milestone |
|---|---|---|---|---|
| QG01 | Acquisition / dataset | Only official DROID-100 input; identity, source manifest, artifact inventory and hashes recorded. | Reject unauthorized source; quarantine unidentifiable artifact. | Source manifest and hashes / C2 |
| QG02 | Normalization / all records | Required canonical fields and verified types are present. | Record schema violation; quarantine if required integrity fails. | Contract-validation report / C2-C3 |
| QG03 | Normalization / IDs | Episode, step and clip IDs are deterministic and unique. | Hard fail collision; stop publication. | ID audit / C3 |
| QG04 | Normalization / episodes | Ordered steps, boundary semantics and step counts reconcile. | Reconcile or quarantine episode; no silent repair. | Episode reconciliation / C3 |
| QG05 | Media / observations | Available images decode and view identities are preserved. | Flag or quarantine corrupted media; retain source reference. | Media-quality report / C6 |
| QG06 | Normalization / state-action | Required numeric values are finite and verified dimensions/units remain explicit. | Quarantine invalid values; do not flatten semantics. | State/action report / C3/C6 |
| QG07 | Clip preparation / multimodal | Actions, observations, language and clips trace to source episode and step range. | Fail untraceable clip; preserve timing uncertainty. | Alignment report / C3/C6 |
| QG08 | Normalization / language | Available instructions retained; empty, invalid, and absent optional values tracked. | Warn or quarantine invalid content; absence is not automatically corruption. | Language accounting / C3/C6 |
| QG09 | Media / clips | Unusable media is detected; thresholds are explicitly calibrated later. | Warn/quarantine according to calibrated policy. | Quality metrics and calibration evidence / C6 |
| QG10 | Curation / duplicates | Exact duplicate artifacts detected and near duplicates supported without deleting legitimate repeated behavior. | Flag candidates; removal needs an explicit policy and evidence. | Pair/retrieval evaluation / C8 |
| QG11 | Embeddings / vectors | Dimensions, finite values, model/preprocessing provenance and compatibility are valid. | Reject incompatible vectors; quarantine invalid records. | Embedding audit / C7 |
| QG12 | Curation / release | Task diversity and filtering effects measured; no unsupported fairness/representativeness claim. | Block release if diversity policy cannot be explained. | Curation report / C8 |
| QG13 | Recovery / runs | Reprocessing is idempotent, restartable and fully reconciled; failed records are visible. | Block publication; quarantine or retry with evidence. | Checkpoint/recovery report / C9 |
| QG14 | Benchmark / runs | Hardware, software, configuration, workload and cold/warm conditions recorded. | Do not publish speedup claim; mark benchmark incomplete. | Benchmark manifest / C10 |

## Policy fields

Required integrity gates are hard. Quality and curation thresholds are configurable only after calibration. A future implementation must store rule ID/version, entity, measured value, status, severity, reason, and provenance in `quality_result.schema.json`. A `SKIPPED` result must include its reason in the run evidence.

## Current status

All runtime gate executions are `NOT_RUN_C0`. The machine-readable policy in `configs/curation.contract.json` intentionally contains deferred thresholds and unverified runtime placeholders.
