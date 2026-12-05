"""Read-only C5A Lance schema, record, and provenance validator.

The Lance dependency is imported only when the CLI is executed. Repository
static tests use the pure validation helpers with lightweight fake schemas and
records; they never open a Lance dataset or inspect media/action payloads.
"""

from __future__ import annotations

import argparse
import json
import math
import numbers
from collections import defaultdict
from pathlib import Path
from typing import Any, Mapping, Sequence


PROJECT_ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FIELDS = (
    "record_schema_version",
    "media_contract_version",
    "clip_id",
    "span_group_id",
    "view_name",
    "source_id",
    "source_dataset",
    "episode_id",
    "episode_index",
    "subtask_index",
    "subtask_name",
    "task_index",
    "task_name",
    "task_description",
    "frame_start",
    "frame_end",
    "start_ns",
    "end_ns",
    "native_fps",
    "episode_from_timestamp",
    "clip_uri",
    "action_data_uri",
    "camera_motion_annotation",
)

STRING_FIELDS = {
    "clip_id",
    "span_group_id",
    "view_name",
    "source_id",
    "source_dataset",
    "episode_id",
    "subtask_name",
    "task_name",
    "task_description",
    "clip_uri",
    "action_data_uri",
}
INTEGER_FIELDS = {
    "record_schema_version",
    "media_contract_version",
    "episode_index",
    "subtask_index",
    "task_index",
    "frame_start",
    "frame_end",
}
NUMERIC_FIELDS = {"start_ns", "end_ns"}
FLOAT_FIELDS = {"native_fps", "episode_from_timestamp"}

EXPECTED_SCHEMA_TYPES = {
    "record_schema_version": {"int32"},
    "media_contract_version": {"int32"},
    "clip_id": {"string"},
    "span_group_id": {"string"},
    "view_name": {"string"},
    "source_id": {"string"},
    "source_dataset": {"string"},
    "episode_id": {"string"},
    "episode_index": {"int32"},
    "subtask_index": {"int32"},
    "subtask_name": {"string"},
    "task_index": {"int32"},
    "task_name": {"string"},
    "task_description": {"large_string"},
    "frame_start": {"int32"},
    "frame_end": {"int32"},
    "start_ns": {"int64"},
    "end_ns": {"int64"},
    "native_fps": {"double", "float64"},
    "episode_from_timestamp": {"double", "float64"},
    "clip_uri": {"large_string"},
    "action_data_uri": {"large_string"},
    "camera_motion_annotation": {"large_string"},
}

EXPECTED_RECORD_SCHEMA_VERSION = 4
EXPECTED_MEDIA_CONTRACT_VERSION = 1

NONEMPTY_FIELDS = {
    "clip_id",
    "span_group_id",
    "view_name",
    "source_dataset",
    "clip_uri",
    "action_data_uri",
}

C5B_DEFERRED_CHECKS = (
    "full media decoding",
    "ACT2 binary payload inspection",
    "cross-file temporal synchronization",
    "media/action payload integrity",
)


class C5AValidationError(RuntimeError):
    """Raised for a validator setup or Lance readback failure."""


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _schema_fields(schema: Any) -> dict[str, dict[str, Any]]:
    """Return stable field metadata from an Arrow-like or test schema."""

    if isinstance(schema, Mapping):
        output: dict[str, dict[str, Any]] = {}
        for name, definition in schema.items():
            if isinstance(definition, Mapping):
                output[str(name)] = {
                    "type": str(definition.get("type", "")),
                    "nullable": bool(definition.get("nullable", True)),
                }
            else:
                output[str(name)] = {"type": str(definition), "nullable": True}
        return output

    fields = getattr(schema, "fields", None)
    if fields is None:
        try:
            fields = list(schema)
        except TypeError as exc:
            raise C5AValidationError("Lance schema is not iterable") from exc

    output = {}
    for field in fields:
        name = getattr(field, "name", None)
        if name is None:
            raise C5AValidationError("Lance schema field has no name")
        output[str(name)] = {
            "type": str(getattr(field, "type", "")),
            "nullable": bool(getattr(field, "nullable", True)),
        }
    return output


def _type_compatible(type_name: str, field_name: str) -> bool:
    normalized = type_name.lower().replace(" ", "")
    return normalized in EXPECTED_SCHEMA_TYPES.get(field_name, {normalized})


