# Milestone Plan

| Milestone | Objective | Dependencies | C0 exit/authorization condition |
|---|---|---|---|
| C0 | Repository baseline, architecture, data contracts and acceptance criteria. | Existing repository inspection. | Static evidence passes; explicit authorization for C1. |
| C1 | Isolated environment setup. | C0 closeout; no data required. | **COMPLETE / PASS:** PC evidence verifies Ubuntu 24.04.5, frozen Pixi environment, Cosmos Curator v2.9.0, compatible dependencies and resource inventory. |
| C2 | Official DROID-100 acquisition and metadata inspection. | C1 authorization and license review. | **COMPLETE / PASS:** official source, isolated path, 33-file inventory, 31 shards, 33-entry SHA-256 manifest, metadata identity/version/split, shard lengths and verified feature structure recorded. |
| C3 | DROID/RLDS adapter. | C2 schema evidence. | **COMPLETE / PASS:** canonical records normalize with source traceability; PC runtime evidence validates 100 episodes and 32,212 steps. |
| C4 | Native NVIDIA Cosmos Curator integration. | C1/C2 compatibility and C3 adapter. | **COMPLETE / PASS:** pinned v2.9.0 native `robot-action-split` accepted the validated LeRobot sample; 16 evidence checks passed with 0 unverified results. |
| C5 | Lance persistence and indexing. | C1/C3/C4 decisions. | **COMPLETE / PASS:** C5A, C5B, and C5C persisted PC evidence passed. |
| C5A | Lance readback, schema contracts, and provenance validation; subdivision of C5. | C4 native Lance output and pinned Lance API. | **COMPLETE / PASS:** 28 runtime checks passed with 0 unverified results and 0 errors. |
| C5B | Media/ACT2 payload integrity and cross-artifact validation; subdivision of C5. | C5A PC validation and native Curator artifacts. | **COMPLETE / PASS:** persisted PC evidence validates three MP4s, one native ACT2 artifact, hashes, frame/FPS/duration relationships, provenance, and read-only behavior with zero errors. |
| C5C | Recovery, reproducibility, and failure-mode validation; subdivision of C5. | C5A/C5B PC validation. | **COMPLETE / PASS:** baseline repeatability/read-only evidence and 19-case sandbox failure-injection evidence passed. |
| C6 | Ray Data quality pipeline. | C3-C5 contracts and runtime. | **COMPLETE / PASS:** persisted PC evidence records Ray Data execution over 3 Lance records, 3 terminal PASS results, zero reconciliation delta, and zero quality failures. |
| C7 | Multimodal embeddings. | C1 model/license decision; C3/C5 media. | **COMPLETE / PASS:** native Curator text/image embeddings validated on the separate C7 working copy; action embedding deferred for the bounded fixture. |
| C8 | Curation, similarity and dataset selection. | C6/C7 evidence. | **IMPLEMENTED / AWAITING_PC_VALIDATION:** native Curator `curate` configuration, isolated workspace preparation, and read-only post-run validation implemented; PC runtime remains pending. |
| C9 | Checkpointing, fault tolerance and recovery. | C5-C8 stages. | Restart/idempotency tests show no silent loss. |
| C10 | Performance and quality benchmarking. | Stable C6-C9 pipeline. | Conditions, measurements and limitations documented. |
| C11 | Developer experience and documentation. | Working pipeline and evidence. | Reproducible setup, CLI/equivalent and troubleshooting. |
| C12 | Product management and competitive analysis. | C10 evidence and public-source review. | Product hypothesis and market analysis are evidence-grounded. |
| C13 | Integrated validation and release readiness. | All prior milestones. | Full validation, license/confidentiality review and release decision. |

## Detailed execution contract

Each milestone must document its objective, dependencies, scope, out-of-scope work, deliverables, acceptance criteria, validation evidence, risks, exit gate, and authorization for the next milestone. Future milestones remain `NOT_STARTED` until explicitly authorized. C0 does not perform dependency installation, acquisition, runtime integration, benchmarking, or product validation.

## C0 closeout

C0 produces the isolated governance file, architecture and contract documentation, five JSON Schema documents, a curation contract, baseline/evidence records, a standard-library validator, and this plan. The parent repository remains unchanged outside this extension.

## C1 closeout

