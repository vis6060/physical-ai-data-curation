# C4 Cosmos Curator Next integration

## Status and boundary

`C0 = COMPLETE / PASS`  
`C1 = COMPLETE / PASS`  
`C2 = COMPLETE / PASS`  
`C3 = COMPLETE / PASS`  
`C4 = COMPLETE / PASS`  
`C5-C13 = NOT_STARTED`

C4 provides a native NVIDIA Cosmos Curator Next interoperability proof using
the persisted PC runtime evidence and repository-side validation.

## Integration path

```text
DROID-100 RLDS
  -> existing C3 DROID adapter
  -> deterministic three-episode LeRobot v3 staging dataset with native video features
  -> native Curator Next robot-action-split
  -> native Curator output
```

The bridge is required because the native `robot-action-split` recipe accepts
LeRobot v3.0 input. The bridge therefore uses LeRobot's official dataset writer
API rather than fabricating parquet, metadata, or video layout files. The
installed LeRobot version is not guessed or pinned here; the PC setup must
derive it from the pinned Cosmos Curator v2.9.0 environment or NVIDIA's native
sample instructions.

## Bridge scope

The default deterministic sample selects C3 train-iteration episode indexes
`0,49,99`. The CLI permits an explicit override. The bridge preserves the
canonical episode identity, source reference, language/task metadata, action
shape `[7]` and dtype `float64`, available robot-state fields, frame index,
and all three verified image streams:

- `exterior_image_1_left`
- `exterior_image_2_left`
- `wrist_image_left`

Generated media and LeRobot runtime files must be written only to a
user-supplied runtime directory outside this Git repository. Evidence contains
counts, identities, paths, mappings, and provenance, never full image/video
payloads.

### Native LeRobot video materialization

The three DROID camera streams are declared as native LeRobot v3 `video`
features, not `image` features, with shape `[180,320,3]` and dimension names
`[height, width, channels]`:

- `observation.images.exterior_image_1_left`
- `observation.images.exterior_image_2_left`
- `observation.images.wrist_image_left`

`LeRobotDataset.create(..., use_videos=True)` owns staging and MP4 encoding.
The bridge passes each decoded NumPy image frame to the official writer and
does not create MP4 files, invoke ffmpeg, or implement a parallel media
layout. PC evidence must record `generated_media_file_count > 0` under the
final LeRobot output tree. The exact MP4 count is intentionally not
hard-coded because LeRobot controls its native chunk/file policy.

The selected sample contains 839 data rows (`166 + 162 + 511`). The apparent
844 total in metadata inspection is not a frame count: it includes 839 data
rows plus three `meta/episodes` rows and two `meta/tasks` rows. Metadata rows
are excluded from the bridge data-frame count.

The LeRobot `task` field is the normalized primary DROID
`language_instruction` value verbatim, including an empty string. The bridge
does not substitute `language_instruction_2` or `language_instruction_3`,
propagate instructions across frames, or fabricate placeholder text. All three
language fields remain independently preserved as regular string features.

## Timing provenance

DROID's published nominal acquisition rate is 15 Hz. The LeRobot 0.7.0 writer
generates its reserved `frame_index` from the episode-local write position and
generates `timestamp = frame_index / fps`. The bridge does not define or pass
either reserved field to `add_frame`; it retains the source ordering separately
as `source_step_index` and records this explicit provenance:

At the LeRobot writer boundary, the bridge validates that the rate is a
positive whole number and passes the Python integer `15`, which is required by
LeRobot 0.7.0/PyAV video encoding. The JSON timing rate remains represented as
`15.0` for nominal-rate evidence. Fractional, zero, and negative rates are
rejected; the bridge does not use `Fraction` or silently truncate rates.

```text
source = DROID published nominal acquisition rate
rate_hz = 15
timing_type = derived_nominal
measured_timestamp = false
```

The generated timestamp is not a measured DROID timestamp. No timestamp
precision or camera synchronization accuracy is inferred.

## Native Curator boundary and compatibility risk

The user must inspect the pinned NVIDIA Cosmos Curator v2.9.0 checkout before
generating any configuration. The inspection must determine the exact native
template, pipeline runtime path, CLI/config interface, LeRobot assumptions,
output contract, and whether local launch or a container is required.

The most important compatibility risk is `source_dataset` and action-binary
behavior. The project must not pretend that DROID has a registered supported
action-binary specification. If native `robot-action-split` requires a DROID
action specification that is not available, and cannot process the generated
sample without modifying NVIDIA source, PC evidence must report C4 `BLOCKED`
with the precise incompatibility. NVIDIA Cosmos Curator source must not be
modified during C4.

The pinned NVIDIA v2.9.0 checkout already registers `droid_lerobot` and its
native DROID ACT2 contract as `action[7]` plus `state[7]`. The native
`robot-action-split` loader maps LeRobot `action` to ACT2 `action` and LeRobot
`observation.state` to ACT2 `state`. Therefore, this bridge creates
`observation.state` by concatenating the C3 cartesian position `[6]` and
gripper position `[1]`, in the documented order
`[x, y, z, rotation_0, rotation_1, rotation_2, gripper]`.

The richer original DROID state fields remain available separately as
`observation.state.cartesian_position`,
`observation.state.gripper_position`, and
`observation.state.joint_position`. The Curator-facing `action` and
`observation.state` values are explicitly converted from source `float64` to
LeRobot/Curator ACT2 `float32`; the bridge manifest records both source and
output dtypes and provenance. No NVIDIA source patch is required, and the
project does not modify `ACTION_BINARY_SPEC_BY_DATASET`.

This mapping is specifically for the pinned Cosmos Curator v2.9.0
`droid_lerobot` integration contract. It must not be generalized to every
possible LeRobot DROID representation or action/state convention.

## PC execution flow

1. Run `scripts/inspect_c4_curator_upstream.py` against the pinned checkout.
2. Persist `evidence/C4_UPSTREAM_INTEGRATION.json`.
3. Run `scripts/export_c4_lerobot_sample.py` with the local DROID version
   directory, an output directory under the C4 runtime, and the default
   indexes `0,49,99`.
4. Persist `evidence/C4_BRIDGE_SUMMARY.json` and `.txt`.
5. Obtain the native Curator template from the inspected v2.9.0 tooling; do
   not hand-write a guessed `robot-action-split` configuration.
6. Persist the exact native template and rendered configuration.
7. Run native config validation/rendering and then the native Curator recipe.
8. Persist `evidence/C4_CURATOR_RUN.txt` and
   `evidence/C4_CURATOR_RESULT.json`.
9. Run `scripts/validate_c4_pc_evidence.py` against the persisted evidence.

The persisted runtime evidence includes the pinned tag/commit, exact native
pipeline kind, rendered configuration, selected episode count, configuration
validation, Ray/GPU runtime markers, native output counts, references, and
errors. The terminal reported `C4_DOCKER_EXIT=0`; no independent
machine-readable process-exit artifact was captured. Detailed Lance schema
and readback inspection remains deferred to C5.

## C4 PASS boundary

C4 can be marked PASS only after PC evidence demonstrates that the pinned
native `robot-action-split` interface accepted the generated three-episode
LeRobot sample and completed within the documented compatibility boundary,
without modifying NVIDIA source or claiming unsupported DROID action semantics.
Missing or incompatible native action-binary support must remain a recorded
blocker rather than being bypassed.

C4 proves native Curator interoperability.

C5 validates the resulting Lance persistence, schema, versions, relationships,
and readback in depth.
