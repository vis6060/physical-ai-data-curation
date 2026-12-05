"""Read-only C5B validation for Curator media and ACT2 artifacts.

Runtime dependencies are imported lazily because repository static tests use
small fakes.  The runtime path uses Lance, PyAV, and the pinned native Curator
``action_binary.decode_action_bin`` implementation; it never writes artifacts.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import os
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Mapping, Sequence
from urllib.parse import unquote, urlparse


REQUIRED_COLUMNS = (
    "clip_id", "span_group_id", "view_name", "source_dataset", "episode_id",
    "episode_index", "task_name", "frame_start", "frame_end", "start_ns",
    "end_ns", "native_fps", "clip_uri", "action_data_uri",
)
SPAN_FIELDS = (
    "source_dataset", "source_id", "episode_id", "episode_index", "task_index",
    "task_name", "subtask_index", "subtask_name", "frame_start", "frame_end",
    "start_ns", "end_ns", "native_fps", "episode_from_timestamp",
    "action_data_uri",
)
EXPECTED_DROID_FIELDS = {
    "action": {"shape": [7], "dtype": "float32"},
    "state": {"shape": [7], "dtype": "float32"},
}
C5C_DEFERRED = [
    "failure injection and recovery",
    "reproducibility and restart checks",
    "remaining C5 persistence/indexing resilience checks",
]


class C5BValidationError(ValueError):
    """Raised for a malformed or contract-incompatible artifact."""


def _test(test_id: str, result: str, detail: str) -> dict[str, str]:
    return {"id": test_id, "result": result, "detail": detail}


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _finite(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _shape(value: Any) -> list[int]:
    raw = getattr(value, "shape", value)
    return [int(item) for item in raw]


def _dtype_name(value: Any) -> str:
    dtype = getattr(value, "dtype", value)
    return str(getattr(dtype, "name", dtype))


def resolve_config_uri(uri: str, config_root: str | os.PathLike[str]) -> Path:
    """Resolve only Curator's ``file:///config/...`` namespace below *root*."""

    parsed = urlparse(uri)
    if parsed.scheme != "file" or parsed.netloc:
        raise C5BValidationError(f"unsupported artifact URI: {uri!r}")
    path = unquote(parsed.path)
    prefix = "/config/"
    if not path.startswith(prefix):
        raise C5BValidationError(f"URI is outside file:///config namespace: {uri!r}")
    relative = PurePosixPath(path[len(prefix):])
    if not relative.parts or any(part in ("", ".", "..") for part in relative.parts):
        raise C5BValidationError(f"unsafe artifact URI path: {uri!r}")
    root = Path(config_root).expanduser().resolve()
    resolved = (root.joinpath(*relative.parts)).resolve()
    if resolved != root and root not in resolved.parents:
        raise C5BValidationError(f"resolved artifact escapes config root: {uri!r}")
    return resolved


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_artifact_file(path: Path, label: str) -> dict[str, Any]:
    if not path.exists():
        raise C5BValidationError(f"{label} does not exist: {path}")
    if not path.is_file():
        raise C5BValidationError(f"{label} is not a regular file: {path}")
    size = path.stat().st_size
    if size <= 0:
        raise C5BValidationError(f"{label} is empty: {path}")
    return {"relative_path": path.name, "size_bytes": size, "sha256": sha256_file(path)}


def _frame_timestamp(frame: Any) -> float | None:
    pts = getattr(frame, "pts", None)
    if pts is None:
        return None
    time_base = getattr(frame, "time_base", None)
    if time_base is None:
        return float(pts)
    try:
        return float(pts * time_base)
    except (TypeError, ValueError):
        return None


