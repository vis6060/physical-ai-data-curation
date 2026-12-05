# C7 - Multimodal Embeddings

## Status and scope

`C7 = COMPLETE / PASS`  
`C0-C6 = COMPLETE / PASS`  
`C8-C13 = NOT_STARTED`

C7 adds native Cosmos Curator v2.9.0 text and image embeddings to a separate
working-copy Lance dataset. It does not alter the canonical C4-C6
`clips.lance`, perform similarity search, fuse modalities, cluster, deduplicate,
or select a release dataset. Those activities belong to C8 or later.

## Native Curator contract

C7 uses the pinned native Curator pipeline kind `embeddings`, not a custom
sentence-transformer or vision pipeline. The configuration is
`configs/C7_DROID_TEXT_IMAGE_EMBEDDINGS.yaml` and requests exactly `text` and
`image` modalities. Native defaults are retained; no custom dimensions,
clustering, deduplication, or action settings are configured.

Text inputs are `task_name` and `subtask_name`. Native outputs are
`embedding_text_task`, `embedding_text_subtask`, and
`embedding_text_model_id`. The pinned contract expects 384-dimensional,
float32, L2-normalized vectors and the native BGE family default
`BAAI/bge-small-en-v1.5`.

Image input is `clip_uri`. Native output is `embedding_image` plus
`embedding_image_model_id`; the native implementation uses the first
displayable clip frame. The pinned contract expects a 384-dimensional,
float32, L2-normalized vector and the native DINOv2 family default
`facebook/dinov2-small`.

Model IDs stored by Curator may be result-identity digests rather than literal
checkpoint names. The C7 validator records both the pinned native model
contract and the stored model-ID values without treating a digest as a model
name.

## Action embedding boundary

Action embeddings are explicitly deferred for this bounded fixture:

`action_embedding_status = DEFERRED_CURRENT_FIXTURE`

`insufficient_distinct_action_artifacts_for_native_97d_PCA_fit`

The native action representation is a 600-dimensional wrist-motion descriptor
projected through a fitted PCA basis to width 97. The current C4-C6 output has
one shared ACT2 action artifact, so C7 does not enable action embeddings,
fabricate an action vector, substitute another method, or require action
columns for PASS.

## Working-copy strategy

Native embeddings add columns to Lance. To preserve the validated artifact,
the user must copy:

```text
source:      /home/vis60/cosmos_curator_local_workspace/c4/output/lerobot-clips/lance/clips.lance
destination: /home/vis60/cosmos_curator_local_workspace/c7/clips.lance
container:   /config/c7/clips.lance
```

The existing media and action URIs may continue to reference `/config/c4/...`
because the full local workspace is mounted beneath `/config`. The preparation
script uses an independent filesystem copy, refuses an existing destination,
does not delete or overwrite the source, does not use hardlinks, and does not
copy media or ACT2 payloads.

## Preparation CLI

The user runs this in the pinned PC environment:

```text
python scripts/prepare_c7_workspace.py \
  --source-lance /home/vis60/cosmos_curator_local_workspace/c4/output/lerobot-clips/lance/clips.lance \
  --destination-lance /home/vis60/cosmos_curator_local_workspace/c7/clips.lance \
  --evidence-dir evidence/c7
```

It records `evidence/C7_PRE_EMBED_BASELINE.json`, including the source and
destination Lance versions, row/schema inventory, clip/span/view/task/source
metadata, artifact URIs, and a deterministic logical fingerprint over the
non-embedding C5 base fields. Physical Lance hashes are intentionally not used.

## Runtime sequence

The PC workflow is:

1. prepare the isolated C7 working copy;
2. validate and render the native C7 YAML with the pinned Curator CLI;
3. run native Curator `embeddings` for text and image only;
4. preserve the configuration/render/run evidence;
5. run the read-only C7 post-run validator.

Codex does not perform these runtime steps, download models, start Ray or
Docker, execute GPU inference, decode media, or access WSL.

## Validation CLI

```text
python scripts/validate_c7_embeddings.py \
  --lance-uri /home/vis60/cosmos_curator_local_workspace/c7/clips.lance \
  --baseline-evidence evidence/c7/C7_PRE_EMBED_BASELINE.json \
  --evidence-dir evidence/c7 \
  --expected-rows 3 \
  --expected-text-dim 384 \
  --expected-image-dim 384 \
  --expected-source-dataset droid_lerobot
```

The validator opens Lance read-only, checks additive schema columns and exact
fixed-size float32 vector dimensions, validates finite values and unit norms,
counts null/failed/populated rows, records model IDs and native provenance,
compares the logical base fingerprint, checks row alignment, and accepts the
current fixture's deferred action group. It writes:

Schema discovery uses the Lance/PyArrow schema's field names and field
accessors directly, including fixed-size-list child type and list size. A
schema API failure is reported as `LANCE_SCHEMA_READ_FAILURE`; it is never
converted into an empty schema or false null-vector result. Existing columns,
null row values, and valid populated vectors remain distinct validation cases.

- `evidence/C7_EMBEDDING_VALIDATION.json`
- `evidence/C7_PC_SUMMARY.txt`

Evidence contains no full embedding vectors, image frames, ACT2 arrays, or
model weights. It records `C8` as unexecuted.

## Acceptance boundary and limitations

C7 establishes native text/image embedding presence, dimensions, finiteness,
normalization, model provenance, population counts, base-row preservation, and
row alignment. Persisted PC evidence records successful native publication and
final Lance validation at version 5 for all three rows. It does not establish
semantic retrieval quality, image-search quality, fusion quality, cluster
quality, deduplication effectiveness, action embedding quality, balanced
sampling, or dataset selection. Native action embeddings remain deferred for
the bounded fixture.

## C7 versus C8

C7 produces and validates additive embedding columns only. C8 owns similarity
retrieval, multimodal fusion, clustering, deduplication, diversity policy, and
selection. No C8 functionality is included here.
