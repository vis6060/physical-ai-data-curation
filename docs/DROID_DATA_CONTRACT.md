# DROID-100 Data Contract

## Contract scope

This document defines the project's canonical interface for the official DROID-100 RLDS subset. It is not a claim that raw DROID records already conform to these fields. C2 inspected the official TFDS metadata and resolved the verified feature names, dtypes, shapes, image encodings, metadata identity, split, shard count, and metadata-derived example count. C3 PC evidence adds bounded payload-level observations for the validated 100-episode run.

The approximate size and episode count sometimes used for planning are hypotheses only: approximately 100 episodes and approximately 2 GB, subject to C2 verification. No raw data is present in C0.

## Evidence classes

1. **Upstream-documented:** semantics explicitly described by official DROID/RLDS documentation.
2. **Project-defined canonical:** stable interfaces defined here for downstream processing.
3. **Observed:** fields and shapes actually seen in the C2 `features.json` evidence.
4. **Derived:** values computed later, with a recorded derivation method; never presented as source facts.

Candidate field names and shapes are not asserted until C2. Optional fields must remain optional when absent upstream.

## C2 observed metadata schema

The official bucket is `gs://gresearch/robotics/droid_100`. Its metadata records
the internal TFDS name `r2d2_faceblur`, version `1.0.0`, and the `train` split.
The internal name is a TFDS metadata identity within the official DROID-100
bucket; it is not evidence of a different dataset.

The verified `features.json` structure is:

- `episode_metadata.file_path`: string scalar;
- `episode_metadata.recording_folderpath`: string scalar;
- variable-length `steps` sequence containing:
  - `action`: float64 `[7]`;
  - `action_dict.cartesian_position`: float64 `[6]`;
  - `action_dict.cartesian_velocity`: float64 `[6]`;
  - `action_dict.gripper_position`: float64 `[1]`;
  - `action_dict.gripper_velocity`: float64 `[1]`;
  - `action_dict.joint_position`: float64 `[7]`;
  - `action_dict.joint_velocity`: float64 `[7]`;
  - `discount`: float32 scalar;
  - `is_first`, `is_last`, `is_terminal`: boolean scalars;
  - `language_instruction`, `language_instruction_2`, `language_instruction_3`: string scalars;
  - `observation.cartesian_position`: float64 `[6]`;
  - `observation.exterior_image_1_left`, `observation.exterior_image_2_left`, `observation.wrist_image_left`: JPEG uint8 `[180, 320, 3]` images;
  - `observation.gripper_position`: float64 `[1]`;
  - `observation.joint_position`: float64 `[7]`;
  - `reward`: float32 scalar.

The C2 metadata evidence does not verify decoded values, units, coordinate
frames, timestamps, calibration, optional-field population, or record-level
episode/step semantics.

## Episode-level contract

| Canonical field | Type | Req. | Source mapping | Nullability / validation |
|---|---|---:|---|---|
| `episode_id` | string | yes | Deterministic ID from verified source identity | Non-empty; `droid100:` prefix; collision handling required |
| `dataset_name` | string | yes | Fixed project identity | Must equal `DROID-100` |
| `dataset_version` | string | yes | Verified source release or acquisition manifest | Non-empty; do not invent a release |
| `source_reference` | string | yes | Source shard/record or equivalent | Non-empty and reproducible |
| `step_count` | integer | yes | Count after verified episode parsing | Non-negative; reconcile with normalized steps |
| `language_instructions` | array of strings | yes | Upstream instruction fields, including alternatives where available | Empty array is distinct from missing source data |
| `metadata` | object | no | Verified upstream metadata | Nullable/optional; preserve unknown fields deliberately |
| `provenance` | object | yes | Project evidence and source mapping | Must identify source dataset, source reference, and contract version |
| `schema_version` | string | yes | Project contract | Fixed at `1.0.0` for C0 contracts |

## Step-level contract

| Canonical field | Type | Req. | Source mapping | Nullability / validation |
|---|---|---:|---|---|
| `episode_id` | string | yes | Canonical parent ID | Must reference one canonical episode |
| `step_index` | integer | yes | Ordered source step position | Non-negative and unique within episode |
| `observations` | object | yes | Camera and other observations | Preserve view IDs; image keys remain subject to C2 |
| `robot_state` | object or null | yes | Cartesian, joint, gripper and other verified state | Units and dimensions are unverified until C2 |
| `action` | object or null | yes | Robot action and structured action fields | Preserve representation and semantics; do not flatten silently |
| `boundary_flags` | object | yes | RLDS boundary indicators where available | Source semantics must be verified; absent flags remain unknown |
| `timestamp` | number, string, or null | yes | Source timing if documented and present | Never replace missing timestamps with fabricated measured times |
| `provenance` | object | yes | Source field paths, transforms and contract version | Required for auditability |

