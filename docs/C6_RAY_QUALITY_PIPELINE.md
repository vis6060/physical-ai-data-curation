# C6 - Ray Data Quality Pipeline

## Status and scope

`C6 = COMPLETE / PASS`  
`C0-C5 = COMPLETE / PASS`  
`C7-C13 = NOT_STARTED`

C6 is a read-only quality-processing milestone over the persisted C5 Lance
metadata and artifact references. It does not regenerate media, decode MP4 or
ACT2 payloads, write Lance, or modify source artifacts. Payload integrity was
validated by C5B; C6 checks metadata/reference quality and auditable record
reconciliation.

## Objective and input contract

The CLI `scripts/run_c6_ray_quality.py` reads the Lance metadata at a caller-
supplied URI and config-root, projects each row into Ray Data, applies
deterministic record-level checks, and writes one compact terminal quality
result per input row. The current C5 fixture is expected to contain three
records, three views, one retained span group, one shared action URI, source
dataset `droid_lerobot`, task `Put the marker in the pot`, nominal FPS 15, and
166 retained frames. These are expectations for the current fixture, not
hard-coded assumptions in the reusable validator.

The three rows remain three camera views of one retained labeled action span,
not three independent spans.

## Ray Data execution architecture

At runtime the CLI opens Lance through the existing read-only C5 helper, builds
deterministic duplicate/span context, preserves the complete C6 input field
set from the Lance schema, creates a Ray Dataset with `ray.data.from_items`,
applies the validator through Ray Data `map`, collects one result per input
row, sorts results deterministically, and aggregates dataset-level metrics.
The source-column assertion runs before Ray processing so projection bugs are
reported as `LANCE_READ_FAILURE`, rather than as record-level missing-data
failures. CPU-only execution is supported. Without `--ray-address`, the CLI
uses normal local `ray.init(...)` (optionally with `--max-workers`); with
`--ray-address`, it connects to that Ray address. The obsolete `--local-mode`
option is not exposed. No GPU resource is requested. The CLI does not write
Lance or create another production data store.

## Terminal quality statuses

Every input row receives exactly one status:

- `PASS`: all active checks pass;
- `WARN`: usable with a non-fatal concern;
- `FAIL`: a required quality contract failed;
- `QUARANTINED`: failure is reported as isolated for review;
- `SKIPPED`: a check could not be evaluated and a nonempty reason is recorded.

`SKIPPED` never counts as `PASS`. C6 reports quarantine status only; it does
not move, delete, rewrite, or physically quarantine artifacts.

## Record-level checks

C6 checks required-field completeness while distinguishing missing, null, and
empty values; schema/media contract versions; unique clip identifiers;
half-open frame ranges; finite timestamps and positive nominal FPS; derived
frame count and duration; safe URI resolution and reference existence when a
config root is supplied; shared action references across views; and
span-level provenance consistency. Camera-specific clip IDs, view names, and
clip URIs may differ.

C6 does not decode referenced video or ACT2 files. Native FPS is nominal, and
no measured synchronization precision is inferred.

## Reason-code taxonomy

Stable codes include `MISSING_REQUIRED_FIELD`, `NULL_REQUIRED_FIELD`,
`EMPTY_REQUIRED_FIELD`, `DUPLICATE_CLIP_ID`, `INVALID_FRAME_RANGE`,
`INVALID_FPS`, `INVALID_TIME_RANGE`, `INVALID_EPISODE_TIMESTAMP`,
`DURATION_BELOW_THRESHOLD`, `DURATION_ABOVE_THRESHOLD`, `INVALID_URI`,
`PATH_ESCAPE_ATTEMPT`, `MISSING_ARTIFACT_REFERENCE`,
`SPAN_PROVENANCE_MISMATCH`, `SOURCE_DATASET_MISMATCH`, `SKIPPED_CHECK`,
`RAY_TASK_FAILURE`, and `RECONCILIATION_FAILURE`.

## Dataset metrics and reconciliation

The report aggregates input, processed, terminal, and status counts; a
reconciliation delta; completeness; unique clips/spans/views/action URIs and
episodes; source/task/view distributions; frame and duration statistics;
missing/null/empty field counts; invalid URI count; and provenance mismatch
count.

The core invariant is:

`input_records == PASS + WARN + FAIL + QUARANTINED + SKIPPED`

and `processed_records == terminal_status_records`. A nonzero delta produces
dataset failure and is never silently ignored. Ray task failures become
explicit per-record `FAIL` results with `RAY_TASK_FAILURE`.

## Threshold classification

Optional duration bounds supplied through `--min-duration-s` and
`--max-duration-s` are labeled `PROVISIONAL`; violations produce `WARN` unless
`--fail-on-warn` is supplied. Unconfigured bounds are recorded as `DEFERRED`.
C6 does not establish production, clinical, or robotics thresholds.

## CLI usage

```text
python scripts/run_c6_ray_quality.py `
  --lance-uri /home/vis60/cosmos_curator_local_workspace/c4/output/lerobot-clips/lance/clips.lance `
  --config-root /home/vis60/cosmos_curator_local_workspace `
  --evidence-dir evidence `
  --expected-source-dataset droid_lerobot `
  --expected-fps 15 `
  --max-workers 4
```

Additional options are `--min-duration-s`, `--max-duration-s`,
`--ray-address`, `--max-workers`, and `--fail-on-warn`. `--help` is supported.
The CLI returns nonzero for dataset-level `FAIL` or execution failure.

## Evidence outputs

Runtime execution writes `evidence/C6_RAY_QUALITY_REPORT.json`,
`evidence/C6_RAY_RECORD_RESULTS.jsonl`, and `evidence/C6_PC_SUMMARY.txt`.
The JSON report contains deterministic metrics, thresholds, status counts,
schema/version, warnings, errors, and checks. JSONL contains exactly one
compact terminal result per input row. Evidence contains no video frames, raw
ACT2 payloads, or large numeric arrays.

## Read-only guarantees and limitations

The implementation reuses C5 URI and Lance read helpers and contains no Lance
write operation, media writer, ACT2 decoder call, or GPU requirement. Static
tests use synthetic rows, mocks, and temporary files only.

C6 establishes structural metadata/reference quality and reconciliation. It
does not establish semantic robot-behavior correctness, label correctness,
visual quality, physical units, measured synchronization, regenerated-artifact
reproducibility, distributed fault tolerance, or production-scale
performance.

## C6 versus C7

C7 owns multimodal embedding generation and embedding-quality validation. C6
does not create embeddings or begin any later milestone.
