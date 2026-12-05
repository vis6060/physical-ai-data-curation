"""Runtime-only DROID-100 to LeRobot v3 bridge.

This module is deliberately safe to import without TensorFlow or LeRobot.
The PC must execute the conversion. It selects deterministic C3 iteration
indexes, reuses the C3 adapter for canonical identity/provenance, and uses
LeRobot's official dataset writer instead of constructing parquet or metadata
files directly.
"""

from __future__ import annotations

import inspect
import json
import math
import os
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping


EXTENSION_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = EXTENSION_ROOT.parent
SOURCE_NOMINAL_FPS = 15.0
DEFAULT_EPISODE_INDEXES = (0, 49, 99)
IMAGE_FIELDS = (
    "exterior_image_1_left",
    "exterior_image_2_left",
    "wrist_image_left",
)
STATE_FIELDS = ("cartesian_position", "gripper_position", "joint_position")
LANGUAGE_FIELDS = (
    "language_instruction",
    "language_instruction_2",
    "language_instruction_3",
)
EXPECTED_DATASET_NAME = "DROID-100"
EXPECTED_SPLIT = "train"
CURATOR_SOURCE_DATASET = "droid_lerobot"
CURATOR_STATE_FIELDS = ("cartesian_position", "gripper_position")
CURATOR_ACTION_SHAPE = (7,)
CURATOR_STATE_SHAPE = (7,)


class BridgeError(RuntimeError):
    """Raised when a bridge invariant cannot be satisfied."""


def parse_episode_indexes(value: str | Iterable[int] | None) -> tuple[int, ...]:
    """Parse and validate deterministic, unique, non-negative episode indexes."""

    if value is None:
        indexes = list(DEFAULT_EPISODE_INDEXES)
    elif isinstance(value, str):
        try:
            indexes = [int(item.strip()) for item in value.split(",") if item.strip()]
        except ValueError as exc:
            raise BridgeError("episode indexes must be comma-separated integers") from exc
    else:
        indexes = [int(item) for item in value]
    if not indexes:
        raise BridgeError("at least one episode index is required")
    if any(index < 0 for index in indexes):
        raise BridgeError("episode indexes must be non-negative")
    if len(set(indexes)) != len(indexes):
        raise BridgeError("episode indexes must be unique")
    return tuple(indexes)


def validate_fps(fps: int | float) -> int:
    """Return the integer FPS required by LeRobot 0.7.0 video encoding."""

    try:
        fps_value = float(fps)
    except (TypeError, ValueError) as exc:
        raise BridgeError("fps must be a positive whole-number rate") from exc
    if not math.isfinite(fps_value) or fps_value <= 0 or not fps_value.is_integer():
        raise BridgeError("fps must be a positive whole-number rate")
    return int(fps_value)


def timing_provenance(fps: float) -> dict[str, Any]:
    """Describe derived interoperability timing without claiming measurements."""

    return {
        "source": "DROID published nominal acquisition rate",
        "rate_hz": float(fps),
        "timing_type": "derived_nominal",
        "measured_timestamp": False,
        "frame_index": "LeRobot-managed episode-local frame index",
        "timestamp": "LeRobot-managed frame_index / fps; not measured DROID time",
    }


def _runtime_value(value: Any) -> Any:
    """Convert a TensorFlow value to a NumPy value only during PC execution."""

    if hasattr(value, "numpy"):
        value = value.numpy()
    try:
        import numpy as np  # type: ignore[import-not-found]

        return np.asarray(value)
    except ImportError as exc:  # pragma: no cover - PC runtime only
        raise BridgeError("NumPy is required by the installed LeRobot runtime") from exc


def _text(value: Any) -> str:
    if hasattr(value, "numpy"):
        value = value.numpy()
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value) if value is not None else ""


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _dataset_version(dataset_dir: Path) -> str:
    version = dataset_dir.name
    if not version:
        raise BridgeError("dataset directory must be a versioned DROID TFDS directory")
    return version