def _test(test_id: str, result: str, detail: str) -> dict[str, str]:
    return {"id": test_id, "result": result, "detail": detail}


def validate_schema(schema: Any) -> tuple[dict[str, dict[str, Any]], list[dict[str, str]], list[str]]:
    """Validate required field presence/types without reading record payloads."""

    fields = _schema_fields(schema)
    tests: list[dict[str, str]] = []
    errors: list[str] = []
    missing = [name for name in REQUIRED_FIELDS if name not in fields]
    if missing:
        detail = f"Missing required schema fields: {missing}"
        tests.append(_test("C5A-T06", "FAIL", detail))
        errors.append(detail)
    else:
        tests.append(_test("C5A-T06", "PASS", "All required Lance schema fields are present."))

    incompatible = [
        f"{name}: {fields[name]['type']}"
        for name in REQUIRED_FIELDS
        if name in fields and not _type_compatible(fields[name]["type"], name)
    ]
    if incompatible:
        detail = f"Incompatible required field types: {incompatible}"
        tests.append(_test("C5A-T07", "FAIL", detail))
        errors.append(detail)
    else:
        tests.append(_test("C5A-T07", "PASS", "Required field types are compatible with the C5A contract."))
    additional = sorted(set(fields) - set(REQUIRED_FIELDS))
    tests.append(_test("C5A-T08", "PASS", f"Additional schema fields recorded: {additional}"))
    return fields, tests, errors


def _is_number(value: Any) -> bool:
    return isinstance(value, numbers.Real) and not isinstance(value, bool)


def _is_integral(value: Any) -> bool:
    return isinstance(value, numbers.Integral) and not isinstance(value, bool)


def _finite_number(value: Any) -> bool:
    return _is_number(value) and math.isfinite(float(value))


def _finite_float(value: Any) -> bool:
    return _is_number(value) and not _is_integral(value) and math.isfinite(float(value))


def _nonempty_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _unique_nonempty(records: Sequence[Mapping[str, Any]], field: str) -> list[str]:
    return sorted({str(row[field]) for row in records if _nonempty_text(row.get(field))})