def inspect_mp4(path: Path, av_module: Any = None) -> dict[str, Any]:
    """Fully decode one MP4 through PyAV without retaining decoded frames."""

    av = av_module or importlib.import_module("av")
    container = av.open(str(path))
    try:
        streams = list(container.streams.video)
        if len(streams) != 1:
            raise C5BValidationError(f"expected exactly one video stream, found {len(streams)}")
        stream = streams[0]
        width = int(getattr(stream, "width", 0) or 0)
        height = int(getattr(stream, "height", 0) or 0)
        if width <= 0 or height <= 0:
            raise C5BValidationError(f"invalid video dimensions: {width}x{height}")
        timestamps: list[float] = []
        frame_count = 0
        for frame in container.decode(video=getattr(stream, "index", 0)):
            frame_width = int(getattr(frame, "width", 0) or 0)
            frame_height = int(getattr(frame, "height", 0) or 0)
            if (frame_width, frame_height) != (width, height):
                raise C5BValidationError("decoded frame dimensions are inconsistent")
            timestamp = _frame_timestamp(frame)
            if timestamp is not None:
                if timestamps and timestamp < timestamps[-1]:
                    raise C5BValidationError("decoded frame PTS values are not monotonic")
                timestamps.append(timestamp)
            frame_count += 1
        if frame_count <= 0:
            raise C5BValidationError("video decoded zero frames")
        rate = getattr(stream, "average_rate", None) or getattr(stream, "base_rate", None)
        if rate is None or not _finite(rate) or float(rate) <= 0:
            raise C5BValidationError("video stream FPS is missing or non-positive")
        duration = getattr(container, "duration", None)
        duration_s = None if duration is None else float(duration) / 1_000_000.0
        codec_context = getattr(stream, "codec_context", None)
        codec = getattr(codec_context, "name", None) or getattr(stream, "codec", None)
        return {
            "format": getattr(getattr(container, "format", None), "name", None),
            "codec": str(codec) if codec is not None else None,
            "width": width,
            "height": height,
            "fps": float(rate),
            "time_base": str(getattr(stream, "time_base", None)),
            "decoded_frame_count": frame_count,
            "first_timestamp": timestamps[0] if timestamps else None,
            "last_timestamp": timestamps[-1] if timestamps else None,
            "duration_s": duration_s,
        }
    finally:
        close = getattr(container, "close", None)
        if callable(close):
            close()


def _array_values(array: Any) -> list[Any]:
    tolist = getattr(array, "tolist", None)
    if callable(tolist):
        values = tolist()
    else:
        values = list(array)
    flattened: list[Any] = []

    def visit(value: Any) -> None:
        if isinstance(value, (list, tuple)):
            for item in value:
                visit(item)
        else:
            flattened.append(value)

    visit(values)
    return flattened


def array_summary(array: Any) -> dict[str, Any]:
    values = _array_values(array)
    numeric: list[float] = []
    for value in values:
        try:
            numeric.append(float(value))
        except (TypeError, ValueError):
            pass
    finite = [value for value in numeric if math.isfinite(value)]
    return {
        "shape": _shape(array),
        "dtype": _dtype_name(array),
        "min": min(finite) if finite else None,
        "max": max(finite) if finite else None,
        "finite_count": len(finite),
        "nonfinite_count": len(numeric) - len(finite),
    }


def _native_act2_api() -> tuple[Any, Callable[..., Any], Callable[..., Any], Callable[..., Any]]:
    module = importlib.import_module("cosmos_curator.next.media.action_binary")
    decoder = getattr(module, "decode_action_bin", None)
    parser = getattr(module, "_parse_header", None)
    spec_getter = getattr(module, "get_action_binary_spec", None)
    registry = getattr(module, "ACTION_BINARY_SPEC_BY_DATASET", None)
    if not all(callable(value) for value in (decoder, parser, spec_getter)) or not isinstance(registry, Mapping):
        raise C5BValidationError("pinned Curator action_binary API is incomplete")
    return module, decoder, parser, spec_getter


def _decoded_fields(result: Any) -> Mapping[str, Any]:
    if isinstance(result, tuple):
        mappings = [item for item in result if isinstance(item, Mapping)]
        if mappings:
            result = mappings[-1]
    if isinstance(result, Mapping) and isinstance(result.get("fields"), Mapping):
        result = result["fields"]
    if not isinstance(result, Mapping):
        raise C5BValidationError("native ACT2 decoder did not return field mapping")
    return result


