# C7 Closeout - Multimodal Embeddings

## Final status

**C7 = COMPLETE / PASS**  
**C0-C6 = COMPLETE / PASS**  
**C8-C13 = NOT_STARTED**

## Objective

C7 adds and validates native NVIDIA Cosmos Curator v2.9.0 text and image
embeddings for the bounded C4-C6 Lance fixture. The milestone validates
native model contracts, persisted vector structure, model identity, finite
values, L2 normalization, row alignment, and preservation of the canonical
base data. It does not perform similarity search or dataset selection.

## Architecture and working-copy strategy

The PC workflow copied the canonical C4-C6 Lance dataset into the isolated C7
working copy at `/home/vis60/cosmos_curator_local_workspace/c7/clips.lance`
(mounted as `/config/c7/clips.lance`). Native Curator's `embeddings` recipe
was run against that working copy with exactly the `text` and `image`
modalities. The canonical C4-C6 Lance dataset was preserved; C7 added five
embedding columns only to the working copy.

The final persisted runtime log records text publication for 3/3 rows, image
publication for 3/3 rows, and the working copy advancing to Lance version 5.
The recorded `C7_EMBEDDING_EXIT_CODE=0` and the independent validator result
confirm successful completion.

## Native Curator configuration and model provenance

The rendered configuration records pipeline kind `embeddings`, requested
modalities `text` and `image`, and no enabled action modality. The pinned
native contracts were:

- Text: BGE, `BAAI/bge-small-en-v1.5`, 384 dimensions, L2 normalization.
- Image: DINOv2, `facebook/dinov2-small`, 384 dimensions, L2 normalization.

The model IDs persisted in Lance are native result-identity digests, not
literal checkpoint names:

- Text task/subtask model ID:
  `baa06ef6e74c42d0c4809fba8cf3782fc30d3f2bec668c7a66d2e478f4037acf`
- Image model ID:
  `918d00b3d79653a582796851942b617ad395a71bf31ca5273bd370d548587bbb`

## Embedding results

The final validation evidence records three applicable, three populated, zero
null, and zero failed rows for each field:

| Modality/field | Population | Dimension | Dtype | Finite values | Non-finite values |
|---|---:|---:|---|---:|---:|
| `embedding_text_task` | 3/3 (100%) | 384 | float32 | 1,152 | 0 |
| `embedding_text_subtask` | 3/3 (100%) | 384 | float32 | 1,152 | 0 |
| `embedding_image` | 3/3 (100%) | 384 | float32 | 1,152 | 0 |

All three vector fields were independently read from the persisted Lance
table. Their schema is `fixed_size_list<float32>[384]`; model-ID fields are
non-null strings as recorded by the validator. The recorded norm statistics
are effectively unit norm and the validator marked L2 normalization valid for
all populated vectors.

## Schema and base-data preservation

The final schema contains the five native embedding fields:

- `embedding_text_task`
- `embedding_text_subtask`
- `embedding_text_model_id`
- `embedding_image`
- `embedding_image_model_id`

The validator recorded `embedding_columns_additive = true`, retained all C5
base fields, preserved three rows and row alignment, and preserved the source
dataset `droid_lerobot`. The base fingerprint before and after embedding was
identical:

`fbba65bad4f52b1e035e305c6e06db3b6874e0e652d76f5dd50baceea79e59de`

The three clip IDs, one span group, and three camera views remain represented.
They are three camera views of one retained labeled action span, not three
independent action spans.

## Action-embedding boundary

Action embeddings remain explicitly deferred:

`action_embedding_status = DEFERRED_CURRENT_FIXTURE`

Reason:
`insufficient_distinct_action_artifacts_for_native_97d_PCA_fit`

The bounded fixture has one shared ACT2 action artifact, which is insufficient
for the pinned native 97-dimensional PCA action-embedding fit. No custom action
embedding was generated and no action-embedding quality claim is made.

## Resolved implementation findings

Two implementation/integration issues were resolved before the final PASS:

1. The downloaded checkpoints were under Hugging Face model-ID directories,
   while the native runtime expected Curator registry-key directories. Local
   aliases were created in the PC runtime workspace. Smoke validation confirmed
   that BGE loaded with dimension 384 and DINOv2 loaded with model type
   `dinov2`.
2. The first validator readback treated the Lance schema as empty. The validator
   was corrected to use the pinned Lance/PyArrow schema APIs and to distinguish
   schema-read failures from missing columns. The final validator independently
   read all five embedding fields and passed.

These were implementation/integration defects, not source-data defects.

## Evidence and validation

The closeout relies on the persisted artifacts:

- `evidence/C7_PRE_EMBED_BASELINE.json`
- `evidence/C7_EMBEDDING_VALIDATION.json`
- `evidence/C7_PC_SUMMARY.txt`
- `evidence/C7_RUNTIME_LOG.txt`
- `evidence/C7_VALIDATION_LOG.txt`
- `evidence/C7_CONFIG_RENDERED.yaml`

The final validator evidence records `status = PASS`, `lance_version = 5`,
`row_count = 3`, `errors = []`, `read_only = true`, and `c8_executed = false`.
No full vectors, image frames, action arrays, or model weights were persisted
in the evidence.

## Limitations and C8 boundary

This is a bounded three-row fixture with one retained labeled action span and
three camera views. C7 establishes structural and native model-contract
validity, not semantic retrieval usefulness. It makes no claim about
similarity quality, multimodal fusion, clustering, deduplication, balanced
sampling, dataset selection, production-scale throughput, cross-hardware
reproducibility, or action-embedding quality. Stored model IDs are native
result-identity digests. Embedding quality here means structural/model-contract
validity, not task-level semantic usefulness.

C8 remains responsible for similarity retrieval, fusion, clustering,
deduplication, diversity policy, and selection. The persisted evidence records
`C8_EXECUTED=false`.

## Final acceptance decision

The persisted PC runtime and final independent validation establish successful
native text and image embedding publication, valid 384-dimensional float32
finite L2-normalized vectors, correct model provenance, additive schema
changes, preserved base data, and no C8 execution. Therefore **C7 = COMPLETE /
PASS**. C8-C13 remain **NOT_STARTED**.
