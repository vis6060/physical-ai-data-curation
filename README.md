# Physical AI Data Curation with NVIDIA Cosmos Curator

> **Status:** C0–C7 validated and complete. C8–C13 are roadmap items and are **not claimed as completed**.

A Physical AI data-engineering portfolio project that transforms heterogeneous robot demonstrations into reliable, queryable, reproducible multimodal datasets using **NVIDIA Cosmos Curator**, **Ray Data**, **Lance**, and **DROID-100**.

## Vision

The long-term goal is to turn heterogeneous robotics demonstrations and multimodal observations into **reliable, discoverable, reproducible training datasets for Physical AI**. The architecture is designed around ingestion, normalization, scalable quality processing, traceable curation, similarity-ready representations, recovery, and developer-facing workflows.

## Architecture

```mermaid
flowchart LR
    A[DROID-100 / RLDS]
    B[C3 Adapter\nSchema + episode normalization]
    C[C4 DROID → LeRobot bridge]
    D[NVIDIA Cosmos Curator v2.9.0\nrobot-action-split]
    E[Lance clips dataset\nvideo + ACT2 + provenance]
    F[C5 Persistence / media / recovery]
    G[C6 Ray Data quality]
    H[C7 Native multimodal embeddings]
    H1[BGE small-en-v1.5\n384-d text]
    H2[DINOv2-small\n384-d image]
    I[C8 Native curation\nfusion / clustering / dedup / selection]
    J[C9 Checkpointing & fault tolerance]
    K[C10 Performance & quality benchmarking]
    L[C11 Developer experience]
    M[C12 Product / competitive analysis]
    N[C13 Integrated validation / release readiness]

    A --> B --> C --> D --> E --> F --> G --> H
    H --> H1
    H --> H2
    H --> I --> J --> K --> L --> M --> N
```

**Completed/validated:** C0–C7  
**Roadmap only:** C8–C13

## Validated milestones

| Milestone | Status | What was validated |
|---|---|---|
| **C0 — Repository baseline & contracts** | COMPLETE / PASS | Repository structure, milestone contracts, validation scaffolding, and acceptance criteria. |
| **C1 — Isolated Curator environment** | COMPLETE / PASS | Pinned **Cosmos Curator v2.9.0**, Python/Ray/PyArrow/Lance compatibility. |
| **C2 — DROID-100 acquisition** | COMPLETE / PASS | 100-example bounded DROID fixture, 31 shards / 33 files, ~2.1 GB. |
| **C3 — DROID / RLDS adapter** | COMPLETE / PASS | 100 episodes, 32,212 steps, 7-D actions, three image streams, language fields, normalized adapter contracts. |
| **C4 — Native NVIDIA Curator integration** | COMPLETE / PASS | DROID→LeRobot bridge for episodes 0/49/99; native `robot-action-split`; three camera clips, one retained action span, one shared ACT2 payload, Lance persistence. |
| **C5 — Lance persistence, media integrity & recovery** | COMPLETE / PASS | Schema/provenance validation, MP4 + ACT2 integrity, deterministic recovery, evidence reconciliation, and failure injection. |
| **C6 — Ray Data quality pipeline** | COMPLETE / PASS | 3 input → 3 processed → 3 PASS; zero dropped/duplicated rows; reconciliation delta 0. |
| **C7 — Native multimodal embeddings** | COMPLETE / PASS | Native Curator text + image embeddings using BGE + DINOv2 with schema, finiteness, normalization, population, provenance, and base-data preservation checks. |

## C4 bounded native Curator fixture

The bounded fixture represents **one retained labeled action span** from three camera views:

- `observation.images.exterior_image_1_left`
- `observation.images.exterior_image_2_left`
- `observation.images.wrist_image_left`

Task:

`Put the marker in the pot`

The three Lance rows share one span group and one ACT2 action artifact. This validates the native contracts without overstating dataset diversity.

## C5 integrity and recovery

C5 validated:

- schema and provenance;
- MP4 decode/frame-count/fps;
- ACT2 binary header, shape, and finite values;
- cross-artifact consistency;
- deterministic repeated validation;
- source-mutation detection;
- evidence-baseline reconciliation; and
- synthetic failure injection across missing, empty, corrupted, mismatched, nondeterministic, and restore scenarios.

## C6 Ray Data quality result

Production result:

