# C5B Closeout — Media/ACT2 Payload Integrity and Cross-Artifact Validation

## Final status

**C5B = COMPLETE / PASS**  
**C5 overall = IN_PROGRESS**  
**C5C = NOT_STARTED**  
**C6-C13 = NOT_STARTED**

## Objective and relationship to C5A

C5B validates the durable media and ACT2 artifacts referenced by the native
Cosmos Curator Lance output. It follows C5A, which validated Lance readback,
schema, record integrity, span/view relationships, provenance, and read-only
access. C5B extends that boundary to MP4 decoding, native ACT2 decoding,
hashes, and cross-artifact frame/FPS/duration relationships. It does not
modify Lance, media, or action files.

## Runtime environment

The user performed the runtime validation on the PC in the pinned Cosmos
Curator v2.9.0 environment. The validated Lance URI was:

`/home/vis60/cosmos_curator_local_workspace/c4/output/lerobot-clips/lance/clips.lance`

The corresponding config root was:

`/home/vis60/cosmos_curator_local_workspace`

Persisted evidence records Lance dataset version **2**, C5B status **PASS**,
read-only validation, and zero validation errors. The runtime log contains
two non-blocking Pixi manifest deprecation warnings (`platform` versus
`subdir`).

## MP4 validation results

Three distinct camera-view MP4 files were opened and fully decoded. Each had
the following observed properties:

- container: MOV/MP4 family;
- codec: `libdav1d`;
- dimensions: `320 x 180`;
- decoded frames: `166`;
- stream FPS: `15.0`;
- time base: `1/15360`;
- first timestamp: `0.0`;
- last timestamp: `11.0`;
- duration: `11.066667` seconds;
- nonempty regular file with a recorded SHA-256 digest.

The three validated views were `observation.images.exterior_image_1_left`,
`observation.images.exterior_image_2_left`, and
`observation.images.wrist_image_left`.

## ACT2 native-decoder results

One shared action artifact was opened read-only and decoded with the pinned
native API:

`cosmos_curator.next.media.action_binary.decode_action_bin`

The native header parser was also recorded. The artifact reported ACT2 format
version **2**, little-endian float32 storage (`<f4`), frame record size **56**
bytes, frame data offset **1024**, and **166** frame records. The header magic,
layout, offsets, source dataset, and registered spec were valid.

The native `droid_lerobot` contract was:

| Field | Decoded shape | Dtype | Non-finite values |
|---|---:|---|---:|
| `action` | `[166, 7]` | `float32` | 0 |
| `state` | `[166, 7]` | `float32` | 0 |

The action and state arrays each contained 1,162 finite values. Evidence stores
only compact shape, dtype, finite-count, minimum, and maximum summaries; it
does not store the raw arrays.

## Artifact hashes

The evidence recorded these content hashes:

| Artifact | Size | SHA-256 |
|---|---:|---|
| `observation.images.exterior_image_1_left` MP4 | 1,450,199 bytes | `8635ea9c127a8e0c6129e8f5814d62d61418b686526fc89b92286ff042aeec66` |
| `observation.images.exterior_image_2_left` MP4 | 1,369,118 bytes | `36926ac3d683775edfb5e8869ab9246980fbfb5823979bd78ee83fb72c4e80f` |
| `observation.images.wrist_image_left` MP4 | 667,162 bytes | `80626b4dc314c3772db04e6e20bf7593a01da6c8f05d513e81e4ad81a6bbbdd0` |
| Shared `droid_lerobot` ACT2 artifact | 10,320 bytes | `a82b2d678426061070c69fe50013aa704d471373ae4ee6386f330aa0afeccea2` |

The hashes identify the validated bytes. They are not interpreted as clip or
action identity values.

## Frame, FPS, and duration integrity

The validator used the repository's half-open Lance convention
`[frame_start, frame_end)`. All three camera records matched the expected
span length of **166** decoded frames. The shared ACT2 artifact also contained
**166** frames. All views reported nominal **15.0 Hz**, and their durations
were mutually consistent and consistent with the frame-count/FPS relationship.

`native_fps` remains nominal metadata. No measured source timestamp accuracy
or sub-frame synchronization precision is claimed. The evidence explicitly
leaves stronger cross-camera PTS alignment unverified rather than asserting it.

## Cross-artifact integrity and provenance

The persisted report records `cross_artifact_valid: true`, `read_only: true`,
and `errors: []`. It validated three unique clip IDs, three unique views, one
span group, one shared action URI, one represented source episode
(`droid_lerobot:0`), source dataset `droid_lerobot`, and task
`Put the marker in the pot`.

The three Lance rows are three camera views of **one retained labeled action
span**, not three independent action spans. The shared action artifact is
therefore the expected relationship; one ACT2 file per camera is not
required.

## Evidence artifacts

- `evidence/C5B_MEDIA_ACTION_VALIDATION.json`
- `evidence/C5B_PC_SUMMARY.txt`
- `evidence/C5B_RUNTIME_LOG.txt`
- `docs/C5B_MEDIA_ACTION_VALIDATION.md`
- `scripts/validate_c5b_media_action.py`
- `tests/test_c5b_media_action_static.py`

The evidence reports three PASS checks, zero unverified checks, and zero
errors. No raw video frames, image payloads, or complete action/state arrays
are persisted in the JSON evidence.

## Limitations and deferred scope

- Stronger cross-camera PTS alignment and synchronization precision are not
  claimed.
- Native FPS is nominal, not a measured source clock.
- The result covers the retained C4 span and its three views, not the two
  unlabeled source spans excluded during C4 discovery or the full DROID-100
  dataset.
- C5C remains responsible for failure injection, recovery,
  reproducibility, restart/idempotency, and remaining C5 resilience checks.
- No production-scale guarantee is implied.

The runtime log does not include a separate machine-readable process-exit-code
artifact. The persisted validator status is PASS with zero errors and the
runtime evidence is internally consistent; this closeout records the missing
independent exit-code artifact explicitly.

## Final acceptance decision

The persisted PC evidence satisfies the C5B media, native ACT2, hashing,
frame-count, FPS, duration, provenance, cross-artifact, and read-only
acceptance boundary. Therefore **C5B = COMPLETE / PASS**. The parent C5
milestone remains **IN_PROGRESS** until C5C is separately authorized and
completed. C5A remains complete, and C6-C13 remain unexecuted.

| Milestone | Status |
|---|---|
| C0-C4 | COMPLETE / PASS |
| C5A | COMPLETE / PASS |
| C5B | COMPLETE / PASS |
| C5 overall | IN_PROGRESS |
| C5C | NOT_STARTED |
| C6-C13 | NOT_STARTED |