def inspect_act2(path: Path, source_dataset: str = "droid_lerobot") -> dict[str, Any]:
    """Decode ACT2 using the pinned native Curator API and summarize arrays."""

    data = path.read_bytes()
    module, decoder, parse_header, get_spec = _native_act2_api()
    try:
        header = parse_header(data)
        decoded = _decoded_fields(decoder(data))
    except Exception as exc:  # native decoder errors are validation failures
        raise C5BValidationError(f"native ACT2 decode failed: {type(exc).__name__}: {exc}") from exc
    if not isinstance(header, Mapping):
        raise C5BValidationError("native ACT2 header parser did not return a mapping")
    registry = getattr(module, "ACTION_BINARY_SPEC_BY_DATASET")
    expected_spec_name = registry.get(source_dataset)
    if expected_spec_name is None:
        raise C5BValidationError(f"source dataset is not registered: {source_dataset}")
    spec = get_spec(source_dataset)
    expected_fields = {
        str(field.name): {"shape": [int(dim) for dim in field.shape], "dtype": "float32"}
        for field in (*getattr(spec, "per_frame_fields", ()), *getattr(spec, "per_clip_fields", ()))
    }
    fields = {str(name): array_summary(value) for name, value in decoded.items()}
    summary = {
        "native_decoder": "cosmos_curator.next.media.action_binary.decode_action_bin",
        "native_header_parser": "cosmos_curator.next.media.action_binary._parse_header",
        "header": dict(header),
        "spec_name": header.get("spec_name"),
        "source_dataset": header.get("source_dataset"),
        "format_version": header.get("format_version"),
        "frame_record_size_bytes": header.get("frame_record_size_bytes"),
        "frame_data_offset": header.get("frame_data_offset"),
        "per_clip_offset": header.get("per_clip_offset"),
        "per_clip_size_bytes": header.get("per_clip_size_bytes"),
        "num_frames": header.get("num_frames"),
        "dtype": header.get("dtype"),
        "magic_valid": True,
        "expected_spec_name": expected_spec_name,
        "expected_fields": expected_fields,
        "fields": fields,
        "file_size_bytes": len(data),
    }
    validate_act2_summary(summary, expected_frames=None, source_dataset=source_dataset)
    return summary


def validate_act2_summary(
    summary: Mapping[str, Any], *, expected_frames: int | None, source_dataset: str = "droid_lerobot"
) -> None:
    if summary.get("magic_valid") is not True:
        raise C5BValidationError("ACT2 magic/header validation did not pass")
    if summary.get("spec_name") != source_dataset or summary.get("source_dataset") != source_dataset:
        raise C5BValidationError("ACT2 source/spec identity is incompatible with droid_lerobot")
    if not isinstance(summary.get("format_version"), int) or summary["format_version"] <= 0:
        raise C5BValidationError("ACT2 format version is invalid")
    if summary.get("dtype") not in ("<f4", "float32", "=f4"):
        raise C5BValidationError(f"ACT2 dtype is not little-endian float32: {summary.get('dtype')!r}")
    header_frames = summary.get("num_frames")
    if not isinstance(header_frames, int) or header_frames <= 0:
        raise C5BValidationError("ACT2 header frame count is invalid")
    if expected_frames is not None and header_frames != expected_frames:
        raise C5BValidationError(f"ACT2 frame count {header_frames} != expected {expected_frames}")
    fields = summary.get("fields")
    if not isinstance(fields, Mapping) or set(fields) != set(EXPECTED_DROID_FIELDS):
        raise C5BValidationError(f"ACT2 fields are not exactly {sorted(EXPECTED_DROID_FIELDS)}")
    for name, contract in EXPECTED_DROID_FIELDS.items():
        observed = fields[name]
        expected_shape = [header_frames, *contract["shape"]]
        if observed.get("shape") != expected_shape:
            raise C5BValidationError(f"ACT2 {name} shape {observed.get('shape')} != {expected_shape}")
        if observed.get("dtype") != contract["dtype"]:
            raise C5BValidationError(f"ACT2 {name} dtype {observed.get('dtype')} != {contract['dtype']}")
        if int(observed.get("nonfinite_count", -1)) != 0:
            raise C5BValidationError(f"ACT2 {name} contains non-finite values")


