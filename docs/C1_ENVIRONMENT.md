# C1 Environment Record

## Final result

**C1 status: COMPLETE / PASS.** This closeout uses the direct-PC execution
record in `evidence/C1_PC_EVIDENCE.txt` and the WSL inventory in
`evidence/C1_WINDOWS_WSL_EVIDENCE.txt`. Codex performed repository-side
validation only; it did not access WSL, install software, clone repositories,
download data or models, start Docker or Ray, or execute GPU workloads.

## Attempt history

- **Attempt 1:** historically `BLOCKED` because Codex could not access WSL and received `Wsl/E_ACCESSDENIED`. That historical result is preserved in this closeout record; it is not treated as the current runtime result.
- **Operating-model change:** host, WSL, installation, checkout, dependency validation, and other heavy execution moved to direct PC execution by the user.
- **Attempt 2:** the user executed the C1 host/environment work on the PC and persisted the results in `C1_PC_EVIDENCE.txt`. Codex performed only static evidence validation and repository closeout.

## Verified environment

| Item | Evidence-backed result |
|---|---|
| WSL | WSL 2.6.1.0; Ubuntu-24.04; Ubuntu 24.04.5 LTS; kernel 6.6.87.2-microsoft-standard-WSL2; x86_64 |
| Resources | 32 logical CPUs; 30 GiB memory; 8 GiB swap; 1007 GiB ext4 root disk with 864 GiB available |
| GPU | NVIDIA GeForce RTX 4090; 24,564 MiB; driver 621.40; CUDA UMD 13.5 |
| Docker/toolkit | Docker 28.4.0; Buildx v0.28.0-desktop.1; NVIDIA Container Toolkit 1.20.2 inspected |
| Pixi | 0.85.0 at `/home/vis60/.pixi/bin/pixi` |
| Curator | NVIDIA Cosmos Curator v2.9.0; commit `84f54d844bfc6fdf839848f6644f3fc893f52209` |
| Environment | Frozen Pixi `dev` environment installed; Python 3.13.14 |
| Dependencies | Curator import PASS; Curator Next import PASS; Ray 2.59.0; PyArrow 25.0.0; pylance 13.0.0 / Lance import PASS |
| CLI | Curator CLI help PASS |

The runtime root is `/home/vis60/physical-ai-data-curation-runtime/c1`, outside
the OneDrive repository. The upstream manifest hashes and submodule commit are
persisted in `evidence/C1_UPSTREAM_PIN.json`.

## Scope restrictions

No DROID-100 or other dataset was downloaded. No model weights were downloaded.
No Docker image was pulled or built, no container was started, Ray was not
started, no GPU computation or embeddings were executed, no Lance dataset was
written, and no DROID adapter or production pipeline was implemented. C2-C13
remain unexecuted.
