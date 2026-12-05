# C1 Closeout

## Final status

**C1: COMPLETE / PASS**

## Operating model and attempt history

- **Attempt 1:** Codex attempted C1 directly and was historically blocked by `Wsl/E_ACCESSDENIED`. That historical result is preserved here and in the C1 environment record; it is not used as the current runtime result.
- **Operating-model change:** heavy host, WSL, installation, checkout, dependency, GPU, container and Ray execution moved to the user's PC.
- **Attempt 2:** the user executed the C1 host/environment work directly on the PC and persisted the authoritative records in `evidence/C1_WINDOWS_WSL_EVIDENCE.txt` and `evidence/C1_PC_EVIDENCE.txt`. Codex performed only repository-side static validation and closeout.

## Evidence-backed result

All 30 C1 acceptance tests are supported by the persisted PC evidence. The
validated environment is Ubuntu 24.04.5 under WSL2 with 32 logical CPUs, 30 GiB
memory, 864 GiB available root disk, an NVIDIA GeForce RTX 4090, NVIDIA driver
621.40, CUDA UMD 13.5, Docker 28.4.0, Buildx v0.28.0-desktop.1, NVIDIA
Container Toolkit 1.20.2, and Pixi 0.85.0.

The pinned upstream target is NVIDIA Cosmos Curator **v2.9.0**, commit
`84f54d844bfc6fdf839848f6644f3fc893f52209`. The frozen Pixi `dev` environment
installed successfully with Python 3.13.14. The evidence records successful
Curator and Curator Next imports, Ray 2.59.0, PyArrow 25.0.0, pylance 13.0.0 /
Lance import, and Curator CLI help.

## Repository preservation

- Parent repository HEAD: `21a832f4ccc856789beb201cc9bb688a4a9fcc11`
- Branch: `main`
- Parent HEAD equals the C0 final HEAD: YES
- Pre-existing user changes outside the extension: preserved as listed in the PC evidence
- C1 changes: confined to the authorized C1 artifacts and minimal planning-document updates
- Git commit created: NO
- Git push performed: NO

## Restrictions attestation

- DROID-100 downloaded: NO
- Other dataset downloaded: NO
- Model weights downloaded: NO
- Docker image pulled or built: NO
- Docker container started: NO
- Ray runtime started: NO
- GPU computation executed: NO
- Embeddings generated: NO
- Lance dataset written: NO
- DROID adapter implemented: NO
- C2 executed: NO
- C3-C13 executed: NO

## C1 artifacts

- `docs/C1_ENVIRONMENT.md`
- `evidence/C1_HOST_INVENTORY.json`
- `evidence/C1_UPSTREAM_PIN.json`
- `evidence/C1_DEPENDENCY_INVENTORY.json`
- `evidence/C1_VALIDATION.json`
- `scripts/validate_c1.py`
- `C1_CLOSEOUT.md`

## Next milestone

C2 remains **NOT_STARTED**. Stop after C1; no C2 or later milestone was
executed or authorized by this task.