def _assert_runtime_output(output_dir: Path) -> Path:
    resolved = output_dir.expanduser().resolve()
    project = PROJECT_ROOT.resolve()
    try:
        resolved.relative_to(project)
    except ValueError:
        return resolved
    raise BridgeError(
        f"runtime output must be outside the Git repository: {resolved}"
    )


def _load_c3_adapter():
    if str(EXTENSION_ROOT) not in sys.path:
        sys.path.insert(0, str(EXTENSION_ROOT))
    from src.droid_adapter import iter_raw_episodes, normalize_episode  # type: ignore

    return iter_raw_episodes, normalize_episode


def selected_episodes(dataset_dir: Path, episode_indexes: tuple[int, ...]):
    """Yield raw/normalized pairs from deterministic C3 train iteration order."""

    iter_raw_episodes, normalize_episode = _load_c3_adapter()
    wanted = set(episode_indexes)
    version = _dataset_version(dataset_dir)
    found: set[int] = set()
    for index, raw_episode in enumerate(iter_raw_episodes(dataset_dir, split=EXPECTED_SPLIT)):
        if index not in wanted:
            continue
        normalized = normalize_episode(
            raw_episode,
            episode_index=index,
            dataset_version=version,
            split=EXPECTED_SPLIT,
        )
        found.add(index)
        yield index, raw_episode, normalized
        if found == wanted:
            break
    missing = sorted(wanted - found)
    if missing:
        raise BridgeError(f"selected episode indexes were not present: {missing}")


def _first_raw_step(raw_episode: Mapping[str, Any]) -> Mapping[str, Any]:
    steps = raw_episode.get("steps")
    if steps is None:
        raise BridgeError("selected episode has no steps")
    for step in steps:
        if isinstance(step, Mapping):
            return step
    raise BridgeError("selected episode has no mapping step")


def _feature(dtype: str, shape: tuple[int, ...], names: list[str] | None = None) -> dict[str, Any]:
    item: dict[str, Any] = {"dtype": dtype, "shape": shape}
    if names:
        item["names"] = names
    return item


def _array_shape(value: Any) -> tuple[int, ...]:
    array = _runtime_value(value)
    return tuple(int(item) for item in array.shape)


def _array_dtype(value: Any) -> str:
    return str(_runtime_value(value).dtype)


def _require_shape(value: Any, expected: tuple[int, ...], field_name: str) -> None:
    actual = _array_shape(value)
    if actual != expected:
        raise BridgeError(
            f"{field_name} shape {list(actual)} is incompatible; expected {list(expected)}"
        )


def _float32(value: Any, field_name: str):
    """Convert a Curator-facing numeric field explicitly to float32."""

    array = _runtime_value(value)
    try:
        import numpy as np  # type: ignore[import-not-found]

        return np.asarray(array, dtype=np.float32)
    except ImportError as exc:  # pragma: no cover - PC runtime only
        raise BridgeError(f"NumPy is required to convert {field_name} to float32") from exc


def _int64_step_index(step_index: int):
    try:
        import numpy as np  # type: ignore[import-not-found]

        return np.asarray([int(step_index)], dtype=np.int64)
    except ImportError as exc:  # pragma: no cover - PC runtime only
        raise BridgeError("NumPy is required for source_step_index") from exc


def _curator_state(raw_step: Mapping[str, Any]):
    """Build native ACT2 state from cartesian position plus gripper position."""

    observation = _mapping(raw_step.get("observation"))
    for field_name, expected in zip(CURATOR_STATE_FIELDS, ((6,), (1,))):
        if field_name not in observation:
            raise BridgeError(f"missing required Curator state field: {field_name}")
        _require_shape(observation[field_name], expected, field_name)
    try:
        import numpy as np  # type: ignore[import-not-found]

        state = np.concatenate(
            [
                _runtime_value(observation["cartesian_position"]).reshape(-1),
                _runtime_value(observation["gripper_position"]).reshape(-1),
            ]
        ).astype(np.float32)
    except ImportError as exc:  # pragma: no cover - PC runtime only
        raise BridgeError("NumPy is required to construct observation.state") from exc
    if tuple(state.shape) != CURATOR_STATE_SHAPE:
        raise BridgeError(
            f"constructed observation.state shape {list(state.shape)} is not [7]"
        )
    return state


