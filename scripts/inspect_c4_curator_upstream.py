"""Read-only inspection of the pinned Cosmos Curator v2.9.0 checkout."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_COMMIT = "84f54d844bfc6fdf839848f6644f3fc893f52209"
EXPECTED_TAG = "v2.9.0"
TEXT_SUFFIXES = {".md", ".markdown", ".py", ".yaml", ".yml", ".toml", ".json", ".txt", ".sh"}
KEYWORDS = (
    "robot-action-split",
    "pipeline_runtime",
    "lerobot",
    "source_dataset",
    "action-binary",
    "action binary",
    "clips.lance",
)


def _git(repo: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args], cwd=repo, check=True, capture_output=True, text=True
        )
        return result.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _text_files(repo: Path):
    for path in repo.rglob("*"):
        if not path.is_file() or ".git" in path.parts or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            if path.stat().st_size > 2_000_000:
                continue
            yield path, path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue


def _matches(repo: Path) -> dict[str, list[str]]:
    result = {keyword: [] for keyword in KEYWORDS}
    for path, text in _text_files(repo):
        relative = str(path.relative_to(repo)).replace("\\", "/")
        lowered = text.lower()
        for keyword in KEYWORDS:
            if keyword.lower() in lowered:
                result[keyword].append(relative)
    return result


def _snippets(repo: Path, patterns: tuple[str, ...], limit: int = 12) -> list[str]:
    findings: list[str] = []
    regex = re.compile("|".join(patterns), re.IGNORECASE)
    for path, text in _text_files(repo):
        relative = str(path.relative_to(repo)).replace("\\", "/")
        for line_number, line in enumerate(text.splitlines(), start=1):
            if regex.search(line):
                findings.append(f"{relative}:{line_number}: {line.strip()[:500]}")
                if len(findings) >= limit:
                    return findings
    return findings


def _args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Inspect the pinned Cosmos Curator checkout without modifying it.")
    parser.add_argument(
        "--repo-dir",
        default=str(Path.home() / "physical-ai-data-curation-runtime" / "c1" / "cosmos-curator"),
    )
    parser.add_argument("--evidence-dir", default=str(PROJECT_ROOT / "evidence"))
    return parser.parse_args()


def main() -> int:
    args = _args()
    repo = Path(args.repo_dir).expanduser().resolve()
    evidence_dir = Path(args.evidence_dir).expanduser().resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    observed_commit = _git(repo, "rev-parse", "HEAD") if repo.is_dir() else None
    observed_tag = _git(repo, "describe", "--tags", "--exact-match", "HEAD") if repo.is_dir() else None
    matches = _matches(repo) if repo.is_dir() else {keyword: [] for keyword in KEYWORDS}
    findings = {
        "robot_action_split": _snippets(repo, (r"robot-action-split",)) if repo.is_dir() else [],
        "pipeline_runtime": _snippets(repo, (r"pipeline_runtime",)) if repo.is_dir() else [],
        "lerobot": _snippets(repo, (r"lerobot",)) if repo.is_dir() else [],
        "source_dataset": _snippets(repo, (r"source_dataset",)) if repo.is_dir() else [],
        "action_binary": _snippets(repo, (r"action.?binary",)) if repo.is_dir() else [],
        "output_contract": _snippets(repo, (r"clips\.lance", r"clip.*output", r"output.*clip")) if repo.is_dir() else [],
        "commands": _snippets(repo, (r"python .*robot-action-split", r"--help", r"docker run", r"local launch")) if repo.is_dir() else [],
    }
    report = {
        "status": "PASS" if observed_commit == EXPECTED_COMMIT else "PENDING",
        "repository_path": str(repo),
        "expected_release": EXPECTED_TAG,
        "expected_commit": EXPECTED_COMMIT,
        "observed_commit": observed_commit,
        "observed_tag": observed_tag,
        "robot_action_split_available": bool(matches["robot-action-split"]),
        "pipeline_runtime_module_path": matches["pipeline_runtime"],
        "relevant_example_config_paths": matches["robot-action-split"],
        "lerobot_input_version_assumptions": findings["lerobot"],
        "native_config_template_command": findings["commands"],
        "native_execution_command": findings["commands"],
        "source_dataset_requirements": findings["source_dataset"],
        "action_binary_compatibility_requirements": findings["action_binary"],
        "output_contract_references": findings["output_contract"],
        "local_launch_or_container_requirements": [
            item for item in findings["commands"] if "docker" in item.lower() or "local" in item.lower()
        ],
        "keyword_paths": matches,
        "findings": findings,
        "errors": [] if repo.is_dir() else ["upstream repository directory does not exist"],
        "read_only": True,
        "upstream_modified": False,
    }
    output = evidence_dir / "C4_UPSTREAM_INTEGRATION.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
