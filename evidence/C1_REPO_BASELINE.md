# C1 Repository Baseline

## Capture

- Initial C1 capture: `2026-12-02T21:20:33-05:00`
- Latest retry capture: `2026-12-02T22:22:07-05:00`
- Repository root: `C:\Users\vis60\OneDrive\Desktop\Physical_AI_NVIDIA_Isaac_Holoscan_MONAI_demo`
- Project extension: `physical-ai-data-curation/`
- Branch: `main`
- Initial parent HEAD: `21a832f4ccc856789beb201cc9bb688a4a9fcc11`
- Git status: `## main...origin/main` plus the pre-existing untracked C0 extension
- Staged files: none
- Modified tracked files: none
- Untracked files: only `physical-ai-data-curation/` and its isolated C0/C1 contents
- C0 prerequisite: PASS, confirmed by `C0_CLOSEOUT.md` and `evidence/C0_VALIDATION.json`

## Isolation evidence

The C0 SHA-256 manifest at `evidence/C0_TRACKED_HASHES.json` is the authoritative pre-existing tracked-file inventory. C1 must leave all tracked files outside `physical-ai-data-curation/` unchanged. The C1 validator compares that manifest after C1 evidence is written.

No C1 runtime directory was created because WSL access was denied before a usable Linux distribution could be selected. No source files, root dependency manifests, C0 evidence, or parent Git state were modified. The latest retry again found no tracked-file changes outside the extension and no Git commit or push.