def _string_feature() -> dict[str, Any]:
    return _feature("string", (1,))


def validate_feature_schema(features: Mapping[str, Mapping[str, Any]]) -> None:
    """Reject feature shapes unsupported by the LeRobot 0.7.0 conversion."""

    for name, definition in features.items():
        shape = tuple(definition.get("shape", ()))
        if not shape or len(shape) > 5:
            raise BridgeError(
                f"feature {name} has unsupported LeRobot shape: {shape}"
            )
        if str(definition.get("dtype", "")) == "string" and shape != (1,):
            raise BridgeError(
                f"string feature {name} must use LeRobot shape (1,), got {shape}"
            )


def validate_frame_against_features(
    frame: Mapping[str, Any], features: Mapping[str, Mapping[str, Any]]
) -> None:
    """Validate LeRobot 0.7.0 frame values before calling ``add_frame``."""

    try:
        import numpy as np  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - PC runtime only
        raise BridgeError("NumPy is required for LeRobot feature validation") from exc

    validate_feature_schema(features)
    if not isinstance(frame.get("task"), str):
        raise BridgeError("LeRobot frame task must be a plain Python str")
    if "frame_index" in frame or "timestamp" in frame:
        raise BridgeError("frame_index and timestamp are managed by LeRobot and must not be supplied")

    numeric_dtypes = {"int8", "int16", "int32", "int64", "uint8", "float16", "float32", "float64"}
    for name, definition in features.items():
        if name not in frame:
            raise BridgeError(f"frame is missing declared feature: {name}")
        dtype = str(definition.get("dtype", ""))
        value = frame[name]
        if dtype == "string":
            if not isinstance(value, str):
                raise BridgeError(f"string feature {name} must be a plain Python str")
            continue
        if dtype in {"image", "video"}:
            if not isinstance(value, np.ndarray):
                raise BridgeError(f"image/video feature {name} must be a numpy.ndarray")
            expected_shape = tuple(definition.get("shape", ()))
            if tuple(value.shape) != expected_shape:
                raise BridgeError(
                    f"image/video feature {name} shape {tuple(value.shape)} != {expected_shape}"
                )
            continue
        if dtype not in numeric_dtypes:
            continue
        if not isinstance(value, np.ndarray):
            raise BridgeError(f"numeric feature {name} must be a numpy.ndarray")
        expected_shape = tuple(definition.get("shape", ()))
        expected_dtype = np.dtype(dtype)
        if tuple(value.shape) != expected_shape:
            raise BridgeError(
                f"numeric feature {name} shape {tuple(value.shape)} != {expected_shape}"
            )
        if value.dtype != expected_dtype:
            raise BridgeError(
                f"numeric feature {name} dtype {value.dtype} != {expected_dtype}"
            )


