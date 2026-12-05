# C5A — Lance Readback, Schema Contracts, and Provenance Validation

## Status and scope

`C5A = COMPLETE / PASS`  
`C5B-C5C = NOT_STARTED`  
`C6-C13 = NOT_STARTED`

C5A is the first submilestone of the original C5 Lance persistence and
indexing milestone. It does not replace or broaden C5. C5A validates read-only
Lance metadata, schema contracts, record-level integrity, span/view
relationships, and provenance. C5B owns media and ACT2 payload validation;
C5C remains a later C5 submilestone for the remaining persistence/indexing
checks.

## C5A objective

Validate that the native Cosmos Curator output can be opened through the
pinned Lance API, that its required schema is readable, and that metadata rows
retain the identity and provenance relationships needed for downstream
quality and readback work.

The validator is read-only. It does not modify Lance tables, media files, or
action binaries.

## C4 baseline expectation

C4 produced the native `robot-action-split` Lance output at the PC runtime
path:

`/home/vis60/cosmos_curator_local_workspace/c4/output/lerobot-clips/lance/clips.lance`

The C4 fixture is expected to contain:

- 3 Lance records;
- 3 unique clip IDs and 3 camera views;
- 1 retained span group;
- 1 shared action URI;
- source dataset `droid_lerobot`;
- nominal native FPS `15`;
- 3 successful outputs and zero Curator failures.

The three rows are three camera views of one retained labeled action span.
Two unlabeled source spans were excluded during C4 discovery. C5A does not
reinterpret those rows as three independent action spans.

## Lance schema and record contract

The validator requires these fields to be present in the actual Lance schema:

`record_schema_version`, `media_contract_version`, `clip_id`,
`span_group_id`, `view_name`, `source_id`, `source_dataset`, `episode_id`,
`episode_index`, `subtask_index`, `subtask_name`, `task_index`, `task_name`,
`task_description`, `frame_start`, `frame_end`, `start_ns`, `end_ns`,
`native_fps`, `episode_from_timestamp`, `clip_uri`, `action_data_uri`, and
`camera_motion_annotation`.

Compatible field types are checked for text, integer, and floating-point
fields. `camera_motion_annotation` is intentionally recorded as an opaque
field at C5A so optional/null values and upstream schema representations are
not rejected without evidence. Additional actual schema fields are recorded,
not rejected.

For the pinned Cosmos Curator v2.9.0 native contract, the exact relevant
Arrow types are `int32` for `record_schema_version`,
`media_contract_version`, episode/task/frame indexes; `int64` for `start_ns`
and `end_ns`; `float64`/Arrow `double` for `native_fps` and
`episode_from_timestamp`; `string` for the short identity/task fields; and
`large_string` for `task_description`, `clip_uri`, `action_data_uri`, and
`camera_motion_annotation`. Every record must contain
`record_schema_version == 4` and `media_contract_version == 1`.

`episode_from_timestamp` is a required finite floating-point time offset in
seconds. Zero, positive fractional values, and integral-valued floats are
valid; null, integer-valued Python values, NaN, infinities, and nonnumeric
values are invalid. This does not claim measured timestamp precision.

Frame ranges use the repository contract's half-open convention:
`[frame_start, frame_end)`. C5A checks finite, nonnegative boundaries and
requires `frame_end > frame_start`; it does not infer any measured timing
accuracy from `native_fps`.

## Validation methodology

The CLI opens the supplied Lance URI through `lance.dataset(...)`, reads the
schema, and reads only the required metadata columns through the Lance table
API. It records the dataset version when exposed by the installed API. It
does not call any Lance write operation and does not read media bytes or ACT2
binary payloads.

Record-level checks include:

- positive readable row count and optional expected row count;
- nonempty unique `clip_id` values;
- nonempty span, view, source dataset, media URI, and action URI values;
- valid frame boundaries, positive FPS, and ordered timestamps when present;
- one action URI per span group while allowing multiple camera views to share
  that action URI;
- mutually consistent source/action-span provenance across records sharing a
  span group while allowing camera-specific clip, view, and clip-URI values;
- source episode, task, source dataset, and provenance aggregates;
- optional expected `source_dataset` and `native_fps` values.

## Runtime requirements and CLI

Run this command in the pinned PC Pixi environment where the Lance Python API
is already available:

```powershell
python scripts/validate_c5a_lance.py `
  --lance-uri /home/vis60/cosmos_curator_local_workspace/c4/output/lerobot-clips/lance/clips.lance `
  --evidence-dir evidence `
  --expected-rows 3 `
  --expected-source-dataset droid_lerobot `
  --expected-fps 15
```

The CLI also supports `--help`. It returns a nonzero exit code for validation
failure or insufficient runtime evidence.

## Evidence artifacts

On PC execution, the CLI writes:

- `evidence/C5A_LANCE_VALIDATION.json`: deterministic schema, aggregate,
  provenance, test, warning, error, and deferred-check evidence;
- `evidence/C5A_PC_SUMMARY.txt`: concise human-readable status and counts.

Evidence contains no image arrays, media bytes, action payloads, or binary
content. The JSON explicitly lists C5B checks that remain deferred.

## C5A versus C5B/C5C

C5A covers Lance opening, schema readback, metadata record integrity, and
provenance relationships. It may verify that URI references are nonempty and
well formed as strings, but it does not claim that referenced files were
decoded or that their contents are valid.

C5B is responsible for full media decoding, ACT2 binary inspection,
cross-file temporal synchronization, and media/action payload integrity.
C5C remains a later C5 submilestone for remaining Lance persistence/indexing
and readback requirements. Neither C5B nor C5C is implemented or executed by
this C5A implementation.

## Known limitations

- C5A validates metadata and references, not referenced payload contents.
- The C4 fixture represents one retained labeled span across three views;
  two unlabeled spans were excluded before native output.
- No full-dataset or production-scale guarantee is claimed.
