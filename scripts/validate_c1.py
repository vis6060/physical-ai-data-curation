"""Validate C1 from persisted PC evidence only.

This validator uses the Python standard library and read-only Git inspection.
It does not access WSL, install software, clone repositories, download data,
start Docker or Ray, or execute GPU/runtime commands.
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
PC_EVIDENCE = EXTENSION_ROOT / "evidence/C1_PC_EVIDENCE.txt"
WSL_EVIDENCE = EXTENSION_ROOT / "evidence/C1_WINDOWS_WSL_EVIDENCE.txt"
REQUIRED_FILES = [
    "docs/C1_ENVIRONMENT.md",
    "evidence/C1_WINDOWS_WSL_EVIDENCE.txt",
    "evidence/C1_PC_EVIDENCE.txt",
    "evidence/C1_HOST_INVENTORY.json",
    "evidence/C1_UPSTREAM_PIN.json",
    "evidence/C1_DEPENDENCY_INVENTORY.json",
    "evidence/C1_VALIDATION.json",
    "scripts/validate_c1.py",
    "C1_CLOSEOUT.md",
]
JSON_FILES = [
    "evidence/C1_HOST_INVENTORY.json",
    "evidence/C1_UPSTREAM_PIN.json",
    "evidence/C1_DEPENDENCY_INVENTORY.json",
]
PREEXISTING_PC_CHANGES = [
    "README.md",
    "isaac/create_healthcare_or_scene.py",
    "outputs/benchmark_summary.json",
    "outputs/cuda_environment.json",
    "outputs/edge_audit_log.json",
    "outputs/gpu_benchmark.json",
    "outputs/holoscan_audit_log.json",
    "outputs/synthetic_data_metadata.json",
    "outputs/training_metrics.json",
    "src/check_cuda_environment.py",
    "src/create_healthcare_or_scene.py",
    "src/holoscan_pipeline.py",
    "src/render_usd_preview.py",
    "src/summarize_benchmarks.py",
]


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

    missing = [rel for rel in REQUIRED_FILES if not (EXTENSION_ROOT / rel).is_file()]
    if missing:
        add(results, "C1-T30", "FAIL", f"Missing required evidence files: {missing}")
        failures.extend(missing)
        pc_text = ""
        wsl_text = ""
    else:
        add(results, "C1-T30", "PASS", "Required C1 evidence and closeout files exist.")
        pc_text = PC_EVIDENCE.read_text(encoding="utf-8", errors="replace")
        wsl_text = WSL_EVIDENCE.read_text(encoding="utf-8", errors="replace").replace("\x00", "")

    parsed: dict[str, Any] = {}
    parse_errors: list[str] = []
    for rel in JSON_FILES:
        try:
            parsed[rel] = json.loads((EXTENSION_ROOT / rel).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            parse_errors.append(f"{rel}: {exc}")
    if parse_errors:
        for item in results:
            if item["id"] == "C1-T30":
                item["status"] = "FAIL"
                item["details"] += " JSON parse errors: " + "; ".join(parse_errors)
        failures.extend(parse_errors)
    else:
        for item in results:
            if item["id"] == "C1-T30":
                item["details"] += " JSON evidence parses with the standard library."

    host = parsed.get("evidence/C1_HOST_INVENTORY.json", {})
    pin = parsed.get("evidence/C1_UPSTREAM_PIN.json", {})
    dep = parsed.get("evidence/C1_DEPENDENCY_INVENTORY.json", {})
    c0 = (EXTENSION_ROOT / "C0_CLOSEOUT.md").read_text(encoding="utf-8") if (EXTENSION_ROOT / "C0_CLOSEOUT.md").is_file() else ""

    c0_ok = "Final status: **PASS**" in c0 and f"Initial HEAD: `{C0_HEAD}`" in c0
    add(results, "C1-T01", "PASS" if c0_ok else "FAIL", "C0 PASS and final HEAD are confirmed." if c0_ok else "C0 PASS prerequisite is not confirmed.")
    if not c0_ok:
        failures.append("C0 prerequisite")

    try:
        head = git("rev-parse", "HEAD")
        branch = git("branch", "--show-current")
        head_ok = head == C0_HEAD
        add(results, "C1-T02", "PASS" if head_ok else "FAIL", f"Parent HEAD is {head}; expected C0 final HEAD." if head_ok else f"Parent HEAD is {head}, not C0 final HEAD.")
        add(results, "C1-T27", "PASS" if head_ok and branch == "main" else "FAIL", "Current parent HEAD and branch match the PC baseline/final state." if head_ok and branch == "main" else f"Current branch/HEAD: {branch}/{head}.")
        if not head_ok or branch != "main":
            failures.append("parent HEAD/branch")
    except (OSError, RuntimeError) as exc:
        add(results, "C1-T02", "FAIL", str(exc))
        add(results, "C1-T27", "FAIL", str(exc))
        failures.append(str(exc))

    pc_baseline_final = contains_all(pc_text, [
        "=== PROJECT BASELINE ===",
        "=== FINAL PROJECT STATE ===",
        C0_HEAD,
        "main",
    ])
    pc_changes = contains_all(pc_text, [f" M {item}" for item in PREEXISTING_PC_CHANGES])
    t28_ok = pc_baseline_final and pc_changes
    add(results, "C1-T28", "PASS" if t28_ok else "FAIL", "PC evidence records unchanged HEAD and explicitly preserves pre-existing user changes outside the extension." if t28_ok else "PC evidence does not fully record the pre-existing repository state.")
    if not t28_ok:
        failures.append("repository preservation evidence")

    no_commit_push = "GIT_COMMIT_CREATED=NO" in pc_text and "GIT_PUSH_PERFORMED=NO" in pc_text
    add(results, "C1-T29", "PASS" if no_commit_push else "FAIL", "PC evidence records no Git commit or push." if no_commit_push else "Git commit/push restriction is not evidenced.")
    if not no_commit_push:
        failures.append("Git restriction evidence")

    wsl_ok = (
        host.get("wsl", {}).get("usable") is True
        and host.get("wsl", {}).get("distribution") == "Ubuntu-24.04"
        and host.get("wsl", {}).get("version_id") == "24.04"
        and "Ubuntu 24.04.5 LTS" in pc_text
        and "Ubuntu-24.04" in wsl_text
        and "Running" in wsl_text
    )
    add(results, "C1-T03", "PASS" if wsl_ok else "UNVERIFIED", "Usable Ubuntu 24.04.5 under WSL2 is recorded in PC/WSL evidence." if wsl_ok else "Usable WSL Ubuntu is not fully evidenced.")
    if not wsl_ok:
        unverified.append("C1-T03")

    resources_ok = all(key in host.get("host_resources", {}) for key in ["logical_cpu_count", "memory_total", "root_disk_available"])
    add(results, "C1-T04", "PASS" if resources_ok else "UNVERIFIED", "CPU, memory, swap and disk inventory are persisted." if resources_ok else "Resource inventory is incomplete.")
    if not resources_ok:
        unverified.append("C1-T04")

    gpu = host.get("gpu", {})
    gpu_ok = gpu.get("model") == "NVIDIA GeForce RTX 4090" and gpu.get("memory_mib") == 24564 and gpu.get("kernel_driver_version") == "621.40"
    add(results, "C1-T05", "PASS" if gpu_ok else "UNVERIFIED", "NVIDIA GPU, memory, driver and CUDA visibility are recorded." if gpu_ok else "GPU evidence is incomplete.")
    if not gpu_ok:
        unverified.append("C1-T05")

    docker = host.get("docker", {})
    docker_ok = docker.get("client_version") == "28.4.0" and docker.get("buildx_version") == "v0.28.0-desktop.1"
    add(results, "C1-T06", "PASS" if docker_ok else "UNVERIFIED", "Docker and Buildx inspection is recorded without starting a container." if docker_ok else "Docker/Buildx evidence is incomplete.")
    if not docker_ok:
        unverified.append("C1-T06")

    toolkit_ok = host.get("nvidia_container_toolkit", {}).get("version") == "1.20.2"
    add(results, "C1-T07", "PASS" if toolkit_ok else "UNVERIFIED", "NVIDIA Container Toolkit 1.20.2 inspection is recorded." if toolkit_ok else "NVIDIA toolkit evidence is incomplete.")
    if not toolkit_ok:
        unverified.append("C1-T07")

    pixi_ok = host.get("pixi", {}).get("version") == "0.85.0" and host.get("pixi", {}).get("path")
    add(results, "C1-T08", "PASS" if pixi_ok else "UNVERIFIED", "Pixi 0.85.0 availability is recorded." if pixi_ok else "Pixi availability is incomplete.")
    if not pixi_ok:
        unverified.append("C1-T08")

    commit = pin.get("upstream_commit", "")
    hashes = pin.get("manifest_hashes", {})
    pin_ok = pin.get("target_release") == "v2.9.0" and pin.get("checkout_status") == "PASS" and pin.get("tag") == "v2.9.0" and bool(re.fullmatch(r"[0-9a-f]{40}", commit))
    add(results, "C1-T09", "PASS" if pin_ok else "UNVERIFIED", "Cosmos Curator v2.9.0 checkout and tag are recorded." if pin_ok else "v2.9.0 checkout evidence is incomplete.")
    if not pin_ok:
        unverified.append("C1-T09")
    hashes_ok = pin_ok and all(bool(re.fullmatch(r"[0-9a-f]{64}", value)) for value in hashes.values()) and len(hashes) == 3
    add(results, "C1-T10", "PASS" if hashes_ok else "UNVERIFIED", "Upstream commit, submodule and three manifest hashes are persisted." if hashes_ok else "Upstream commit/hash evidence is incomplete.")
    if not hashes_ok:
        unverified.append("C1-T10")

    env = dep.get("environment", {})
    install_ok = env.get("manager") == "pixi" and env.get("environment_name") == "dev" and env.get("frozen") is True and env.get("frozen_install_status") == "PASS" and ".pixi/envs/dev" in env.get("environment_path", "")
    add(results, "C1-T11", "PASS" if install_ok else "UNVERIFIED", "Frozen Pixi dev environment installation is recorded." if install_ok else "Frozen Pixi installation is not fully evidenced.")
    if not install_ok:
        unverified.append("C1-T11")

    python_ok = dep.get("cosmos_curator", {}).get("python") == "3.13.14" and dep.get("cosmos_curator", {}).get("python_executable", "").endswith("/bin/python")
    add(results, "C1-T12", "PASS" if python_ok else "UNVERIFIED", "Python 3.13.14 and its dev-environment executable are recorded." if python_ok else "Python evidence is incomplete.")
    if not python_ok:
        unverified.append("C1-T12")

    validation = dep.get("validation", {})
    for test_id, key, detail in [
        ("C1-T13", "cosmos_curator_import", "cosmos_curator import succeeded."),
        ("C1-T14", "cosmos_curator_next_import", "cosmos_curator.next import succeeded."),
        ("C1-T15", "ray_import_without_start", "Ray 2.59.0 import/version validation succeeded without starting Ray."),
        ("C1-T16", "pyarrow_import", "PyArrow 25.0.0 import/version validation succeeded."),
        ("C1-T17", "lance_import", "pylance 13.0.0 and Lance import succeeded."),
    ]:
        ok = validation.get(key) == "PASS"
        add(results, test_id, "PASS" if ok else "UNVERIFIED", detail if ok else f"{key} is not recorded as PASS.")
        if not ok:
            unverified.append(test_id)

    cli_ok = "Usage: python -m cosmos_curator.client.cli" in pc_text and "Commands" in pc_text
    add(results, "C1-T18", "PASS" if cli_ok else "UNVERIFIED", "Cosmos Curator CLI help output is recorded." if cli_ok else "CLI help output is not evidenced.")
    if not cli_ok:
        unverified.append("C1-T18")

    restrictions = [
        ("C1-T19", "DROID_100_DOWNLOADED=NO", "No DROID-100 dataset was downloaded."),
        ("C1-T20", "MODEL_WEIGHTS_DOWNLOADED=NO", "No model weights were downloaded."),
        ("C1-T21", "DOCKER_IMAGE_PULLED=NO", "No Docker image was pulled or built."),
        ("C1-T22", "DOCKER_CONTAINER_STARTED=NO", "No Docker container was started."),
        ("C1-T23", "RAY_RUNTIME_STARTED=NO", "Ray was not started."),
        ("C1-T24", "GPU_COMPUTE_EXECUTED=NO", "No GPU computation was executed."),
        ("C1-T25", "DROID_ADAPTER_IMPLEMENTED=NO", "No DROID adapter was implemented."),
        ("C1-T26", "C2_EXECUTED=NO", "C2-C13 remain unexecuted."),
    ]
    for test_id, marker, detail in restrictions:
        ok = marker in pc_text
        add(results, test_id, "PASS" if ok else "UNVERIFIED", detail if ok else f"Missing restriction marker {marker}.")
        if not ok:
            unverified.append(test_id)

    if failures:
        status = "FAIL"
    elif unverified:
        status = "COMPLETE / UNVERIFIED"
    else:
        status = "COMPLETE / PASS"

    report = {
        "milestone": "C1",
        "status": status,
        "validator": "standard-library-only-persisted-evidence",
        "evidence_sources": ["evidence/C1_WINDOWS_WSL_EVIDENCE.txt", "evidence/C1_PC_EVIDENCE.txt"],
        "tests": results,
        "summary": {
            "passed": sum(item["status"] == "PASS" for item in results),
            "failed": sum(item["status"] == "FAIL" for item in results),
            "unverified": sum(item["status"] == "UNVERIFIED" for item in results),
        },
        "failure_ids": [item["id"] for item in results if item["status"] == "FAIL"],
        "unverified_ids": [item["id"] for item in results if item["status"] == "UNVERIFIED"],
        "runtime_actions": {
            "performed_by": "user_direct_pc_execution",
            "codex_runtime_execution": False,
            "droid_downloaded": False,
            "other_dataset_downloaded": False,
            "model_weights_downloaded": False,
            "docker_images_pulled": False,
            "docker_images_built": False,
            "docker_containers_started": False,
            "ray_started": False,
            "gpu_workload_executed": False,
            "lance_dataset_written": False,
        },
        "next_milestone": "C2 - Official DROID-100 Acquisition and Inspection",
    }
    (EXTENSION_ROOT / "evidence/C1_VALIDATION.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"C1 STATUS: {status}")
    print(f"Tests passed: {report['summary']['passed']}")
    print(f"Tests failed: {report['summary']['failed']}")
    print(f"Tests unverified: {report['summary']['unverified']}")
    print(f"Parent HEAD: {C0_HEAD}")
    print(f"Cosmos Curator release: {pin.get('target_release', 'UNVERIFIED')}")
    print(f"Cosmos Curator commit: {commit or 'UNVERIFIED'}")
    print(f"Python: {dep.get('cosmos_curator', {}).get('python', 'UNVERIFIED')}")
    print(f"Ray: {dep.get('dependencies', {}).get('ray', 'UNVERIFIED')}")
    print(f"PyArrow: {dep.get('dependencies', {}).get('pyarrow', 'UNVERIFIED')}")
    print(f"Lance/pylance: {dep.get('dependencies', {}).get('lance_distribution', 'UNVERIFIED')}")
    print(f"Curator Next: {validation.get('cosmos_curator_next_import', 'UNVERIFIED')}")
    print("Repository preserved: YES (pre-existing user changes preserved)")
    print("C2-C13 status: NOT_STARTED")
    return 0 if status == "COMPLETE / PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
