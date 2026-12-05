# Acceptance Tests C0-C13

## Test status vocabulary

`PASS` means the test was executed and its condition was met. `FAIL` means it was executed and not met. `BLOCKED` means execution could not occur under the authorized conditions. `UNVERIFIED` means the persisted evidence does not support a definitive result. `NOT_RUN_C0` means the test belongs to a later runtime milestone. Definitions and manual attestations are not evidence of a runtime result.

## C0 static acceptance tests

| ID | Acceptance condition | Verification | C0 status |
|---|---|---|---|
| C0-T01 | Repository root and Git HEAD identified. | Baseline and validator read-only Git inspection. | PASS if validator |
| C0-T02 | Mandatory directories and files exist. | Standard-library path checks. | PASS if validator |
| C0-T03 | All JSON contracts parse. | Standard-library `json.loads`. | PASS if validator |
| C0-T04 | Schemas contain Draft 2020-12 and version metadata. | Structural inspection; not full JSON Schema validation. | PASS if validator |
| C0-T05 | C0-C13 documented. | Milestone-plan and acceptance-text scan. | PASS if validator |
| C0-T06 | DROID-100 is the only authorized dataset. | Contract and policy inspection. | PASS if validator |
| C0-T07 | No dataset/model/container/binary artifacts introduced. | Extension artifact scan; execution-log attestation for external events. | PASS if validator + attestation |
| C0-T08 | Existing repository files outside extension unchanged. | Git status and SHA-256 manifest comparison. | PASS if validator |
| C0-T09 | Git HEAD and staged changes unchanged. | Baseline/current branch, HEAD, and status comparison. | PASS if validator |
| C0-T10 | Quality gates and acceptance criteria trace to later milestones. | QG01-QG14 and milestone references. | PASS if validator |
| C0-T11 | Public sources, license uncertainties, and integration assumptions recorded. | Sources and licenses review. | PASS if validator |
| C0-T12 | Local ignore policy covers generated paths without hiding required evidence. | Pattern and required-file checks. | PASS if validator |
| C0-T13 | No production pipeline or later implementation introduced. | Allowed-file and runtime-code scan. | PASS if validator |
| C0-T14 | Baseline and validation evidence persisted. | Evidence file existence and JSON structure. | PASS if validator |
| C0-T15 | C0 execution restrictions satisfied. | Repository evidence plus explicit execution attestation; filesystem alone cannot prove external installation/workloads did not occur. | PASS if validator + attestation |

## Future milestone acceptance targets

| Milestone | Target | C0 status |
|---|---|---|
| C1 | Reproducible isolated environment, compatible versions, resource verification. | COMPLETE / PASS; validated from PC evidence |
| C2 | Official DROID-100 acquisition, integrity, actual metadata schema, counts and inventory. | COMPLETE / PASS; validated from PC evidence |
| C3 | Correct RLDS normalization and source traceability. | COMPLETE / PASS; validated from PC evidence |
| C4 | Demonstrated native Cosmos Curator integration. | COMPLETE / PASS; 16 persisted evidence checks passed |
| C5 | Lance persistence, versioned readback and referential integrity. | COMPLETE / PASS; C5A, C5B, and C5C persisted PC evidence passed |
| C5A | Read-only Lance readback, schema contracts, record integrity, span/view relationships, and provenance. | COMPLETE / PASS; 28 runtime checks passed |
| C5B | Read-only MP4/ACT2 payload integrity and cross-artifact validation. | COMPLETE / PASS; persisted PC evidence validates three MP4s, one shared ACT2 artifact, and cross-artifact integrity with zero errors |
| C5C | Recovery, reproducibility, and failure-mode validation. | COMPLETE / PASS; baseline and 19-case failure-injection evidence passed |
| C6 | Ray quality execution and auditable record reconciliation. | COMPLETE / PASS; persisted PC evidence records 3/3 terminal PASS results and zero reconciliation delta |
| C7 | Real native text/image embeddings with verified model metadata, dimensions, finite values, normalization, additive schema, and base-row preservation; action deferred for the bounded fixture. | COMPLETE / PASS; persisted PC runtime and validator evidence passed |
| C8 | Native Curator multimodal fusion, locality clustering, near-duplicate evaluation, fairness/target selection, and additive verdict validation. | IMPLEMENTED / AWAITING_PC_VALIDATION |
| C9 | Failure injection, restart and idempotent recovery without silent record loss. | NOT_STARTED |
| C10 | Measured throughput, latency, resources and quality outcomes against baselines. | NOT_STARTED |
| C11 | Developer instructions, CLI/equivalent, troubleshooting and reproducibility. | NOT_STARTED |
| C12 | Evidence-grounded product analysis, competitive positioning, customers, KPIs and roadmap. | NOT_STARTED |
| C13 | Integrated validation, reproducibility, license/confidentiality review and repository readiness. | NOT_STARTED |

## C1 evidence note