C1 is complete using the user-generated PC evidence. Attempt 1 was historically
blocked by Codex-side WSL access. Under the revised operating model, the user
performed host/runtime execution directly on the PC and Codex validated only
persisted evidence and repository state. C2-C13 remain `NOT_STARTED`.

## C2 closeout

C2 is complete using user-generated PC evidence. The official DROID-100
metadata and acquisition manifest are recorded without decoding TFRecord
payloads. The DROID adapter and C3 payload reconciliation remain `NOT_STARTED`.

## C3 closeout

C3 is complete using the user-generated PC runtime evidence and the
repository-side standard-library validator. The adapter implementation and
canonical evidence preserve source provenance, action/action_dict separation,
observed image metadata, language fields, boundary validation, and numeric
finiteness results. C4-C13 remain `NOT_STARTED`; no Cosmos Curator, Ray,
Lance, GPU, or downstream milestone execution occurred.

## C4 closeout

C4 is complete using the user's persisted PC runtime evidence and the
repository-side evidence validator. The pinned Cosmos Curator v2.9.0 native
`robot-action-split` pipeline accepted the three-episode LeRobot v3 sample,
produced three successful camera-view clips and three Lance records, and
reported no processing errors. The three clips represent one retained
labeled action span; two unlabeled source spans were excluded during
discovery. C5-C13 remain `NOT_STARTED`.

## C5A closeout

C5A is the first subdivision of C5 and is complete using the user's persisted
PC Lance validation evidence. The validator recorded Lance version 2, three
records, one retained span group, three camera views, one shared action URI,
valid provenance, and read-only validation with 28 PASS checks, zero
unverified checks, and zero errors. C5B and C5C are also complete, so C5 is
`COMPLETE / PASS`; C6-C13 remain `NOT_STARTED`.

## C5B closeout

C5B is the second subdivision of C5 and is complete using the user's
persisted PC validation evidence. Three MP4 views and one shared native
`droid_lerobot` ACT2 artifact passed read-only decoding, hashing,
frame-count/FPS/duration, provenance, and cross-artifact checks with zero
errors. C5C is complete using the persisted baseline and failure-injection
evidence, so C5 is `COMPLETE / PASS`; C6-C13 remain `NOT_STARTED`.

## C5C implementation

C5C is implemented as the third and final subdivision of C5. The read-only
recovery validator, deterministic fingerprinting, repeat-read checks,
machine-readable failure taxonomy, sandbox-only failure injection, external
restore/revalidation contract, and prior-evidence comparison are persisted.
The persisted PC baseline passed with 3/3 deterministic repeats, unchanged
source bytes, and matching C5A/C5B evidence. The persisted failure-injection
campaign passed all 19 synthetic/sandbox-only cases with zero errors. C5C is
`COMPLETE / PASS`, C5 is `COMPLETE / PASS`, and C6-C13 remain `NOT_STARTED`.

## C6 closeout

C6 is complete using the persisted PC Ray Data evidence. The corrected
read-only pipeline processed all 3 Lance records and produced 3 terminal PASS
results with zero WARN, FAIL, QUARANTINED, or SKIPPED results and a zero
reconciliation delta. The records represent three camera views of one retained
labeled action span. C7-C13 remain `NOT_STARTED`.

## C7 closeout

C7 is complete using persisted PC runtime and independent validation evidence.
Native Curator v2.9.0 published text and image embeddings for all three rows in
the isolated Lance working copy, which advanced to version 5. The validator
confirmed additive 384-dimensional float32 finite L2-normalized vectors,
model-ID provenance, preserved base data, and zero errors. Action embeddings
remain deferred because the bounded fixture has one shared action artifact and
is insufficient for the native 97-dimensional PCA fit. C7 is `COMPLETE / PASS`;
C8-C13 remain `NOT_STARTED`.

## C8 implementation note

C8 is implemented as a native Cosmos Curator v2.9.0 `curate` workflow over an
independent copy of the C7 Lance table. The checked-in fixture configuration
uses subtask/image/action weights `0.75/0.25/0.0`, target count `2`, dedup
epsilon `0.01`, and one locality/subtask cluster. Workspace preparation,
non-curate fingerprinting, native-result reconciliation, output-schema checks,
and centroids metadata validation are implemented read-only. PC native runtime
execution remains pending; C9-C13 remain `NOT_STARTED`.
