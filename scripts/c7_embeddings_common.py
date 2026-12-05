"""Dependency-light C7 embedding contracts and logical fingerprint helpers."""

from __future__ import annotations

import hashlib
import json
import math
import numbers
import re
from collections.abc import Mapping, Sequence
from typing import Any

try:
    from scripts import validate_c5a_lance as c5a
except ModuleNotFoundError:  # pragma: no cover - direct script support
    import validate_c5a_lance as c5a


BASE_FIELDS = tuple(c5a.REQUIRED_FIELDS)
TEXT_VECTOR_FIELD = "embedding_text_task"
TEXT_SUBTASK_VECTOR_FIELD = "embedding_text_subtask"
TEXT_MODEL_FIELD = "embedding_text_model_id"
IMAGE_VECTOR_FIELD = "embedding_image"
IMAGE_MODEL_FIELD = "embedding_image_model_id"
ACTION_VECTOR_FIELD = "embedding_action"
EMBEDDING_FIELDS = (
    TEXT_VECTOR_FIELD,
    TEXT_SUBTASK_VECTOR_FIELD,
    TEXT_MODEL_FIELD,
    IMAGE_VECTOR_FIELD,
    IMAGE_MODEL_FIELD,
    ACTION_VECTOR_FIELD,
)
TEXT_FIELDS = (TEXT_VECTOR_FIELD, TEXT_SUBTASK_VECTOR_FIELD, TEXT_MODEL_FIELD)
IMAGE_FIELDS = (IMAGE_VECTOR_FIELD, IMAGE_MODEL_FIELD)
EXPECTED_DIMENSION = 384
EXPECTED_ACTION_DIMENSION = 97
ACTION_EMBEDDING_STATUS = "DEFERRED_CURRENT_FIXTURE"
ACTION_EMBEDDING_REASON = "insufficient_distinct_action_artifacts_for_native_97d_PCA_fit"
EXPECTED_MODEL_PROVENANCE = {
    "text": {
        "registry_key": "text",
        "model_family": "BGE",
        "checkpoint": "BAAI/bge-small-en-v1.5",
        "pooling": "native Curator text pooling",
        "normalization": "L2",
        "dimension": EXPECTED_DIMENSION,
    },
    "image": {
        "registry_key": "image",
        "model_family": "DINOv2",
        "checkpoint": "facebook/dinov2-small",
        "pooling": "native Curator image pooling",
        "normalization": "L2",
        "dimension": EXPECTED_DIMENSION,
    },
}


class SchemaReadError(RuntimeError):
    """Raised when a Lance/PyArrow schema cannot be enumerated safely."""