def validate_records(
    records: Sequence[Mapping[str, Any]],
    *,
    expected_source_dataset: str | None = None,
    expected_fps: float | None = None,
) -> tuple[dict[str, Any], list[dict[str, str]], list[str], list[str]]:
    """Validate metadata rows and return deterministic aggregates."""

    tests: list[dict[str, str]] = []
    errors: list[str] = []
    warnings: list[str] = []
    rows = [dict(row) for row in records]

    if not rows:
        tests.append(_test("C5A-T04", "FAIL", "Lance dataset contains no readable records."))
        errors.append("Lance dataset contains no readable records.")
    else:
        tests.append(_test("C5A-T04", "PASS", f"Read {len(rows)} Lance records."))

    missing_row_fields = sorted({name for row in rows for name in REQUIRED_FIELDS if name not in row})
    if missing_row_fields:
        detail = f"Records are missing required fields: {missing_row_fields}"
        tests.append(_test("C5A-T09", "FAIL", detail))
        errors.append(detail)
    else:
        tests.append(_test("C5A-T09", "PASS", "Every readable record contains the required provenance fields."))

    for field in sorted(NONEMPTY_FIELDS):
        invalid = [index for index, row in enumerate(rows) if not _nonempty_text(row.get(field))]
        if invalid:
            detail = f"Field {field!r} is empty or non-text in rows {invalid}"
            tests.append(_test("C5A-T10", "FAIL", detail))
            errors.append(detail)
        else:
            tests.append(_test("C5A-T10", "PASS", f"Field {field!r} is nonempty for all records."))

    clip_ids = [row.get("clip_id") for row in rows]
    duplicate_clip_ids = sorted({value for value in clip_ids if clip_ids.count(value) > 1})
    if duplicate_clip_ids:
        detail = f"Duplicate clip_id values: {duplicate_clip_ids}"
        tests.append(_test("C5A-T11", "FAIL", detail))
        errors.append(detail)
    else:
        tests.append(_test("C5A-T11", "PASS", "clip_id values are nonempty and unique."))

    invalid_boundaries: list[str] = []
    invalid_fps: list[str] = []
    invalid_timestamps: list[str] = []
    invalid_optional_numeric: list[str] = []
    invalid_episode_offsets: list[str] = []
    invalid_record_versions: list[str] = []
    invalid_media_versions: list[str] = []
    for index, row in enumerate(rows):
        if row.get("record_schema_version") != EXPECTED_RECORD_SCHEMA_VERSION or not _is_integral(row.get("record_schema_version")):
            invalid_record_versions.append(str(index))
        if row.get("media_contract_version") != EXPECTED_MEDIA_CONTRACT_VERSION or not _is_integral(row.get("media_contract_version")):
            invalid_media_versions.append(str(index))
        start = row.get("frame_start")
        end = row.get("frame_end")
        if not _finite_number(start) or not _finite_number(end) or float(start) < 0 or float(end) <= float(start):
            invalid_boundaries.append(str(index))
        fps = row.get("native_fps")
        if not _finite_number(fps) or float(fps) <= 0:
            invalid_fps.append(str(index))
        start_ns = row.get("start_ns")
        end_ns = row.get("end_ns")
        if start_ns is not None or end_ns is not None:
            if start_ns is None or end_ns is None or not _finite_number(start_ns) or not _finite_number(end_ns) or float(end_ns) < float(start_ns):
                invalid_timestamps.append(str(index))
        for field in INTEGER_FIELDS - {
            "record_schema_version", "media_contract_version", "frame_start", "frame_end"
        }:
            value = row.get(field)
            if value is not None and not _is_integral(value):
                invalid_optional_numeric.append(f"{index}:{field}")
        if not _finite_float(row.get("episode_from_timestamp")):
            invalid_episode_offsets.append(str(index))

    def record_validation(test_id: str, invalid: list[str], label: str, success: str) -> None:
        if invalid:
            detail = f"Invalid {label} in rows {invalid}"
            tests.append(_test(test_id, "FAIL", detail))
            errors.append(detail)
        else:
            tests.append(_test(test_id, "PASS", success))

    record_validation("C5A-T12", invalid_boundaries, "half-open frame boundaries", "Frame ranges are finite, nonnegative, and frame_end is greater than frame_start.")
    record_validation("C5A-T13", invalid_fps, "native_fps values", "All native_fps values are finite and positive.")
    record_validation("C5A-T14", invalid_timestamps, "timestamp ordering", "Present timestamp ranges are finite and ordered.")
    record_validation("C5A-T15", invalid_optional_numeric, "optional numeric provenance", "Optional numeric provenance fields are compatible when populated.")
    record_validation("C5A-T16", invalid_episode_offsets, "episode_from_timestamp time offsets", "episode_from_timestamp values are finite floating-point seconds, including zero and fractional offsets.")
    record_validation("C5A-T22", invalid_record_versions, "record_schema_version values", "Every record has record_schema_version == 4.")
    record_validation("C5A-T23", invalid_media_versions, "media_contract_version values", "Every record has media_contract_version == 1.")

    source_datasets = _unique_nonempty(rows, "source_dataset")
    tasks = _unique_nonempty(rows, "task_name")
    clip_uris = _unique_nonempty(rows, "clip_uri")
    action_uris = _unique_nonempty(rows, "action_data_uri")
    span_groups = _unique_nonempty(rows, "span_group_id")
    views = _unique_nonempty(rows, "view_name")
    source_episodes = _unique_nonempty(rows, "episode_id")

    if expected_source_dataset is not None and source_datasets != [expected_source_dataset]:
        detail = f"Expected source_dataset {expected_source_dataset!r}; observed {source_datasets}"
        tests.append(_test("C5A-T17", "FAIL", detail))
        errors.append(detail)
    else:
        tests.append(_test("C5A-T17", "PASS", f"Observed source_dataset values: {source_datasets}"))

    if expected_fps is not None:
        mismatched = [index for index, row in enumerate(rows) if not _finite_number(row.get("native_fps")) or not math.isclose(float(row["native_fps"]), expected_fps)]
        record_validation("C5A-T18", mismatched, f"native_fps values against expected {expected_fps}", f"All native_fps values match expected {expected_fps}.")
    else:
        tests.append(_test("C5A-T18", "PASS", "No external expected FPS was supplied; observed nominal FPS is recorded."))

    span_to_actions: dict[str, set[str]] = defaultdict(set)
    span_to_views: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        span = row.get("span_group_id")
        action = row.get("action_data_uri")
        view = row.get("view_name")
        if _nonempty_text(span) and _nonempty_text(action):
            span_to_actions[str(span)].add(str(action))
        if _nonempty_text(span) and _nonempty_text(view):
            span_to_views[str(span)].add(str(view))
    inconsistent_spans = sorted(span for span, actions in span_to_actions.items() if len(actions) != 1)
    if inconsistent_spans:
        detail = f"Inconsistent shared action relationships for span groups: {inconsistent_spans}"
        tests.append(_test("C5A-T19", "FAIL", detail))
        errors.append(detail)
    else:
        tests.append(_test("C5A-T19", "PASS", "Each span group maps to one action URI; shared action URIs remain valid across views."))

    provenance_fields = [
        "clip_id", "span_group_id", "source_dataset", "episode_id", "episode_index",
        "task_index", "task_name", "subtask_index", "subtask_name", "view_name",
        "frame_start", "frame_end", "start_ns", "end_ns", "native_fps",
        "episode_from_timestamp", "clip_uri", "action_data_uri",
    ]
    span_consistency_fields = (
        "source_dataset", "source_id", "episode_id", "episode_index", "task_index",
        "task_name", "subtask_index", "subtask_name", "frame_start", "frame_end",
        "start_ns", "end_ns", "native_fps", "episode_from_timestamp", "action_data_uri",
    )
    span_consistency_errors: list[str] = []
    for span, span_rows in ((span, [row for row in rows if row.get("span_group_id") == span]) for span in span_groups):
        for field in span_consistency_fields:
            signatures = {json.dumps(row.get(field), sort_keys=True, default=str) for row in span_rows}
            if len(signatures) > 1:
                span_consistency_errors.append(f"{span}:{field}")
    span_required_nonempty = ("source_id", "source_dataset", "episode_id", "action_data_uri")
    missing_span_provenance = [
        f"{index}:{field}"
        for index, row in enumerate(rows)
        for field in span_required_nonempty
        if not _nonempty_text(row.get(field))
    ]
    provenance_ok = not missing_row_fields and not span_consistency_errors and not missing_span_provenance
    if not provenance_ok:
        detail = f"Span provenance inconsistencies={span_consistency_errors}; missing required values={missing_span_provenance}"
    else:
        detail = "Span-level provenance is mutually consistent; camera-specific clip/view fields may differ."
    tests.append(_test("C5A-T20", "PASS" if provenance_ok else "FAIL", detail))
    if not provenance_ok:
        errors.append(f"Provenance associations are not valid: {detail}")

    warnings.append("native_fps is treated as nominal metadata; no measured timestamp accuracy is inferred.")
    warnings.append("C5A validates reference strings only; media and ACT2 payload contents are deferred to C5B.")
    aggregates = {
        "total_records": len(rows),
        "unique_clip_ids": sorted({str(value) for value in clip_ids if _nonempty_text(value)}),
        "unique_clip_id_count": len({str(value) for value in clip_ids if _nonempty_text(value)}),
        "unique_span_groups": span_groups,
        "unique_span_group_count": len(span_groups),
        "unique_views": views,
        "unique_view_count": len(views),
        "unique_action_uris": action_uris,
        "unique_action_uri_count": len(action_uris),
        "unique_source_episodes": source_episodes,
        "unique_source_episode_count": len(source_episodes),
        "source_datasets": source_datasets,
        "observed_tasks": tasks,
        "records_per_span_group": {span: sum(1 for row in rows if row.get("span_group_id") == span) for span in span_groups},
        "views_per_span_group": {span: sorted(views_for_span) for span, views_for_span in span_to_views.items()},
        "provenance_fields": provenance_fields,
        "provenance_valid": provenance_ok,
        "frame_boundary_convention": "half-open [frame_start, frame_end), per repository clip identity contract",
        "timing_provenance": "native_fps is nominal; measured timestamp accuracy is not claimed",
    }
    return aggregates, tests, errors, warnings


