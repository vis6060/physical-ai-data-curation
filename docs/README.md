# Physical AI Data Curation

An isolated technical portfolio extension for designing a DROID-100 RLDS data-curation workflow using NVIDIA Cosmos Curator, Ray Data, Lance, and multimodal embeddings.

The extension is intentionally documentation- and contract-first. C0 contains architecture, data contracts, quality gates, acceptance criteria, a static validator, and repository evidence. It does not acquire DROID-100, install dependencies, download models or containers, or execute runtime workloads.

## Current status

**C0 — PASS pending validation evidence** when `scripts/validate_c0.py` completes with all mandatory static tests passing. C1-C13 remain `NOT_STARTED`.

## Boundaries

- The official DROID-100 RLDS subset is the sole authorized dataset.
- This extension is independent of the parent Isaac Sim, Holoscan, and MONAI demo.
- Raw media, Lance data, models, caches, logs, and benchmark outputs are ignored locally and are not part of C0.
- Runtime compatibility, actual DROID schema, Cosmos Curator integration, and performance are deliberately deferred.

See `docs/MILESTONE_PLAN.md` for the complete C0-C13 sequence and `C0_CLOSEOUT.md` for the execution record.