- **3 input rows**
- **3 processed rows**
- **3 PASS**
- **0 WARN**
- **0 FAIL**
- **0 QUARANTINED**
- **0 SKIPPED**
- **reconciliation delta = 0**

Checks covered required fields, schema/media contract versions, frame and timestamp ranges, FPS, artifact URIs, source-dataset consistency, span provenance, and record uniqueness.

## C7 native multimodal embeddings

C7 uses the native Cosmos Curator v2.9.0 `embeddings` recipe against an independent Lance working copy.

### Text

Model: `BAAI/bge-small-en-v1.5`

Persisted:

- `embedding_text_task`
- `embedding_text_subtask`
- `embedding_text_model_id`

Validated:

- task 3/3 populated
- subtask 3/3 populated
- 384 dimensions
- float32
- zero non-finite values
- L2 norm ≈ 1.0
- consistent native result-identity model ID

### Image

Model: `facebook/dinov2-small`

Persisted:

- `embedding_image`
- `embedding_image_model_id`

Validated:

- 3/3 populated
- 384 dimensions
- float32
- zero non-finite values
- L2 norm ≈ 1.0
- consistent native result-identity model ID

### Action embedding

`DEFERRED_CURRENT_FIXTURE`

The native action path requires enough distinct valid action descriptors to fit the native 97-dimensional PCA representation. This bounded fixture does not contain enough distinct action artifacts, so the project does **not** fabricate an action vector or weaken the native requirement.

## Engineering principles

- **Native-first integration** with NVIDIA Cosmos Curator.
- **Immutable milestone boundaries** using independent Lance working copies.
- **Read-only validation** of persisted outputs.
- **Evidence-backed claims** using schemas, fingerprints, hashes, model IDs, and reconciliation counts.
- **Failure transparency** separating integration defects from source-data defects.
- **Deterministic recovery** and synthetic failure injection.
- **GPU-backed execution** on an NVIDIA GeForce RTX 4090.
- **Claims discipline**: bounded fixtures validate architecture/contracts, not population-scale quality.

## Technology stack

- NVIDIA Cosmos Curator v2.9.0
- NVIDIA GPU / CUDA
- Ray / Ray Data
- Lance
- PyArrow
- LeRobot
- DROID / RLDS
- BGE (`BAAI/bge-small-en-v1.5`)
- DINOv2 (`facebook/dinov2-small`)
- Docker
- WSL2 / Ubuntu
- Python

## Roadmap through C13

### C8 — Native multimodal curation
Planned: multimodal fusion, locality clustering, semantic deduplication, balanced selection, and persisted selection verdicts.

### C9 — Checkpointing, fault tolerance & recovery
Planned: resilient stage checkpoints, interrupted-run recovery, restart semantics, partial-failure handling, and reproducibility across resumed executions.

### C10 — Performance & quality benchmarking
Planned: throughput, latency, resource utilization, GPU/CPU scaling, cost-oriented benchmarks, and quality/coverage measurements.

### C11 — Developer experience & documentation
Planned: simplified setup, reproducible commands, developer/operator workflows, tutorials, troubleshooting, and production-readiness documentation.

### C12 — Product management & competitive analysis
Planned: customer/use-case framing, ecosystem positioning, alternatives analysis, product requirements, value propositions, adoption barriers, and roadmap tradeoffs.

### C13 — Integrated validation & release readiness
Planned: end-to-end release validation, evidence reconciliation, reproducibility review, final architecture package, portfolio narrative, and release-readiness decision.

These are **roadmap items only** in this release.

## Repository layout

```text
physical-ai-data-curation/
├── configs/
├── docs/
├── evidence/
├── scripts/
├── tests/
├── C*_CLOSEOUT.md
└── README.md
```

Large datasets, model weights, Lance runtime workspaces, containers, and GPU caches should remain outside Git.

## What this release does not claim

This release does **not** claim:

- production-scale DROID curation;
- broad robot-task diversity from the three-row fixture;
- action embeddings for the bounded fixture;
- production-calibrated clustering/dedup thresholds;
- semantic retrieval quality;
- statistically meaningful fairness;
- production throughput;
- completion of C8–C13.

## Upstream

This project integrates with NVIDIA Cosmos Curator while keeping NVIDIA upstream source separate from project-specific extensions, evidence, and validation logic.

## License

Add the appropriate repository license before public release. NVIDIA Cosmos Curator and third-party model/data assets retain their respective upstream licenses and terms.
