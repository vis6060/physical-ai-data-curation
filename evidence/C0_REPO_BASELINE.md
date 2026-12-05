# C0 Repository Baseline

## Capture

- Repository root: `C:\Users\vis60\OneDrive\Desktop\Physical_AI_NVIDIA_Isaac_Holoscan_MONAI_demo`
- Initial branch: `main`
- Initial HEAD: `21a832f4ccc856789beb201cc9bb688a4a9fcc11`
- Initial status: clean (`main...origin/main`; no staged, unstaged, or untracked files)
- Historical SHA supplied by project prompt: `21a832f4ccc856789beb201cc9bb688a4a9fcc11` (observed current HEAD; not forced)
- Existing top-level directories: `.git`, `data`, `isaac`, `outputs`, `src`
- Existing root manifests: `requirements-cpu.txt`, `requirements-gpu.txt`
- Root `AGENTS.md`: absent at baseline
- Existing milestone/architecture evidence: none found at baseline
- Existing tracked-file inventory and SHA-256 values: `evidence/C0_TRACKED_HASHES.json`

## Preservation rule

The extension is the only permitted write scope. The hash manifest is used by `scripts/validate_c0.py` to compare every pre-existing tracked file outside `physical-ai-data-curation/` after C0. Existing user files and dirty-worktree changes must be preserved in future milestones.

## Existing project context

The parent repository is an independent healthcare physical-AI demonstration involving synthetic imaging, MONAI/PyTorch/CUDA, Holoscan-style orchestration, and an Isaac Sim scene. This extension does not import or modify those components and does not treat their prior outputs as evidence for DROID-100 curation.