def _dataset_version(dataset: Any) -> Any:
    value = getattr(dataset, "version", None)
    if callable(value):
        value = value()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _dataset_schema(dataset: Any) -> Any:
    value = getattr(dataset, "schema", None)
    if callable(value):
        value = value()
    if value is None:
        raise C5AValidationError("Lance dataset did not expose a readable schema")
    return value


def _read_metadata_records(dataset: Any) -> list[Mapping[str, Any]]:
    table_reader = getattr(dataset, "to_table", None)
    if not callable(table_reader):
        raise C5AValidationError("Lance dataset does not expose read-only to_table()")
    table = table_reader(columns=list(REQUIRED_FIELDS))
    if hasattr(table, "to_pylist"):
        rows = table.to_pylist()
    elif isinstance(table, Sequence) and not isinstance(table, (str, bytes, bytearray)):
        rows = list(table)
    else:
        raise C5AValidationError("Lance metadata read did not return rows or an Arrow-like table")
    if not all(isinstance(row, Mapping) for row in rows):
        raise C5AValidationError("Lance metadata rows are not mapping-like records")
    return rows


def validate_dataset(
    dataset: Any,
    *,
    lance_uri: str,
    expected_rows: int | None = None,
    expected_source_dataset: str | None = None,
    expected_fps: float | None = None,
) -> dict[str, Any]:
    """Validate an opened Lance dataset without invoking any write API."""

    tests: list[dict[str, str]] = [_test("C5A-T01", "PASS", "Lance dataset opened successfully.")]
    errors: list[str] = []
    warnings: list[str] = []
    version = _dataset_version(dataset)
    tests.append(_test("C5A-T05", "PASS" if version is not None else "UNVERIFIED", "Dataset version recorded." if version is not None else "Installed Lance API did not expose a dataset version."))
    if version is None:
        warnings.append("Dataset version was not exposed by the installed Lance API.")

    try:
        schema = _dataset_schema(dataset)
        fields, schema_tests, schema_errors = validate_schema(schema)
        tests.append(_test("C5A-T02", "PASS", "Lance schema is readable."))
        tests.extend(schema_tests)
        errors.extend(schema_errors)
    except C5AValidationError as exc:
        fields = {}
        tests.append(_test("C5A-T02", "FAIL", str(exc)))
        errors.append(str(exc))

    rows: list[Mapping[str, Any]] = []
    if not errors or set(REQUIRED_FIELDS).issubset(fields):
        try:
            rows = _read_metadata_records(dataset)
            tests.append(_test("C5A-T03", "PASS", "Metadata records were read through the Lance table API."))
        except Exception as exc:  # noqa: BLE001 - preserve runtime validation failure in evidence
            detail = f"Lance records could not be read: {type(exc).__name__}: {exc}"
            tests.append(_test("C5A-T03", "FAIL", detail))
            errors.append(detail)
    else:
        tests.append(_test("C5A-T03", "UNVERIFIED", "Record read deferred because required schema validation failed."))

    aggregates: dict[str, Any] = {
        "total_records": len(rows),
        "unique_clip_ids": [],
        "unique_clip_id_count": 0,
        "unique_span_groups": [],
        "unique_span_group_count": 0,
        "unique_views": [],
        "unique_view_count": 0,
        "unique_action_uris": [],
        "unique_action_uri_count": 0,
        "unique_source_episodes": [],
        "unique_source_episode_count": 0,
        "source_datasets": [],
        "observed_tasks": [],
        "records_per_span_group": {},
        "views_per_span_group": {},
        "provenance_fields": [],
        "provenance_valid": False,
        "frame_boundary_convention": "half-open [frame_start, frame_end), per repository clip identity contract",
        "timing_provenance": "native_fps is nominal; measured timestamp accuracy is not claimed",
    }
    if rows:
        record_aggregates, record_tests, record_errors, record_warnings = validate_records(
            rows,
            expected_source_dataset=expected_source_dataset,
            expected_fps=expected_fps,
        )
        aggregates = record_aggregates
        tests.extend(record_tests)
        errors.extend(record_errors)
        warnings.extend(record_warnings)

    if expected_rows is not None:
        passed = len(rows) == expected_rows
        detail = f"Expected {expected_rows} rows; observed {len(rows)}."
        tests.append(_test("C5A-T21", "PASS" if passed else "FAIL", detail))
        if not passed:
            errors.append(detail)
    else:
        tests.append(_test("C5A-T21", "PASS", "No external expected row count was supplied; observed count is recorded."))

    status = "FAIL" if errors else "UNVERIFIED" if any(test["result"] == "UNVERIFIED" for test in tests) else "PASS"
    passed_count = sum(test["result"] == "PASS" for test in tests)
    unverified_count = sum(test["result"] == "UNVERIFIED" for test in tests)
    return {
        "milestone": "C5A",
        "status": status,
        "lance_uri": lance_uri,
        "dataset_version": version,
        "schema": {
            "fields": fields,
            "required_fields": list(REQUIRED_FIELDS),
            "additional_fields": sorted(set(fields) - set(REQUIRED_FIELDS)),
        },
        **aggregates,
        "tests_passed": passed_count,
        "tests_unverified": unverified_count,
        "tests": tests,
        "errors": sorted(set(errors)),
        "warnings": sorted(set(warnings)),
        "c5b_checks_deferred": list(C5B_DEFERRED_CHECKS),
        "read_only": True,
    }