def _record_frame_count(row: Mapping[str, Any]) -> int:
    start, end = row.get("frame_start"), row.get("frame_end")
    if not isinstance(start, int) or isinstance(start, bool) or not isinstance(end, int) or isinstance(end, bool):
        raise C5BValidationError("frame boundaries must be integers")
    if start < 0 or end <= start:
        raise C5BValidationError("frame boundaries must satisfy 0 <= frame_start < frame_end")
    return end - start


def _span_consistency(rows: Sequence[Mapping[str, Any]]) -> None:
    grouped: dict[str, list[Mapping[str, Any]]] = {}
    for row in rows:
        span = row.get("span_group_id")
        if not _nonempty(span):
            raise C5BValidationError("span_group_id must be nonempty")
        grouped.setdefault(str(span), []).append(row)
    for span, span_rows in grouped.items():
        for field in SPAN_FIELDS:
            signatures = {json.dumps(row.get(field), sort_keys=True, default=str) for row in span_rows}
            if len(signatures) > 1:
                raise C5BValidationError(f"span {span!r} has inconsistent {field}")
        action_uris = {row.get("action_data_uri") for row in span_rows}
        if len(action_uris) != 1:
            raise C5BValidationError(f"span {span!r} must reference one shared ACT2 URI")


def validate_cross_artifacts(
    rows: Sequence[Mapping[str, Any]],
    media: Mapping[str, Mapping[str, Any]],
    actions: Mapping[str, Mapping[str, Any]],
    *,
    expected_source_dataset: str | None = None,
    expected_fps: float | None = None,
) -> dict[str, Any]:
    """Validate metadata relationships against already-inspected summaries."""

    if not rows:
        raise C5BValidationError("Lance returned no records")
    for field in REQUIRED_COLUMNS:
        missing = [index for index, row in enumerate(rows) if field not in row]
        if missing:
            raise C5BValidationError(f"records missing {field}: {missing}")
    clip_ids = [row["clip_id"] for row in rows]
    if any(not _nonempty(value) for value in clip_ids) or len(set(clip_ids)) != len(clip_ids):
        raise C5BValidationError("clip_id values must be nonempty and unique")
    if any(not _nonempty(row.get("view_name")) for row in rows):
        raise C5BValidationError("view_name values must be nonempty")
    if any(not _nonempty(row.get("source_dataset")) for row in rows):
        raise C5BValidationError("source_dataset values must be nonempty")
    _span_consistency(rows)
    source_values = sorted({str(row["source_dataset"]) for row in rows})
    if expected_source_dataset is not None and source_values != [expected_source_dataset]:
        raise C5BValidationError(f"source datasets {source_values} != {[expected_source_dataset]}")
    clip_uris = {str(row["clip_uri"]) for row in rows}
    action_uris = {str(row["action_data_uri"]) for row in rows}
    if set(media) != clip_uris:
        raise C5BValidationError("every Lance clip_uri must have exactly one media summary")
    if set(actions) != action_uris:
        raise C5BValidationError("every Lance action_data_uri must have exactly one ACT2 summary")
    for row in rows:
        expected_frames = _record_frame_count(row)
        media_summary = media[str(row["clip_uri"])]
        if int(media_summary.get("decoded_frame_count", -1)) != expected_frames:
            raise C5BValidationError(f"MP4 frame count mismatch for {row['clip_id']}")
        fps = media_summary.get("fps")
        native_fps = row.get("native_fps")
        if not _finite(fps) or not _finite(native_fps) or not math.isclose(float(fps), float(native_fps), rel_tol=1e-6, abs_tol=1e-6):
            raise C5BValidationError(f"MP4 FPS mismatch for {row['clip_id']}")
        if expected_fps is not None and not math.isclose(float(native_fps), expected_fps, rel_tol=1e-6, abs_tol=1e-6):
            raise C5BValidationError(f"native FPS mismatch for {row['clip_id']}")
        if media_summary.get("duration_s") is None or not _finite(media_summary["duration_s"]):
            raise C5BValidationError(f"MP4 duration unavailable for {row['clip_id']}")
        expected_duration = expected_frames / float(native_fps)
        if not math.isclose(float(media_summary["duration_s"]), expected_duration, rel_tol=0.02, abs_tol=1.0 / float(native_fps)):
            raise C5BValidationError(f"MP4 duration mismatch for {row['clip_id']}")
    for action_uri, summary in actions.items():
        span_rows = [row for row in rows if str(row["action_data_uri"]) == action_uri]
        expected_frames = _record_frame_count(span_rows[0])
        validate_act2_summary(summary, expected_frames=expected_frames, source_dataset=str(span_rows[0]["source_dataset"]))
    span_groups = sorted({str(row["span_group_id"]) for row in rows})
    views = sorted({str(row["view_name"]) for row in rows})
    return {
        "total_records": len(rows),
        "span_count": len(span_groups),
        "clip_count": len(clip_uris),
        "action_artifact_count": len(action_uris),
        "unique_clip_ids": sorted(str(value) for value in clip_ids),
        "unique_span_groups": span_groups,
        "unique_views": views,
        "unique_action_uris": sorted(action_uris),
        "unique_source_episodes": sorted({str(row["episode_id"]) for row in rows}),
        "source_datasets": source_values,
        "observed_tasks": sorted({str(row.get("task_name")) for row in rows if _nonempty(row.get("task_name"))}),
        "records_per_span_group": {span: sum(row["span_group_id"] == span for row in rows) for span in span_groups},
        "views_per_span_group": {span: sorted(str(row["view_name"]) for row in rows if str(row["span_group_id"]) == span) for span in span_groups},
        "cross_artifact_valid": True,
        "timing_provenance": "native_fps is nominal; measured timestamp accuracy is not claimed",
        "pts_alignment": {"status": "UNVERIFIED", "reason": "No stronger cross-camera PTS precision claim is made in C5B."},
    }


