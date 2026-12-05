"""Read-only C6 Ray Data quality pipeline.

The pure validation and aggregation helpers are dependency-light so static
tests can exercise C6 without Ray, Lance, media, or ACT2.  The CLI imports
Lance and Ray only when it is executed against the real C5 artifact set.
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import math
import numbers
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Mapping, Sequence

try:
    from scripts import validate_c5a_lance as c5a
    from scripts import validate_c5b_media_action as c5b
except ModuleNotFoundError:  # Supports direct ``python scripts/...`` invocation.
    def _load_sibling(name: str) -> Any:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
        if spec is None or spec.loader is None:  # pragma: no cover - packaging failure
            raise ImportError(f"unable to load {name}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    c5a = _load_sibling("validate_c5a_lance")
    c5b = _load_sibling("validate_c5b_media_action")


PROJECT_ROOT = Path(__file__).resolve().parents[1]
NULLABLE_C5_FIELDS = {"task_description", "camera_motion_annotation"}
# One authoritative field set is used for Lance projection and Ray records.
# Required-field validation derives its non-nullable subset from this set.
C6_INPUT_FIELDS = tuple(c5a.REQUIRED_FIELDS)
C6_REQUIRED_FIELDS = tuple(field for field in C6_INPUT_FIELDS if field not in NULLABLE_C5_FIELDS)
REQUIRED_FIELDS = C6_REQUIRED_FIELDS  # compatibility alias for existing helpers/tests
SPAN_FIELDS = (
    "source_dataset", "source_id", "episode_id", "episode_index", "task_index",
    "task_name", "subtask_index", "subtask_name", "frame_start", "frame_end",
    "start_ns", "end_ns", "native_fps", "episode_from_timestamp", "action_data_uri",
)
REASON_CODES = {
    "MISSING_REQUIRED_FIELD", "NULL_REQUIRED_FIELD", "EMPTY_REQUIRED_FIELD",
    "DUPLICATE_CLIP_ID", "INVALID_FRAME_RANGE", "INVALID_FPS", "INVALID_TIME_RANGE",
    "INVALID_EPISODE_TIMESTAMP", "DURATION_BELOW_THRESHOLD", "DURATION_ABOVE_THRESHOLD",
    "INVALID_URI", "PATH_ESCAPE_ATTEMPT", "MISSING_ARTIFACT_REFERENCE",
    "SPAN_PROVENANCE_MISMATCH", "SOURCE_DATASET_MISMATCH", "SKIPPED_CHECK",
    "RAY_TASK_FAILURE", "RECONCILIATION_FAILURE", "INVALID_RECORD_SCHEMA_VERSION",
    "INVALID_MEDIA_CONTRACT_VERSION", "LANCE_READ_FAILURE", "INVALID_SCALAR_VALUE",
}


class C6ValidationError(ValueError):
    """A classified C6 quality or execution failure."""

    def __init__(self, code: str, detail: str):
        if code not in REASON_CODES:
            raise ValueError(f"unknown C6 reason code: {code}")
        super().__init__(detail)
        self.code = code
        self.detail = detail


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _finite_number(value: Any) -> bool:
    return isinstance(value, numbers.Real) and not isinstance(value, bool) and math.isfinite(float(value))


def _integer(value: Any) -> bool:
    return isinstance(value, numbers.Integral) and not isinstance(value, bool)


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _add_reason(reasons: list[dict[str, str]], code: str, detail: str) -> None:
    if not any(item["code"] == code and item["detail"] == detail for item in reasons):
        reasons.append({"code": code, "detail": detail})


def _schema_field_names(schema: Any) -> set[str]:
    """Return actual Lance/Arrow schema column names without reading payloads."""

    if isinstance(schema, Mapping):
        fields = schema.get("fields", schema)
        if isinstance(fields, Mapping):
            return {str(name) for name in fields}
    names = getattr(schema, "names", None)
    if callable(names):
        names = names()
    if names is not None:
        return {str(name) for name in names}
    fields = getattr(schema, "fields", None)
    if fields is not None:
        return {str(getattr(field, "name", field)) for field in fields}
    try:
        return {str(getattr(field, "name", field)) for field in schema}
    except TypeError as exc:
        raise C6ValidationError("LANCE_READ_FAILURE", "Lance schema did not expose column names") from exc


def assert_source_columns(actual_columns: Sequence[str] | set[str]) -> None:
    missing = sorted(set(C6_INPUT_FIELDS) - set(actual_columns))
    if missing:
        raise C6ValidationError(
            "LANCE_READ_FAILURE",
            f"C6 source schema is missing required columns before Ray projection: {missing}",
        )


def project_lance_record(row: Mapping[str, Any], ordinal: int | None = None) -> dict[str, Any]:
    """Preserve every C6 source field without defaults or synthetic values."""

    missing = [field for field in C6_INPUT_FIELDS if field not in row]
    if missing:
        raise C6ValidationError(
            "LANCE_READ_FAILURE",
            f"C6 record projection omitted required source columns: {missing}",
        )
    projected = {field: row[field] for field in C6_INPUT_FIELDS}
    if ordinal is not None:
        projected["_c6_input_ordinal"] = ordinal
    return projected


def build_ray_records(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Build Ray inputs from the same authoritative C6 field set."""

    return [
        project_lance_record(row, row.get("_c6_input_ordinal"))
        for row in rows
    ]