def _jsonable(value: Any) -> Any:
    if hasattr(value, "as_py") and callable(value.as_py):
        return _jsonable(value.as_py())
    if isinstance(value, Mapping):
        return {str(key): _jsonable(value[key]) for key in sorted(value, key=str)}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def canonical_json(value: Any) -> str:
    return json.dumps(_jsonable(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def base_records(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    records = [{field: _jsonable(row.get(field)) for field in BASE_FIELDS} for row in rows]
    return sorted(records, key=lambda row: (str(row.get("clip_id")), str(row.get("view_name"))))


def base_fingerprint(rows: Sequence[Mapping[str, Any]]) -> str:
    payload = canonical_json(base_records(rows)).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def row_identity(rows: Sequence[Mapping[str, Any]]) -> list[tuple[str, str, str]]:
    return sorted(
        (
            str(row.get("clip_id")),
            str(row.get("span_group_id")),
            str(row.get("view_name")),
        )
        for row in rows
    )


def schema_names(schema: Any) -> list[str]:
    names = getattr(schema, "names", None)
    if callable(names):
        names = names()
    if names is not None:
        return [str(name) for name in names]
    if isinstance(schema, Mapping):
        return [str(name) for name in schema]
    fields = getattr(schema, "fields", None)
    if fields is not None:
        return [str(getattr(field, "name", field)) for field in fields]
    return [str(getattr(field, "name", field)) for field in schema]


def schema_types(schema: Any) -> dict[str, str]:
    if schema is None:
        raise SchemaReadError("Lance dataset did not expose a schema")
    fields = getattr(schema, "fields", None)
    if fields is not None:
        return {str(field.name): str(field.type) for field in fields}
    if isinstance(schema, Mapping):
        return {str(name): str(value) for name, value in schema.items()}
    names = getattr(schema, "names", None)
    if callable(names):
        names = names()
    if names is not None:
        names = [str(name) for name in names]
        field_accessor = getattr(schema, "field", None)
        if callable(field_accessor):
            return {name: str(field_accessor(name).type) for name in names}
        types = getattr(schema, "types", None)
        if types is not None and len(types) == len(names):
            return {name: str(type_value) for name, type_value in zip(names, types)}
        if not names:
            return {}
        raise SchemaReadError("Lance schema exposed names but no field/type accessor")
    try:
        fields = list(schema)
    except TypeError as exc:
        raise SchemaReadError("unsupported Lance/PyArrow schema object") from exc
    if not fields:
        return {}
    if all(hasattr(field, "name") and hasattr(field, "type") for field in fields):
        return {str(field.name): str(field.type) for field in fields}
    raise SchemaReadError("Lance schema fields did not expose names and types")


def fixed_vector_type_compatible(type_name: str, dimension: int, dtype: str = "float32") -> bool:
    normalized = str(type_name).lower().replace(" ", "")
    if "fixed_size_list" not in normalized:
        return False
    if f"[{dimension}]" not in normalized:
        return False
    if dtype == "float32":
        return "double" not in normalized and "float64" not in normalized and "float" in normalized
    return dtype.lower().replace(" ", "") in normalized


def vector_validation(
    value: Any,
    *,
    schema_dtype: str,
    expected_dtype: str = "float32",
    expected_dimension: int = EXPECTED_DIMENSION,
    unit_norm_atol: float = 1e-3,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": "PASS",
        "null": value is None,
        "failed": False,
        "dimension": expected_dimension,
        "dtype": schema_dtype,
        "finite_values": 0,
        "nonfinite_values": 0,
        "norm": None,
        "detail": None,
    }
    if value is None:
        result.update(status="NULL", null=True, detail="vector is null")
        return result
    if schema_dtype != expected_dtype:
        result.update(status="FAIL", failed=True, detail=f"schema dtype {schema_dtype!r} != {expected_dtype!r}")
        return result
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        result.update(status="FAIL", failed=True, detail="vector is not a sequence")
        return result
    if len(value) != expected_dimension:
        result.update(status="FAIL", failed=True, detail=f"vector length {len(value)} != {expected_dimension}")
        return result
    values: list[float] = []
    for item in value:
        if not isinstance(item, numbers.Real) or isinstance(item, bool):
            result.update(status="FAIL", failed=True, detail="vector contains a nonnumeric value")
            return result
        numeric = float(item)
        if not math.isfinite(numeric):
            result["nonfinite_values"] += 1
        else:
            result["finite_values"] += 1
            values.append(numeric)
    if result["nonfinite_values"]:
        result.update(status="FAIL", failed=True, detail="vector contains non-finite values")
        return result
    norm = math.sqrt(sum(item * item for item in values))
    result["norm"] = norm
    if not math.isfinite(norm) or abs(norm - 1.0) > unit_norm_atol:
        result.update(status="FAIL", failed=True, detail=f"vector norm {norm} is outside unit-norm tolerance")
    return result


def model_id_validation(value: Any) -> tuple[bool, str | None]:
    if not isinstance(value, str) or not value.strip():
        return False, "model ID is null or empty"
    return True, None


def norm_stats(values: Sequence[float]) -> dict[str, float | None]:
    if not values:
        return {"min": None, "max": None, "mean": None}
    return {"min": min(values), "max": max(values), "mean": sum(values) / len(values)}


def parse_vector_type(type_name: str) -> tuple[str | None, int | None]:
    normalized = str(type_name).lower().replace(" ", "")
    if "fixed_size_list" not in normalized:
        return None, None
    dimension_match = re.search(r"\[(\d+)\]", normalized)
    dimension = int(dimension_match.group(1)) if dimension_match else None
    if "double" in normalized or "float64" in normalized:
        dtype = "float64"
    elif "float" in normalized:
        dtype = "float32"
    else:
        dtype = None
    return dtype, dimension