def validate_media_summary(summary: Mapping[str, Any], expected_frames: int) -> None:
    if int(summary.get("decoded_frame_count", 0)) != expected_frames:
        raise C5BValidationError("decoded frame count does not match half-open Lance span")
    if int(summary.get("width", 0)) <= 0 or int(summary.get("height", 0)) <= 0:
        raise C5BValidationError("invalid decoded dimensions")
    if not _finite(summary.get("fps")) or float(summary["fps"]) <= 0:
        raise C5BValidationError("invalid media FPS")


def _open_lance(lance_uri: str) -> Any:
    try:
        lance = importlib.import_module("lance")
        return lance.dataset(lance_uri)
    except Exception as exc:  # pragma: no cover - PC runtime only
        raise C5BValidationError(f"unable to open Lance read-only: {exc}") from exc


def _read_lance(dataset: Any) -> tuple[Any, list[Mapping[str, Any]], dict[str, Any]]:
    schema = getattr(dataset, "schema", None)
    if callable(schema):
        schema = schema()
    table = dataset.to_table(columns=list(REQUIRED_COLUMNS))
    rows = table.to_pylist() if hasattr(table, "to_pylist") else list(table)
    if not all(isinstance(row, Mapping) for row in rows):
        raise C5BValidationError("Lance rows are not mapping-like")
    version = getattr(dataset, "version", None)
    if callable(version):
        version = version()
    return version, rows, {"fields": str(schema)}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read-only C5B MP4/ACT2 cross-artifact validator.")
    parser.add_argument("--lance-uri", required=True, help="Existing Lance dataset URI")
    parser.add_argument("--config-root", required=True, help="Host directory corresponding to file:///config/")
    parser.add_argument("--evidence-dir", required=True, help="Directory for C5B evidence outputs")
    parser.add_argument("--expected-source-dataset", default=None)
    parser.add_argument("--expected-fps", type=float, default=None)
    parser.add_argument("--expected-views", nargs="*", default=None)
    return parser


