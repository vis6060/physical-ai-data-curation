"""Static C6 tests using synthetic Lance-like rows and temporary evidence only."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from scripts import run_c6_ray_quality as c6


def _row(clip: str = "clip-1", view: str = "cam-a", **overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "record_schema_version": 4,
        "media_contract_version": 1,
        "clip_id": clip,
        "span_group_id": "span-1",
        "view_name": view,
        "source_id": "source-1",
        "source_dataset": "droid_lerobot",
        "episode_id": "episode-1",
        "episode_index": 0,
        "subtask_index": 0,
        "subtask_name": "marker",
        "task_index": 0,
        "task_name": "Put the marker in the pot",
        "task_description": None,
        "camera_motion_annotation": None,
        "frame_start": 0,
        "frame_end": 10,
        "start_ns": 0,
        "end_ns": 666_667_000,
        "native_fps": 15.0,
        "episode_from_timestamp": 0.0,
        "clip_uri": f"file:///config/clips/{clip}.mp4",
        "action_data_uri": "file:///config/action/shared.bin",
    }
    row.update(overrides)
    return row


class C6RayQualityStaticTests(unittest.TestCase):
    def test_valid_record_passes(self):
        result = c6.validate_record(_row(), 0)
        self.assertEqual(result["terminal_status"], "PASS")
        self.assertEqual(result["derived_frame_count"], 10)

    def test_all_c6_fields_survive_projection(self):
        projected = c6.project_lance_record(_row(), 7)
        self.assertEqual(set(c6.C6_INPUT_FIELDS), set(projected) - {"_c6_input_ordinal"})
        self.assertEqual(projected["record_schema_version"], 4)
        self.assertEqual(projected["media_contract_version"], 1)
        self.assertEqual(projected["source_id"], "source-1")
        self.assertEqual(projected["subtask_index"], 0)
        self.assertEqual(projected["subtask_name"], "marker")
        self.assertEqual(projected["task_index"], 0)
        self.assertEqual(projected["episode_from_timestamp"], 0.0)
        self.assertEqual(projected["_c6_input_ordinal"], 7)

    def test_all_c6_fields_survive_ray_record_construction(self):
        ray_rows = c6.build_ray_records([c6.project_lance_record(_row(), 3)])
        self.assertEqual(set(c6.C6_INPUT_FIELDS), set(ray_rows[0]) - {"_c6_input_ordinal"})
        self.assertEqual(ray_rows[0]["source_id"], "source-1")
        self.assertEqual(ray_rows[0]["episode_from_timestamp"], 0.0)
        self.assertEqual(ray_rows[0]["_c6_input_ordinal"], 3)

    def test_projection_preserves_fractional_episode_timestamp(self):
        projected = c6.project_lance_record(_row(episode_from_timestamp=1.25))
        self.assertEqual(projected["episode_from_timestamp"], 1.25)
        self.assertIsInstance(projected["episode_from_timestamp"], float)

    def test_nullable_c5_fields_are_preserved_and_allowed(self):
        projected = c6.project_lance_record(_row(task_description=None, camera_motion_annotation=None))
        result = c6.validate_record(projected, 0)
        self.assertIsNone(projected["task_description"])
        self.assertIsNone(projected["camera_motion_annotation"])
        self.assertEqual(result["terminal_status"], "PASS")

    def test_source_column_absence_fails_before_ray(self):
        columns = set(c6.C6_INPUT_FIELDS) - {"source_id"}
        with self.assertRaises(c6.C6ValidationError) as context:
            c6.assert_source_columns(columns)
        self.assertEqual(context.exception.code, "LANCE_READ_FAILURE")

    def test_projection_omission_is_runtime_failure_not_quality_missingness(self):
        row = _row(); del row["source_id"]
        with self.assertRaises(c6.C6ValidationError) as context:
            c6.project_lance_record(row)
        self.assertEqual(context.exception.code, "LANCE_READ_FAILURE")
        quality = c6.validate_record(_row(), 0)
        self.assertNotIn("MISSING_REQUIRED_FIELD", {item["code"] for item in quality["reason_codes"]})

    def test_version_fields_are_not_defaulted(self):
        row = _row(); del row["record_schema_version"]
        with self.assertRaises(c6.C6ValidationError):
            c6.project_lance_record(row)
        invalid = c6.validate_record(_row(record_schema_version=3, media_contract_version=2), 0)
        codes = {item["code"] for item in invalid["reason_codes"]}
        self.assertIn("INVALID_RECORD_SCHEMA_VERSION", codes)
        self.assertIn("INVALID_MEDIA_CONTRACT_VERSION", codes)

    def test_missing_required_field_detected(self):
        row = _row(); del row["task_name"]
        self.assertIn("MISSING_REQUIRED_FIELD", {x["code"] for x in c6.validate_record(row, 0)["reason_codes"]})

    def test_null_required_field_detected(self):
        result = c6.validate_record(_row(source_dataset=None), 0)
        self.assertIn("NULL_REQUIRED_FIELD", {x["code"] for x in result["reason_codes"]})

    def test_empty_required_field_detected(self):
        result = c6.validate_record(_row(task_name=""), 0)
        self.assertIn("EMPTY_REQUIRED_FIELD", {x["code"] for x in result["reason_codes"]})

    def test_duplicate_clip_ids_detected(self):
        rows = [_row(), _row(view="cam-b")]
        context = c6.build_quality_context(rows)
        self.assertEqual({"clip-1"}, context["duplicate_clip_ids"])
        self.assertIn("DUPLICATE_CLIP_ID", {x["code"] for x in c6.validate_record(rows[0], 0, context=context)["reason_codes"]})

    def test_shared_span_group_across_views_is_accepted(self):
        rows = [_row(), _row("clip-2", "cam-b")]
        results = [c6.validate_record(row, i, context=c6.build_quality_context(rows)) for i, row in enumerate(rows)]
        self.assertTrue(all(result["terminal_status"] == "PASS" for result in results))

    def test_shared_action_uri_across_views_is_accepted(self):
        rows = [_row(), _row("clip-2", "cam-b")]
        self.assertEqual(len({row["action_data_uri"] for row in rows}), 1)
        self.assertFalse(any(item["code"] == "SPAN_PROVENANCE_MISMATCH" for item in c6.validate_record(rows[1], 1, context=c6.build_quality_context(rows))["reason_codes"]))

    def test_invalid_frame_start_detected(self):
        result = c6.validate_record(_row(frame_start=-1), 0)
        self.assertIn("INVALID_FRAME_RANGE", {x["code"] for x in result["reason_codes"]})

    def test_frame_end_not_after_start_detected(self):
        result = c6.validate_record(_row(frame_end=0), 0)
        self.assertIn("INVALID_FRAME_RANGE", {x["code"] for x in result["reason_codes"]})

    def test_invalid_fps_detected(self):
        result = c6.validate_record(_row(native_fps=0), 0)
        self.assertIn("INVALID_FPS", {x["code"] for x in result["reason_codes"]})

    def test_invalid_time_range_detected(self):
        result = c6.validate_record(_row(end_ns=0), 0)
        self.assertIn("INVALID_TIME_RANGE", {x["code"] for x in result["reason_codes"]})

    def test_invalid_episode_timestamp_detected(self):
        result = c6.validate_record(_row(episode_from_timestamp=float("nan")), 0)
        self.assertIn("INVALID_EPISODE_TIMESTAMP", {x["code"] for x in result["reason_codes"]})

    def test_duration_below_threshold_warns(self):
        result = c6.validate_record(_row(), 0, min_duration_s=1.0)
        self.assertEqual(result["terminal_status"], "WARN")
        self.assertEqual(result["warnings"][0]["code"], "DURATION_BELOW_THRESHOLD")

    def test_duration_above_threshold_warns(self):
        result = c6.validate_record(_row(), 0, max_duration_s=0.5)
        self.assertEqual(result["terminal_status"], "WARN")
        self.assertEqual(result["warnings"][0]["code"], "DURATION_ABOVE_THRESHOLD")

    def test_provisional_threshold_is_labeled(self):
        thresholds = c6._thresholds(1.0, 2.0)
        self.assertEqual(thresholds["min_duration_s"]["classification"], "PROVISIONAL")

    def test_deferred_threshold_is_not_validated(self):
        thresholds = c6._thresholds(None, None)
        self.assertEqual(thresholds["min_duration_s"]["classification"], "DEFERRED")
        self.assertEqual(thresholds["max_duration_s"]["classification"], "DEFERRED")

    def test_malformed_uri_detected(self):
        result = c6.validate_record(_row(clip_uri="not-a-uri"), 0)
        self.assertIn("INVALID_URI", {x["code"] for x in result["reason_codes"]})

    def test_unsupported_uri_detected(self):
        result = c6.validate_record(_row(clip_uri="s3://bucket/clip.mp4"), 0)
        self.assertIn("INVALID_URI", {x["code"] for x in result["reason_codes"]})

    def test_path_escape_detected(self):
        result = c6.validate_record(_row(clip_uri="file:///config/../secret.mp4"), 0)
        self.assertIn("PATH_ESCAPE_ATTEMPT", {x["code"] for x in result["reason_codes"]})

    def test_missing_artifact_reference_detected(self):
        with tempfile.TemporaryDirectory() as root:
            result = c6.validate_record(_row(), 0, config_root=Path(root))
        self.assertIn("MISSING_ARTIFACT_REFERENCE", {x["code"] for x in result["reason_codes"]})

    def test_valid_multiview_provenance_accepted(self):
        rows = [_row(), _row("clip-2", "cam-b"), _row("clip-3", "cam-c")]
        context = c6.build_quality_context(rows)
        self.assertTrue(all(not fields for fields in context["span_inconsistent_fields"].values()))
        self.assertTrue(all(c6.validate_record(row, i, context=context)["provenance_status"] == "PASS" for i, row in enumerate(rows)))

    def test_span_provenance_mismatch_detected(self):
        rows = [_row(), _row("clip-2", "cam-b", episode_id="other")]
        context = c6.build_quality_context(rows)
        result = c6.validate_record(rows[0], 0, context=context)
        self.assertIn("SPAN_PROVENANCE_MISMATCH", {x["code"] for x in result["reason_codes"]})

    def test_source_dataset_mismatch_detected(self):
        result = c6.validate_record(_row(source_dataset="other"), 0, expected_source_dataset="droid_lerobot")
        self.assertIn("SOURCE_DATASET_MISMATCH", {x["code"] for x in result["reason_codes"]})

    def test_task_distribution(self):
        rows = [_row(), _row("clip-2", "cam-b", task_name="Other")]
        metrics = c6.aggregate_quality(rows, [c6.validate_record(row, i, context=c6.build_quality_context(rows)) for i, row in enumerate(rows)])
        self.assertEqual(metrics["task_distribution"], {"Other": 1, "Put the marker in the pot": 1})

    def test_view_distribution(self):
        rows = [_row(), _row("clip-2", "cam-b")]
        metrics = c6.aggregate_quality(rows, [c6.validate_record(row, i, context=c6.build_quality_context(rows)) for i, row in enumerate(rows)])
        self.assertEqual(metrics["view_distribution"], {"cam-a": 1, "cam-b": 1})

    def test_missing_field_counts(self):
        row = _row(); del row["task_name"]
        metrics = c6.aggregate_quality([row], [c6.validate_record(row, 0)])
        self.assertEqual(metrics["missing_field_counts"]["task_name"], 1)

    def test_completeness_percentage(self):
        rows = [_row(), _row("clip-2", "cam-b")]
        results = [c6.validate_record(row, i, context=c6.build_quality_context(rows)) for i, row in enumerate(rows)]
        self.assertEqual(c6.aggregate_quality(rows, results)["completeness_percentage"], 100.0)

    def test_all_terminal_status_counts_are_supported(self):
        rows = [_row() for _ in range(5)]
        results = [
            c6.validate_record(rows[0], 0),
            c6.validate_record(rows[1], 1, min_duration_s=1.0),
            c6.validate_record(rows[2], 2, skip_reason="not evaluated"),
            c6.validate_record(rows[3], 3, quarantine_on_failure=True, expected_source_dataset="other"),
            c6.validate_record(rows[4], 4, expected_source_dataset="other"),
        ]
        counts = c6.aggregate_quality(rows, results)["status_counts"]
        self.assertEqual(counts, {"PASS": 1, "WARN": 1, "FAIL": 1, "QUARANTINED": 1, "SKIPPED": 1})

    def test_skipped_requires_reason(self):
        with self.assertRaises(ValueError):
            c6.validate_record(_row(), 0, skip_reason="")

    def test_skipped_does_not_count_as_pass(self):
        result = c6.validate_record(_row(), 0, skip_reason="deferred")
        self.assertEqual(result["terminal_status"], "SKIPPED")
        self.assertNotEqual(result["terminal_status"], "PASS")

    def test_every_record_receives_one_terminal_status(self):
        rows = [_row(), _row("clip-2", "cam-b")]
        results = [c6.validate_record(row, i, context=c6.build_quality_context(rows)) for i, row in enumerate(rows)]
        self.assertEqual(len(results), len(rows))
        self.assertTrue(all(result["terminal_status"] in {"PASS", "WARN", "FAIL", "QUARANTINED", "SKIPPED"} for result in results))

    def test_reconciliation_passes(self):
        rows = [_row(), _row("clip-2", "cam-b")]
        results = [c6.validate_record(row, i, context=c6.build_quality_context(rows)) for i, row in enumerate(rows)]
        metrics = c6.aggregate_quality(rows, results)
        self.assertEqual(metrics["reconciliation_delta"], 0)
        self.assertEqual(c6.determine_dataset_status(metrics), "PASS")

    def test_reconciliation_delta_detected(self):
        metrics = c6.aggregate_quality([_row()], [])
        self.assertEqual(metrics["reconciliation_delta"], 1)
        self.assertEqual(c6.determine_dataset_status(metrics), "FAIL")

    def test_ray_task_failure_is_explicit(self):
        result = c6.make_ray_task_failure_result(_row(), 0, "synthetic task error")
        self.assertEqual(result["terminal_status"], "FAIL")
        self.assertEqual(result["reason_codes"][0]["code"], "RAY_TASK_FAILURE")

    def test_empty_dataset_is_safe(self):
        metrics = c6.aggregate_quality([], [])
        self.assertEqual(metrics["input_records"], 0)
        self.assertIsNone(metrics["completeness_percentage"])
        self.assertEqual(metrics["reconciliation_delta"], 0)
        self.assertEqual(c6.determine_dataset_status(metrics), "PASS")

    def test_output_ordering_is_deterministic(self):
        rows = [_row("clip-z", "cam-z"), _row("clip-a", "cam-a")]
        context = c6.build_quality_context(rows)
        results = sorted([c6.validate_record(row, i, context=context) for i, row in enumerate(rows)], key=lambda x: str(x["clip_id"]))
        self.assertEqual([result["clip_id"] for result in results], ["clip-a", "clip-z"])

    def test_evidence_structure_is_deterministic(self):
        value = {"b": 2, "a": [1, 2]}
        self.assertEqual(c6.canonical_json(value), c6.canonical_json(value))

    def test_jsonl_has_one_result_per_input(self):
        rows = [_row(), _row("clip-2", "cam-b")]
        results = [c6.validate_record(row, i, context=c6.build_quality_context(rows)) for i, row in enumerate(rows)]
        report = {"milestone": "C6", "status": "PASS", "metrics": c6.aggregate_quality(rows, results)}
        with tempfile.TemporaryDirectory() as root:
            c6._write_evidence(report, results, Path(root))
            lines = (Path(root) / "C6_RAY_RECORD_RESULTS.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), len(rows))

    def test_raw_media_payloads_absent(self):
        result = c6.validate_record(_row(), 0)
        encoded = json.dumps(result).lower()
        self.assertNotIn("pixel", encoded)
        self.assertNotIn("raw_bytes", encoded)

    def test_raw_act2_arrays_absent(self):
        report = {"metrics": c6.aggregate_quality([_row()], [c6.validate_record(_row(), 0)])}
        encoded = json.dumps(report).lower()
        self.assertNotIn("action_array", encoded)
        self.assertNotIn("state_array", encoded)

    def test_source_artifacts_are_not_modified_by_uri_check(self):
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root); artifact = root_path / "clips" / "clip-1.mp4"
            artifact.parent.mkdir(); artifact.write_bytes(b"fixture")
            before = artifact.read_bytes()
            result = c6._check_uri("file:///config/clips/clip-1.mp4", root_path)
            self.assertEqual(result[0], "PASS")
            self.assertEqual(artifact.read_bytes(), before)

    def test_no_lance_write_operation(self):
        source = Path(c6.__file__).read_text(encoding="utf-8").lower()
        self.assertNotIn("lance.write", source)
        self.assertNotIn("dataset.write", source)

    def test_c7_plus_remains_unimplemented(self):
        source = Path(c6.__file__).read_text(encoding="utf-8").lower()
        self.assertNotIn("ray.train", source)
        self.assertNotIn("embedding", source)
        self.assertIn("c7_plus_executed", source)

    def test_ray_data_execution_path_is_present(self):
        source = Path(c6.__file__).read_text(encoding="utf-8")
        self.assertIn("ray.data.from_items", source)
        self.assertIn("ray.init", source)

    def test_cli_arguments_are_available(self):
        args = c6._parser().parse_args(["--lance-uri", "x", "--config-root", "r", "--evidence-dir", "e", "--max-workers", "2"])
        self.assertEqual(args.max_workers, 2)
        self.assertFalse(hasattr(args, "local_mode"))

    def test_ray_init_does_not_use_obsolete_local_mode(self):
        source = Path(c6.__file__).read_text(encoding="utf-8")
        self.assertNotIn("local_mode", source)

    def test_fail_on_warn_changes_dataset_status(self):
        rows = [_row()]
        results = [c6.validate_record(rows[0], 0, min_duration_s=1.0)]
        metrics = c6.aggregate_quality(rows, results)
        self.assertEqual(c6.determine_dataset_status(metrics), "WARN")
        self.assertEqual(c6.determine_dataset_status(metrics, fail_on_warn=True), "FAIL")

    def test_nonzero_exit_on_dataset_failure(self):
        bad = _row(frame_end=0)
        with tempfile.TemporaryDirectory() as root:
            with mock.patch.object(c6, "read_lance_metadata", return_value=(2, [bad], {})), \
                 mock.patch.object(c6, "execute_ray_quality", return_value=([c6.validate_record(bad, 0)], "ray_data")), \
                 mock.patch.object(c6.importlib, "import_module", return_value=SimpleNamespace(__version__="2.0")):
                code = c6.main(["--lance-uri", "fixture", "--config-root", root, "--evidence-dir", root])
        self.assertNotEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
