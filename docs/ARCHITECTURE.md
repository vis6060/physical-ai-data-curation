# Architecture

## Purpose and boundary

This extension designs a reproducible physical-AI data-curation workflow around the official DROID-100 RLDS subset. It is an independent portfolio project and does not depend on the parent repository's Isaac Sim, Holoscan, MONAI, CUDA, or synthetic medical-imaging workflow. C0 specifies interfaces and evidence; it does not execute the workflow.

## Logical dataflow

```mermaid
flowchart TD
    A[DROID-100 RLDS] --> B[DROID adapter]
    B --> C[Canonical episode and step records]
    C --> D[Video and clip preparation]
    D --> E[Cosmos Curator integration]
    E --> F[Lance persistence and snapshots]
    F --> G[Ray Data quality stages]
    G --> H[Multimodal embeddings]
    H --> I[Similarity and deduplication]
    I --> J[Diversity-aware release]
    J --> K[Validation and benchmark evidence]
    R[Recovery and checkpoints] -.-> B
    R -.-> F
    R -.-> G
```

## Component responsibilities

| Component | Responsibility | C0 status |
|---|---|---|
| Acquisition manifest | Identify only the official DROID-100 source, version, license references, and artifact hashes. | Contracted; acquisition not run |
| DROID adapter | Read verified RLDS records and preserve source references without changing action semantics. | Planned |
| Normalization | Map verified upstream fields to canonical episode and step contracts; distinguish missing, null, invalid, and derived values. | Contracted |
| Video/clip preparation | Create traceable clip references with episode IDs, camera views, and half-open step ranges. | Planned |
| Cosmos Curator | Use native NVIDIA Curator capabilities after version and compatibility verification; project extensions remain explicit. | `COMPLETE / PASS` |
| Lance persistence | Store versioned logical entities and indexes with immutable input/run manifests. | `C5 COMPLETE / PASS; C5A/C5B/C5C COMPLETE / PASS` |
| Ray Data quality | Execute scalable quality transformations and reconcile every input record. | `C6 COMPLETE / PASS` |
| Embeddings | Generate modality-specific records with model, preprocessing, dimension, and normalization provenance. | `C7 COMPLETE / PASS` |
| Similarity/curation | Retrieve candidates, detect near duplicates, and apply diversity-aware policies without silently deleting legitimate repeated behavior. | `C8 IMPLEMENTED / AWAITING_PC_VALIDATION` |
| Recovery | Make stages idempotent, checkpointed, retryable, and auditable; quarantine failures. | Planned |
| Benchmark/evaluation | Measure quality and resource use under documented conditions; no unmeasured speedup claims. | Planned |
| Developer interface | Provide a later CLI or equivalent for manifests, validation, dry runs, and reproducible execution. | Planned |

## Multimodal linkage

The canonical episode is the root identity. A step is keyed by `(episode_id, step_index)` and retains observation view identifiers, robot state, action representation, language reference, boundary flags, and source provenance. A clip is keyed independently but must retain `(episode_id, camera_view, start_step, end_step_exclusive)` and its source media reference. This permits reconstruction of which robot observations, actions, language and camera frames contributed to a clip.

Original action semantics are preserved in structured fields and source references. A later adapter may expose a convenience vector only when the upstream schema verifies that the representations are compatible; it must not silently collapse heterogeneous controls. Missing timestamps remain missing. Derived timing, if needed, is labeled derived and records its method and assumptions.

## Native Curator boundary

The intended design prefers upstream Cosmos Curator / Curator Next architecture and its native abstractions. C0 does not assume a version, API, supported media backend, or runtime layout. In C4, native Curator behavior will be verified first. Project-specific work is limited to DROID/RLDS adaptation, canonical contracts, provenance, policy configuration, publication manifests, and evidence. An unnecessary second distributed execution framework will not be added around Curator.

## Cross-cutting controls

- Deterministic IDs and canonical serialization.
- Schema validation and explicit contract versions.
- Source and transformation provenance.
- Checkpoints, idempotency, bounded retries, and failed-record quarantine.
- Run manifests with configuration and source-manifest hashes.
- Resource monitoring and workload-specific benchmark conditions.
- Developer-facing dry-run and inspection interfaces in C11.
- Quality gates QG01-QG14 and the C0-C13 acceptance plan.

## Future integration

The extension may later exchange artifacts with the parent physical-AI demo through documented files or APIs, but the parent demo is not a runtime dependency. Such integration requires an explicit milestone decision, compatibility evidence, and a review that no healthcare or employer-owned data has entered the project.

## C4 integration implementation

C4 prepares a read-only upstream inspection, a deterministic three-episode
DROID-to-LeRobot bridge, native Curator configuration discovery, and persisted
PC evidence validation. Runtime media and LeRobot outputs remain outside the
repository. C4 native execution, C5A Lance metadata validation, C5B media/action
validation, and C5C recovery validation are complete using persisted PC
evidence. The
C4 bridge does not reimplement Curator,
and C5B/C5C use Curator's native ACT2 decoder and read-only artifact contracts.
C6 adds a CPU-capable Ray Data quality layer over validated Lance metadata and
references. Persisted PC evidence records 3/3 terminal PASS results and zero
reconciliation delta. C7 subsequently used a separate working copy and did
not modify the canonical C4-C6 Lance dataset.

## C7 embedding boundary

C7 prepares native Curator v2.9.0 text and image embeddings against a separate
Lance working copy so the canonical C4-C6 dataset remains unchanged. The
working copy is validated by logical base-row fingerprint, schema, vector
dimension, finiteness, normalization, provenance, and row alignment. Action
embeddings remain deferred for the bounded fixture because native 97-dimensional
PCA fitting requires more distinct action descriptors than the one shared ACT2
artifact provides. C8 owns similarity, fusion, clustering, deduplication, and
selection.

Persisted C7 PC evidence confirms native Curator v2.9.0 text and image
publication on the separate working copy: three rows, five additive embedding
fields, 384-dimensional float32 finite L2-normalized vectors, and preserved
C4-C6 base data. Action embeddings remain deferred for the bounded fixture
because the single shared action artifact is insufficient for the native
97-dimensional PCA fit. C8-C13 remain `NOT_STARTED`.

## C8 curation boundary

C8 consumes the C7 working-copy embeddings through native Cosmos Curator
`curate`. It owns no custom fusion, clustering, deduplication, or fairness
algorithm. The independent C8 copy may receive only native verdict columns and
the native centroids artifact; the canonical C7 table remains immutable. The
fixture uses text-subtask/image weights `0.75/0.25`, action weight `0`, target
count `2`, and dedup epsilon `0.01`. C9 owns checkpointing and recovery.
