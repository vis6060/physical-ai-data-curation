"""Read-only DROID/RLDS adapter for the locally prepared TFDS directory.

TensorFlow and TensorFlow Datasets are imported only when a runtime loading
function is called. The module is therefore safe to inspect and statically
test in the repository environment.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any


CANONICAL_SCHEMA_VERSION = "1.0.0"
CANONICAL_DATASET_NAME = "DROID-100"
DEFAULT_SPLIT = "train"
IMAGE_FIELDS = frozenset(
    {
        "exterior_image_1_left",
        "exterior_image_2_left",
        "wrist_image_left",
    }
)
STATE_FIELDS = frozenset({"cartesian_position", "gripper_position", "joint_position"})
LANGUAGE_FIELDS = (
    "language_instruction",
    "language_instruction_2",
    "language_instruction_3",
)
BOUNDARY_FIELDS = ("is_first", "is_last", "is_terminal")


class AdapterError(RuntimeError):
    """Raised when a source episode cannot be normalized safely."""


@dataclass(frozen=True)
class NormalizedEpisode:
    """Canonical episode plus its normalized canonical steps."""

    episode: dict[str, Any]
    steps: tuple[dict[str, Any], ...]


def deterministic_id(
    dataset_name: str,
    dataset_version: str,
    source_reference: str,
    *,
    step_index: int | None = None,
) -> str:
    """Return a stable project ID from canonical source identity inputs.

    The serialized identity is UTF-8 JSON with sorted keys and compact
    separators. Episode IDs use the ``droid100:`` prefix; step IDs are scoped
    to their parent episode by adding ``step_index`` to the hashed payload.
    """

    identity: dict[str, Any] = {
        "dataset_name": dataset_name,
        "dataset_version": dataset_version,
        "source_reference": source_reference,
        "schema_version": CANONICAL_SCHEMA_VERSION,
    }
    prefix = "droid100:episode:"
    if step_index is not None:
        identity["step_index"] = step_index
        prefix = "droid100:step:"
    serialized = json.dumps(identity, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    return prefix + digest


def _lazy_tfds() -> Any:
    """Import TensorFlow Datasets only for user-executed runtime work."""

    try:
        import tensorflow_datasets as tfds  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - requires C3 PC environment
        raise AdapterError(
            "tensorflow-datasets is required for runtime adapter execution; "
            "install requirements-c3.txt in the separate C3 environment"
        ) from exc
    return tfds


def _decode_text(value: Any) -> str | None:
    """Decode a scalar string/bytes value without inventing a replacement."""

    if value is None:
        return None
    if hasattr(value, "numpy"):
        value = value.numpy()
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, str):
        return value
    if hasattr(value, "item"):
        try:
            return _decode_text(value.item())
        except (AttributeError, ValueError, TypeError):
            pass
    return str(value)


def _shape(value: Any) -> list[int] | None:
    shape = getattr(value, "shape", None)
    if shape is None:
        return None
    try:
        return [int(dimension) for dimension in shape]
    except (TypeError, ValueError):
        return None


def _dtype(value: Any) -> str | None:
    dtype = getattr(value, "dtype", None)
    return str(dtype) if dtype is not None else None


def _to_json_value(value: Any) -> Any:
    """Convert scalar and small numeric Tensor/NumPy values to JSON values."""

    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if hasattr(value, "numpy"):
        return _to_json_value(value.numpy())
    if isinstance(value, Mapping):
        return {str(key): _to_json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_json_value(item) for item in value]
    if hasattr(value, "tolist"):
        return _to_json_value(value.tolist())
    if hasattr(value, "item"):
        try:
            return _to_json_value(value.item())
        except (AttributeError, ValueError, TypeError):
            pass
    return str(value)


def _encoded_tensor(value: Any) -> dict[str, Any]:
    """Preserve a decoded tensor value with explicit shape and dtype metadata."""

    return {
        "value": _to_json_value(value),
        "dtype": _dtype(value),
        "shape": _shape(value),
    }


def _encoded_mapping(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _encoded_mapping(item) for key, item in value.items()}
    return _encoded_tensor(value)


def _image_metadata(field_name: str, value: Any) -> dict[str, Any]:
    """Return metadata only; never serialize a full image tensor to JSON."""

    return {
        "field_name": field_name,
        "dtype": _dtype(value),
        "shape": _shape(value),
        "encoding_format": "jpeg",
        "payload_included": False,
    }


def _mapping_value(mapping: Mapping[str, Any], key: str) -> Any:
    return mapping[key] if key in mapping else None


def _source_reference(raw_episode: Mapping[str, Any], episode_index: int) -> str:
    metadata = raw_episode.get("episode_metadata", {})
    if isinstance(metadata, Mapping):
        for key in ("file_path", "recording_folderpath"):
            value = _decode_text(metadata.get(key))
            if value:
                return value
    return f"episode-index:{episode_index}"


def normalize_step(
    raw_step: Mapping[str, Any],
    *,
    episode_id: str,
    step_index: int,
    source_reference: str,
) -> dict[str, Any]:
    """Normalize one verified C2 step without collapsing representations."""

    raw_observation = raw_step.get("observation", {})
    if not isinstance(raw_observation, Mapping):
        raw_observation = {}

    robot_state: dict[str, Any] = {}
    images: dict[str, Any] = {}
    other_observations: dict[str, Any] = {}
    for field_name, value in raw_observation.items():
        if field_name in IMAGE_FIELDS:
            images[field_name] = _image_metadata(field_name, value)
        elif field_name in STATE_FIELDS:
            robot_state[str(field_name)] = _encoded_tensor(value)
        else:
            other_observations[str(field_name)] = _encoded_mapping(value)

    language: dict[str, str] = {}
    for field_name in LANGUAGE_FIELDS:
        if field_name in raw_step:
            decoded = _decode_text(raw_step[field_name])
            if decoded is not None:
                language[field_name] = decoded

    observations: dict[str, Any] = {}
    if other_observations:
        observations["other"] = other_observations
    if images:
        observations["images"] = images
    if language:
        observations["language"] = language
    for field_name in ("reward", "discount"):
        if field_name in raw_step:
            observations[field_name] = _encoded_tensor(raw_step[field_name])

    boundary_flags = {
        field_name: bool(_to_json_value(raw_step[field_name]))
        for field_name in BOUNDARY_FIELDS
        if field_name in raw_step
    }

    action: dict[str, Any] | None = None
    if "action" in raw_step or "action_dict" in raw_step:
        action = {}
        if "action" in raw_step:
            action["vector"] = _encoded_tensor(raw_step["action"])
        if "action_dict" in raw_step:
            action["action_dict"] = _encoded_mapping(raw_step["action_dict"])

    source_fields = {
        "action": "steps.action",
        "action_dict": "steps.action_dict",
        "observation": "steps.observation",
        "language": "steps.language_instruction*",
        "boundary_flags": "steps.is_first/is_last/is_terminal",
    }
    return {
        "episode_id": episode_id,
        "step_index": step_index,
        "observations": observations,
        "robot_state": robot_state or None,
        "action": action,
        "boundary_flags": boundary_flags,
        "timestamp": None,
        "provenance": {
            "source_dataset": CANONICAL_DATASET_NAME,
            "source_reference": source_reference,
            "source_step_index": step_index,
            "source_fields": source_fields,
            "contract_version": CANONICAL_SCHEMA_VERSION,
        },
    }


def normalize_episode(
    raw_episode: Mapping[str, Any],
    *,
    episode_index: int,
    dataset_version: str,
    split: str = DEFAULT_SPLIT,
) -> NormalizedEpisode:
    """Normalize one TFDS episode and all of its steps."""

    if not isinstance(raw_episode, Mapping):
        raise AdapterError(f"episode {episode_index}: expected a mapping")
    source_reference = _source_reference(raw_episode, episode_index)
    episode_id = deterministic_id(CANONICAL_DATASET_NAME, dataset_version, source_reference)
    raw_steps = raw_episode.get("steps")
    if raw_steps is None:
        raise AdapterError(f"episode {episode_index}: missing steps sequence")

    steps: list[dict[str, Any]] = []
    instructions: list[str] = []
    for step_index, raw_step in enumerate(raw_steps):
        if not isinstance(raw_step, Mapping):
            raise AdapterError(f"episode {episode_index}, step {step_index}: expected a mapping")
        normalized = normalize_step(
            raw_step,
            episode_id=episode_id,
            step_index=step_index,
            source_reference=source_reference,
        )
        steps.append(normalized)
        language = normalized["observations"].get("language", {})
        for field_name in LANGUAGE_FIELDS:
            value = language.get(field_name)
            if value and value not in instructions:
                instructions.append(value)

    raw_metadata = raw_episode.get("episode_metadata", {})
    metadata = _to_json_value(raw_metadata) if isinstance(raw_metadata, Mapping) else None
    episode_record = {
        "episode_id": episode_id,
        "dataset_name": CANONICAL_DATASET_NAME,
        "dataset_version": dataset_version,
        "source_reference": source_reference,
        "step_count": len(steps),
        "language_instructions": instructions,
        "schema_version": CANONICAL_SCHEMA_VERSION,
        "provenance": {
            "source_dataset": CANONICAL_DATASET_NAME,
            "source_reference": source_reference,
            "source_split": split,
            "contract_version": CANONICAL_SCHEMA_VERSION,
            "source_metadata_fields": [
                "episode_metadata.file_path",
                "episode_metadata.recording_folderpath",
            ],
        },
        "metadata": {"episode_metadata": metadata} if metadata is not None else None,
    }
    return NormalizedEpisode(episode=episode_record, steps=tuple(steps))


def _builder_and_dataset(dataset_version_directory: str | Path, split: str) -> tuple[Any, Any]:
    dataset_path = Path(dataset_version_directory)
    if not dataset_path.exists() or not dataset_path.is_dir():
        raise AdapterError(f"dataset version directory does not exist: {dataset_path}")
    tfds = _lazy_tfds()
    builder = tfds.builder_from_directory(str(dataset_path))
    dataset = builder.as_dataset(split=split, shuffle_files=False)
    return builder, dataset


def iter_raw_episodes(dataset_version_directory: str | Path, split: str = DEFAULT_SPLIT) -> Iterable[Mapping[str, Any]]:
    """Yield raw TFDS episodes in deterministic, non-shuffled order."""

    _, dataset = _builder_and_dataset(dataset_version_directory, split)
    yield from dataset


def iter_normalized_episodes(
    dataset_version_directory: str | Path,
    *,
    split: str = DEFAULT_SPLIT,
    on_error: Callable[[dict[str, Any]], None] | None = None,
) -> Iterable[NormalizedEpisode]:
    """Yield normalized episodes, optionally recording recoverable errors."""

    builder, dataset = _builder_and_dataset(dataset_version_directory, split)
    info = getattr(builder, "info", None)
    version = str(getattr(info, "version", "")) if info is not None else ""
    if not version:
        raise AdapterError("TFDS builder did not expose a dataset version")

    for episode_index, raw_episode in enumerate(dataset):
        try:
            yield normalize_episode(
                raw_episode,
                episode_index=episode_index,
                dataset_version=version,
                split=split,
            )
        except Exception as exc:  # noqa: BLE001 - recorded for audit and continued safely
            error = {
                "episode_index": episode_index,
                "step_index": None,
                "exception_type": type(exc).__name__,
                "error": str(exc),
            }
            if on_error is None:
                raise AdapterError(json.dumps(error, sort_keys=True)) from exc
            on_error(error)
