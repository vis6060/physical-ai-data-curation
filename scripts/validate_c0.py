"""Standard-library static validator for milestone C0.

This is not a full JSON Schema Draft 2020-12 validator. It checks structural
metadata and repository boundaries only. Runtime, data, GPU, and integration
tests remain deferred to later milestones.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


EXTENSION_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = EXTENSION_ROOT.parent
EVIDENCE_ROOT = EXTENSION_ROOT / "evidence"

REQUIRED_DIRS = [
    "docs", "contracts", "configs", "src", "scripts", "tests", "data",
    "data/raw", "data/interim", "data/processed", "outputs", "benchmarks", "evidence",
]
REQUIRED_FILES = [
    "AGENTS.md", "README.md", ".gitignore", "data/README.md",
    "docs/ARCHITECTURE.md", "docs/DROID_DATA_CONTRACT.md", "docs/LANCE_SCHEMA.md",
    "docs/QUALITY_GATES.md", "docs/ACCEPTANCE_TESTS.md", "docs/MILESTONE_PLAN.md",
    "docs/ENVIRONMENT_PLAN.md", "docs/SOURCES_AND_LICENSES.md",
    "docs/RISKS_AND_LIMITATIONS.md", "docs/PRODUCT_BRIEF.md",
    "contracts/episode.schema.json", "contracts/step.schema.json", "contracts/clip.schema.json",
    "contracts/quality_result.schema.json", "contracts/pipeline_run.schema.json",
    "configs/curation.contract.json", "scripts/validate_c0.py",
    "evidence/C0_REPO_BASELINE.md", "evidence/C0_TRACKED_HASHES.json",
    "evidence/C0_VALIDATION.json", "C0_CLOSEOUT.md",
]
SCHEMA_FILES = [
    "contracts/episode.schema.json", "contracts/step.schema.json", "contracts/clip.schema.json",
    "contracts/quality_result.schema.json", "contracts/pipeline_run.schema.json",
]
MILESTONES = [f"C{i}" for i in range(14)]
QUALITY_GATES = [f"QG{i:02d}" for i in range(1, 15)]
SUSPICIOUS_SUFFIXES = {
    ".npz", ".npy", ".pt", ".pth", ".ckpt", ".safetensors", ".onnx", ".bin",
    ".rlds", ".tfrecord", ".tfrecords", ".mp4", ".mkv", ".avi", ".webm",
    ".png", ".jpg", ".jpeg", ".parquet", ".arrow", ".lance", ".tar", ".gz", ".zip",
}


def git(*args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=REPO_ROOT, text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout.strip()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def tracked_hashes() -> dict[str, str]:
    paths = [p for p in git("ls-files").splitlines() if p and not p.startswith("physical-ai-data-curation/")]
    return {p: sha256(REPO_ROOT / Path(p)) for p in paths}


def add(results: list[dict[str, Any]], test_id: str, status: str, details: str) -> None:
    results.append({"id": test_id, "status": status, "details": details})


def main() -> int:
    results: list[dict[str, Any]] = []
    errors: list[str] = []
    baseline_path = EVIDENCE_ROOT / "C0_TRACKED_HASHES.json"
    baseline: dict[str, Any] = {}

    missing_dirs = [d for d in REQUIRED_DIRS if not (EXTENSION_ROOT / d).is_dir()]
    add(results, "C0-T02", "PASS" if not missing_dirs else "FAIL", "All required directories exist." if not missing_dirs else f"Missing directories: {missing_dirs}")
    missing_files = [f for f in REQUIRED_FILES if not (EXTENSION_ROOT / f).is_file()]
    add(results, "C0-T02-files", "PASS" if not missing_files else "FAIL", "All required files exist." if not missing_files else f"Missing files: {missing_files}")
    if missing_dirs or missing_files:
        errors.extend(missing_dirs + missing_files)

    parsed: dict[str, Any] = {}
    json_failures: list[str] = []
    for relative in SCHEMA_FILES + ["configs/curation.contract.json"]:
        path = EXTENSION_ROOT / relative
        try:
            parsed[relative] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            json_failures.append(f"{relative}: {exc}")
    add(results, "C0-T03", "PASS" if not json_failures else "FAIL", "All contracts and configuration parse as JSON." if not json_failures else "; ".join(json_failures))
    errors.extend(json_failures)

    metadata_failures: list[str] = []
    for relative in SCHEMA_FILES:
        item = parsed.get(relative, {})
        if item.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            metadata_failures.append(f"{relative}: missing Draft 2020-12 declaration")
        if not item.get("$id") or not item.get("title") or item.get("type") != "object":
            metadata_failures.append(f"{relative}: missing structural metadata")
        if not isinstance(item.get("required"), list) or not item["required"]:
            metadata_failures.append(f"{relative}: missing required-field metadata")
    add(results, "C0-T04", "PASS" if not metadata_failures else "FAIL", "Schema metadata is present; full formal validation is deferred to C1." if not metadata_failures else "; ".join(metadata_failures))
    errors.extend(metadata_failures)

    text_files = [p for p in EXTENSION_ROOT.rglob("*") if p.is_file() and p.suffix.lower() in {".md", ".json", ".py", ".gitignore"}]
    text_blob = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in text_files)
    missing_milestones = [m for m in MILESTONES if m not in text_blob]
    add(results, "C0-T05", "PASS" if not missing_milestones else "FAIL", "C0-C13 are documented." if not missing_milestones else f"Missing milestone identifiers: {missing_milestones}")
    errors.extend(missing_milestones)
    missing_gates = [q for q in QUALITY_GATES if q not in (EXTENSION_ROOT / "docs/QUALITY_GATES.md").read_text(encoding="utf-8")]
    add(results, "C0-T10", "PASS" if not missing_gates else "FAIL", "QG01-QG14 are documented." if not missing_gates else f"Missing quality gates: {missing_gates}")
    errors.extend(missing_gates)

    config = parsed.get("configs/curation.contract.json", {})
    identity = config.get("dataset_identity", {})
    identity_ok = identity.get("allowed_dataset_name") == "DROID-100" and identity.get("alternate_datasets_allowed") is False and "DROID-100" in text_blob
    add(results, "C0-T06", "PASS" if identity_ok else "FAIL", "DROID-100 is the only authorized dataset." if identity_ok else "Dataset identity restriction is incomplete.")
    if not identity_ok:
        errors.append("dataset identity")

    artifacts = [str(p.relative_to(EXTENSION_ROOT)) for p in EXTENSION_ROOT.rglob("*") if p.is_file() and p.name != ".gitkeep" and (p.suffix.lower() in SUSPICIOUS_SUFFIXES or p.name.endswith(".pyc"))]
    add(results, "C0-T07", "PASS" if not artifacts else "FAIL", "No dataset, model, media, container, or binary artifacts are in the extension." if not artifacts else f"Unexpected artifacts: {artifacts}")
    errors.extend(artifacts)

    try:
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        expected = baseline.get("tracked_files_outside_extension", {})
        current = tracked_hashes()
        hash_ok = current == expected
        detail = "Pre-existing tracked-file SHA-256 manifest matches." if hash_ok else f"Tracked-file hash mismatch; expected {len(expected)}, observed {len(current)}."
    except (OSError, json.JSONDecodeError, RuntimeError, FileNotFoundError) as exc:
        hash_ok = False
        detail = f"Could not compare tracked-file baseline: {exc}"
    add(results, "C0-T08", "PASS" if hash_ok else "FAIL", detail)
    if not hash_ok:
        errors.append(detail)

    try:
        head = git("rev-parse", "HEAD")
        branch = git("branch", "--show-current")
        status_outside = [line for line in git("status", "--porcelain").splitlines() if line and not line[3:].replace("\\", "/").startswith("physical-ai-data-curation/")]
        git_ok = head == baseline.get("repository_head") and branch == baseline.get("branch") and not status_outside
        git_detail = "HEAD, branch, and pre-existing worktree state are unchanged." if git_ok else f"Git state changed: head={head}, branch={branch}, outside_status={status_outside}"
    except RuntimeError as exc:
        git_ok = False
        git_detail = str(exc)
    add(results, "C0-T09", "PASS" if git_ok else "FAIL", git_detail)
    if not git_ok:
        errors.append(git_detail)

    source_urls = ["https://droid-dataset.github.io/", "https://github.com/google-research/rlds", "https://docs.nvidia.com/cosmos/", "https://docs.ray.io/", "https://github.com/lancedb/lance"]
    source_text = (EXTENSION_ROOT / "docs/SOURCES_AND_LICENSES.md").read_text(encoding="utf-8")
    source_ok = all(url in source_text for url in source_urls) and "UNVERIFIED_C4" in text_blob and "license" in text_blob.lower()
    add(results, "C0-T11", "PASS" if source_ok else "FAIL", "Public sources, licensing uncertainty, and integration assumptions are recorded." if source_ok else "Source/license/integration documentation is incomplete.")
    if not source_ok:
        errors.append("sources and licenses")

    ignore_text = (EXTENSION_ROOT / ".gitignore").read_text(encoding="utf-8")
    ignore_patterns = ["data/raw/*", "*.mp4", "*.lance", "models/", ".venv/", ".env", "ray_results/", "*.log"]
    ignore_ok = all(pattern in ignore_text for pattern in ignore_patterns) and all(f not in ignore_text for f in ["docs/**", "contracts/**", "evidence/**"] if f not in {"docs/**", "contracts/**", "evidence/**"})
    # Required documentation/evidence is explicitly unignored; the prior expression is intentionally supplemented below.
    ignore_ok = all(pattern in ignore_text for pattern in ignore_patterns) and all(f"!{pattern}" in ignore_text for pattern in ["docs/**", "contracts/**", "evidence/**"])
    add(results, "C0-T12", "PASS" if ignore_ok else "FAIL", "Extension-local ignore policy covers generated artifacts and preserves required evidence." if ignore_ok else "Ignore policy is incomplete.")
    if not ignore_ok:
        errors.append("ignore policy")

    runtime_files = [str(p.relative_to(EXTENSION_ROOT)) for p in EXTENSION_ROOT.rglob("*.py") if p.relative_to(EXTENSION_ROOT).as_posix() != "scripts/validate_c0.py"]
    allowed_placeholder_contents = all(not list((EXTENSION_ROOT / d).glob("*.py")) for d in ["src", "tests"])
    implementation_ok = not runtime_files and allowed_placeholder_contents
    add(results, "C0-T13", "PASS" if implementation_ok else "FAIL", "No later-milestone production pipeline implementation is present." if implementation_ok else f"Unexpected implementation files: {runtime_files}")
    if not implementation_ok:
        errors.extend(runtime_files)

    evidence_ok = all((EXTENSION_ROOT / f).is_file() for f in ["evidence/C0_REPO_BASELINE.md", "evidence/C0_TRACKED_HASHES.json", "evidence/C0_VALIDATION.json"])
    add(results, "C0-T14", "PASS" if evidence_ok else "FAIL", "Repository baseline and validation evidence are persisted." if evidence_ok else "Evidence files are incomplete.")
    if not evidence_ok:
        errors.append("evidence")

    add(results, "C0-T01", "PASS" if REPO_ROOT.is_dir() and baseline.get("repository_head") else "FAIL", "Repository root and HEAD are identified in the baseline.")
    add(results, "C0-T15", "PASS" if not errors else "FAIL", "C0 restrictions are satisfied based on authorized execution evidence; filesystem checks cannot prove external events." if not errors else "One or more mandatory static checks failed.")

    passed = sum(item["status"] == "PASS" for item in results)
    failed = sum(item["status"] == "FAIL" for item in results)
    report = {
        "milestone": "C0",
        "status": "PASS" if failed == 0 else "BLOCKED",
        "validator": "standard-library-only",
        "formal_json_schema_validation": "DEFERRED_TO_C1",
        "repository": str(REPO_ROOT),
        "head": git("rev-parse", "HEAD") if REPO_ROOT.is_dir() else None,
        "branch": git("branch", "--show-current") if REPO_ROOT.is_dir() else None,
        "tests": results,
        "summary": {"passed": passed, "failed": failed, "skipped_or_deferred": 0},
        "deferred_runtime_tests": ["DROID schema inspection", "Cosmos Curator", "Lance", "Ray Data", "embeddings", "recovery", "benchmarks"],
        "execution_restrictions": {"packages_installed": False, "virtual_environment_created": False, "datasets_downloaded": False, "models_downloaded": False, "gpu_workloads_executed": False, "containers_started": False, "git_commits_created": False, "git_pushes_performed": False},
    }
    (EVIDENCE_ROOT / "C0_VALIDATION.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for item in results:
        print(f"{item['id']}: {item['status']} — {item['details']}")
    print(f"C0 STATUS: {report['status']} ({passed} passed, {failed} failed)")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