def _open_lance_dataset(lance_uri: str) -> Any:
    try:
        import lance  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - PC runtime only
        raise C5AValidationError("The pinned Lance environment is required to run C5A validation") from exc
    try:
        return lance.dataset(lance_uri)
    except Exception as exc:  # pragma: no cover - PC runtime only
        raise C5AValidationError(f"Unable to open Lance dataset {lance_uri!r}: {exc}") from exc


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read-only C5A Lance schema, record, and provenance validator.")
    parser.add_argument("--lance-uri", required=True, help="Lance dataset URI or local path")
    parser.add_argument("--evidence-dir", required=True, help="Directory for C5A evidence outputs")
    parser.add_argument("--expected-rows", type=int, default=None, help="Optional expected Lance row count")
    parser.add_argument("--expected-source-dataset", default=None, help="Optional expected source_dataset value")
    parser.add_argument("--expected-fps", type=float, default=None, help="Optional expected native_fps value")
    return parser


def _write_evidence(report: Mapping[str, Any], evidence_dir: Path) -> None:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "C5A_LANCE_VALIDATION.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    lines = [
        f"C5A_STATUS={report['status']}",
        f"LANCE_URI={report['lance_uri']}",
        f"DATASET_VERSION={report.get('dataset_version')}",
        f"TOTAL_RECORDS={report.get('total_records')}",
        f"UNIQUE_CLIPS={report.get('unique_clip_id_count')}",
        f"UNIQUE_SPAN_GROUPS={report.get('unique_span_group_count')}",
        f"UNIQUE_VIEWS={report.get('unique_view_count')}",
        f"UNIQUE_ACTION_URIS={report.get('unique_action_uri_count')}",
        f"UNIQUE_SOURCE_EPISODES={report.get('unique_source_episode_count')}",
        f"SOURCE_DATASETS={report.get('source_datasets')}",
        f"OBSERVED_TASKS={report.get('observed_tasks')}",
        f"TESTS_PASSED={report.get('tests_passed')}",
        f"TESTS_UNVERIFIED={report.get('tests_unverified')}",
        f"ERRORS={len(report.get('errors', []))}",
        f"WARNINGS={len(report.get('warnings', []))}",
        "C5B_CHECKS_DEFERRED=true",
        "READ_ONLY=true",
    ]
    (evidence_dir / "C5A_PC_SUMMARY.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    evidence_dir = Path(args.evidence_dir).expanduser().resolve()
    try:
        dataset = _open_lance_dataset(args.lance_uri)
        report = validate_dataset(
            dataset,
            lance_uri=args.lance_uri,
            expected_rows=args.expected_rows,
            expected_source_dataset=args.expected_source_dataset,
            expected_fps=args.expected_fps,
        )
    except C5AValidationError as exc:
        report = {
            "milestone": "C5A",
            "status": "UNVERIFIED",
            "lance_uri": args.lance_uri,
            "dataset_version": None,
            "schema": {"fields": {}, "required_fields": list(REQUIRED_FIELDS), "additional_fields": []},
            "total_records": 0,
            "tests_passed": 0,
            "tests_unverified": 1,
            "tests": [_test("C5A-T01", "UNVERIFIED", str(exc))],
            "errors": [],
            "warnings": [str(exc)],
            "c5b_checks_deferred": list(C5B_DEFERRED_CHECKS),
            "read_only": True,
        }
    _write_evidence(report, evidence_dir)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
