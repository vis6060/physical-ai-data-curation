# Environment and Integration Plan

## Intended environment

| Item | Status | Planning note |
|---|---|---|
| Windows host | VERIFIED_C1_PC | Host-side evidence was captured by the user on the PC. |
| WSL2 Ubuntu | VERIFIED_C1_PC | Ubuntu 24.04.5 LTS under WSL2 is usable and recorded in PC evidence. |
| NVIDIA RTX 4090 | VERIFIED_C1_PC | GPU, driver, CUDA UMD and zero-workload state are recorded. |
| Isolated Linux execution environment | VERIFIED_C1_PC | Runtime root is outside the OneDrive repository. |
| Separate dependency configuration | VERIFIED_C1_PC | Cosmos Curator v2.9.0 uses its frozen Pixi `dev` environment. |

No environment fact in this document is a C0 runtime verification. Labels are intentionally explicit: `VERIFIED_C1_PC`, `HISTORICAL`, `PROPOSED`, `UNVERIFIED_C1`, and `UNVERIFIED_C4`.

## C1 compatibility checks

C1 must evaluate, without assuming compatibility:

- Python version and supported ABI.
- NVIDIA driver/CUDA compatibility and available GPU memory.
- NVIDIA Cosmos Curator v2.9.0 / Curator Next version and supported install/container approach.
- Ray Data version.
- Lance and PyArrow versions.
- TensorFlow/TensorFlow Datasets requirements for RLDS ingestion.
- Video encoding/decoding libraries and fidelity constraints.
- Candidate embedding model and its hardware requirements.
- CPU, system memory, disk, and temporary-storage headroom.

The C1 PC evidence records exact compatible versions, installation provenance,
upstream commit and manifest checksums, plus the isolated runtime location.
The frozen upstream lockfile is used; no new project lockfile was created.

## Resource and integration risks

The single-workstation plan may constrain video decoding, Ray object-store memory, Lance writes, and embedding batches. A local RTX 4090 would not demonstrate multi-node scaling. GPU memory limits, temporary media volume, and retry amplification must be measured rather than inferred. The parent Isaac Sim/Holoscan/MONAI project remains outside the runtime dependency graph.

## Milestone status

C1 environment setup and compatibility validation are **COMPLETE / PASS** using
the persisted PC evidence. The current pinned upstream target is Cosmos Curator
**v2.9.0**. C2 acquisition, model acquisition, container execution and all
later runtime milestones remain deferred.
