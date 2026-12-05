# Physical AI Data Curation Extension Instructions

## Scope and isolation

This directory is an isolated extension of the parent Physical AI demonstration repository. It must not become a runtime dependency of the existing Isaac Sim, Holoscan, or MONAI demonstration. Existing files outside this directory are read-only for this project.

## Data and execution policy

- The only authorized dataset is the official DROID-100 RLDS subset.
- No alternate, synthetic, smoke-test, or substitute dataset is permitted.
- C0 defines contracts and documentation only. Do not install packages, create virtual environments, acquire data, download models or containers, start Docker/WSL/Ray/Isaac Sim/Holoscan, run GPU workloads, run inference, or implement production pipeline components.
- Dataset acquisition begins only in C2 after explicit authorization. Dependencies begin only in C1. Runtime integration begins only in its named milestone.
- Do not silently substitute a custom implementation for NVIDIA Cosmos Curator.
- Do not fabricate benchmark, quality, validation, customer, commercial, or production-readiness claims.

## Milestones

Milestones are executed sequentially from C0 through C13. Future milestones remain `NOT_STARTED` until explicitly authorized. A blocked milestone is recorded as `BLOCKED` or `PARTIAL`, never `PASS`.

No Git commit or push is permitted until final C13 validation and explicit user authorization. Do not reset, clean, stash, checkout, or otherwise rewrite Git state.

## Confidentiality and licensing

Do not access employer-owned code, data, documentation, credentials, or unrelated personal files. This independent portfolio project does not imply NVIDIA affiliation or endorsement. Review dataset, software, and model licenses before redistribution or publication; repository code licenses do not automatically govern data or weights.

All milestone completion claims require persisted evidence. Unknown upstream details are labeled `UNVERIFIED_C2` or `UNVERIFIED_C4` as applicable.