def _check_uri(uri: Any, config_root: Path | None) -> tuple[str, str | None]:
    if uri is None:
        return "MISSING_ARTIFACT_REFERENCE", "artifact URI is null"
    if not isinstance(uri, str) or not uri.strip():
        return "EMPTY_REQUIRED_FIELD", "artifact URI is empty"
    if config_root is None:
        try:
            c5b.resolve_config_uri(uri, PROJECT_ROOT)
        except Exception as exc:  # noqa: BLE001 - map to stable quality code
            message = str(exc).lower()
            return ("PATH_ESCAPE_ATTEMPT" if "escape" in message or "unsafe" in message else "INVALID_URI", str(exc))
        return "PASS", None
    try:
        path = c5b.resolve_config_uri(uri, config_root)
    except Exception as exc:  # noqa: BLE001 - map to stable quality code
        message = str(exc).lower()
        return ("PATH_ESCAPE_ATTEMPT" if "escape" in message or "unsafe" in message else "INVALID_URI", str(exc))
    if not path.exists() or not path.is_file() or path.stat().st_size <= 0:
        return "MISSING_ARTIFACT_REFERENCE", f"artifact is missing, non-file, or empty: {uri}"
    return "PASS", None


def build_quality_context(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    clip_counts = Counter(row.get("clip_id") for row in rows if row.get("clip_id") not in (None, ""))
    duplicates = {key for key, count in clip_counts.items() if count > 1}
    span_values: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for row in rows:
        span = str(row.get("span_group_id"))
        for field in SPAN_FIELDS:
            value = row.get(field)
            try:
                normalized = canonical_json(value)
            except TypeError:
                normalized = repr(value)
            span_values[span][field].add(normalized)
    inconsistent = {
        span: {field for field, values in fields.items() if len(values) > 1}
        for span, fields in span_values.items()
    }
    return {"duplicate_clip_ids": duplicates, "span_values": span_values, "span_inconsistent_fields": inconsistent}


def _thresholds(min_duration_s: float | None, max_duration_s: float | None) -> dict[str, dict[str, Any]]:
    return {
        "min_duration_s": {"value": min_duration_s, "classification": "PROVISIONAL" if min_duration_s is not None else "DEFERRED"},
        "max_duration_s": {"value": max_duration_s, "classification": "PROVISIONAL" if max_duration_s is not None else "DEFERRED"},
    }


def validate_record(
    row: Mapping[str, Any],
    ordinal: int,
    *,
    config_root: Path | None = None,
    context: Mapping[str, Any] | None = None,
    expected_source_dataset: str | None = None,
    expected_fps: float | None = None,
    min_duration_s: float | None = None,
    max_duration_s: float | None = None,
    skip_reason: str | None = None,
    quarantine_on_failure: bool = False,
) -> dict[str, Any]:
    """Return exactly one compact terminal quality result for one Lance row."""

    context = context or build_quality_context([row])
    clip_id = row.get("clip_id")
    result: dict[str, Any] = {
        "record_ordinal": ordinal,
        "record_key": f"{clip_id if clip_id is not None else '<missing>'}#{ordinal}",
        "clip_id": clip_id,
        "span_group_id": row.get("span_group_id"),
        "view_name": row.get("view_name"),
        "source_dataset": row.get("source_dataset"),
        "episode_id": row.get("episode_id"),
        "terminal_status": "PASS",
        "checks_run": [],
        "check_results": {},
        "reason_codes": [],
        "warnings": [],
        "derived_frame_count": None,
        "derived_duration_s": None,
        "artifact_reference_status": {},
        "provenance_status": "PASS",
    }
    reasons: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    def check(name: str, passed: bool, reason: str | None = None, detail: str = "") -> None:
        result["checks_run"].append(name)
        result["check_results"][name] = "PASS" if passed else (reason or "FAIL")
        if not passed and reason:
            _add_reason(reasons, reason, detail or name)

    for field in REQUIRED_FIELDS:
        if field not in row:
            check(f"required:{field}", False, "MISSING_REQUIRED_FIELD", f"missing required field: {field}")
        elif row.get(field) is None:
            check(f"required:{field}", False, "NULL_REQUIRED_FIELD", f"null required field: {field}")
        elif isinstance(row.get(field), str) and not row.get(field).strip():
            check(f"required:{field}", False, "EMPTY_REQUIRED_FIELD", f"empty required field: {field}")
        else:
            check(f"required:{field}", True)

    duplicate_ids = context.get("duplicate_clip_ids", set())
    if clip_id in duplicate_ids:
        check("identifier:clip_id_unique", False, "DUPLICATE_CLIP_ID", f"duplicate clip_id: {clip_id}")
    else:
        check("identifier:clip_id_unique", _nonempty(clip_id), "EMPTY_REQUIRED_FIELD", "clip_id must be nonempty")
    schema_version_valid = row.get("record_schema_version") == 4
    check("identifier:record_schema_version", schema_version_valid, "INVALID_RECORD_SCHEMA_VERSION", "record_schema_version must equal 4")
    media_version_valid = row.get("media_contract_version") == 1
    check("identifier:media_contract_version", media_version_valid, "INVALID_MEDIA_CONTRACT_VERSION", "media_contract_version must equal 1")

    frame_start, frame_end = row.get("frame_start"), row.get("frame_end")
    frame_valid = _integer(frame_start) and _integer(frame_end) and frame_start >= 0 and frame_end > frame_start
    check("frame_range", frame_valid, "INVALID_FRAME_RANGE", "frame range must satisfy 0 <= frame_start < frame_end")
    if frame_valid:
        result["derived_frame_count"] = int(frame_end - frame_start)

    fps = row.get("native_fps")
    fps_valid = _finite_number(fps) and float(fps) > 0
    check("temporal:native_fps", fps_valid, "INVALID_FPS", "native_fps must be finite and positive")
    start_ns, end_ns = row.get("start_ns"), row.get("end_ns")
    time_valid = _integer(start_ns) and _integer(end_ns) and end_ns > start_ns
    check("temporal:timestamp_range", time_valid, "INVALID_TIME_RANGE", "end_ns must be greater than start_ns")
    episode_timestamp_valid = _finite_number(row.get("episode_from_timestamp"))
    check("temporal:episode_from_timestamp", episode_timestamp_valid, "INVALID_EPISODE_TIMESTAMP", "episode_from_timestamp must be finite")
    if frame_valid and fps_valid:
        result["derived_duration_s"] = (frame_end - frame_start) / float(fps)
    if result["derived_duration_s"] is not None:
        if min_duration_s is not None and result["derived_duration_s"] < min_duration_s:
            warnings.append({"code": "DURATION_BELOW_THRESHOLD", "detail": f"duration {result['derived_duration_s']} < {min_duration_s}"})
        if max_duration_s is not None and result["derived_duration_s"] > max_duration_s:
            warnings.append({"code": "DURATION_ABOVE_THRESHOLD", "detail": f"duration {result['derived_duration_s']} > {max_duration_s}"})
    for field in ("clip_uri", "action_data_uri"):
        code, detail = _check_uri(row.get(field), config_root)
        result["artifact_reference_status"][field] = code
        check(f"artifact:{field}", code == "PASS", code if code != "PASS" else None, detail or "artifact reference is valid")

    span = str(row.get("span_group_id"))
    inconsistent_fields = context.get("span_inconsistent_fields", {}).get(span, set())
    if inconsistent_fields:
        result["provenance_status"] = "FAIL"
        check("provenance:span_consistency", False, "SPAN_PROVENANCE_MISMATCH", f"inconsistent span fields: {sorted(inconsistent_fields)}")
    else:
        check("provenance:span_consistency", True)
    if expected_source_dataset is not None and row.get("source_dataset") != expected_source_dataset:
        result["provenance_status"] = "FAIL"
        check("provenance:source_dataset", False, "SOURCE_DATASET_MISMATCH", f"source_dataset != {expected_source_dataset}")
    else:
        check("provenance:source_dataset", True)
    if expected_fps is not None and fps_valid and not math.isclose(float(fps), float(expected_fps), rel_tol=0.0, abs_tol=1e-9):
        check("temporal:expected_fps", False, "INVALID_FPS", f"native_fps {fps} != expected {expected_fps}")
    elif expected_fps is not None:
        check("temporal:expected_fps", True)

    if skip_reason is not None:
        if not isinstance(skip_reason, str) or not skip_reason.strip():
            raise ValueError("SKIPPED requires a nonempty reason")
        result["terminal_status"] = "SKIPPED"
        _add_reason(reasons, "SKIPPED_CHECK", skip_reason)
    elif reasons:
        result["terminal_status"] = "QUARANTINED" if quarantine_on_failure else "FAIL"
    elif warnings:
        result["terminal_status"] = "WARN"
    result["reason_codes"] = reasons
    result["warnings"] = warnings
    return result


def make_ray_task_failure_result(row: Mapping[str, Any], ordinal: int, detail: str) -> dict[str, Any]:
    result = validate_record(row, ordinal, config_root=None, context=build_quality_context([row]))
    result["terminal_status"] = "FAIL"
    result["checks_run"] = ["ray_task"]
    result["check_results"] = {"ray_task": "FAIL"}
    result["reason_codes"] = [{"code": "RAY_TASK_FAILURE", "detail": detail}]
    result["warnings"] = []
    return result


def aggregate_quality(
    rows: Sequence[Mapping[str, Any]],
    results: Sequence[Mapping[str, Any]],
    *,
    threshold_definitions: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    input_count = len(rows)
    terminal_counts = Counter(str(result.get("terminal_status")) for result in results)
    processed_count = len(results)
    terminal_count = sum(terminal_counts.values())
    reconciliation_delta = input_count - terminal_count
    all_frame_counts = [int(result["derived_frame_count"]) for result in results if result.get("derived_frame_count") is not None]
    durations = [float(result["derived_duration_s"]) for result in results if result.get("derived_duration_s") is not None]
    missing_counts: Counter[str] = Counter()
    null_counts: Counter[str] = Counter()
    empty_counts: Counter[str] = Counter()
    invalid_uri_count = 0
    provenance_mismatch_count = 0
    for row in rows:
        for field in REQUIRED_FIELDS:
            if field not in row:
                missing_counts[field] += 1
            elif row.get(field) is None:
                null_counts[field] += 1
            elif isinstance(row.get(field), str) and not row[field].strip():
                empty_counts[field] += 1
    for result in results:
        invalid_uri_count += sum(value in {"INVALID_URI", "PATH_ESCAPE_ATTEMPT", "MISSING_ARTIFACT_REFERENCE", "EMPTY_REQUIRED_FIELD"} for value in result.get("artifact_reference_status", {}).values())
        provenance_mismatch_count += any(item.get("code") == "SPAN_PROVENANCE_MISMATCH" for item in result.get("reason_codes", []))
    def stats(values: Sequence[float | int]) -> dict[str, float | int | None]:
        if not values:
            return {"min": None, "max": None, "mean": None}
        return {"min": min(values), "max": max(values), "mean": statistics.fmean(values)}
    unique = lambda field: sorted({str(row.get(field)) for row in rows if row.get(field) not in (None, "")})
    source_distribution = dict(sorted(Counter(str(row.get("source_dataset")) for row in rows if row.get("source_dataset") is not None).items()))
    task_distribution = dict(sorted(Counter(str(row.get("task_name")) for row in rows if row.get("task_name") is not None).items()))
    view_distribution = dict(sorted(Counter(str(row.get("view_name")) for row in rows if row.get("view_name") is not None).items()))
    return {
        "input_records": input_count,
        "processed_records": processed_count,
        "terminal_status_records": terminal_count,
        "status_counts": {status: terminal_counts.get(status, 0) for status in ("PASS", "WARN", "FAIL", "QUARANTINED", "SKIPPED")},
        "reconciliation_delta": reconciliation_delta,
        "completeness_percentage": (processed_count / input_count * 100.0) if input_count else None,
        "unique_clip_ids": unique("clip_id"),
        "duplicate_clip_id_count": sum(1 for count in Counter(row.get("clip_id") for row in rows).values() if count > 1),
        "unique_span_groups": unique("span_group_id"),
        "unique_views": unique("view_name"),
        "unique_action_uris": unique("action_data_uri"),
        "unique_source_episodes": sorted({f"{row.get('source_dataset')}:{row.get('episode_id')}" for row in rows if row.get("episode_id") is not None}),
        "source_dataset_distribution": source_distribution,
        "task_distribution": task_distribution,
        "view_distribution": view_distribution,
        "frame_count_statistics": stats(all_frame_counts),
        "nominal_duration_statistics": stats(durations),
        "missing_field_counts": dict(sorted(missing_counts.items())),
        "null_field_counts": dict(sorted(null_counts.items())),
        "empty_string_counts": dict(sorted(empty_counts.items())),
        "invalid_uri_count": invalid_uri_count,
        "provenance_mismatch_count": provenance_mismatch_count,
        "threshold_definitions": dict(threshold_definitions or {}),
    }


def determine_dataset_status(metrics: Mapping[str, Any], *, fail_on_warn: bool = False) -> str:
    counts = metrics.get("status_counts", {})
    if metrics.get("reconciliation_delta") != 0:
        return "FAIL"
    if counts.get("FAIL", 0) or counts.get("QUARANTINED", 0):
        return "FAIL"
    if fail_on_warn and counts.get("WARN", 0):
        return "FAIL"
    if counts.get("WARN", 0) or counts.get("SKIPPED", 0):
        return "WARN"
    return "PASS"


def read_lance_metadata(lance_uri: str) -> tuple[Any, list[Mapping[str, Any]], dict[str, Any]]:
    try:
        dataset = c5b._open_lance(lance_uri)
        schema = getattr(dataset, "schema", None)
        if callable(schema):
            schema = schema()
        actual_columns = _schema_field_names(schema)
        assert_source_columns(actual_columns)
        table = dataset.to_table(columns=list(C6_INPUT_FIELDS))
        rows = table.to_pylist() if hasattr(table, "to_pylist") else list(table)
        projected_rows = [project_lance_record(row) for row in rows]
        version = getattr(dataset, "version", None)
        if callable(version):
            version = version()
        return version, projected_rows, {"fields": str(schema), "projected_fields": list(C6_INPUT_FIELDS)}
    except C6ValidationError:
        raise
    except Exception as exc:  # noqa: BLE001 - CLI converts to stable evidence
        raise C6ValidationError("LANCE_READ_FAILURE", f"unable to read Lance metadata: {type(exc).__name__}: {exc}") from exc


def execute_ray_quality(
    rows: Sequence[Mapping[str, Any]],
    *,
    config_root: Path,
    expected_source_dataset: str | None,
    expected_fps: float | None,
    min_duration_s: float | None,
    max_duration_s: float | None,
    ray_address: str | None,
    max_workers: int | None,
) -> tuple[list[dict[str, Any]], str]:
    """Execute record checks through Ray Data; called only by the real CLI."""

    try:
        ray = importlib.import_module("ray")
    except ImportError as exc:  # pragma: no cover - PC runtime only
        raise C6ValidationError("RAY_TASK_FAILURE", f"Ray is unavailable: {exc}") from exc
    context = build_quality_context(rows)
    initialized_here = False
    try:
        if not ray.is_initialized():
            init_kwargs: dict[str, Any] = {"ignore_reinit_error": True}
            if ray_address:
                init_kwargs["address"] = ray_address
            elif max_workers is not None:
                init_kwargs["num_cpus"] = max_workers
            ray.init(**init_kwargs)
            initialized_here = True
        dataset = ray.data.from_items(build_ray_records(rows))
        mapped = dataset.map(
            lambda row: validate_record(
                row,
                int(row.get("_c6_input_ordinal", 0)),
                config_root=config_root,
                context=context,
                expected_source_dataset=expected_source_dataset,
                expected_fps=expected_fps,
                min_duration_s=min_duration_s,
                max_duration_s=max_duration_s,
            )
        )
        return list(mapped.take_all()), "ray_data"
    except C6ValidationError:
        raise
    except Exception as exc:  # noqa: BLE001 - make each input auditable
        return [make_ray_task_failure_result(row, index, f"{type(exc).__name__}: {exc}") for index, row in enumerate(rows)], "ray_data_task_failure"
    finally:
        if initialized_here:
            ray.shutdown()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read-only C6 Ray Data quality pipeline.")
    parser.add_argument("--lance-uri", required=True)
    parser.add_argument("--config-root", required=True)
    parser.add_argument("--evidence-dir", required=True)
    parser.add_argument("--expected-source-dataset", default=None)
    parser.add_argument("--expected-fps", type=float, default=None)
    parser.add_argument("--min-duration-s", type=float, default=None)
    parser.add_argument("--max-duration-s", type=float, default=None)
    parser.add_argument("--ray-address", default=None)
    parser.add_argument("--max-workers", type=int, default=None)
    parser.add_argument("--fail-on-warn", action="store_true")
    return parser


def _write_evidence(report: Mapping[str, Any], results: Sequence[Mapping[str, Any]], evidence_dir: Path) -> None:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "C6_RAY_QUALITY_REPORT.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    with (evidence_dir / "C6_RAY_RECORD_RESULTS.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for result in results:
            handle.write(canonical_json(result) + "\n")
    metrics = report.get("metrics", {})
    counts = metrics.get("status_counts", {})
    lines = [
        f"C6_STATUS={report.get('status')}",
        f"RAY_VERSION={report.get('ray_version')}",
        f"INPUT_RECORDS={metrics.get('input_records')}",
        f"PROCESSED_RECORDS={metrics.get('processed_records')}",
        f"PASS={counts.get('PASS', 0)}",
        f"WARN={counts.get('WARN', 0)}",
        f"FAIL={counts.get('FAIL', 0)}",
        f"QUARANTINED={counts.get('QUARANTINED', 0)}",
        f"SKIPPED={counts.get('SKIPPED', 0)}",
        f"RECONCILIATION_DELTA={metrics.get('reconciliation_delta')}",
        f"COMPLETENESS_PERCENTAGE={metrics.get('completeness_percentage')}",
        f"DUPLICATE_CLIP_IDS={metrics.get('duplicate_clip_id_count')}",
        f"INVALID_URIS={metrics.get('invalid_uri_count')}",
        "C7_PLUS_EXECUTED=false",
        "READ_ONLY=true",
    ]
    (evidence_dir / "C6_PC_SUMMARY.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    evidence_dir = Path(args.evidence_dir).expanduser().resolve()
    if args.max_workers is not None and args.max_workers < 1:
        report = {"milestone": "C6", "status": "FAIL", "errors": [{"code": "RAY_TASK_FAILURE", "detail": "--max-workers must be positive"}], "c7_plus_executed": False, "read_only": True}
        _write_evidence(report, [], evidence_dir)
        return 1
    if args.expected_fps is not None and (not math.isfinite(args.expected_fps) or args.expected_fps <= 0):
        report = {"milestone": "C6", "status": "FAIL", "errors": [{"code": "INVALID_FPS", "detail": "--expected-fps must be positive"}], "c7_plus_executed": False, "read_only": True}
        _write_evidence(report, [], evidence_dir)
        return 1
    if args.min_duration_s is not None and args.max_duration_s is not None and args.min_duration_s > args.max_duration_s:
        report = {"milestone": "C6", "status": "FAIL", "errors": [{"code": "INVALID_TIME_RANGE", "detail": "minimum duration exceeds maximum duration"}], "c7_plus_executed": False, "read_only": True}
        _write_evidence(report, [], evidence_dir)
        return 1

    try:
        version, source_rows, schema = read_lance_metadata(args.lance_uri)
        rows = [project_lance_record(row, index) for index, row in enumerate(source_rows)]
        results, execution_mode = execute_ray_quality(
            rows,
            config_root=Path(args.config_root).expanduser().resolve(),
            expected_source_dataset=args.expected_source_dataset,
            expected_fps=args.expected_fps,
            min_duration_s=args.min_duration_s,
            max_duration_s=args.max_duration_s,
            ray_address=args.ray_address,
            max_workers=args.max_workers,
        )
        results = sorted(results, key=lambda result: (str(result.get("clip_id")), str(result.get("view_name")), int(result.get("record_ordinal", 0))))
        threshold_definitions = _thresholds(args.min_duration_s, args.max_duration_s)
        metrics = aggregate_quality(rows, results, threshold_definitions=threshold_definitions)
        status = determine_dataset_status(metrics, fail_on_warn=args.fail_on_warn)
        errors = []
        if metrics["reconciliation_delta"] != 0:
            errors.append({"code": "RECONCILIATION_FAILURE", "detail": "input and terminal record counts differ"})
        report = {
            "milestone": "C6",
            "status": status,
            "ray_version": getattr(importlib.import_module("ray"), "__version__", None),
            "lance_uri": args.lance_uri,
            "dataset_version": version,
            "execution_mode": execution_mode,
            "schema": schema,
            "metrics": metrics,
            "warnings": ["C6 validates metadata/reference quality; it does not decode MP4 or ACT2 payloads.", "native_fps is nominal; measured synchronization precision is not claimed."],
            "errors": errors,
            "tests": [
                {"id": "C6-T01", "result": "PASS", "detail": "Lance metadata was read read-only."},
                {"id": "C6-T02", "result": "PASS" if metrics["reconciliation_delta"] == 0 else "FAIL", "detail": "Input records reconcile to terminal quality results."},
            ],
            "c7_plus_executed": False,
            "read_only": True,
        }
    except C6ValidationError as exc:
        report = {"milestone": "C6", "status": "FAIL", "lance_uri": args.lance_uri, "errors": [{"code": exc.code, "detail": exc.detail}], "c7_plus_executed": False, "read_only": True}
        results = []
    _write_evidence(report, results, evidence_dir)
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report["status"] in {"PASS", "WARN"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
