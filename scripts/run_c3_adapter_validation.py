"""User-executed C3 DROID adapter validation harness.

This script is intentionally separate from repository-side static validation.
Run it only in the user's C3 environment with the local TFDS version directory.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path
from typing import Any


# Prevent TensorFlow from seeing a GPU before the lazy adapter import can load it.
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.droid_adapter import (  # noqa: E402
    AdapterError,
    NormalizedEpisode,
    iter_normalized_episodes,
)


def _walk(value: Any, path: str = ""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _walk(item, f"{path}.{key}" if path else str(key))
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            yield from _walk(item, f"{path}[{index}]")
    else:
        yield path, value


def _nonfinite_paths(value: Any) -> list[str]:
    paths: list[str] = []
    for path, item in _walk(value):
        if isinstance(item, float) and not math.isfinite(item):
            paths.append(path)
    return paths


def _add_signature(bucket: set[str], encoded: Any) -> None:
    if not isinstance(encoded, dict):
        return
    dtype = encoded.get("dtype")
    shape = encoded.get("shape")
    if dtype is not None or shape is not None:
        signature = {"dtype": dtype, "shape": shape}
        if "field" in encoded:
            signature["field"] = encoded["field"]
        bucket.add(json.dumps(signature, sort_keys=True))


def _collect_step_observations(step: dict[str, Any], observed: dict[str, set[str]]) -> None:
    action = step.get("action") or {}
    _add_signature(observed["action_shapes_dtypes"], action.get("vector"))
    action_dict = action.get("action_dict") if isinstance(action, dict) else None
    if isinstance(action_dict, dict):
        for name, encoded in action_dict.items():
            _add_signature(observed["action_dict_shapes_dtypes"], {"field": name, **encoded})

    robot_state = step.get("robot_state") or {}
    if isinstance(robot_state, dict):
        for name, encoded in robot_state.items():
            observed["state_shapes_dtypes"].add(
                json.dumps({"field": name, "dtype": encoded.get("dtype"), "shape": encoded.get("shape")}, sort_keys=True)
            )

    observations = step.get("observations") or {}
    images = observations.get("images", {}) if isinstance(observations, dict) else {}
    if isinstance(images, dict):
        for name, metadata in images.items():
            observed["image_keys"].add(name)
            observed["image_shapes_dtypes"].add(
                json.dumps({"field": name, "dtype": metadata.get("dtype"), "shape": metadata.get("shape")}, sort_keys=True)
            )
    language = observations.get("language", {}) if isinstance(observations, dict) else {}
    if isinstance(language, dict):
        observed["language_fields"].update(language)
    observed["boundary_fields"].update(step.get("boundary_flags", {}))
    for field_name in ("reward", "discount"):
        if isinstance(observations, dict) and field_name in observations:
            _add_signature(observed[f"{field_name}_shapes_dtypes"], observations[field_name])


def _validate_episode(bundle: NormalizedEpisode, errors: list[dict[str, Any]]) -> None:
    episode = bundle.episode
    steps = list(bundle.steps)
    if not steps:
        errors.append({"episode_id": episode.get("episode_id"), "exception_type": "EmptyEpisode", "error": "episode contains no steps"})
        return
    indexes = [step.get("step_index") for step in steps]
    if indexes != list(range(len(steps))):
        errors.append({"episode_id": episode.get("episode_id"), "exception_type": "NonContiguousSteps", "error": str(indexes)})
    first_flags = steps[0].get("boundary_flags", {})
    last_flags = steps[-1].get("boundary_flags", {})
    if first_flags.get("is_first") is not True:
        errors.append({"episode_id": episode.get("episode_id"), "step_index": 0, "exception_type": "BoundaryError", "error": "first step is not marked is_first"})
    if last_flags.get("is_last") is not True:
        errors.append({"episode_id": episode.get("episode_id"), "step_index": len(steps) - 1, "exception_type": "BoundaryError", "error": "final step is not marked is_last"})
    if not episode.get("provenance") or not all(step.get("provenance") for step in steps):
        errors.append({"episode_id": episode.get("episode_id"), "exception_type": "ProvenanceError", "error": "episode or step provenance missing"})
    for step in steps:
        for path in _nonfinite_paths(step):
            errors.append({"episode_id": episode.get("episode_id"), "step_index": step.get("step_index"), "exception_type": "NonFiniteNumeric", "error": path})


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate the local DROID-100 TFDS directory through the C3 adapter.")
    parser.add_argument("--dataset-dir", required=True, help="Path to the local DROID-100/1.0.0 directory")
    parser.add_argument("--output-dir", required=True, help="Project evidence directory")
    parser.add_argument("--expected-episodes", type=int, default=100)
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    errors: list[dict[str, Any]] = []
    observed = {
        "action_shapes_dtypes": set(),
        "action_dict_shapes_dtypes": set(),
        "state_shapes_dtypes": set(),
        "image_keys": set(),
        "image_shapes_dtypes": set(),
        "language_fields": set(),
        "boundary_fields": set(),
        "reward_shapes_dtypes": set(),
        "discount_shapes_dtypes": set(),
    }
    episode_summaries: list[dict[str, Any]] = []
    sample: dict[str, Any] | None = None
    episode_ids: set[str] = set()
    bundles_seen = 0
    total_steps = 0
    min_steps: int | None = None
    max_steps = 0
    dataset_name = "DROID-100"
    dataset_version = None
    split = "train"

    def record_adapter_error(error: dict[str, Any]) -> None:
        errors.append(error)

    try:
        for bundle in iter_normalized_episodes(args.dataset_dir, split=split, on_error=record_adapter_error):
            bundles_seen += 1
            episode = bundle.episode
            steps = list(bundle.steps)
            dataset_version = dataset_version or episode.get("dataset_version")
            episode_id = episode.get("episode_id")
            if episode_id in episode_ids:
                errors.append({"episode_id": episode_id, "exception_type": "DuplicateEpisodeID", "error": "deterministic ID repeated"})
            episode_ids.add(str(episode_id))
            _validate_episode(bundle, errors)
            for step in steps:
                _collect_step_observations(step, observed)
            count = len(steps)
            total_steps += count
            min_steps = count if min_steps is None else min(min_steps, count)
            max_steps = max(max_steps, count)
            episode_summaries.append({
                "episode_id": episode_id,
                "source_reference": episode.get("source_reference"),
                "step_count": count,
                "language_instruction_count": len(episode.get("language_instructions", [])),
                "image_fields": sorted(observed["image_keys"]),
            })
            if sample is None:
                sample = {"episode": episode, "steps": steps[:3]}
    except Exception as exc:  # noqa: BLE001 - persisted as validation evidence
        errors.append({"episode_index": bundles_seen, "exception_type": type(exc).__name__, "error": str(exc)})

    expected_ok = bundles_seen == args.expected_episodes
    all_nonempty = all(summary["step_count"] > 0 for summary in episode_summaries)
    status = "PASS" if expected_ok and all_nonempty and not errors else "FAIL"
    validation = {
        "status": status,
        "dataset_dir": str(Path(args.dataset_dir).resolve()),
        "dataset_name": dataset_name,
        "dataset_version": dataset_version,
        "split": split,
        "expected_episodes": args.expected_episodes,
        "episodes_decoded": bundles_seen,
        "total_steps": total_steps,
        "min_steps_per_episode": min_steps,
        "max_steps_per_episode": max_steps,
        "unique_episode_ids": len(episode_ids),
        "boundary_validation": "PASS" if not any(error.get("exception_type") == "BoundaryError" for error in errors) else "FAIL",
        "nonfinite_numeric_values": sum(error.get("exception_type") == "NonFiniteNumeric" for error in errors),
        "errors": errors,
        "restrictions": {
            "gpu_used": "NO",
            "ray_started": "NO",
            "cosmos_curator_executed": "NO",
            "lance_dataset_written": "NO",
            "c4_executed": "NO",
        },
    }
    runtime_schema = {
        "dataset_name": dataset_name,
        "dataset_version": dataset_version,
        "split": split,
        "action_shapes_dtypes": sorted(observed["action_shapes_dtypes"]),
        "action_dict_shapes_dtypes": sorted(observed["action_dict_shapes_dtypes"]),
        "state_shapes_dtypes": sorted(observed["state_shapes_dtypes"]),
        "image_keys": sorted(observed["image_keys"]),
        "image_shapes_dtypes": sorted(observed["image_shapes_dtypes"]),
        "language_fields": sorted(observed["language_fields"]),
        "boundary_fields": sorted(observed["boundary_fields"]),
        "reward_shapes_dtypes": sorted(observed["reward_shapes_dtypes"]),
        "discount_shapes_dtypes": sorted(observed["discount_shapes_dtypes"]),
    }
    (output_dir / "C3_PC_VALIDATION.json").write_text(json.dumps(validation, indent=2) + "\n", encoding="utf-8")
    (output_dir / "C3_RUNTIME_SCHEMA.json").write_text(json.dumps(runtime_schema, indent=2) + "\n", encoding="utf-8")
    with (output_dir / "C3_EPISODE_SUMMARY.jsonl").open("w", encoding="utf-8") as handle:
        for summary in episode_summaries:
            handle.write(json.dumps(summary, sort_keys=True) + "\n")
    (output_dir / "C3_SAMPLE_CANONICAL.json").write_text(json.dumps(sample, indent=2) + "\n", encoding="utf-8")
    summary_lines = [
        f"C3_PC_STATUS={status}",
        f"DATASET_NAME={dataset_name}",
        f"DATASET_VERSION={dataset_version}",
        f"SPLIT={split}",
        f"EPISODES_DECODED={bundles_seen}",
        f"TOTAL_STEPS={total_steps}",
        f"MIN_STEPS_PER_EPISODE={min_steps}",
        f"MAX_STEPS_PER_EPISODE={max_steps}",
        f"UNIQUE_EPISODE_IDS={len(episode_ids)}",
        f"ACTION_SHAPES={sorted(observed['action_shapes_dtypes'])}",
        f"ACTION_DTYPES={sorted(observed['action_shapes_dtypes'])}",
        f"IMAGE_KEYS={sorted(observed['image_keys'])}",
        f"IMAGE_SHAPES={sorted(observed['image_shapes_dtypes'])}",
        f"LANGUAGE_FIELDS={sorted(observed['language_fields'])}",
        f"BOUNDARY_VALIDATION={validation['boundary_validation']}",
        f"NONFINITE_NUMERIC_VALUES={validation['nonfinite_numeric_values']}",
        f"ERRORS={len(errors)}",
        "GPU_USED=NO",
        "RAY_STARTED=NO",
        "COSMOS_CURATOR_EXECUTED=NO",
        "LANCE_DATASET_WRITTEN=NO",
        "C4_EXECUTED=NO",
    ]
    (output_dir / "C3_PC_SUMMARY.txt").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    print(f"C3_PC_STATUS={status}")
    print(f"EPISODES_DECODED={bundles_seen}")
    print(f"TOTAL_STEPS={total_steps}")
    print(f"ERRORS={len(errors)}")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
