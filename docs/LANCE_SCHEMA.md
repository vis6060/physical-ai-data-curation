# Lance Storage Contract

## Logical model

The proposed logical entities are Episodes, Robot Steps, Video Clips, Quality Results, Embeddings, and Pipeline Run Manifests. They need not become six independent physical Lance datasets. The final physical layout must align with native Cosmos Curator requirements verified in C4 and Lance/PyArrow compatibility verified in C1 and C5.

| Entity | Proposed key | Representative Arrow-compatible fields | Access patterns |
|---|---|---|---|
| Episode | `episode_id` | string, dataset/version strings, int64 step count, list<string> instructions, struct provenance | Reconstruct episode; filter by metadata; snapshot membership |
| Robot step | `(episode_id, step_index)` | string, int64, struct observations/state/action, nullable timing, struct boundaries/provenance | Ordered episode reads; action/state joins; quality filtering |
| Video clip | `clip_id` | strings, int64 step bounds/frame count, struct timing/provenance | Clip retrieval; camera filtering; source reconstruction |
| Quality result | `(entity_id, rule_id, rule_version)` | strings, enum-like strings, nullable scalar/struct measured value, reason, provenance | Gate evaluation; quarantine; audit reports |
| Embedding | `embedding_id` | entity ID, modality/model/version strings, nullable fixed-size vector, dimension, preprocessing and normalization metadata | Similarity search; compatibility filtering; reproducible retrieval |
| Run manifest | `run_id` | hashes, stage-status map, count/error maps, timing and environment structs | Reconciliation; recovery; immutable publication reference |

Fields are nullable when source or a later stage may legitimately lack them. The actual Arrow types and physical schemas remain **UNVERIFIED_C1** and **UNVERIFIED_C5**. Do not hardcode an embedding dimension before model selection and validation.

## Keys, relationships and provenance

- Every step references one `episode_id`; `step_index` is unique within that episode.
- Every clip references one episode and a half-open step range plus `camera_view`.
- Every quality result references one entity and one rule version.
- Every embedding references an entity, modality, model name/version, dimension, preprocessing version, normalization method, and source reference.
- Every run identifies its immutable input snapshot, configuration hash, source manifest hash, and output publication manifest.

Source references are retained even when media is copied or transcoded. Duplicate source references, duplicate IDs, and contradictory parent relationships are reported rather than overwritten.

## Physical representation and versioning

Media may remain external references or be materialized according to Curator requirements; C4/C5 must decide and document the choice. Lance dataset versions identify immutable input snapshots for each run. A publication manifest binds the logical versions of the entities and the run manifest into one reproducible release. This avoids claiming transactional guarantees across multiple independent physical datasets.

Reprocessing writes a new run and version or an idempotently replaceable record keyed by the same deterministic identity. It must never mutate the evidence needed to explain the prior release. Recovery uses checkpoints and run manifests to distinguish completed, retryable, quarantined, and unreconciled records.

## Required capabilities

The design must support metadata filtering, episode reconstruction, clip retrieval, quality filtering, embedding similarity search, reproducible snapshots, and reprocessing/recovery. Performance indexes and partitioning are deferred until workload measurements and native integration constraints are known.