C1 runtime execution was performed directly by the user on the PC. The
authoritative records are `evidence/C1_WINDOWS_WSL_EVIDENCE.txt` and
`evidence/C1_PC_EVIDENCE.txt`. The first Codex attempt's `Wsl/E_ACCESSDENIED`
blocker is preserved as historical evidence and does not replace the PC
execution record.

## C2 evidence note

C2 uses the user's persisted PC acquisition, metadata-inspection, and SHA-256
manifest evidence. It verified metadata and packaging only; TFRecord payload
decoding and the DROID adapter were deferred to C3.

## C3 evidence note

C3 uses the user's persisted PC runtime evidence. The five authoritative files
are `evidence/C3_PC_VALIDATION.json`, `evidence/C3_RUNTIME_SCHEMA.json`,
`evidence/C3_EPISODE_SUMMARY.jsonl`, `evidence/C3_SAMPLE_CANONICAL.json`, and
`evidence/C3_PC_SUMMARY.txt`. The repository-side validator checks those files,
the adapter implementation restrictions, and parent HEAD without importing
TensorFlow or reading the DROID dataset.

## Runtime restriction

C0 does not claim actual DROID schema inspection, Cosmos Curator execution, Lance persistence, Ray processing, media decoding, embeddings, or performance results. Full formal JSON Schema conformance is deferred until the required dependency is available in C1; C0 uses only standard-library structural checks.

## C4 closeout note

C4 is `COMPLETE / PASS` based on the persisted PC bridge and native Curator
evidence. `evidence/C4_PC_VALIDATION.json` records 16 PASS results, 0 FAIL,
and 0 UNVERIFIED. The validator cross-checks the native pipeline kind,
rendered configuration, completion log, run summary, PASS result, empty error
report, and pinned checkout HEAD. The terminal reported `C4_DOCKER_EXIT=0`,
but no independent machine-readable process-exit artifact was captured.

The native result contains three successful clips and three Lance records, but
the three camera-view clips represent one retained labeled action span. Two
unlabeled source spans were excluded during discovery. C5-C13 remain
`NOT_STARTED`.

## C5A closeout note

C5A is a subdivision of the original C5 milestone. Persisted PC evidence
records a successful read-only Lance validation with version 2, three records,
one span group, three camera views, one shared action URI, valid provenance,
28 PASS runtime checks, zero unverified checks, and zero errors. C5A is
`COMPLETE / PASS`; C5 remains `IN_PROGRESS`.

## C5B closeout note

C5B is complete using persisted PC validation against the real C4 outputs. The
validator used PyAV for complete MP4 decode and the pinned native Curator ACT2
decoder for `droid_lerobot`. Evidence records three 166-frame camera clips,
one shared 166-frame ACT2 artifact, nominal 15 Hz timing, valid hashes and
cross-artifact relationships, read-only validation, and zero errors. Stronger
cross-camera PTS precision remains explicitly unclaimed. C5C is tracked
separately below; C6-C13 remain `NOT_STARTED`.

## C5C implementation note

C5C is implemented but awaits real PC validation. The validator repeats the
read-only C5 artifact graph, computes a deterministic fingerprint, compares
before/after source hashes, classifies failures explicitly, compares supplied
C5A/C5B evidence, and performs failure injection only in a temporary sandbox.
It does not repair production artifacts or claim deterministic regeneration.
Persisted PC evidence records baseline PASS and failure-injection PASS with all
19 cases classified correctly. C5 overall is `COMPLETE / PASS`; C6-C13 remain
`NOT_STARTED`.

## C6 implementation note

C6 is complete as a read-only Ray Data quality pipeline. Persisted PC evidence
records Ray 2.59.0 processing of 3 Lance records, 3 terminal PASS results,
zero warnings/failures/quarantines/skips, and zero reconciliation delta. It
checks C5 Lance metadata and safe artifact references, emits one terminal
result per input row, aggregates distributions and quality counts, and
enforces auditable reconciliation. C7 is now `COMPLETE / PASS`; C8-C13 remain
`NOT_STARTED`.

## C7 implementation note

C7 is implemented as a native Cosmos Curator v2.9.0 `embeddings` workflow
preparation and read-only post-run validation for text and image modalities.
It uses a separate Lance working copy, preserves the C4-C6 base fingerprint,
requires native 384-dimensional finite normalized vectors, and records model
provenance and population/null/failure counts. Native action embeddings are
explicitly deferred because the single shared action artifact is insufficient
for the native 97-dimensional PCA fit. PC model staging, native Curator
execution, and real Lance validation are complete using persisted PC evidence;
the final validator reports PASS with zero errors. C8-C13 remain
`NOT_STARTED`.

## C8 implementation note

C8 uses the pinned native Curator v2.9.0 `curate` recipe against a separate
C7 working copy. The implementation records the fixture-specific two-modality
fusion weights, native reason vocabulary, target/dedup/clustering contracts,
and read-only post-run reconciliation. Action embedding is excluded by its
zero weight. Native PC execution and C8 validation remain pending; C9-C13
remain `NOT_STARTED`.