The inspected metadata verifies three camera keys: `wrist_image_left`,
`exterior_image_1_left`, and `exterior_image_2_left`; all are JPEG uint8 images
with shape `[180, 320, 3]`. Calibration, sampling rates, image-to-action
alignment, action units, coordinate frames, and source timestamps remain
**UNVERIFIED_C3**. Reward and discount are represented in the observed schema,
but their decoded values and runtime semantics remain unverified.

## Clip-level contract

A clip has a deterministic `clip_id`, a parent `episode_id`, a `camera_view`, half-open step range `[start_step, end_step_exclusive)`, a media reference, frame count, timing metadata, source provenance, and contract version. Clip creation must not sever the link to original robot actions, state, language, or multiview observations. If frame-to-step timing is uncertain, the uncertainty is recorded rather than hidden.

## Identifier and serialization rules

Canonical IDs use SHA-256 over UTF-8 canonical JSON with sorted keys and no insignificant whitespace, with a type prefix and explicit contract version included in the hashed payload. For example, an episode identity is derived from the verified dataset name/version plus immutable source reference; a step identity additionally includes `step_index`; a clip identity additionally includes camera view and step range. The exact serialized payload is stored in provenance. A detected digest collision is a hard integrity failure and must not be resolved by truncation or silent renaming.

## Missing, null, invalid and derived values

- **Missing:** source did not provide a field or it was not present in the verified schema.
- **Null:** the canonical field is applicable but no value is available.
- **Invalid:** a value exists but fails type, range, finiteness, decoding, or source-semantic checks.
- **Derived:** computed from source values; includes method, inputs, and version.

No missing timestamp becomes a synthetic timestamp. No absent camera or robot field is inferred from a different view or action representation. Invalid records are reported and may be quarantined under later quality gates.

## C2 completion and C3 boundary

C2 recorded the official source, isolated runtime path, local packaging counts,
metadata identity/version/split, split byte count, 31 shard lengths, their sum
of 100, and a 33-entry SHA-256 manifest. The official source license and
redistribution terms remain unverified because they were not present in the
persisted C2 evidence.

C3 decoded the TFRecord payloads through the DROID adapter for the authorized
100-episode PC validation run, reconciled episode and step records to the
metadata, and preserved source provenance. No C2 metadata observation is
promoted beyond the properties explicitly recorded in the C3 evidence.

## C3 adapter implementation clarification

The C3 adapter uses the local TFDS version directory supplied at runtime and
loads it read-only through `tfds.builder_from_directory(...)` followed by
`builder.as_dataset(split="train", shuffle_files=False)`. It creates
project-defined deterministic IDs and retains upstream source references
separately. It preserves `action` and `action_dict` as distinct structures,
maps verified state and image fields without inventing absent values, and
represents images as metadata in JSON evidence rather than materializing media.

The adapter's nullable `timestamp` remains `null` unless a verified source
timestamp is present. No units, calibration, sampling frequency, or optional
values are inferred. Runtime validation was performed in the separate PC C3
environment and is recorded in `evidence/C3_PC_VALIDATION.json`,
`evidence/C3_RUNTIME_SCHEMA.json`, and the canonical sample evidence.

## C3 observed runtime properties

The PC-generated C3 evidence verifies the following bounded observations:

- 100 episodes decoded; 32,212 total steps; minimum 13 and maximum 1,627
  steps per episode; 100 unique deterministic project episode IDs.
- `action` has observed shape `[7]` and dtype `float64`; `action_dict` remains
  a separate preserved representation.
- Observed image fields are `exterior_image_1_left`,
  `exterior_image_2_left`, and `wrist_image_left`; each is observed as
  `[180, 320, 3]` and `uint8`. Canonical JSON retains image metadata only and
  does not persist full pixel payloads.
- Observed language fields are `language_instruction`,
  `language_instruction_2`, and `language_instruction_3`.
- Boundary validation passed, non-finite numeric value count was zero, and
  runtime error count was zero for this run. Source dataset, source reference,
  split, source step index, and contract version are retained in canonical
  provenance.

These observations do not establish physical units, coordinate frames,
absolute timestamp meaning, camera calibration, synchronization precision,
sampling frequency, broader full-DROID guarantees, or production-scale
performance. Those semantics remain explicitly unverified. TFRecord payload
decoding is complete for C3's bounded validation run; downstream Lance,
Cosmos Curator, quality, embedding, and performance work remains deferred.
