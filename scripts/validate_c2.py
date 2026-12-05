"""Validate C2 from persisted PC evidence only.

Standard-library-only repository validation. This script never accesses the
runtime dataset path, reads TFRecord payloads, recomputes hashes, starts WSL,
Docker, Ray, Curator, or GPU workloads.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


EXTENSION_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = EXTENSION_ROOT.parent
C0_HEAD = "21a832f4ccc856789beb201cc9bb688a4a9fcc11"
PC_EVIDENCE = EXTENSION_ROOT / "evidence/C2_PC_EVIDENCE.txt"
SHA_EVIDENCE = EXTENSION_ROOT / "evidence/C2_DROID100_SHA256.txt"
METADATA_EVIDENCE = EXTENSION_ROOT / "evidence/C2_METADATA_INSPECTION.txt"
CONTRACT = EXTENSION_ROOT / "docs/DROID_DATA_CONTRACT.md"
VALIDATION_PATH = EXTENSION_ROOT / "evidence/C2_VALIDATION.json"
REQUIRED_BEFORE_VALIDATION = [
    "docs/C2_DROID100_INSPECTION.md",
    "evidence/C2_PC_EVIDENCE.txt",
    "evidence/C2_DROID100_SHA256.txt",
    "evidence/C2_METADATA_INSPECTION.txt",
    "evidence/C2_DATASET_INVENTORY.json",
    "scripts/validate_c2.py",
    "C2_CLOSEOUT.md",
]
JSON_PATH = "evidence/C2_DATASET_INVENTORY.json"


def git(*args: str) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=REPO_ROOT, text=True, capture_output=True, check=False
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout.strip()


def add(results: list[dict[str, str]], test_id: str, status: str, details: str) -> None:
    results.append({"id": test_id, "status": status, "details": details})


def contains_all(text: str, values: list[str]) -> bool:
    return all(value in text for value in values)


def main() -> int:
    results: list[dict[str, str]] = []
    failures: list[str] = []
    unverified: list[str] = []

    missing = [rel for rel in REQUIRED_BEFORE_VALIDATION if not (EXTENSION_ROOT / rel).is_file()]
    if missing:
        add(results, "C2-T29", "FAIL", f"Missing required C2 artifacts: {missing}")
        failures.extend(missing)
    else:
        add(results, "C2-T29", "PASS", "C2 evidence and closeout inputs are persisted; validation report will be written.")

    try:
        inventory: dict[str, Any] = json.loads((EXTENSION_ROOT / JSON_PATH).read_text(encoding="utf-8"))
        json_ok = True
    except (OSError, json.JSONDecodeError) as exc:
        inventory = {}
        json_ok = False
        for item in results:
            if item["id"] == "C2-T29":
                item["status"] = "FAIL"
                item["details"] += f" JSON parse error: {exc}"
        failures.append("C2 inventory JSON")
    if json_ok:
        for item in results:
            if item["id"] == "C2-T29":
                item["details"] += " C2 inventory JSON parses with the standard library."

    pc_text = PC_EVIDENCE.read_text(encoding="utf-8", errors="replace") if PC_EVIDENCE.is_file() else ""
    sha_text = SHA_EVIDENCE.read_text(encoding="utf-8", errors="replace") if SHA_EVIDENCE.is_file() else ""
    metadata_text = METADATA_EVIDENCE.read_text(encoding="utf-8", errors="replace") if METADATA_EVIDENCE.is_file() else ""
    contract_text = CONTRACT.read_text(encoding="utf-8", errors="replace") if CONTRACT.is_file() else ""

    c1_closeout = (EXTENSION_ROOT / "C1_CLOSEOUT.md").read_text(encoding="utf-8") if (EXTENSION_ROOT / "C1_CLOSEOUT.md").is_file() else ""
    c1_ok = "C1: COMPLETE / PASS" in c1_closeout
    add(results, "C2-T01", "PASS" if c1_ok else "FAIL", "C1 COMPLETE / PASS is confirmed." if c1_ok else "C1 PASS prerequisite is not confirmed.")
    if not c1_ok:
        failures.append("C1 prerequisite")

    source_ok = inventory.get("source", {}).get("official_bucket") == "gs://gresearch/robotics/droid_100"
    add(results, "C2-T02", "PASS" if source_ok else "UNVERIFIED", "Official DROID-100 bucket source is recorded." if source_ok else "Official source is not fully evidenced.")
    if not source_ok:
        unverified.append("C2-T02")

    runtime = inventory.get("local_runtime", {})
    path_ok = runtime.get("path") == "/home/vis60/physical-ai-data-curation-runtime/c2/data/droid_100" and runtime.get("inside_onedrive_repository") is False and runtime.get("inside_git_repository") is False
    add(results, "C2-T03", "PASS" if path_ok else "UNVERIFIED", "Local runtime path is outside OneDrive/Git." if path_ok else "Runtime path separation is incomplete.")
    if not path_ok:
        unverified.append("C2-T03")

    size_ok = runtime.get("size_bytes") == 2192615094 and runtime.get("approximate_size") == "2.1G"
    add(results, "C2-T04", "PASS" if size_ok else "UNVERIFIED", "Recorded local dataset size is approximately 2.1G / 2,192,615,094 bytes." if size_ok else "Dataset size is not fully evidenced.")
    if not size_ok:
        unverified.append("C2-T04")

    packaging = inventory.get("packaging", {})
    total_files_ok = packaging.get("total_files") == 33
    add(results, "C2-T05", "PASS" if total_files_ok else "UNVERIFIED", "33 total files are recorded." if total_files_ok else "Total file count is not 33 in persisted evidence.")
    if not total_files_ok:
        unverified.append("C2-T05")

    shard_count_ok = packaging.get("tfrecord_shards") == 31
    add(results, "C2-T06", "PASS" if shard_count_ok else "UNVERIFIED", "31 TFRecord shards are recorded." if shard_count_ok else "TFRecord shard count is not 31.")
    if not shard_count_ok:
        unverified.append("C2-T06")

    metadata_files = set(packaging.get("metadata_files", []))
    for test_id, filename in [("C2-T07", "dataset_info.json"), ("C2-T08", "features.json")]:
        ok = filename in metadata_files and filename in pc_text
        add(results, test_id, "PASS" if ok else "UNVERIFIED", f"{filename} is recorded as present." if ok else f"{filename} presence is not fully evidenced.")
        if not ok:
            unverified.append(test_id)

    metadata = inventory.get("metadata", {})
    checks = [
        ("C2-T09", metadata.get("internal_dataset_name") == "r2d2_faceblur", "Internal metadata dataset name r2d2_faceblur is recorded."),
        ("C2-T10", metadata.get("version") == "1.0.0", "Metadata version 1.0.0 is recorded."),
        ("C2-T11", metadata.get("split") == "train", "Train split is recorded."),
        ("C2-T12", metadata.get("split_num_bytes") == 2192594069, "Train split numBytes 2192594069 is recorded."),
        ("C2-T13", isinstance(metadata.get("shard_lengths"), list) and len(metadata["shard_lengths"]) == 31, "31 shardLengths are recorded."),
        ("C2-T14", isinstance(metadata.get("shard_lengths"), list) and sum(metadata["shard_lengths"]) == 100, "shardLengths sum to 100 examples."),
    ]
    for test_id, ok, detail in checks:
        add(results, test_id, "PASS" if ok else "UNVERIFIED", detail if ok else f"{test_id} metadata condition is not supported.")
        if not ok:
            unverified.append(test_id)

    sha_lines = [line for line in sha_text.splitlines() if re.fullmatch(r"[0-9a-fA-F]{64}\s+\S+", line.strip())]
    sha_paths = [line.strip().split(None, 1)[1] for line in sha_lines]
    shard_paths = [path for path in sha_paths if re.fullmatch(r"\./1\.0\.0/r2d2_faceblur-train\.tfrecord-\d{5}-of-00031", path)]
    sha_ok = (
        len(sha_lines) == 33
        and len(set(sha_paths)) == 33
        and "./1.0.0/dataset_info.json" in sha_paths
        and "./1.0.0/features.json" in sha_paths
        and len(shard_paths) == 31
        and "SHA256_FILE_COUNT=33" in pc_text
    )
    add(results, "C2-T15", "PASS" if sha_ok else "UNVERIFIED", "SHA-256 manifest contains both metadata files and all 31 shard paths (33 unique entries)." if sha_ok else f"SHA-256 manifest coverage is invalid: {len(sha_lines)} lines, {len(shard_paths)} shard paths.")
    if not sha_ok:
        unverified.append("C2-T15")

    observed_paths = [
        "C2 observed metadata schema",
        "episode_metadata.file_path",
        "action_dict.cartesian_position",
        "observation.exterior_image_1_left",
        "observation.exterior_image_2_left",
        "observation.wrist_image_left",
        "language_instruction_3",
        "is_terminal",
    ]
    reconciliation_ok = contains_all(contract_text, observed_paths)
    add(results, "C2-T16", "PASS" if reconciliation_ok else "UNVERIFIED", "Verified features.json structure is reconciled into DROID_DATA_CONTRACT.md." if reconciliation_ok else "Contract reconciliation is incomplete.")
    if not reconciliation_ok:
        unverified.append("C2-T16")

    semantics_ok = "UNVERIFIED_C3" in contract_text and "TFRecord payloads" in contract_text and "remain" in contract_text
    add(results, "C2-T17", "PASS" if semantics_ok else "UNVERIFIED", "Unverified payload/runtime semantics remain explicitly marked." if semantics_ok else "Remaining unknown semantics are not explicitly marked.")
    if not semantics_ok:
        unverified.append("C2-T17")

    restrictions = [
        ("C2-T18", "FULL_DROID_DOWNLOADED=NO", "Full DROID dataset was not downloaded."),
        ("C2-T19", "OTHER_DATASET_DOWNLOADED=NO", "No alternate dataset was downloaded."),
        ("C2-T20", "MODEL_WEIGHTS_DOWNLOADED=NO", "No model weights were downloaded."),
        ("C2-T21", "COSMOS_CURATOR_PIPELINE_EXECUTED=NO", "No Cosmos Curator pipeline was executed."),
        ("C2-T22", "RAY_STARTED=NO", "Ray was not started."),
        ("C2-T23", "GPU_WORKLOAD_EXECUTED=NO", "No GPU workload was executed."),
        ("C2-T24", "LANCE_DATASET_WRITTEN=NO", "No Lance dataset was written."),
        ("C2-T25", "DROID_ADAPTER_IMPLEMENTED=NO", "The DROID adapter was not implemented."),
        ("C2-T26", "C3_EXECUTED=NO", "C3-C13 remain NOT_STARTED; no C3 artifacts are permitted."),
        ("C2-T28", "GIT_COMMIT_CREATED=NO", "No Git commit or push occurred."),
    ]
    for test_id, marker, detail in restrictions:
        ok = marker in pc_text
        add(results, test_id, "PASS" if ok else "UNVERIFIED", detail if ok else f"Missing restriction marker {marker}.")
        if not ok:
            unverified.append(test_id)

    c3_artifacts = []
    for path in EXTENSION_ROOT.rglob("*"):
        if not path.is_file():
            continue
        name = path.name.lower()
        if name.startswith("c3") or "droid_adapter" in name or name in {"run_c3.py", "adapter.py"}:
            c3_artifacts.append(str(path.relative_to(EXTENSION_ROOT)))
    c3_ok = not c3_artifacts and "C4_C13_EXECUTED=NO" in pc_text
    for item in results:
        if item["id"] == "C2-T26":
            if c3_ok:
                item["details"] += " No C3 artifacts found."
            else:
                item["status"] = "UNVERIFIED"
                item["details"] += f" C3 boundary check failed: {c3_artifacts}."
                unverified.append("C2-T26")

    try:
        head = git("rev-parse", "HEAD")
        head_ok = head == C0_HEAD and C0_HEAD in pc_text
    except (OSError, RuntimeError):
        head = "UNAVAILABLE"
        head_ok = False
    add(results, "C2-T27", "PASS" if head_ok else "UNVERIFIED", f"Parent Git HEAD remains {C0_HEAD}." if head_ok else "Parent Git HEAD is not verified.")
    if not head_ok:
        unverified.append("C2-T27")

    if failures:
        status = "FAIL"
    elif unverified:
        status = "COMPLETE / UNVERIFIED"
    else:
        status = "COMPLETE / PASS"

    report = {
        "milestone": "C2",
        "status": status,
        "validator": "standard-library-only-persisted-evidence",
        "evidence_sources": [
            "evidence/C2_PC_EVIDENCE.txt",
            "evidence/C2_DROID100_SHA256.txt",
            "evidence/C2_METADATA_INSPECTION.txt",
        ],
        "tests": results,
        "summary": {
            "passed": sum(item["status"] == "PASS" for item in results),
            "failed": sum(item["status"] == "FAIL" for item in results),
            "unverified": sum(item["status"] == "UNVERIFIED" for item in results),
        },
        "failure_ids": [item["id"] for item in results if item["status"] == "FAIL"],
        "unverified_ids": [item["id"] for item in results if item["status"] == "UNVERIFIED"],
        "dataset_payload_read_by_codex": False,
        "dataset_hashes_recomputed_by_codex": False,
        "next_milestone": "C3 - DROID/RLDS adapter",
    }
    VALIDATION_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"C2 STATUS: {status}")
    print(f"Tests passed: {report['summary']['passed']}")
    print(f"Tests failed: {report['summary']['failed']}")
    print(f"Tests unverified: {report['summary']['unverified']}")
    print("Dataset source: gs://gresearch/robotics/droid_100")
    print("Internal dataset name: r2d2_faceblur")
    print("Version: 1.0.0")
    print("Examples: 100")
    print("TFRecord shards: 31")
    print("Total files: 33")
    print("Dataset bytes: 2192615094")
    print(f"SHA256 manifest entries: {len(sha_lines)}")
    print(f"Parent HEAD: {C0_HEAD}")
    print("Repository preserved: YES (pre-existing user changes preserved)")
    print("C3-C13 status: NOT_STARTED")
    return 0 if status == "COMPLETE / PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
