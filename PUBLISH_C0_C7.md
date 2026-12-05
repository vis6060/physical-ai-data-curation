# Publish validated C0–C7 release

## Recommended repository name

`physical-ai-data-curation`

## GitHub description

`GPU-accelerated multimodal robotics data curation with NVIDIA Cosmos Curator, Ray Data, Lance, and DROID-100.`

Use the existing local project folder `physical-ai-data-curation/`; do not create another nested Git folder.

## Release boundary

Publish only validated work through **C7**.

C8 implementation files from unfinished work should not be part of this release. Typical C8-only files to exclude:

- `scripts/c8_curation_common.py`
- `scripts/prepare_c8_workspace.py`
- `scripts/validate_c8_curation.py`
- `configs/C8_DROID_TEXT_IMAGE_CURATE.yaml`
- `tests/test_c8_curation_static.py`
- `docs/C8_MULTIMODAL_CURATION.md`

Make sure status documentation says:

- C0–C7 = COMPLETE / PASS
- C8–C13 = NOT_STARTED / ROADMAP

## Final Git commands

```bash
git init
git branch -M main

git add README.md .gitignore
git add scripts configs docs tests evidence
git add C*_CLOSEOUT.md 2>/dev/null || true

git restore --staged   scripts/c8_curation_common.py   scripts/prepare_c8_workspace.py   scripts/validate_c8_curation.py   configs/C8_DROID_TEXT_IMAGE_CURATE.yaml   tests/test_c8_curation_static.py   docs/C8_MULTIMODAL_CURATION.md 2>/dev/null || true

git status
git commit -m "Release validated Physical AI data-curation pipeline through C7"
```

Create the GitHub repository `physical-ai-data-curation`, then:

```bash
git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/physical-ai-data-curation.git
git push -u origin main
```

Recommended topics:

`nvidia-cosmos-curator`, `physical-ai`, `robotics`, `droid`, `ray-data`, `lance`, `multimodal-ai`, `embeddings`, `gpu`, `data-curation`
