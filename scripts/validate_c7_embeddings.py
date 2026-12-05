"""Read-only validator for native Cosmos Curator C7 embeddings."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

try:
    from scripts import c7_embeddings_common as c7
except ModuleNotFoundError:  # pragma: no cover - direct script support
    import c7_embeddings_common as c7


class C7ValidationError(ValueError):
    pass


def _load_lance() -> Any:
    try:
        import lance
    except ImportError as exc:  # pragma: no cover - PC runtime only
        raise C7ValidationError(f"Lance is required for C7 validation: {exc}") from exc
    return lance


def _open_dataset(lance_uri: str) -> Any:
    return _load_lance().dataset(lance_uri)


def _dataset_version(dataset: Any) -> Any:
    value = getattr(dataset, "version", None)
    return value() if callable(value) else value


def _read_rows(dataset: Any, columns: Sequence[str]) -> list[Mapping[str, Any]]:
    table = dataset.to_table(columns=list(columns))
    return list(table.to_pylist()) if hasattr(table, "to_pylist") else list(table)


def _required_schema_checks(schema_types: Mapping[str, str], expected_text_dim: int, expected_image_dim: int) -> tuple[dict[str, Any], list[str]]:
    errors: list[str] = []
    schema: dict[str, Any] = {"fields": dict(sorted(schema_types.items()))}
    required = {
        c7.TEXT_VECTOR_FIELD: expected_text_dim,
        c7.TEXT_SUBTASK_VECTOR_FIELD: expected_text_dim,
        c7.IMAGE_VECTOR_FIELD: expected_image_dim,
    }
    for field, dimension in required.items():
        type_name = schema_types.get(field)
        dtype, actual_dimension = c7.parse_vector_type(type_name or "")
        schema[field] = {"type": type_name, "dtype": dtype, "dimension": actual_dimension}
        if type_name is None:
            errors.append(f"missing embedding schema field: {field}")
        elif not c7.fixed_vector_type_compatible(type_name, dimension, "float32"):
            errors.append(f"incompatible embedding schema field {field}: {type_name}")
    for field in (c7.TEXT_MODEL_FIELD, c7.IMAGE_MODEL_FIELD):
        type_name = schema_types.get(field)
        schema[field] = {"type": type_name}
        if type_name is None:
            errors.append(f"missing embedding schema field: {field}")
        elif "string" not in type_name.lower() and "large_string" not in type_name.lower():
            errors.append(f"model ID field is not string-like: {field}: {type_name}")
    return schema, errors


def _additive_schema_errors(schema_types: Mapping[str, str], baseline: Mapping[str, Any], action_columns: Sequence[str]) -> list[str]:
    baseline_fields = baseline.get("base_fields", list(c7.BASE_FIELDS))
    missing_base = sorted(set(str(field) for field in baseline_fields) - set(schema_types))
    errors = [f"baseline base field removed from post-embedding schema: {field}" for field in missing_base]
    required_embedding_fields = set(c7.TEXT_FIELDS + c7.IMAGE_FIELDS)
    missing_embedding = sorted(required_embedding_fields - set(schema_types))
    errors.extend(f"embedding field not added to post-embedding schema: {field}" for field in missing_embedding)
    if action_columns:
        errors.append(f"unexpected action embedding columns for text/image-only C7 run: {list(action_columns)}")
    return errors


def _modality_summary(
    rows: Sequence[Mapping[str, Any]],
    vector_field: str,
    model_field: str,
    schema_dtype: str,
    expected_dimension: int,
    unit_norm_atol: float,
) -> tuple[dict[str, Any], list[str]]:
    errors: list[str] = []
    results = [
        c7.vector_validation(
            row.get(vector_field),
            schema_dtype=schema_dtype,
            expected_dimension=expected_dimension,
            unit_norm_atol=unit_norm_atol,
        )
        for row in rows
    ]
    model_ids = [row.get(model_field) for row in rows]
    model_errors = []
    for index, value in enumerate(model_ids):
        valid, detail = c7.model_id_validation(value)
        if not valid:
            model_errors.append(f"row {index} {model_field}: {detail}")
    if model_errors:
        errors.extend(model_errors)
    populated = sum(result["status"] == "PASS" for result in results)
    null_count = sum(result["status"] == "NULL" for result in results)
    failed = sum(result["status"] == "FAIL" for result in results)
    norms = [result["norm"] for result in results if result["norm"] is not None and result["status"] == "PASS"]
    nonfinite = sum(result["nonfinite_values"] for result in results)
    finite = sum(result["finite_values"] for result in results)
    if failed or null_count or model_errors:
        errors.extend(
            f"{vector_field}: {result['detail']}" for result in results if result["status"] == "FAIL"
        )
    return {
        "applicable_rows": len(rows),
        "populated_rows": populated,
        "null_rows": null_count,
        "failed_rows": failed + len(model_errors),
        "population_percentage": (100.0 * populated / len(rows)) if rows else None,
        "finite_values": finite,
        "nonfinite_values": nonfinite,
        "norm_statistics": c7.norm_stats(norms),
        "model_id_values": sorted({str(value) for value in model_ids if value is not None}),
        "unique_model_id_count": len({str(value) for value in model_ids if value is not None}),
        "model_id_consistent": len({str(value) for value in model_ids if value is not None}) <= 1,
        "vector_field": vector_field,
        "model_id_field": model_field,
    }, errors


def validate_embedding_data(
    rows: Sequence[Mapping[str, Any]],
    schema_types: Mapping[str, str],
    baseline: Mapping[str, Any],
    *,
    lance_uri: str = "fixture",
    dataset_version: Any = None,
    expected_rows: int | None = None,
    expected_text_dim: int = c7.EXPECTED_DIMENSION,
    expected_image_dim: int = c7.EXPECTED_DIMENSION,
    expected_source_dataset: str | None = None,
    unit_norm_atol: float = 1e-3,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings = [
        "C7 validates native text/image embeddings only; C8 similarity and fusion are not executed.",
        "Stored model IDs may be native result-identity digests rather than literal checkpoint names.",
    ]
    row_count = len(rows)
    if expected_rows is not None and row_count != expected_rows:
        errors.append(f"row count {row_count} != expected {expected_rows}")
    if baseline.get("destination_row_count") is not None and row_count != baseline.get("destination_row_count"):
        errors.append("post-embedding row count differs from C7 baseline")
    schema, schema_errors = _required_schema_checks(schema_types, expected_text_dim, expected_image_dim)
    errors.extend(schema_errors)

    action_columns = sorted(name for name in schema_types if name == c7.ACTION_VECTOR_FIELD or name.startswith("embedding_action_"))
    action_status = c7.ACTION_EMBEDDING_STATUS
    action_reason = c7.ACTION_EMBEDDING_REASON
    additive_errors = _additive_schema_errors(schema_types, baseline, action_columns)
    if action_columns:
        action_status = "UNEXPECTED_PRESENT"
    errors.extend(additive_errors)

    base_after = c7.base_fingerprint(rows)
    base_before = baseline.get("base_fingerprint_sha256")
    base_preserved = bool(base_before) and base_before == base_after
    if not base_preserved:
        errors.append("post-embedding base logical fingerprint does not match baseline")

    identities_after = c7.row_identity(rows)
    identities_before = baseline.get("row_identities")
    if identities_before is not None:
        row_alignment = identities_after == sorted(tuple(item) for item in identities_before)
    else:
        row_alignment = (
            sorted(str(row.get("clip_id")) for row in rows) == sorted(str(value) for value in baseline.get("clip_ids", []))
            and sorted(str(row.get("span_group_id")) for row in rows) == sorted(str(value) for value in baseline.get("span_group_ids", []))
            and sorted(str(row.get("view_name")) for row in rows) == sorted(str(value) for value in baseline.get("views", []))
        )
    if not row_alignment:
        errors.append("post-embedding row identities do not match the C7 baseline")

    source_datasets = sorted({str(row.get("source_dataset")) for row in rows})
    if expected_source_dataset is not None and source_datasets != [expected_source_dataset]:
        errors.append(f"source datasets {source_datasets} != expected {[expected_source_dataset]}")

    text_dtype = schema.get(c7.TEXT_VECTOR_FIELD, {}).get("dtype") or ""
    image_dtype = schema.get(c7.IMAGE_VECTOR_FIELD, {}).get("dtype") or ""
    text_task, text_task_errors = _modality_summary(rows, c7.TEXT_VECTOR_FIELD, c7.TEXT_MODEL_FIELD, text_dtype, expected_text_dim, unit_norm_atol)
    text_subtask, text_subtask_errors = _modality_summary(rows, c7.TEXT_SUBTASK_VECTOR_FIELD, c7.TEXT_MODEL_FIELD, text_dtype, expected_text_dim, unit_norm_atol)
    image, image_errors = _modality_summary(rows, c7.IMAGE_VECTOR_FIELD, c7.IMAGE_MODEL_FIELD, image_dtype, expected_image_dim, unit_norm_atol)
    errors.extend(text_task_errors + text_subtask_errors + image_errors)

    for field, summary in ((c7.TEXT_VECTOR_FIELD, text_task), (c7.TEXT_SUBTASK_VECTOR_FIELD, text_subtask), (c7.IMAGE_VECTOR_FIELD, image)):
        if summary["populated_rows"] != row_count:
            errors.append(f"{field} is not populated for every applicable row")

    model_provenance = {
        "source": "pinned Cosmos Curator v2.9.0 native embeddings contract",
        "text": dict(c7.EXPECTED_MODEL_PROVENANCE["text"]),
        "image": dict(c7.EXPECTED_MODEL_PROVENANCE["image"]),
    }
    checks = {
        "row_count_unchanged": not any("row count" in error for error in errors),
        "base_data_preserved": base_preserved,
        "embedding_columns_additive": not additive_errors,
        "text_schema": not any("embedding schema field embedding_text" in error for error in errors),
        "image_schema": not any("embedding schema field embedding_image" in error for error in errors),
        "action_deferred": not action_columns,
        "row_alignment": row_alignment,
        "source_dataset": expected_source_dataset is None or source_datasets == [expected_source_dataset],
    }
    return {
        "milestone": "C7",
        "status": "PASS" if not errors else "FAIL",
        "lance_uri": lance_uri,
        "lance_version": dataset_version,
        "base_fingerprint_before": base_before,
        "base_fingerprint_after": base_after,
        "base_data_preserved": base_preserved,
        "row_count": row_count,
        "modalities_requested": ["text", "image"],
        "modalities_present": ["text", "image"] if not schema_errors else [],
        "action_embedding_status": action_status,
        "action_embedding_reason": action_reason,
        "schema": schema,
        "model_provenance": model_provenance,
        "text": {"task": text_task, "subtask": text_subtask},
        "image": image,
        "source_dataset_values": source_datasets,
        "clip_ids": sorted(str(row.get("clip_id")) for row in rows),
        "span_group_ids": sorted(str(row.get("span_group_id")) for row in rows),
        "views": sorted(str(row.get("view_name")) for row in rows),
        "row_alignment": row_alignment,
        "checks": checks,
        "errors": sorted(set(errors)),
        "warnings": warnings,
        "c8_executed": False,
        "read_only": True,
        "full_vectors_in_evidence": False,
    }


def _failure_report(args: argparse.Namespace, detail: str) -> dict[str, Any]:
    marker = "LANCE_SCHEMA_READ_FAILURE:"
    if marker in detail:
        errors: list[Any] = [{"code": "LANCE_SCHEMA_READ_FAILURE", "detail": detail.split(marker, 1)[1].strip()}]
    else:
        errors = [detail]
    return {
        "milestone": "C7",
        "status": "FAIL",
        "lance_uri": args.lance_uri,
        "errors": errors,
        "c8_executed": False,
        "read_only": True,
        "full_vectors_in_evidence": False,
    }


def _write_evidence(report: Mapping[str, Any], evidence_dir: Path) -> None:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "C7_EMBEDDING_VALIDATION.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = [
        f"C7_STATUS={report.get('status')}",
        f"LANCE_VERSION={report.get('lance_version')}",
        f"ROWS={report.get('row_count')}",
        f"TEXT_TASK_POPULATED={report.get('text', {}).get('task', {}).get('populated_rows')}",
        f"TEXT_SUBTASK_POPULATED={report.get('text', {}).get('subtask', {}).get('populated_rows')}",
        f"IMAGE_POPULATED={report.get('image', {}).get('populated_rows')}",
        f"ACTION_EMBEDDING_STATUS={report.get('action_embedding_status')}",
        "C8_EXECUTED=false",
        "READ_ONLY=true",
    ]
    (evidence_dir / "C7_PC_SUMMARY.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read-only validator for native C7 text and image embeddings.")
    parser.add_argument("--lance-uri", required=True)
    parser.add_argument("--baseline-evidence", required=True)
    parser.add_argument("--evidence-dir", required=True)
    parser.add_argument("--expected-rows", type=int, default=None)
    parser.add_argument("--expected-text-dim", type=int, default=c7.EXPECTED_DIMENSION)
    parser.add_argument("--expected-image-dim", type=int, default=c7.EXPECTED_DIMENSION)
    parser.add_argument("--expected-source-dataset", default=None)
    parser.add_argument("--unit-norm-atol", type=float, default=1e-3)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    evidence_dir = Path(args.evidence_dir).expanduser().resolve()
    try:
        baseline = json.loads(Path(args.baseline_evidence).read_text(encoding="utf-8"))
        dataset = _open_dataset(args.lance_uri)
        schema_obj = getattr(dataset, "schema", None)
        if callable(schema_obj):
            schema_obj = schema_obj()
        try:
            schema_types = c7.schema_types(schema_obj)
        except c7.SchemaReadError as exc:
            raise C7ValidationError(f"LANCE_SCHEMA_READ_FAILURE: {exc}") from exc
        columns = list(schema_types)
        read_columns = list(dict.fromkeys(c7.BASE_FIELDS + tuple(name for name in columns if name in c7.EMBEDDING_FIELDS)))
        rows = _read_rows(dataset, read_columns)
        report = validate_embedding_data(
            rows,
            schema_types,
            baseline,
            lance_uri=args.lance_uri,
            dataset_version=_dataset_version(dataset),
            expected_rows=args.expected_rows,
            expected_text_dim=args.expected_text_dim,
            expected_image_dim=args.expected_image_dim,
            expected_source_dataset=args.expected_source_dataset,
            unit_norm_atol=args.unit_norm_atol,
        )
    except Exception as exc:  # pragma: no cover - runtime error evidence
        report = _failure_report(args, f"{type(exc).__name__}: {exc}")
    _write_evidence(report, evidence_dir)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report.get("status") == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
