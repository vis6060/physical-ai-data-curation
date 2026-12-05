"""PC-facing export of the deterministic C4 LeRobot sample."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.droid_lerobot_bridge import (  # noqa: E402
    BridgeError,
    DEFAULT_EPISODE_INDEXES,
    SOURCE_NOMINAL_FPS,
    export_sample,
)


def _args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export the C4 DROID sample through LeRobot's official writer.")
    parser.add_argument("--dataset-dir", required=True, help="Versioned DROID-100 TFDS directory")
    parser.add_argument("--output-dir", required=True, help="Runtime output directory outside the Git repository")
    parser.add_argument("--episode-indexes", default=",".join(map(str, DEFAULT_EPISODE_INDEXES)))
    parser.add_argument("--fps", type=int, default=int(SOURCE_NOMINAL_FPS))
    parser.add_argument("--evidence-dir", default=str(PROJECT_ROOT / "evidence"))
    return parser.parse_args()


def _media_count(output_dir: Path) -> int:
    return sum(1 for path in output_dir.rglob("*") if path.is_file() and path.suffix.lower() == ".mp4")


def main() -> int:
    args = _args()
    evidence_dir = Path(args.evidence_dir).expanduser().resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    output_dir = Path(args.output_dir).expanduser().resolve()
    try:
        manifest = export_sample(
            args.dataset_dir,
            output_dir,
            episode_indexes=args.episode_indexes,
            fps=args.fps,
        )
        summary = {
            "status": "EXPORT_PASS_PENDING_CURATOR",
            "source_dataset": manifest["source_dataset"],
            "source_split": manifest["source_split"],
            "source_dataset_directory": manifest["source_dataset_directory"],
            "output_directory": manifest["output_directory"],
            "selected_episode_count": len(manifest["episodes"]),
            "selected_episode_indexes": manifest["selected_episode_indexes"],
            "selected_episode_ids": [item["episode_id"] for item in manifest["episodes"]],
            "source_episode_references": [item["source_reference"] for item in manifest["episodes"]],
            "steps_per_episode": [item["step_count"] for item in manifest["episodes"]],
            "selected_data_frame_count": manifest["selected_data_frame_count"],
            "data_frame_count_basis": manifest["data_frame_count_basis"],
            "image_views": manifest["episodes"][0]["image_views"],
            "camera_feature_dtype": manifest["camera_feature_dtype"],
            "camera_feature_shape": manifest["camera_feature_shape"],
            "camera_feature_names": manifest["camera_feature_names"],
            "use_videos": manifest["use_videos"],
            "lerobot_writer_fps": manifest["lerobot_writer_fps"],
            "fps": manifest["timing_provenance"]["rate_hz"],
            "timing_provenance": manifest["timing_provenance"],
            "task_language_mapping": manifest["field_mapping"]["language"],
            "action_mapping": manifest["field_mapping"]["action"],
            "state_mapping": manifest["field_mapping"]["robot_state"],
            "curator_source_dataset": manifest["curator_source_dataset"],
            "curator_action_contract": manifest["curator_action_contract"],
            "source_action_dtype": manifest["source_action_dtype"],
            "source_state_dtype": manifest["source_state_dtype"],
            "lerobot_action_dtype": manifest["lerobot_action_dtype"],
            "lerobot_state_dtype": manifest["lerobot_state_dtype"],
            "curator_act2_dtype": manifest["curator_act2_dtype"],
            "generated_media_file_count": _media_count(output_dir),
            "lerobot_version": manifest.get("lerobot_version"),
            "errors": [],
            "full_image_payloads_in_evidence": False,
        }
        (evidence_dir / "C4_BRIDGE_SUMMARY.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        lines = [
            f"C4_BRIDGE_STATUS={summary['status']}",
            f"SOURCE_DATASET={summary['source_dataset']}",
            f"SOURCE_SPLIT={summary['source_split']}",
            f"SELECTED_EPISODES={summary['selected_episode_count']}",
            f"EPISODE_INDEXES={summary['selected_episode_indexes']}",
            f"STEPS_PER_EPISODE={summary['steps_per_episode']}",
            f"IMAGE_VIEWS={summary['image_views']}",
            f"CAMERA_FEATURE_DTYPE={summary['camera_feature_dtype']}",
            f"SELECTED_DATA_FRAME_COUNT={summary['selected_data_frame_count']}",
            f"FPS={summary['fps']}",
            f"LEROBOT_WRITER_FPS={summary['lerobot_writer_fps']}",
            f"CURATOR_SOURCE_DATASET={summary['curator_source_dataset']}",
            f"SOURCE_ACTION_DTYPE={summary['source_action_dtype']}",
            f"SOURCE_STATE_DTYPE={summary['source_state_dtype']}",
            f"LEROBOT_ACTION_DTYPE={summary['lerobot_action_dtype']}",
            f"LEROBOT_STATE_DTYPE={summary['lerobot_state_dtype']}",
            f"CURATOR_ACT2_DTYPE={summary['curator_act2_dtype']}",
            "TIMING_TYPE=derived_nominal",
            "MEASURED_TIMESTAMP=false",
            f"MP4_FILES={summary['generated_media_file_count']}",
            f"LEROBOT_VERSION={summary['lerobot_version']}",
            "ERRORS=0",
        ]
        (evidence_dir / "C4_BRIDGE_SUMMARY.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return 0
    except Exception as exc:  # noqa: BLE001 - persist a PC-readable failure record
        summary = {"status": "FAIL", "errors": [{"type": type(exc).__name__, "error": str(exc)}]}
        (evidence_dir / "C4_BRIDGE_SUMMARY.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        (evidence_dir / "C4_BRIDGE_SUMMARY.txt").write_text(
            f"C4_BRIDGE_STATUS=FAIL\nERRORS=1\nERROR={type(exc).__name__}: {exc}\n",
            encoding="utf-8",
        )
        print(json.dumps(summary, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