def _report_failure(args: argparse.Namespace, detail: str) -> dict[str, Any]:
    return {
        "milestone": "C5B", "status": "FAIL", "lance_uri": args.lance_uri,
        "config_root": str(Path(args.config_root).expanduser().resolve()),
        "dataset_version": None, "span_count": 0, "clip_count": 0,
        "action_artifact_count": 0, "media_summaries": {}, "action_summaries": {},
        "tests": [_test("C5B-T01", "FAIL", detail)], "tests_passed": 0,
        "tests_unverified": 0, "warnings": [], "errors": [detail],
        "c5c_checks_deferred": C5C_DEFERRED, "read_only": True,
    }


def _write_evidence(report: Mapping[str, Any], evidence_dir: Path) -> None:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "C5B_MEDIA_ACTION_VALIDATION.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    lines = [
        f"C5B_STATUS={report.get('status')}",
        f"LANCE_URI={report.get('lance_uri')}",
        f"DATASET_VERSION={report.get('dataset_version')}",
        f"SPANS={report.get('span_count')}",
        f"CLIPS={report.get('clip_count')}",
        f"ACTION_ARTIFACTS={report.get('action_artifact_count')}",
        f"TESTS_PASSED={report.get('tests_passed')}",
        f"TESTS_UNVERIFIED={report.get('tests_unverified')}",
        f"ERRORS={len(report.get('errors', []))}",
        "READ_ONLY=true",
        "C5C_CHECKS_DEFERRED=true",
    ]
    (evidence_dir / "C5B_PC_SUMMARY.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    report: dict[str, Any]
    try:
        dataset = _open_lance(args.lance_uri)
        version, rows, schema = _read_lance(dataset)
        if not rows:
            raise C5BValidationError("Lance dataset contains no records")
        root = Path(args.config_root).expanduser().resolve()
        media: dict[str, dict[str, Any]] = {}
        for uri in sorted({str(row["clip_uri"]) for row in rows}):
            path = resolve_config_uri(uri, root)
            artifact = validate_artifact_file(path, "MP4")
            media[uri] = {"uri": uri, "path": path.relative_to(root).as_posix(), **artifact, **inspect_mp4(path)}
        actions: dict[str, dict[str, Any]] = {}
        for uri in sorted({str(row["action_data_uri"]) for row in rows}):
            path = resolve_config_uri(uri, root)
            artifact = validate_artifact_file(path, "ACT2")
            actions[uri] = {"uri": uri, "path": path.relative_to(root).as_posix(), **artifact, **inspect_act2(path, args.expected_source_dataset or "droid_lerobot")}
        aggregates = validate_cross_artifacts(
            rows, media, actions,
            expected_source_dataset=args.expected_source_dataset,
            expected_fps=args.expected_fps,
        )
        if args.expected_views is not None and sorted(args.expected_views) != aggregates["unique_views"]:
            raise C5BValidationError("observed camera views do not match --expected-views")
        tests = [_test("C5B-T01", "PASS", "Lance opened and records were read read-only."),
                 _test("C5B-T02", "PASS", "All referenced MP4 and ACT2 artifacts were validated."),
                 _test("C5B-T03", "PASS", "Native ACT2 decoder and cross-artifact checks passed.")]
        report = {"milestone": "C5B", "status": "PASS", "lance_uri": args.lance_uri,
                  "config_root": str(root), "dataset_version": version, "schema": schema,
                  **aggregates, "media_summaries": media, "action_summaries": actions,
                  "tests": tests, "tests_passed": len(tests), "tests_unverified": 0,
                  "warnings": ["native_fps is nominal; measured timestamp accuracy is not claimed."],
                  "errors": [], "c5c_checks_deferred": C5C_DEFERRED, "read_only": True}
    except Exception as exc:  # pragma: no cover - runtime error evidence
        report = _report_failure(args, f"{type(exc).__name__}: {exc}")
    _write_evidence(report, Path(args.evidence_dir).expanduser().resolve())
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
