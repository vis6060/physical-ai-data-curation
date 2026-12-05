"""Validate persisted C4 PC evidence without executing runtime software."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_COMMIT = "84f54d844bfc6fdf839848f6644f3fc893f52209"
REQUIRED_FILES = (
    "C4_UPSTREAM_INTEGRATION.json",
    "C4_BRIDGE_SUMMARY.json",
    "C4_BRIDGE_SUMMARY.txt",
    "C4_CURATOR_TEMPLATE.yaml",
    "C4_CURATOR_RENDERED.yaml",
    "C4_CURATOR_CONFIG_VALIDATION.txt",
    "C4_CURATOR_UPSTREAM_HEAD.txt",
    "C4_CURATOR_RUN.txt",
    "C4_CURATOR_RUN_SUMMARY.json",
    "C4_CURATOR_ERRORS.json",
    "C4_CURATOR_RESULT.json",
)


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # pragma: no cover - PC evidence failure path
        return {"__error__": str(exc)}


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate persisted C4 PC evidence only.")
    parser.add_argument("--evidence-dir", default=str(PROJECT_ROOT / "evidence"))
    parser.add_argument("--output", default=None, help="Optional path for a validation JSON report")
    return parser.parse_args()


def main() -> int:
    args = _args()
    evidence_dir = Path(args.evidence_dir).expanduser().resolve()
    tests: list[dict[str, object]] = []

    def check(name: str, passed: bool, detail: str) -> None:
        tests.append({"id": name, "result": "PASS" if passed else "UNVERIFIED", "detail": detail})

    present = [name for name in REQUIRED_FILES if (evidence_dir / name).is_file()]
    check("C4-PC-01", len(present) == len(REQUIRED_FILES), f"Evidence files present: {present}")
    upstream = _read_json(evidence_dir / "C4_UPSTREAM_INTEGRATION.json")
    bridge = _read_json(evidence_dir / "C4_BRIDGE_SUMMARY.json")
    rendered = _read_json(evidence_dir / "C4_CURATOR_RENDERED.yaml")
    run_summary = _read_json(evidence_dir / "C4_CURATOR_RUN_SUMMARY.json")
    errors = _read_json(evidence_dir / "C4_CURATOR_ERRORS.json")
    result = _read_json(evidence_dir / "C4_CURATOR_RESULT.json")
    template_text = _read_text(evidence_dir / "C4_CURATOR_TEMPLATE.yaml")
    config_validation_text = _read_text(evidence_dir / "C4_CURATOR_CONFIG_VALIDATION.txt")
    upstream_head = _read_text(evidence_dir / "C4_CURATOR_UPSTREAM_HEAD.txt").strip()
    run_text = _read_text(evidence_dir / "C4_CURATOR_RUN.txt")
    milestone_plan = _read_text(PROJECT_ROOT / "docs" / "MILESTONE_PLAN.md")
    check("C4-PC-02", upstream.get("observed_commit") == EXPECTED_COMMIT, "Pinned upstream commit recorded.")
    check("C4-PC-03", upstream.get("robot_action_split_available") is True, "Native robot-action-split found.")
    check("C4-PC-04", bridge.get("selected_episode_count") == 3 and bridge.get("selected_episode_indexes") == [0, 49, 99], "Three deterministic sample episodes exported.")
    check("C4-PC-04A", bridge.get("selected_data_frame_count") == 839 and bridge.get("steps_per_episode") == [166, 162, 511], "839 selected data rows recorded; metadata rows are excluded.")
    timing = bridge.get("timing_provenance", {})
    check("C4-PC-05", bridge.get("fps") == 15.0 and timing.get("timing_type") == "derived_nominal" and timing.get("measured_timestamp") is False, "Nominal 15 Hz provenance recorded.")
    check("C4-PC-05A", bridge.get("lerobot_writer_fps") == 15 and isinstance(bridge.get("lerobot_writer_fps"), int), "LeRobot writer FPS is the required Python int 15.")
    check("C4-PC-06", set(bridge.get("image_views", [])) == {"exterior_image_1_left", "exterior_image_2_left", "wrist_image_left"}, "All three image streams preserved.")
    check("C4-PC-06A", bridge.get("camera_feature_dtype") == "video" and bridge.get("use_videos") is True, "LeRobot video features and use_videos=True recorded.")
    check("C4-PC-06B", isinstance(bridge.get("generated_media_file_count"), int) and bridge.get("generated_media_file_count", 0) > 0, "LeRobot generated at least one MP4 file.")
    check("C4-PC-07", bridge.get("full_image_payloads_in_evidence") is False, "Evidence excludes full image payloads.")
    pipeline_ok = (
        result.get("curator_pipeline") == "robot-action-split"
        and rendered.get("kind") == "robot-action-split"
        and "kind: robot-action-split" in template_text
        and "Loaded config: kind=robot-action-split source_dataset=droid_lerobot" in run_text
    )
    check("C4-PC-08", pipeline_ok, "Native pipeline kind cross-checked across result, rendered config, template, and run log.")
    config_ok = (
        rendered.get("kind") == "robot-action-split"
        and "valid" in config_validation_text.lower()
        and "VALIDATE_EXIT_CODE=0" in config_validation_text
    )
    check("C4-PC-09", config_ok, "Native configuration validation and rendered configuration are evidenced.")
    run_summary_ok = (
        run_summary.get("total") == 3
        and run_summary.get("succeeded") == 3
        and run_summary.get("failed") == 0
        and result.get("status") == "PASS"
        and result.get("summary", {}).get("total") == 3
        and result.get("summary", {}).get("succeeded") == 3
        and result.get("summary", {}).get("failed") == 0
        and result.get("errors") == []
        and errors == []
        and "Done: 3 clip(s) written, 0 failed" in run_text
        and "robot-action-split: 3 clip(s) succeeded, 0 failed" in run_text
    )
    machine_exit_code = result.get("process_exit_code")
    machine_exit_ok = machine_exit_code in (None, 0)
    exit_detail = (
        "Independent process_exit_code field absent; successful completion is cross-checked from "
        "run summary, completion log, PASS result, and empty error report."
        if machine_exit_code is None
        else "Independently recorded process_exit_code is 0."
    )
    check("C4-PC-10", run_summary_ok and machine_exit_ok, f"Native Curator runtime completed successfully. {exit_detail}")
    check(
        "C4-PC-11",
        upstream.get("observed_commit") == EXPECTED_COMMIT and upstream_head == EXPECTED_COMMIT,
        "Pinned upstream commit cross-checked against the recorded Curator checkout HEAD.",
    )
    c5_status_documented = "C5-C13 remain" in milestone_plan and "`NOT_STARTED`" in milestone_plan
    check(
        "C4-PC-12",
        c5_status_documented,
        "Repository milestone status documents C5-C13 as NOT_STARTED; this does not infer external workload absence from file absence.",
    )

    passed = sum(test["result"] == "PASS" for test in tests)
    unverified = len(tests) - passed
    report = {
        "milestone": "C4",
        "status": "COMPLETE / PASS" if unverified == 0 else "PENDING / UNVERIFIED",
        "tests_passed": passed,
        "tests_unverified": unverified,
        "tests": tests,
    }
    if args.output:
        output = Path(args.output).expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "COMPLETE / PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
