# C2 DROID-100 Inspection

## Result

**C2 status: COMPLETE / PASS**, based on the PC-generated evidence persisted in
`evidence/C2_PC_EVIDENCE.txt`, `evidence/C2_DROID100_SHA256.txt`, and
`evidence/C2_METADATA_INSPECTION.txt`. Codex did not access WSL, download data,
hash files, parse TFRecord payloads, or execute a runtime pipeline.

## Acquisition and packaging

| Item | Verified result |
|---|---|
| Official source | `gs://gresearch/robotics/droid_100` |
| Local runtime location | `/home/vis60/physical-ai-data-curation-runtime/c2/data/droid_100` |
| Repository separation | Outside OneDrive/Git repository |
| Local size | Approximately 2.1G; 2,192,615,094 recorded bytes |
| Total files | 33 |
| TFRecord shards | 31 |
| Metadata | `dataset_info.json`, `features.json` |
| Internal TFDS name | `r2d2_faceblur` |
| Metadata version | `1.0.0` |
| Split | `train` |
| Split `numBytes` | `2,192,594,069` |
| Examples represented by `shardLengths` | 100 |

The official DROID-100 bucket identity is the project/source identity. The
internal name `r2d2_faceblur` is the name recorded by the TFDS metadata inside
that bucket and does not indicate that a different dataset was downloaded.

## Verified feature structure

The inspected `features.json` records an `episode_metadata` object with:

- `file_path`: string scalar;
- `recording_folderpath`: string scalar.

It records a variable-length `steps` sequence. Verified step fields are:

- `action`: float64 vector of shape `[7]`, described as six joint velocities plus one gripper position;
- `action_dict`: float64 vectors for `cartesian_position[6]`, `cartesian_velocity[6]`, `gripper_position[1]`, `gripper_velocity[1]`, `joint_position[7]`, and `joint_velocity[7]`;
- `discount`: float32 scalar;
- `is_first`, `is_last`, and `is_terminal`: boolean scalars;
- `language_instruction`, `language_instruction_2`, and `language_instruction_3`: string scalars;
- `observation.cartesian_position[6]`, `observation.gripper_position[1]`, and `observation.joint_position[7]`: float64 vectors;
- `observation.exterior_image_1_left`, `observation.exterior_image_2_left`, and `observation.wrist_image_left`: JPEG-encoded uint8 images with shape `[180, 320, 3]`;
- `reward`: float32 scalar.

These are metadata-schema observations only. They are not claims about decoded
payload values, units, timing, calibration, or population rates.

## Integrity and remaining unknowns

The PC-generated SHA-256 manifest contains 33 entries covering the two metadata
files and all 31 TFRecord shards. Codex did not recompute those hashes.

Remaining C3 questions include payload decoding, actual episode/step records,
timestamp availability, action units and coordinate frames, robot identity,
camera calibration, image-to-action alignment, optional-field population,
decoding fidelity, and license/redistribution terms. TFRecord payload decoding
is explicitly deferred to the C3 adapter implementation.
