# C5C — Recovery, Reproducibility, and Failure-Mode Validation

## Status and scope

`C5C = IMPLEMENTED / AWAITING_PC_VALIDATION`  
`C5A = COMPLETE / PASS`  
`C5B = COMPLETE / PASS`  
`C5 overall = IN_PROGRESS`  
`C6-C13 = NOT_STARTED`

C5C is the third and final subdivision of C5. It validates the same durable
artifact set already validated by C5A and C5B. It does not regenerate or
repair production artifacts and does not replace C5A or C5B.

## Objective

`scripts/validate_c5c_recovery.py` proves, at runtime on the user's PC, that
the persisted Lance/media/ACT2 graph can be read repeatedly and deterministically,
that source bytes remain stable, that prior evidence agrees with current facts,
and that invalid inputs fail with explicit machine-readable classifications.

The implementation is read-only for production artifacts. Failure injection
uses only a temporary sandbox containing tiny synthetic files. Recovery means
detect → external restore → revalidate; the validator never repairs production
files.

## Baseline inventory and fingerprint

The baseline graph is read from Lance and includes the dataset version, record
and span/view inventory, source datasets and episodes, task labels, durable
MP4/ACT2 URIs, file sizes, and SHA-256 values. The deterministic fingerprint
input contains stable schema and identity metadata plus sorted artifact URI,
size, and digest tuples. Canonical JSON uses sorted keys and compact separators.

The fingerprint excludes wall-clock time, absolute temporary paths, process
IDs, random values, and evidence-generation timestamps. Reordering semantically
unordered lists does not change the fingerprint; changing an artifact digest
does.

## Repeatability and restart safety

The baseline mode independently re-reads Lance and revalidates the media and
ACT2 artifacts for each repeat. The default is three repeats and can be
changed with `--repeat-count`. It compares dataset version, identities, URI
sets, sizes, hashes, structural media/action summaries, cross-artifact checks,
and the fingerprint for every repeat.

Before and after source maps contain only size and SHA-256 values. The
`source_mutation` field is `true` only when at least one captured production
artifact differs in size or SHA-256; identical maps produce
`source_mutation = false`. If the maps cannot be captured, the value remains
unavailable rather than being treated as a mutation. Stable before/after values
establish read-only byte preservation; modification times are not used as the
primary proof. C5C does not claim deterministic
regeneration, cross-version reproducibility, cross-hardware reproducibility,
or distributed Curator crash recovery.

## Failure taxonomy

C5C reports explicit codes rather than one generic validation failure:

`MISSING_LANCE`, `LANCE_OPEN_FAILURE`, `SCHEMA_MISMATCH`, `MISSING_CLIP`,
`EMPTY_CLIP`, `CLIP_HASH_MISMATCH`, `CLIP_DECODE_FAILURE`, `MISSING_ACTION`,
`EMPTY_ACTION`, `ACTION_HASH_MISMATCH`, `ACTION_DECODE_FAILURE`,
`FRAME_COUNT_MISMATCH`, `FPS_MISMATCH`, `SPAN_PROVENANCE_MISMATCH`,
`URI_RESOLUTION_FAILURE`, `PATH_ESCAPE_ATTEMPT`, `SOURCE_DATASET_MISMATCH`,
`EVIDENCE_BASELINE_MISMATCH`, `NONDETERMINISTIC_REPEAT`,
`VALIDATOR_DEPENDENCY_FAILURE`, and `SOURCE_ARTIFACT_MUTATED`.

Missing Lance/artifacts, malformed payloads, hash changes, relationship errors,
path traversal, stale evidence, nondeterminism, and missing Lance/PyAV/native
Curator dependencies are intentionally distinguishable.

## Sandbox failure injection and recovery

`--mode failure-injection` creates a temporary directory and tests missing,
empty, hash-mismatched, malformed, and path-escape cases for both media and
ACT2 references. It also injects synthetic span-provenance, frame-count, FPS,
source-dataset, unsupported-URI, prior-evidence, and nondeterministic-repeat
failures. The campaign demonstrates external restoration followed by valid
revalidation. The production Lance URI and config root are never passed to
the sandbox writer and no real source artifact is changed.

Every case is persisted with its case name, expected code, observed code, and
pass/fail result. The campaign status is `PASS` only when every expected
classification matches; expected injected failures are successful detections
and do not populate the top-level `errors` list.

The baseline mode does not run failure injection, and its failure-injection and
recovery fields remain `DEFERRED` rather than contributing errors. This
separation prevents a destructive test from being accidentally applied to the
real C4/C5 outputs; those checks are evaluated only in
`--mode failure-injection`.

## Prior-evidence comparison

Optional `--c5a-evidence` and `--c5b-evidence` paths allow comparison of facts
actually present in prior JSON evidence: dataset version, record count, source
datasets, clip/span/view/episode identities, and available artifact facts.
Absent fields are reported as unavailable, not fabricated. Current artifact
facts, including the current Lance `dataset_version`, remain authoritative;
prior evidence cannot overwrite them. A populated prior field that conflicts
with current facts produces
`EVIDENCE_BASELINE_MISMATCH`.

## Usage

Baseline mode:

```text
python scripts/validate_c5c_recovery.py \
  --mode baseline \
  --lance-uri /home/vis60/cosmos_curator_local_workspace/c4/output/lerobot-clips/lance/clips.lance \
  --config-root "$HOME/cosmos_curator_local_workspace" \
  --evidence-dir evidence \
  --c5a-evidence evidence/C5A_LANCE_VALIDATION.json \
  --c5b-evidence evidence/C5B_MEDIA_ACTION_VALIDATION.json \
  --expected-source-dataset droid_lerobot \
  --expected-fps 15 \
  --repeat-count 3
```

Sandbox failure-injection mode:

```text
python scripts/validate_c5c_recovery.py \
  --mode failure-injection \
  --lance-uri unused \
  --config-root unused \
  --evidence-dir evidence
```

The runtime writes `evidence/C5C_RECOVERY_VALIDATION.json` and
`evidence/C5C_PC_SUMMARY.txt`. Evidence contains compact structural summaries,
fingerprints, hashes, classifications, and test outcomes only. It never
embeds video frames, raw ACT2 bytes, or complete action/state arrays.

## Relationship to C5A and C5B

C5A establishes Lance schema, record, provenance, and read-only contracts.
C5B establishes MP4/ACT2 payload, hash, frame/FPS/duration, and cross-artifact
integrity. C5C validates repeatability, failure classification, sandbox
injection, external-restore recovery, prior-evidence agreement, and source
byte stability across those already-produced artifacts.

## Runtime requirements and limitations

PC baseline validation requires the pinned environment with Lance, PyAV, NumPy,
and the native Curator ACT2 decoder available through the C5B validator. The
repository static tests use only mocks, temporary files, and synthetic metadata.
C5C does not claim object-store disaster recovery, production backup/restore,
full distributed-pipeline crash recovery, deterministic artifact regeneration,
cross-version behavior, or cross-hardware behavior. C6-C13 are outside scope.