def build_features(raw_step: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Build LeRobot feature declarations from the observed first step."""

    observation = _mapping(raw_step.get("observation"))
    action_dict = _mapping(raw_step.get("action_dict"))
    features: dict[str, dict[str, Any]] = {}

    if "action" not in raw_step:
        raise BridgeError("selected step has no action field")
    _require_shape(raw_step["action"], CURATOR_ACTION_SHAPE, "action")
    features["action"] = _feature("float32", CURATOR_ACTION_SHAPE)

    observation_state = _curator_state(raw_step)
    if tuple(observation_state.shape) != CURATOR_STATE_SHAPE:
        raise BridgeError("observation.state must have shape [7]")
    features["observation.state"] = _feature("float32", CURATOR_STATE_SHAPE)

    for name, value in action_dict.items():
        features[f"action_dict.{name}"] = _feature(_array_dtype(value), _array_shape(value))

    for name in STATE_FIELDS:
        if name in observation:
            features[f"observation.state.{name}"] = _feature(
                _array_dtype(observation[name]), _array_shape(observation[name])
            )

    for name in IMAGE_FIELDS:
        if name not in observation:
            raise BridgeError(f"selected step is missing required image field: {name}")
        features[f"observation.images.{name}"] = _feature(
            "video", _array_shape(observation[name]), ["height", "width", "channels"]
        )

    for name in LANGUAGE_FIELDS:
        features[name] = _string_feature()
    features["source_episode_id"] = _string_feature()
    features["source_reference"] = _string_feature()
    features["source_step_index"] = _feature("int64", (1,))
    return features


def _language_values(raw_step: Mapping[str, Any]) -> dict[str, str]:
    return {name: _text(raw_step[name]) for name in LANGUAGE_FIELDS if name in raw_step}


def _task_from_language(raw_step: Mapping[str, Any]) -> str:
    """Return primary DROID language as the LeRobot task, including empty text."""

    language = _language_values(raw_step)
    return str(language.get("language_instruction", ""))


def _frame(
    raw_step: Mapping[str, Any],
    normalized_step: Mapping[str, Any],
    *,
    episode_id: str,
    source_reference: str,
    step_index: int,
) -> dict[str, Any]:
    observation = _mapping(raw_step.get("observation"))
    if "action" not in raw_step:
        raise BridgeError("selected step has no action field")
    _require_shape(raw_step["action"], CURATOR_ACTION_SHAPE, "action")
    curator_state = _curator_state(raw_step)
    frame: dict[str, Any] = {
        "action": _float32(raw_step["action"], "action"),
        "observation.state": curator_state,
        "source_step_index": _int64_step_index(step_index),
        "source_episode_id": episode_id,
        "source_reference": source_reference,
    }
    action_dict = _mapping(raw_step.get("action_dict"))
    for name, value in action_dict.items():
        frame[f"action_dict.{name}"] = _runtime_value(value)
    for name in STATE_FIELDS:
        if name in observation:
            frame[f"observation.state.{name}"] = _runtime_value(observation[name])
    for name in IMAGE_FIELDS:
        frame[f"observation.images.{name}"] = _runtime_value(observation[name])

    language = _language_values(raw_step)
    for name in LANGUAGE_FIELDS:
        frame[name] = language.get(name, "")
    frame["task"] = _task_from_language(raw_step)

    # Keep this access explicit so the C3-normalized record remains the source
    # of canonical identity and provenance for every written frame.
    if normalized_step.get("episode_id") != episode_id:
        raise BridgeError("normalized step episode identity mismatch")
    return frame


def _create_lerobot_writer(output_dir: Path, fps: int, features: dict[str, Any]):
    """Create a writer through the installed official LeRobot API."""

    try:
        from lerobot.datasets.lerobot_dataset import LeRobotDataset  # type: ignore
    except ImportError as exc:  # pragma: no cover - PC runtime only
        raise BridgeError(
            "compatible LeRobot is required in the PC C4 environment; derive its version from Curator v2.9.0"
        ) from exc

    create = getattr(LeRobotDataset, "create", None)
    if create is None:
        raise BridgeError("installed LeRobot API does not expose LeRobotDataset.create")
    supported = inspect.signature(create).parameters
    candidates: dict[str, Any] = {
        "repo_id": "droid100-c4-sample",
        "root": str(output_dir),
        "fps": fps,
        "robot_type": "droid",
        "features": features,
        "use_videos": True,
    }
    kwargs = {key: value for key, value in candidates.items() if key in supported}
    required = {"repo_id", "root", "fps", "features", "use_videos"}
    if not required.issubset(kwargs):
        raise BridgeError(
            "installed LeRobot create API does not expose the required official writer arguments"
        )
    try:
        import importlib.metadata as importlib_metadata

        lerobot_version = importlib_metadata.version("lerobot")
    except importlib_metadata.PackageNotFoundError:  # pragma: no cover - PC runtime fallback
        lerobot_version = getattr(LeRobotDataset, "__version__", None)
    return create(**kwargs), lerobot_version


def export_sample(
    dataset_dir: str | Path,
    output_dir: str | Path,
    *,
    episode_indexes: Iterable[int] | None = None,
    fps: int | float = SOURCE_NOMINAL_FPS,
) -> dict[str, Any]:
    """Export exactly the selected episodes through the installed LeRobot writer."""

    dataset_path = Path(dataset_dir).expanduser().resolve()
    runtime_output = _assert_runtime_output(Path(output_dir))
    fps = validate_fps(fps)
    indexes = parse_episode_indexes(episode_indexes)
    selected = list(selected_episodes(dataset_path, indexes))
    if len(selected) != len(indexes):
        raise BridgeError("selected episode count did not match requested indexes")

    first_raw = _first_raw_step(selected[0][1])
    features = build_features(first_raw)
    writer, lerobot_version = _create_lerobot_writer(runtime_output, fps, features)
    episode_summaries: list[dict[str, Any]] = []

    for index, raw_episode, normalized in selected:
        raw_steps = list(raw_episode.get("steps", []))
        if len(raw_steps) != len(normalized.steps):
            raise BridgeError(f"step count mismatch at episode index {index}")
        for raw_step, normalized_step in zip(raw_steps, normalized.steps):
            frame = _frame(
                raw_step,
                normalized_step,
                episode_id=normalized.episode["episode_id"],
                source_reference=normalized.episode["source_reference"],
                step_index=int(normalized_step["step_index"]),
            )
            validate_frame_against_features(frame, features)
            writer.add_frame(frame)
        writer.save_episode()
        episode_summaries.append(
            {
                "episode_index": index,
                "episode_id": normalized.episode["episode_id"],
                "source_reference": normalized.episode["source_reference"],
                "step_count": len(normalized.steps),
                "image_views": list(IMAGE_FIELDS),
                "language_fields": list(LANGUAGE_FIELDS),
                "action_shape": [7],
                "action_dtype": "float64",
                "state_fields": sorted(
                    key.removeprefix("observation.state.")
                    for key in features
                    if key.startswith("observation.state.")
                ),
            }
        )
    finalize = getattr(writer, "finalize", None)
    if callable(finalize):
        finalize()

    manifest = {
        "bridge_schema_version": "1.0.0",
        "source_dataset": EXPECTED_DATASET_NAME,
        "source_split": EXPECTED_SPLIT,
        "source_dataset_directory": str(dataset_path),
        "output_directory": str(runtime_output),
        "selected_episode_indexes": list(indexes),
        "episodes": episode_summaries,
        "selected_data_frame_count": sum(item["step_count"] for item in episode_summaries),
        "data_frame_count_basis": "sum of selected episode step counts; metadata rows are excluded",
        "camera_feature_dtype": "video",
        "camera_feature_shape": [180, 320, 3],
        "camera_feature_names": ["height", "width", "channels"],
        "use_videos": True,
        "lerobot_writer_fps": fps,
        "timing_provenance": timing_provenance(fps),
        "field_mapping": {
            "action": "steps.action -> action (float64 -> float32)",
            "action_dict": "action_dict.<field>",
            "robot_state": "observation.state.<field> (richer preserved fields)",
            "curator_state": "observation.cartesian_position[6] + observation.gripper_position[1] -> observation.state[7]",
            "images": "observation.images.<field>",
            "language": "language_instruction* and task",
            "source_provenance": "source_episode_id and source_reference",
        },
        "omissions": [],
        "lerobot_version": lerobot_version,
        "curator_source_dataset": CURATOR_SOURCE_DATASET,
        "source_action_dtype": "float64",
        "source_state_dtype": "float64",
        "lerobot_action_dtype": "float32",
        "lerobot_state_dtype": "float32",
        "curator_act2_dtype": "float32",
        "curator_action_contract": {
            "action": {
                "source": "steps.action",
                "source_shape": [7],
                "output_shape": [7],
                "source_dtype": "float64",
                "output_dtype": "float32",
            },
            "state": {
                "source": [
                    "observation.cartesian_position",
                    "observation.gripper_position",
                ],
                "source_shapes": [[6], [1]],
                "output_feature": "observation.state",
                "output_shape": [7],
                "output_dtype": "float32",
                "ordering": [
                    "x",
                    "y",
                    "z",
                    "rotation_0",
                    "rotation_1",
                    "rotation_2",
                    "gripper",
                ],
            },
            "timing": timing_provenance(fps),
        },
    }
    runtime_output.mkdir(parents=True, exist_ok=True)
    (runtime_output / "c4_bridge_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest
