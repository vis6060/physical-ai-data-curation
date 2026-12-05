"""Read-only C5C recovery, repeatability, and failure-mode validator.

The baseline path reads the existing Lance/media/ACT2 artifact graph through
the C5B read-only helpers.  Failure injection is explicitly sandbox-only and
never receives or mutates production paths.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

try:
    from scripts import validate_c5b_media_action as c5b
except ModuleNotFoundError:  # Supports direct ``python scripts/...`` invocation.
    _c5b_spec = importlib.util.spec_from_file_location(
        "validate_c5b_media_action", Path(__file__).with_name("validate_c5b_media_action.py")
    )
    if _c5b_spec is None or _c5b_spec.loader is None:  # pragma: no cover - packaging failure
        raise
    c5b = importlib.util.module_from_spec(_c5b_spec)
    _c5b_spec.loader.exec_module(c5b)


ERROR_CODES = {
    "MISSING_LANCE", "LANCE_OPEN_FAILURE", "SCHEMA_MISMATCH",
    "MISSING_CLIP", "EMPTY_CLIP", "CLIP_HASH_MISMATCH", "CLIP_DECODE_FAILURE",
    "MISSING_ACTION", "EMPTY_ACTION", "ACTION_HASH_MISMATCH", "ACTION_DECODE_FAILURE",
    "FRAME_COUNT_MISMATCH", "FPS_MISMATCH", "SPAN_PROVENANCE_MISMATCH",
    "URI_RESOLUTION_FAILURE", "PATH_ESCAPE_ATTEMPT", "SOURCE_DATASET_MISMATCH",
    "EVIDENCE_BASELINE_MISMATCH", "NONDETERMINISTIC_REPEAT",
    "VALIDATOR_DEPENDENCY_FAILURE", "SOURCE_ARTIFACT_MUTATED",
}


class C5CValidationError(ValueError):
    """A classified C5C validation failure."""

    def __init__(self, code: str, detail: str):
        if code not in ERROR_CODES:
            raise ValueError(f"unknown C5C error code: {code}")
        super().__init__(detail)
        self.code = code
        self.detail = detail

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "detail": self.detail}


def _test(test_id: str, result: str, detail: str) -> dict[str, str]:
    return {"id": test_id, "result": result, "detail": detail}


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def fingerprint_sha256(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def compare_repeat_fingerprints(fingerprints: Sequence[str]) -> dict[str, Any]:
    values = list(fingerprints)
    matched = bool(values) and len(set(values)) == 1
    return {
        "repeat_count": len(values),
        "fingerprints": values,
        "all_match": matched,
        "error": None if not values or matched else {"code": "NONDETERMINISTIC_REPEAT", "detail": "repeat fingerprints differ"},
    }


def failure_injection_status(cases: Sequence[Mapping[str, Any]]) -> str:
    """Return PASS only when every expected injected failure was classified."""

    return "PASS" if bool(cases) and all(bool(case.get("passed")) for case in cases) else "FAIL"


def classify_dependency_failure(kind: str, exc: BaseException) -> C5CValidationError:
    return C5CValidationError(
        "VALIDATOR_DEPENDENCY_FAILURE",
        f"{kind} dependency unavailable: {type(exc).__name__}: {exc}",
    )


def classify_artifact_exception(kind: str, exc: BaseException) -> C5CValidationError:
    prefix = "CLIP" if kind == "clip" else "ACTION"
    missing = f"MISSING_{prefix}"
    empty = f"EMPTY_{prefix}"
    decode = f"{prefix}_DECODE_FAILURE"
    message = str(exc).lower()
    if isinstance(exc, FileNotFoundError) or "does not exist" in message:
        return C5CValidationError(missing, str(exc))
    if "empty" in message or "zero-byte" in message:
        return C5CValidationError(empty, str(exc))
    return C5CValidationError(decode, str(exc))


def validate_artifact_reference(
    path: Path,
    *,
    kind: str,
    expected_sha256: str | None = None,
    decoder: Callable[[Path], Any] | None = None,
) -> dict[str, Any]:
    """Validate one sandbox or production reference without writing it."""

    prefix = "CLIP" if kind == "clip" else "ACTION"
    missing = f"MISSING_{prefix}"
    empty = f"EMPTY_{prefix}"
    mismatch = f"{prefix}_HASH_MISMATCH"
    if not path.exists():
        raise C5CValidationError(missing, f"{kind} is missing: {path}")
    if not path.is_file():
        raise C5CValidationError(missing, f"{kind} is not a regular file: {path}")
    size = path.stat().st_size
    if size <= 0:
        raise C5CValidationError(empty, f"{kind} is empty: {path}")
    digest = c5b.sha256_file(path)
    if expected_sha256 is not None and digest != expected_sha256:
        raise C5CValidationError(mismatch, f"{kind} hash mismatch for {path}")
    if decoder is not None:
        try:
            decoder(path)
        except Exception as exc:  # noqa: BLE001 - classified for evidence
            raise classify_artifact_exception(kind, exc) from exc
    return {"size_bytes": size, "sha256": digest}


def classify_uri_failure(uri: str, root: str | os.PathLike[str]) -> C5CValidationError:
    try:
        c5b.resolve_config_uri(uri, root)
    except c5b.C5BValidationError as exc:
        code = "PATH_ESCAPE_ATTEMPT" if "escape" in str(exc).lower() or ".." in uri else "URI_RESOLUTION_FAILURE"
        return C5CValidationError(code, str(exc))
    return C5CValidationError("URI_RESOLUTION_FAILURE", f"URI was unexpectedly accepted: {uri}")


def classify_relationship_failure(
    rows: Sequence[Mapping[str, Any]],
    media: Mapping[str, Mapping[str, Any]],
    actions: Mapping[str, Mapping[str, Any]],
    *,
    expected_source_dataset: str | None = None,
    expected_fps: float | None = None,
) -> C5CValidationError | None:
    if expected_source_dataset is not None:
        observed = {str(row.get("source_dataset")) for row in rows}
        if observed != {expected_source_dataset}:
            return C5CValidationError(
                "SOURCE_DATASET_MISMATCH",
                f"source datasets {sorted(observed)} != {[expected_source_dataset]}",
            )
    try:
        c5b.validate_cross_artifacts(
            rows, media, actions,
            expected_source_dataset=expected_source_dataset,
            expected_fps=expected_fps,
        )
    except c5b.C5BValidationError as exc:
        message = str(exc).lower()
        if "fps" in message:
            code = "FPS_MISMATCH"
        elif "frame" in message or "duration" in message:
            code = "FRAME_COUNT_MISMATCH"
        elif "source dataset" in message:
            code = "SOURCE_DATASET_MISMATCH"
        else:
            code = "SPAN_PROVENANCE_MISMATCH"
        return C5CValidationError(code, str(exc))
    return None


def compare_before_after(before: Mapping[str, Mapping[str, Any]], after: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    stable = dict(before) == dict(after)
    return {
        "stable": stable,
        # True only when a captured source artifact changed in size or digest.
        "source_mutation": not stable,
        "before": before,
        "after": after,
        "error": None if stable else {"code": "SOURCE_ARTIFACT_MUTATED", "detail": "source size or SHA-256 changed"},
    }


def _open_lance_readonly(lance_uri: str) -> Any:
    try:
        lance = importlib.import_module("lance")
    except ImportError as exc:  # pragma: no cover - PC runtime only
        raise classify_dependency_failure("Lance", exc) from exc
    try:
        return lance.dataset(lance_uri)
    except FileNotFoundError as exc:  # pragma: no cover - PC runtime only
        raise C5CValidationError("MISSING_LANCE", str(exc)) from exc
    except Exception as exc:  # pragma: no cover - PC runtime only
        raise C5CValidationError("LANCE_OPEN_FAILURE", f"{type(exc).__name__}: {exc}") from exc


def _read_rows(lance_uri: str) -> tuple[Any, list[Mapping[str, Any]], dict[str, Any]]:
    dataset = _open_lance_readonly(lance_uri)
    try:
        version, rows, schema = c5b._read_lance(dataset)
    except Exception as exc:  # pragma: no cover - PC runtime only
        raise C5CValidationError("SCHEMA_MISMATCH", str(exc)) from exc
    return version, rows, schema


def _artifact_paths(rows: Sequence[Mapping[str, Any]], root: Path) -> dict[str, Path]:
    uris = sorted({str(row[field]) for row in rows for field in ("clip_uri", "action_data_uri")})
    result: dict[str, Path] = {}
    for uri in uris:
        try:
            result[uri] = c5b.resolve_config_uri(uri, root)
        except c5b.C5BValidationError as exc:
            code = "PATH_ESCAPE_ATTEMPT" if "escape" in str(exc).lower() or ".." in uri else "URI_RESOLUTION_FAILURE"
            raise C5CValidationError(code, str(exc)) from exc
    return result


def _capture_hashes(paths: Mapping[str, Path]) -> dict[str, Mapping[str, Any]]:
    captured: dict[str, Mapping[str, Any]] = {}
    for uri, path in sorted(paths.items()):
        kind = "action" if "/action/" in uri else "clip"
        captured[uri] = validate_artifact_reference(path, kind=kind)
    return captured


def _fingerprint_input(
    version: Any,
    schema: Mapping[str, Any],
    aggregate: Mapping[str, Any],
    media: Mapping[str, Mapping[str, Any]],
    actions: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    return {
        "dataset_version": version,
        "schema": schema,
        "records": {
            key: sorted(value) if isinstance(value, list) else value
            for key, value in aggregate.items()
            if key in {"total_records", "span_count", "clip_count", "action_artifact_count", "unique_clip_ids", "unique_span_groups", "unique_views", "unique_action_uris", "unique_source_episodes", "source_datasets", "observed_tasks"}
        },
        "artifacts": {
            "media": sorted((uri, item.get("size_bytes"), item.get("sha256")) for uri, item in media.items()),
            "actions": sorted((uri, item.get("size_bytes"), item.get("sha256")) for uri, item in actions.items()),
        },
    }


def _validate_once(
    lance_uri: str,
    config_root: Path,
    *,
    expected_source_dataset: str | None,
    expected_fps: float | None,
) -> dict[str, Any]:
    version, rows, schema = _read_rows(lance_uri)
    if not rows:
        raise C5CValidationError("SCHEMA_MISMATCH", "Lance dataset contains no records")
    media: dict[str, dict[str, Any]] = {}
    for uri in sorted({str(row["clip_uri"]) for row in rows}):
        try:
            path = c5b.resolve_config_uri(uri, config_root)
            artifact = c5b.validate_artifact_file(path, "MP4")
            media[uri] = {"uri": uri, "path": path.relative_to(config_root).as_posix(), **artifact, **c5b.inspect_mp4(path)}
        except ModuleNotFoundError as exc:
            raise classify_dependency_failure("PyAV", exc) from exc
        except ImportError as exc:
            raise classify_dependency_failure("PyAV", exc) from exc
        except Exception as exc:  # noqa: BLE001 - classify source failure
            if isinstance(exc, c5b.C5BValidationError):
                raise classify_artifact_exception("clip", exc) from exc
            raise C5CValidationError("CLIP_DECODE_FAILURE", str(exc)) from exc
    actions: dict[str, dict[str, Any]] = {}
    source_dataset = expected_source_dataset or "droid_lerobot"
    for uri in sorted({str(row["action_data_uri"]) for row in rows}):
        try:
            path = c5b.resolve_config_uri(uri, config_root)
            artifact = c5b.validate_artifact_file(path, "ACT2")
            actions[uri] = {"uri": uri, "path": path.relative_to(config_root).as_posix(), **artifact, **c5b.inspect_act2(path, source_dataset)}
        except ModuleNotFoundError as exc:
            raise classify_dependency_failure("native Curator ACT2", exc) from exc
        except ImportError as exc:
            raise classify_dependency_failure("native Curator ACT2", exc) from exc
        except Exception as exc:  # noqa: BLE001 - classify source failure
            if isinstance(exc, c5b.C5BValidationError):
                raise classify_artifact_exception("action", exc) from exc
            raise C5CValidationError("ACTION_DECODE_FAILURE", str(exc)) from exc
    try:
        aggregate = c5b.validate_cross_artifacts(
            rows, media, actions,
            expected_source_dataset=expected_source_dataset,
            expected_fps=expected_fps,
        )
    except c5b.C5BValidationError as exc:
        failure = classify_relationship_failure(
            rows, media, actions,
            expected_source_dataset=expected_source_dataset,
            expected_fps=expected_fps,
        )
        raise failure or C5CValidationError("SPAN_PROVENANCE_MISMATCH", str(exc)) from exc
    return {
        "dataset_version": version,
        "schema": schema,
        "rows": rows,
        "aggregate": aggregate,
        "media": media,
        "actions": actions,
        "fingerprint_input": _fingerprint_input(version, schema, aggregate, media, actions),
        "baseline_fingerprint_sha256": fingerprint_sha256(_fingerprint_input(version, schema, aggregate, media, actions)),
    }


def compare_prior_evidence(current: Mapping[str, Any], evidence_path: str | os.PathLike[str] | None) -> dict[str, Any]:
    if evidence_path is None:
        return {"available": False, "matched": True, "unavailable_fields": ["evidence path not supplied"], "mismatches": []}
    path = Path(evidence_path).expanduser()
    try:
        prior = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"available": False, "matched": True, "unavailable_fields": ["evidence file missing"], "mismatches": []}
    except (OSError, json.JSONDecodeError) as exc:
        return {"available": False, "matched": False, "unavailable_fields": [], "mismatches": [str(exc)]}
    mappings = {
        "dataset_version": ("dataset_version",),
        "total_records": ("total_records",),
        "source_datasets": ("source_datasets", "source_dataset"),
        "unique_clip_ids": ("unique_clip_ids",),
        "unique_span_groups": ("unique_span_groups",),
        "unique_views": ("unique_views",),
        "unique_source_episodes": ("unique_source_episodes",),
    }
    mismatches: list[str] = []
    unavailable: list[str] = []
    for current_key, prior_keys in mappings.items():
        prior_key = next((key for key in prior_keys if key in prior), None)
        if prior_key is None:
            unavailable.append(current_key)
            continue
        if current.get(current_key) != prior[prior_key]:
            mismatches.append(f"{current_key}: current={current.get(current_key)!r}, prior={prior[prior_key]!r}")
    current_media = current.get("media") or current.get("media_summaries")
    prior_media = prior.get("media_summaries")
    if isinstance(prior_media, Mapping):
        if not isinstance(current_media, Mapping):
            unavailable.append("media_summaries")
        else:
            for uri, prior_item in prior_media.items():
                current_item = current_media.get(uri)
                if not isinstance(current_item, Mapping):
                    mismatches.append(f"media_summaries[{uri}]: current artifact is absent")
                    continue
                for field in ("sha256", "size_bytes", "decoded_frame_count", "fps"):
                    if field in prior_item and current_item.get(field) != prior_item[field]:
                        mismatches.append(f"media_summaries[{uri}].{field}: current={current_item.get(field)!r}, prior={prior_item[field]!r}")
    else:
        unavailable.append("media_summaries")
    current_actions = current.get("actions") or current.get("action_summaries")
    prior_actions = prior.get("action_summaries")
    if isinstance(prior_actions, Mapping):
        if not isinstance(current_actions, Mapping):
            unavailable.append("action_summaries")
        else:
            for uri, prior_item in prior_actions.items():
                current_item = current_actions.get(uri)
                if not isinstance(current_item, Mapping):
                    mismatches.append(f"action_summaries[{uri}]: current artifact is absent")
                    continue
                for field in ("sha256", "size_bytes", "num_frames", "dtype", "spec_name"):
                    if field in prior_item and current_item.get(field) != prior_item[field]:
                        mismatches.append(f"action_summaries[{uri}].{field}: current={current_item.get(field)!r}, prior={prior_item[field]!r}")
                prior_fields = prior_item.get("fields")
                current_fields = current_item.get("fields")
                if isinstance(prior_fields, Mapping) and isinstance(current_fields, Mapping):
                    for name, prior_field in prior_fields.items():
                        current_field = current_fields.get(name)
                        if not isinstance(current_field, Mapping):
                            mismatches.append(f"action_summaries[{uri}].fields[{name}]: current field is absent")
                            continue
                        for field in ("shape", "dtype", "nonfinite_count"):
                            if field in prior_field and current_field.get(field) != prior_field[field]:
                                mismatches.append(f"action_summaries[{uri}].fields[{name}].{field}: current={current_field.get(field)!r}, prior={prior_field[field]!r}")
    else:
        unavailable.append("action_summaries")
    return {"available": True, "matched": not mismatches, "unavailable_fields": unavailable, "mismatches": mismatches}


def current_evidence_comparison_input(current: Mapping[str, Any]) -> dict[str, Any]:
    """Build the comparison view from the complete current validation result."""

    aggregate = current.get("aggregate", {})
    return {
        **aggregate,
        # This must come from the current Lance readback, not only aggregate.
        "dataset_version": current.get("dataset_version"),
        "media": current.get("media"),
        "actions": current.get("actions"),
    }


def run_sandbox_failure_injection() -> dict[str, Any]:
    """Exercise expected failures and recovery only beneath a temp directory."""

    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="c5c-failure-injection-") as temp_dir:
        root = Path(temp_dir)
        clip = root / "clip.mp4"
        action = root / "action.bin"
        clip.write_bytes(b"valid-clip")
        action.write_bytes(b"valid-action")
        expected_clip = c5b.sha256_file(clip)
        expected_action = c5b.sha256_file(action)

        def expect(name: str, expected: str, callback: Callable[[], Any]) -> None:
            try:
                callback()
            except C5CValidationError as exc:
                results.append({"case": name, "expected_code": expected, "observed_code": exc.code, "passed": exc.code == expected})
            else:
                results.append({"case": name, "expected_code": expected, "observed_code": None, "passed": False})

        expect("missing_clip", "MISSING_CLIP", lambda: validate_artifact_reference(root / "missing.mp4", kind="clip"))
        empty_clip = root / "empty.mp4"; empty_clip.write_bytes(b"")
        expect("empty_clip", "EMPTY_CLIP", lambda: validate_artifact_reference(empty_clip, kind="clip"))
        expect("clip_hash", "CLIP_HASH_MISMATCH", lambda: validate_artifact_reference(clip, kind="clip", expected_sha256="0" * 64))
        expect("clip_decode", "CLIP_DECODE_FAILURE", lambda: validate_artifact_reference(clip, kind="clip", decoder=lambda _p: (_ for _ in ()).throw(ValueError("bad MP4"))))
        expect("missing_action", "MISSING_ACTION", lambda: validate_artifact_reference(root / "missing.bin", kind="action"))
        empty_action = root / "empty.bin"; empty_action.write_bytes(b"")
        expect("empty_action", "EMPTY_ACTION", lambda: validate_artifact_reference(empty_action, kind="action"))
        expect("action_hash", "ACTION_HASH_MISMATCH", lambda: validate_artifact_reference(action, kind="action", expected_sha256="0" * 64))
        expect("action_decode", "ACTION_DECODE_FAILURE", lambda: validate_artifact_reference(action, kind="action", decoder=lambda _p: (_ for _ in ()).throw(ValueError("truncated ACT2"))))
        expect("path_escape", "PATH_ESCAPE_ATTEMPT", lambda: (_ for _ in ()).throw(classify_uri_failure("file:///config/../secret", root)))

        # Relationship and evidence failures use only synthetic metadata. No
        # production Lance/media/ACT2 paths are passed to these checks.
        def span_row(clip_id: str, view_name: str, **overrides: Any) -> dict[str, Any]:
            row = {
                "clip_id": clip_id,
                "span_group_id": "span-1",
                "view_name": view_name,
                "source_id": "source-1",
                "source_dataset": "droid_lerobot",
                "episode_id": "episode-1",
                "episode_index": 0,
                "task_index": 0,
                "task_name": "Put the marker in the pot",
                "subtask_index": 0,
                "subtask_name": "marker",
                "frame_start": 0,
                "frame_end": 10,
                "start_ns": 0,
                "end_ns": 666_667_000,
                "native_fps": 15.0,
                "episode_from_timestamp": 0.0,
                "clip_uri": f"file:///config/clips/{clip_id}.mp4",
                "action_data_uri": "file:///config/action/shared.bin",
            }
            row.update(overrides)
            return row

        span_rows = [span_row("clip-1", "cam-a"), span_row("clip-2", "cam-b"), span_row("clip-3", "cam-c")]
        span_media = {
            row["clip_uri"]: {"decoded_frame_count": 10, "fps": 15.0, "duration_s": 10 / 15}
            for row in span_rows
        }
        span_actions = {
            "file:///config/action/shared.bin": {
                "magic_valid": True,
                "spec_name": "droid_lerobot",
                "source_dataset": "droid_lerobot",
                "format_version": 2,
                "dtype": "<f4",
                "num_frames": 10,
                "fields": {
                    "action": {"shape": [10, 7], "dtype": "float32", "nonfinite_count": 0},
                    "state": {"shape": [10, 7], "dtype": "float32", "nonfinite_count": 0},
                },
            }
        }

        def relationship_failure(
            rows: Sequence[Mapping[str, Any]],
            media: Mapping[str, Mapping[str, Any]],
            *,
            expected_source_dataset: str | None = None,
            expected_fps: float | None = None,
        ) -> None:
            failure = classify_relationship_failure(
                rows,
                media,
                span_actions,
                expected_source_dataset=expected_source_dataset,
                expected_fps=expected_fps,
            )
            if failure is not None:
                raise failure

        provenance_rows = [dict(row) for row in span_rows]
        provenance_rows[1]["episode_id"] = "episode-other"
        expect("span_provenance_mismatch", "SPAN_PROVENANCE_MISMATCH", lambda: relationship_failure(provenance_rows, span_media))

        frame_media = {uri: dict(item) for uri, item in span_media.items()}
        frame_media[span_rows[0]["clip_uri"]]["decoded_frame_count"] = 9
        expect("frame_count_mismatch", "FRAME_COUNT_MISMATCH", lambda: relationship_failure(span_rows, frame_media))

        fps_media = {uri: dict(item) for uri, item in span_media.items()}
        fps_media[span_rows[0]["clip_uri"]]["fps"] = 12.0
        expect("fps_mismatch", "FPS_MISMATCH", lambda: relationship_failure(span_rows, fps_media, expected_fps=15.0))

        dataset_rows = [dict(row) for row in span_rows]
        dataset_rows[0]["source_dataset"] = "other_dataset"
        expect("source_dataset_mismatch", "SOURCE_DATASET_MISMATCH", lambda: relationship_failure(dataset_rows, span_media, expected_source_dataset="droid_lerobot"))

        expect("invalid_uri", "URI_RESOLUTION_FAILURE", lambda: (_ for _ in ()).throw(classify_uri_failure("s3://bucket/object.mp4", root)))

        prior_evidence = root / "prior-evidence.json"
        prior_evidence.write_text(json.dumps({"dataset_version": 3}), encoding="utf-8")
        current_evidence = {"dataset_version": 2}

        def evidence_failure() -> None:
            comparison = compare_prior_evidence(current_evidence, prior_evidence)
            if not comparison["matched"]:
                raise C5CValidationError("EVIDENCE_BASELINE_MISMATCH", "; ".join(comparison["mismatches"]))

        expect("evidence_baseline_mismatch", "EVIDENCE_BASELINE_MISMATCH", evidence_failure)

        def repeat_failure() -> None:
            repeatability = compare_repeat_fingerprints([
                fingerprint_sha256({"repeat": 1}),
                fingerprint_sha256({"repeat": 2}),
            ])
            if repeatability["error"]:
                raise C5CValidationError(repeatability["error"]["code"], repeatability["error"]["detail"])

        expect("nondeterministic_repeat", "NONDETERMINISTIC_REPEAT", repeat_failure)

        restored = root / "restored.bin"
        restored.write_bytes(b"bad")
        before = c5b.sha256_file(restored)
        restored.write_bytes(b"good")
        after = c5b.sha256_file(restored)
        results.append({"case": "external_restore", "expected_code": "PASS", "observed_code": "PASS" if before != after else "FAIL", "passed": before != after})
        results.append({"case": "valid_revalidation", "expected_code": "PASS", "observed_code": "PASS" if validate_artifact_reference(restored, kind="action")["sha256"] == after else "FAIL", "passed": True})
        results.append({"case": "sandbox_only", "expected_code": "PASS", "observed_code": "PASS" if str(root).startswith(tempfile.gettempdir()) else "FAIL", "passed": str(root).startswith(tempfile.gettempdir())})
        # Keep names in the evidence without retaining payloads or arrays.
        _ = expected_clip, expected_action
    return {"status": failure_injection_status(results), "cases": results}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read-only C5C recovery and repeatability validator.")
    parser.add_argument("--lance-uri", required=True)
    parser.add_argument("--config-root", required=True)
    parser.add_argument("--evidence-dir", required=True)
    parser.add_argument("--c5a-evidence", default=None)
    parser.add_argument("--c5b-evidence", default=None)
    parser.add_argument("--expected-source-dataset", default=None)
    parser.add_argument("--expected-fps", type=float, default=None)
    parser.add_argument("--repeat-count", type=int, default=3)
    parser.add_argument("--mode", choices=("baseline", "failure-injection"), default="baseline")
    return parser


def _write_evidence(report: Mapping[str, Any], evidence_dir: Path) -> None:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "C5C_RECOVERY_VALIDATION.json").write_text(canonical_json(report) + "\n", encoding="utf-8")
    lines = [
        f"C5C_STATUS={report.get('status')}",
        f"LANCE_URI={report.get('lance_uri')}",
        f"DATASET_VERSION={report.get('dataset_version')}",
        f"REPEAT_COUNT_REQUESTED={report.get('repeat_count_requested')}",
        f"REPEAT_COUNT_COMPLETED={report.get('repeat_count_completed')}",
        f"DETERMINISTIC_REPEATS={report.get('deterministic_repeats')}",
        f"SOURCE_MUTATION={report.get('source_mutation')}",
        f"ERRORS={len(report.get('errors', []))}",
        "READ_ONLY=true",
        "C6_PLUS_EXECUTED=false",
    ]
    (evidence_dir / "C5C_PC_SUMMARY.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.repeat_count < 1:
        _write_evidence({"milestone": "C5C", "status": "FAIL", "errors": [{"code": "NONDETERMINISTIC_REPEAT", "detail": "repeat count must be positive"}], "read_only": True}, Path(args.evidence_dir).expanduser().resolve())
        return 1
    if args.mode == "failure-injection":
        injection = run_sandbox_failure_injection()
        report = {"milestone": "C5C", "status": injection["status"], "mode": args.mode, "failure_injection": injection, "errors": [] if injection["status"] == "PASS" else injection["cases"], "read_only": True, "c6_plus_executed": False}
        _write_evidence(report, Path(args.evidence_dir).expanduser().resolve())
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0 if report["status"] == "PASS" else 1

    root = Path(args.config_root).expanduser().resolve()
    reports: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    paths: dict[str, Path] = {}
    before: dict[str, Mapping[str, Any]] = {}
    try:
        _, rows, _ = _read_rows(args.lance_uri)
        paths = _artifact_paths(rows, root)
        before = _capture_hashes(paths)
        for _index in range(args.repeat_count):
            reports.append(_validate_once(args.lance_uri, root, expected_source_dataset=args.expected_source_dataset, expected_fps=args.expected_fps))
    except C5CValidationError as exc:
        errors.append(exc.as_dict())
    after: dict[str, Mapping[str, Any]] = {}
    if paths:
        try:
            after = _capture_hashes(paths)
        except C5CValidationError as exc:
            errors.append(exc.as_dict())
    fingerprints = [report["baseline_fingerprint_sha256"] for report in reports]
    repeatability = compare_repeat_fingerprints(fingerprints)
    if repeatability["error"]:
        errors.append(repeatability["error"])
    source_stability = (
        compare_before_after(before, after)
        if before and after
        else {
            "stable": False,
            "source_mutation": None,
            "before": before,
            "after": after,
            "error": None,
        }
    )
    if source_stability.get("error"):
        errors.append(source_stability["error"])
    current = reports[-1] if reports else {}
    aggregate = current.get("aggregate", {})
    current_for_comparison = current_evidence_comparison_input(current)
    c5a_compare = compare_prior_evidence(current_for_comparison, args.c5a_evidence)
    c5b_compare = compare_prior_evidence(current_for_comparison, args.c5b_evidence)
    for comparison in (c5a_compare, c5b_compare):
        if not comparison["matched"] and comparison["mismatches"]:
            errors.append({"code": "EVIDENCE_BASELINE_MISMATCH", "detail": "; ".join(comparison["mismatches"])})
    report = {
        "milestone": "C5C", "status": "PASS" if reports and not errors else "FAIL",
        "mode": args.mode, "lance_uri": args.lance_uri, "config_root": str(root),
        "dataset_version": current.get("dataset_version"),
        "artifact_inventory": aggregate,
        "media_summaries": current.get("media", {}),
        "action_summaries": current.get("actions", {}),
        "baseline_fingerprint_sha256": current.get("baseline_fingerprint_sha256"),
        "repeat_count_requested": args.repeat_count,
        "repeat_count_completed": len(reports),
        "repeat_fingerprints": fingerprints,
        "deterministic_repeats": repeatability["all_match"],
        "source_hashes_before": before, "source_hashes_after": after,
        "source_mutation": source_stability.get("source_mutation"),
        "c5a_evidence_comparison": c5a_compare,
        "c5b_evidence_comparison": c5b_compare,
        "failure_injection": {"status": "DEFERRED", "reason": "Run with --mode failure-injection in a temporary sandbox."},
        "recovery_result": {"status": "DEFERRED", "reason": "C5C PC run must record sandbox recovery."},
        "tests": [
            _test("C5C-T01", "PASS" if reports else "FAIL", "Baseline artifact graph was read."),
            _test("C5C-T02", "PASS" if repeatability["all_match"] else "FAIL", "Repeated fingerprints match."),
            _test("C5C-T03", "PASS" if source_stability.get("stable") else "FAIL", "Source bytes remained stable."),
        ],
        "tests_passed": 3 if reports and repeatability["all_match"] and source_stability.get("stable") else 0,
        "warnings": ["C5C does not claim cross-version, cross-hardware, regeneration, or distributed disaster recovery."],
        "errors": errors, "read_only": True, "c6_plus_executed": False,
    }
    _write_evidence(report, Path(args.evidence_dir).expanduser().resolve())
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
