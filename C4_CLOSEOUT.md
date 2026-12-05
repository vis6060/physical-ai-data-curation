# C4 Closeout — Native Cosmos Curator Integration

## Final status

**C4 = COMPLETE / PASS**  
**C0-C3 = COMPLETE / PASS**  
**C5-C13 = NOT_STARTED**

C4 demonstrates native NVIDIA Cosmos Curator v2.9.0 interoperability with a
deterministic DROID-100 sample converted through the official LeRobot writer.
The PC performed the runtime execution; repository-side validation consumed
only the persisted evidence.

## Milestone objective

Validate that the DROID-to-LeRobot bridge produces a LeRobot v3.0 sample
accepted by the pinned native `robot-action-split` pipeline, including the
registered `droid_lerobot` action contract, video-backed camera streams,
nominal timing provenance, valid action artifacts, and native output records.

## Implementation and environment

- Official source dataset: DROID-100, train split.
- Selected episode indexes: `0`, `49`, `99`.
- LeRobot dataset format: v3.0.
- LeRobot writer version: `0.7.0`.
- Camera features: three native video-backed streams with `use_videos=True`.
- Writer FPS: Python integer `15`; evidence timing rate remains nominal `15.0` Hz.
- Timing: `derived_nominal`; timestamps are LeRobot-managed and are not
  measured DROID timestamps.
- Cosmos Curator release: `v2.9.0`.
- Cosmos Curator commit: `84f54d844bfc6fdf839848f6644f3fc893f52209`.
- Native pipeline: `robot-action-split`.
- Native source dataset registration: `droid_lerobot`.

The user performed the PC-side Docker, Ray, GPU, bridge, and native Curator
execution. Codex performed repository-side evidence validation and closeout
only. No NVIDIA upstream source was modified.

## DROID-to-LeRobot results

The bridge evidence records three deterministic episodes with frame counts
`166`, `162`, and `511`, for **839 data frames** total. Metadata rows are not
included in that data-frame count. The bridge preserved source language,
richer action/state fields, and source provenance.

Validated Curator-facing fields:

- `action`: shape `[7]`, `float32`.
- `observation.state`: shape `[7]`, `float32`.
- `source_step_index`: NumPy shape `(1,)`, `int64`.
- Camera streams: three video features, shape `[180,320,3]`.
- Generated media files: `3` MP4 files.

## Native Cosmos Curator results

The native run evidence records:

- Three successful outputs and zero failures.
- Three Lance records.
- Three camera-view clips.
- One retained action-span group.
- One shared ACT2 action binary.
- Valid and nonempty media/action references.
- Empty error report: `[]`.
- Native Ray runtime initialization with an RTX 4090 visible.

The run log records successful completion of the native pipeline:
`3 clip(s) written, 0 failed`. The PC terminal displayed
`C4_DOCKER_EXIT=0`. No independent machine-readable process-exit-code artifact
was captured; runtime success is independently corroborated by the completion
log, run summary, PASS result, and empty error report.

## Verification evidence

`evidence/C4_PC_VALIDATION.json` records **16 PASS**, **0 FAIL**, and
**0 UNVERIFIED** checks. The validator cross-checks:

- required upstream, bridge, configuration, run, summary, error, and result files;
- native pipeline kind across the template, rendered configuration, result, and run log;
- configuration validation with `VALIDATE_EXIT_CODE=0`;
- successful runtime counts and empty errors;
- the pinned upstream commit against `C4_CURATOR_UPSTREAM_HEAD.txt`;
- the repository milestone status showing C5-C13 as `NOT_STARTED`.

The repository’s lightweight C4 static suite completed with **23 passed, 0
failed** tests. Parent repository HEAD remains
`21a832f4ccc856789beb201cc9bb688a4a9fcc11`. No commit or push was performed.

## Coverage limitations and known risks

Two unlabeled source spans were excluded during native discovery. The three
output clips are three camera views of **one retained labeled action span**;
they are not three independently curated labeled episodes. The result
therefore demonstrates native interoperability and output production for the
retained span, not broad labeled-span coverage of the full DROID-100 dataset.

Detailed Lance schema, versioned readback, referential-integrity inspection,
quality processing, embeddings, recovery, benchmarking, and downstream
milestones remain deferred to C5 and later. No production-scale or
full-dataset Curator guarantee is claimed.

## Final acceptance decision

The persisted evidence satisfies the C4 acceptance boundary. The native
Cosmos Curator v2.9.0 `robot-action-split` pipeline accepted the generated
LeRobot sample and completed with three successful outputs and zero failures.
Therefore **C4 is COMPLETE / PASS**. C5-C13 remain **NOT_STARTED** and are not
authorized or executed by this closeout.

## Milestone status

| Milestone | Status |
|---|---|
| C0 | COMPLETE / PASS |
| C1 | COMPLETE / PASS |
| C2 | COMPLETE / PASS |
| C3 | COMPLETE / PASS |
| C4 | COMPLETE / PASS |
| C5-C13 | NOT_STARTED |

