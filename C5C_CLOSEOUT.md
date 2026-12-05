# C5C Closeout - Recovery, Reproducibility, and Failure-Mode Validation

## Final status

**C5C = COMPLETE / PASS**  
**C5 overall = COMPLETE / PASS**  
**C6-C13 = NOT_STARTED**

## Objective and relationship to C5A/C5B

C5C validates repeatable, read-only readback of the native Curator artifact
graph, agreement with prior C5A/C5B evidence, explicit failure classification,
and external-restore/revalidation behavior. C5A established Lance metadata,
schema, provenance, and record contracts. C5B established MP4/ACT2 payload and
cross-artifact integrity. C5C did not regenerate, repair, or modify any
production artifact.

## Baseline validation

The persisted baseline evidence records:

- status `PASS`, exit code `0`, and read-only validation;
- Lance dataset version `2`;
- 3 requested and 3 completed validation repeats;
- identical fingerprints across all repeats;
- deterministic repeats `true`;
- source mutation `false` and zero errors;
- matching C5A and C5B prior-evidence comparisons;
- C6+ execution `false`.

The baseline fingerprint was:

`41cdccee92b96d547ff8471d7ca784681774793a60cdca93cbae8994c23e246a`

The validator compares size and SHA-256 maps before and after validation. The
persisted result confirms that production source bytes remained unchanged.

## Failure taxonomy and injection

The persisted failure-injection evidence records status `PASS`, exit code `0`,
zero errors, and read-only sandbox behavior. All 19 cases passed:

| Case | Expected and observed result |
|---|---|
| `missing_clip` | `MISSING_CLIP` |
| `empty_clip` | `EMPTY_CLIP` |
| `clip_hash` | `CLIP_HASH_MISMATCH` |
| `clip_decode` | `CLIP_DECODE_FAILURE` |
| `missing_action` | `MISSING_ACTION` |
| `empty_action` | `EMPTY_ACTION` |
| `action_hash` | `ACTION_HASH_MISMATCH` |
| `action_decode` | `ACTION_DECODE_FAILURE` |
| `path_escape` | `PATH_ESCAPE_ATTEMPT` |
| `span_provenance_mismatch` | `SPAN_PROVENANCE_MISMATCH` |
| `frame_count_mismatch` | `FRAME_COUNT_MISMATCH` |
| `fps_mismatch` | `FPS_MISMATCH` |
| `source_dataset_mismatch` | `SOURCE_DATASET_MISMATCH` |
| `invalid_uri` | `URI_RESOLUTION_FAILURE` |
| `evidence_baseline_mismatch` | `EVIDENCE_BASELINE_MISMATCH` |
| `nondeterministic_repeat` | `NONDETERMINISTIC_REPEAT` |
| `external_restore` | `PASS` |
| `valid_revalidation` | `PASS` |
| `sandbox_only` | `PASS` |

The injected failures are successful detections, not production failures, and
therefore the failure-injection report correctly contains `errors: []`.
External restore followed by valid revalidation passed. No production Lance,
MP4, or ACT2 path was used as a mutation target.

## Evidence artifacts

- `evidence/c5c_baseline/C5C_RECOVERY_VALIDATION.json`
- `evidence/c5c_baseline/C5C_PC_SUMMARY.txt`
- `evidence/C5C_BASELINE_RUNTIME_LOG.txt`
- `evidence/c5c_failure_injection/C5C_RECOVERY_VALIDATION.json`
- `evidence/c5c_failure_injection/C5C_PC_SUMMARY.txt`
- `evidence/C5C_FAILURE_INJECTION_RUNTIME_LOG.txt`
- `docs/C5C_RECOVERY_VALIDATION.md`

## Limitations

C5C does not claim deterministic regeneration, cross-version reproducibility,
cross-hardware reproducibility, distributed or object-store disaster
recovery, or broader production-scale guarantees. The C4/C5 output represents
one retained labeled action span through three camera views; two unlabeled
source spans were excluded earlier. Native FPS remains nominal rather than
measured timing, and stronger cross-camera sub-frame PTS alignment was not
established.

## Final acceptance decision

The persisted baseline and failure-injection evidence satisfies the C5C
acceptance boundary: deterministic repeated readback, source-byte stability,
prior-evidence agreement, machine-readable failure detection, sandbox-only
injection, and external-restore/revalidation all passed. Therefore **C5C =
COMPLETE / PASS**.
