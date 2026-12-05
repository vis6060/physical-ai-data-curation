# C3 DROID/RLDS Adapter

## Status and boundary

This document describes the C3 implementation only. The implementation is
complete pending user execution against the local DROID-100 TFDS directory:

`C0 = COMPLETE / PASS`  
`C1 = COMPLETE / PASS`  
`C2 = COMPLETE / PASS`  
`C3 = IMPLEMENTED / AWAITING_PC_VALIDATION`  
`C4-C13 = NOT_STARTED`

No runtime property in this document is marked verified until the user returns
the C3 PC evidence. The adapter does not execute during this Codex task.

## Purpose and C2 inputs

`src/droid_adapter.py` provides a compact, read-only adapter for the local
TFDS DROID-100 version directory documented by C2. It uses the verified C2
feature structure: episode metadata, a variable-length `steps` sequence,
action and action_dict, state/observation fields, language fields, boundary
flags, reward, discount, and three JPEG image observations.

The runtime dataset directory is supplied through `--dataset-dir`; no path is
hard-coded into adapter source. The adapter does not download data, call
`download_and_prepare`, materialize media, create clips, write Lance data, or
invoke other pipeline frameworks.

## TFDS loading

TensorFlow Datasets is imported lazily. Runtime loading uses:

```python
tfds.builder_from_directory(dataset_version_directory)
builder.as_dataset(split=split, shuffle_files=False)
```

The default split is `train`. The builder-provided version is carried into
canonical records. Iteration is deterministic because file shuffling is
disabled and the adapter preserves the dataset's iteration order.

## Canonical episode mapping

Each episode produces the project-defined fields:

- `episode_id`
- `dataset_name = DROID-100`
- `dataset_version`
- `source_reference`
- `step_count`
- `language_instructions`
- `schema_version = 1.0.0`
- `provenance`

The source reference prefers `episode_metadata.file_path`, then
`episode_metadata.recording_folderpath`, and uses an explicit
`episode-index:<n>` fallback only when both source fields are absent. The
fallback is project-derived and is not claimed to be an upstream DROID ID.

## Canonical step mapping

Steps preserve `episode_id`, zero-based `step_index`, boundary flags, the
three language fields, reward, discount, action, action_dict, verified state
fields, verified image fields, a nullable timestamp, and provenance.

`action` and `action_dict` remain separate representations. State fields remain
under `robot_state`; image observations remain under metadata-only `observations.images`.
No action or state representation is silently flattened.

## Deterministic IDs and provenance

IDs use SHA-256 over compact UTF-8 JSON with sorted keys containing dataset
identity, dataset version, source reference, contract version, and—only for a
step—`step_index`. Episode IDs use `droid100:episode:<hex>` and step IDs use
`droid100:step:<hex>`. This is a project identity, not an upstream DROID ID.

Every canonical record retains the source reference, source field paths,
source split where applicable, source step index, and contract version.

## Missing, null, and numeric behavior

Missing optional source values are not fabricated. Missing timestamps remain
`null`; no measured timestamp is synthesized. Missing source mappings remain
empty or `null` according to the canonical contract. UTF-8 byte strings are
decoded defensively with replacement for malformed bytes. Tensor/NumPy scalars,
arrays, booleans, and strings use explicit conversion helpers while retaining
dtype and shape metadata.

## Image handling

C3 is an adapter milestone, not media materialization. Image values are not
written to disk, transcoded, or converted into video. Canonical JSON summaries
contain only field name, dtype, shape, JPEG encoding metadata, and
`payload_included: false`. The adapter may expose decoded values to a direct
downstream caller, but the validation evidence never serializes full image
arrays.

## PC validation harness

The user installs the separate C3 requirements and runs:

```text
python scripts/run_c3_adapter_validation.py \
  --dataset-dir <path-to-droid_100/1.0.0> \
  --output-dir evidence \
  --expected-episodes 100
```

The harness disables GPU visibility before TensorFlow import, validates all
expected episodes, records recoverable episode errors, checks IDs, step
indexes, boundaries, provenance, expected fields, and non-finite numeric
values, and writes compact evidence:

- `evidence/C3_PC_VALIDATION.json`
- `evidence/C3_RUNTIME_SCHEMA.json`
- `evidence/C3_EPISODE_SUMMARY.jsonl`
- `evidence/C3_SAMPLE_CANONICAL.json`
- `evidence/C3_PC_SUMMARY.txt`

## Runtime isolation and limitations

`requirements-c3.txt` is separate from the C1 Cosmos Curator Pixi environment.
Codex static tests do not require TensorFlow, TensorFlow Datasets, the runtime
dataset, or any downloaded artifact. The harness does not start Ray, execute
Cosmos Curator, write Lance, generate embeddings, create video, or execute C4.

Payload-level episode/step semantics, decoded values, timing, units,
calibration, image alignment, optional-field population, and full-dataset
validation remain pending until the user runs the PC command and returns the
five C3 evidence files. C3 does not complete C4 or later milestones.
