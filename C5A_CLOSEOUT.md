# C5A Closeout — Lance Readback, Schema Contracts, and Provenance Validation

## Final status

**C5A = COMPLETE / PASS**  
**C5 overall = IN_PROGRESS**  
**C5B-C5C = NOT_STARTED**  
**C6-C13 = NOT_STARTED**

C5A formally validates the C4 native Cosmos Curator Lance output at the
metadata, schema, record-integrity, span/view, provenance, nominal-timing, and
read-only boundaries. C5A does not complete the broader C5 milestone.

## Objective and implementation summary

C5A introduced the read-only CLI `scripts/validate_c5a_lance.py`, lightweight
static coverage in `tests/test_c5a_lance_static.py`, and the C5A validation
contract in `docs/C5A_LANCE_VALIDATION.md`. The validator opens the supplied
Lance URI through the pinned Lance API, reads the schema and required metadata
columns, validates record relationships, and writes deterministic JSON and
text evidence.

No Lance write operation, media decode, or ACT2 payload read is performed.

## Runtime environment and dataset

The user executed validation on the PC in the pinned Cosmos Curator/Lance
environment. The validated Lance URI was:

`/home/vis60/cosmos_curator_local_workspace/c4/output/lerobot-clips/lance/clips.lance`

The persisted runtime evidence records Lance dataset version **2** and a
successful process exit code of **0**.

## Native Lance schema contract

The actual schema matched the pinned Cosmos Curator v2.9.0 native contract:

- `record_schema_version`: non-null Arrow `int32`, every value `4`.
- `media_contract_version`: non-null Arrow `int32`, every value `1`.
- Identity/source/task fields: Arrow `string` or the contractually required
  `large_string` representations.
- Episode/task/frame indexes: non-null Arrow `int32`.
- `start_ns` and `end_ns`: non-null Arrow `int64`.
- `native_fps` and `episode_from_timestamp`: non-null Arrow `double`/
  `float64`.
- `task_description`, `clip_uri`, `action_data_uri`, and
  `camera_motion_annotation`: native `large_string` fields with the observed
  nullable properties.

The frame-boundary convention is half-open `[frame_start, frame_end)`. Native
FPS is nominal metadata; no measured timestamp precision is claimed.

## PC validation results

The authoritative `evidence/C5A_LANCE_VALIDATION.json` records:

- Status: `PASS`.
- Runtime checks passed: **28**.
- Runtime checks unverified: **0**.
- Errors: `[]`.
- Total Lance records: **3**.
- Unique clip IDs: **3**.
- Unique span groups: **1**.
- Unique camera views: **3**.
- Unique action URIs: **1**.
- Unique source episodes: **1**.
- Source dataset: `droid_lerobot`.
- Observed task: `Put the marker in the pot`.
- Provenance valid: `true`.
- Read-only validation: `true`.

The concise runtime summary is persisted in
`evidence/C5A_PC_SUMMARY.txt`; the runtime log is persisted in
`evidence/C5A_RUNTIME_LOG.txt`.

## Provenance and span/view relationship

The three Lance rows are three camera views of **one retained labeled action
span**, not three independent action spans. The validator confirmed one shared
`span_group_id`, one shared `action_data_uri`, one source episode, and three
distinct camera-view records. Camera-specific `clip_id`, `view_name`, and
`clip_uri` values are allowed to differ. Span-level source, episode, task,
frame, timing, and action provenance is mutually consistent.

## Evidence artifacts

- `evidence/C5A_LANCE_VALIDATION.json`
- `evidence/C5A_PC_SUMMARY.txt`
- `evidence/C5A_RUNTIME_LOG.txt`
- `docs/C5A_LANCE_VALIDATION.md`
- `scripts/validate_c5a_lance.py`
- `tests/test_c5a_lance_static.py`

The existing C4 evidence and closeout remain the provenance baseline and were
not reopened or modified by C5A closeout.

## Deferred scope and limitations

C5B remains responsible for:

- full MP4 decoding;
- ACT2 binary payload inspection;
- cross-file temporal synchronization;
- media/action payload integrity.

C5A validated reference strings only; it did not validate referenced file
contents. C5B-C5C and all C6-C13 work remain unexecuted. No full-dataset or
production-scale guarantee is claimed.

## Final acceptance decision

The persisted C5A runtime evidence satisfies the C5A acceptance boundary:
Lance readback, schema contracts, record integrity, span/view relationships,
provenance, nominal timing metadata, and read-only behavior all passed.
Therefore **C5A = COMPLETE / PASS**. The parent C5 milestone remains
**IN_PROGRESS** until C5B and C5C are separately authorized and completed.

| Milestone | Status |
|---|---|
| C0-C4 | COMPLETE / PASS |
| C5A | COMPLETE / PASS |
| C5B-C5C | NOT_STARTED |
| C5 overall | IN_PROGRESS |
| C6-C13 | NOT_STARTED |

