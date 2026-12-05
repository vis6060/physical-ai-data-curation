# C5 Closeout - Lance Persistence, Payload Integrity, and Recovery Validation

## Final status

**C5 = COMPLETE / PASS**  
**C5A = COMPLETE / PASS**  
**C5B = COMPLETE / PASS**  
**C5C = COMPLETE / PASS**  
**C6-C13 = NOT_STARTED**

## Milestone objective

C5 validates the persisted native Cosmos Curator output across Lance metadata,
schema and provenance, referenced media and action payloads, cross-artifact
relationships, deterministic repeated readback, source-byte stability, and
controlled failure/recovery behavior. The milestone is read-only with respect
to production artifacts.

## C5A - Lance readback, schema, and provenance

Persisted C5A evidence records Lance dataset version `2`, 3 records, 3 unique
clips, 1 retained span group, 3 camera views, 1 shared action URI, 1 source
episode, source dataset `droid_lerobot`, and task `Put the marker in the pot`.
The native schema contract passed with `record_schema_version = 4`,
`media_contract_version = 1`, valid frame boundaries, nominal FPS `15`, and
finite floating-point `episode_from_timestamp` values. C5A recorded 28 runtime
checks PASS, 0 unverified, 0 errors, and read-only validation.

## C5B - MP4/ACT2 payload and cross-artifact integrity

Persisted C5B evidence records three successfully decoded MP4 clips and one
shared ACT2 artifact. Each MP4 contains 166 decoded frames at 15 FPS with
11.066667 seconds duration. The native Curator ACT2 decoder validated format
version 2, little-endian float32 storage, action and state shapes `[166, 7]`,
finite values, and the `droid_lerobot` contract. Frame-count, FPS, duration,
provenance, shared-action, and cross-artifact checks passed; SHA-256 hashes
were persisted and validation remained read-only. Stronger cross-camera
sub-frame PTS precision remains unclaimed.

## C5C - Repeatability, read-only guarantees, and failure detection

The C5C baseline passed with Lance version `2`, 3/3 completed repeats,
deterministic fingerprints, source mutation `false`, matching C5A/C5B
evidence, zero errors, and read-only validation. The baseline fingerprint is:

`41cdccee92b96d547ff8471d7ca784681774793a60cdca93cbae8994c23e246a`

The separate failure-injection campaign passed all 19 persisted synthetic and
sandbox-only cases, including missing/empty/corrupt artifact detection,
provenance/frame/FPS/source mismatches, URI and evidence failures,
nondeterministic repeat detection, external restore, valid revalidation, and
sandbox isolation. Expected injected failures were recorded as successful
detections with zero top-level errors.

## Overall validated boundary

Across C5A-C5C, the persisted Curator output was validated for:

- metadata and Lance schema;
- source, span, camera-view, task, and action provenance;
- MP4 media payloads and native ACT2 action payload;
- frame-count, FPS, duration, and cross-artifact relationships;
- deterministic repeated readback;
- byte stability during read-only validation;
- missing, empty, corrupt, hash, URI, provenance, and nondeterminism detection;
- external restore followed by valid revalidation.

These results do not claim payload regeneration, cross-version or
cross-hardware reproducibility, distributed/object-store disaster recovery,
or stronger temporal synchronization than was tested.

## Evidence artifacts

The C5 evidence set is preserved in:

- `evidence/C5A_LANCE_VALIDATION.json` and `evidence/C5A_PC_SUMMARY.txt`;
- `evidence/C5B_MEDIA_ACTION_VALIDATION.json` and `evidence/C5B_PC_SUMMARY.txt`;
- `evidence/c5c_baseline/C5C_RECOVERY_VALIDATION.json` and
  `evidence/c5c_baseline/C5C_PC_SUMMARY.txt`;
- `evidence/c5c_failure_injection/C5C_RECOVERY_VALIDATION.json` and
  `evidence/c5c_failure_injection/C5C_PC_SUMMARY.txt`;
- `evidence/C5C_BASELINE_RUNTIME_LOG.txt` and
  `evidence/C5C_FAILURE_INJECTION_RUNTIME_LOG.txt`.

The three output camera clips represent one retained labeled action span, not
three independent spans. Two unlabeled source spans were excluded earlier.

## Final acceptance decision

C5A, C5B, and C5C each satisfy their persisted evidence-backed acceptance
boundaries. Therefore **C5 = COMPLETE / PASS**. C6-C13 remain
**NOT_STARTED**.
