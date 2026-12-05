# C5B — Media/ACT2 Payload Integrity and Cross-Artifact Validation

## Status and boundary

`C5B = IMPLEMENTED / AWAITING_PC_VALIDATION`  
`C5A = COMPLETE / PASS`  
`C5C = NOT_STARTED`  
`C6-C13 = NOT_STARTED`

C5B is the second subdivision of the original C5 Lance persistence and
indexing milestone. It validates already-produced Curator media and action
artifacts read-only. It does not regenerate, rewrite, or publish any artifact.

## Objective

The CLI `scripts/validate_c5b_media_action.py` opens the existing Lance
records, safely resolves their `file:///config/...` references below a
caller-supplied root, hashes the referenced files, fully decodes each MP4 with
PyAV, and decodes each unique ACT2 file through the pinned native Curator
decoder. It then checks frame-count, FPS, duration, provenance, span, and
cross-artifact relationships without retaining frames or raw action arrays.

The runtime validator is intentionally not run by Codex. The user runs it in
the pinned Cosmos Curator environment after the C5B implementation is reviewed.

## Native ACT2 contract

The pinned Curator v2.9.0 module is
`cosmos_curator.next.media.action_binary`. C5B uses its
`decode_action_bin`, native header parser, registered action specification, and
`droid_lerobot` registry entry. The validated contract is the native
self-describing ACT2 format with little-endian float32 per-frame fields:

| Field | Shape per frame | Storage dtype |
|---|---:|---|
| `action` | `[7]` | `float32` |
| `state` | `[7]` | `float32` |

The decoder, not this project, owns ACT2 framing, magic/version, offsets, and
registered-spec interpretation. C5B rejects a wrong spec, field set, shape,
dtype, frame count, truncated decode, or non-finite numeric payload.

## MP4 and cross-artifact checks

For each distinct clip URI, C5B requires one regular nonempty file, exactly one
video stream, valid dimensions and FPS, monotonic exposed PTS values, and a
complete decode. The decoded count must equal the repository's half-open Lance
span `frame_end - frame_start`. For each span group, all views must agree on
frame range, nominal FPS, frame count, and compatible duration. One shared ACT2
artifact for multiple camera views is valid and expected; one action binary per
camera is not required.

`native_fps` remains nominal metadata. C5B does not claim measured source
timestamp precision or sub-frame camera synchronization. If stronger PTS
alignment is unavailable from the native encoding contract, the evidence
records that limitation explicitly.

## URI and read-only rules

Use `--config-root` for the host directory corresponding to Curator's
`file:///config/` namespace. Only `file:///config/...` URIs are accepted.
Traversal, absolute alternate namespaces, missing files, directories, and
zero-byte files fail validation. The script only calls Lance read APIs,
`Path.read_bytes`, PyAV decode, the native ACT2 decoder, and hashing. It has no
Lance write, media write, action write, Curator pipeline, Ray, Docker, or DROID
TFRecord operation.

## Usage

```text
python scripts/validate_c5b_media_action.py \
  --lance-uri /home/vis60/cosmos_curator_local_workspace/c4/output/lerobot-clips/lance/clips.lance \
  --config-root "$HOME/cosmos_curator_local_workspace" \
  --evidence-dir evidence \
  --expected-source-dataset droid_lerobot \
  --expected-fps 15 \
  --expected-views \
    observation.images.exterior_image_1_left \
    observation.images.exterior_image_2_left \
    observation.images.wrist_image_left
```

The runtime writes `evidence/C5B_MEDIA_ACTION_VALIDATION.json` and
`evidence/C5B_PC_SUMMARY.txt`. Evidence contains metadata, hashes, compact
array summaries, comparison results, tests, warnings, and errors; it never
embeds video frames, raw ACT2 bytes, or complete action/state arrays.

## C4 baseline expectations

The C4 fixture has three Lance rows, three camera-view clips, one retained
labeled span group, one shared ACT2 action artifact, source dataset
`droid_lerobot`, and nominal 15 Hz timing. The three views are not three
independent action spans. Two unlabeled source spans were excluded during C4
discovery.

## C5A/C5C responsibilities

C5A validated Lance readback, schema, record integrity, span/view
relationships, provenance, and read-only behavior. C5B adds the referenced
MP4/ACT2 and cross-artifact checks described above. C5C remains responsible for
failure injection, recovery/reproducibility, restart/idempotency, and any
remaining C5 resilience requirements. C5B does not mark C5 complete.

## Runtime requirements and limitations

PC validation requires the pinned Cosmos Curator v2.9.0 Pixi environment with
Lance, PyAV, NumPy, and the native `cosmos_curator.next.media.action_binary`
module available. Codex static tests use only fakes and temporary tiny files;
they do not validate the real Lance dataset, MP4 files, or ACT2 bytes. No
production-scale, full-DROID, physical-unit, synchronization-precision, or
media codec guarantee is claimed until the user records the actual C5B runtime
evidence.
