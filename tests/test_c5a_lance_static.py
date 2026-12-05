"""Lightweight C5A tests using fake Arrow/Lance-like metadata only."""

from __future__ import annotations

import contextlib
import io
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import validate_c5a_lance as c5a


SCHEMA = {
    "record_schema_version": "int32",
    "media_contract_version": "int32",
    "clip_id": "string",
    "span_group_id": "string",
    "view_name": "string",
    "source_id": "string",
    "source_dataset": "string",
    "episode_id": "string",
    "episode_index": "int32",
    "subtask_index": "int32",
    "subtask_name": "string",
    "task_index": "int32",
    "task_name": "string",
    "task_description": "large_string",
    "frame_start": "int32",
    "frame_end": "int32",
    "start_ns": "int64",
    "end_ns": "int64",
    "native_fps": "double",
    "episode_from_timestamp": "double",
    "clip_uri": "large_string",
    "action_data_uri": "large_string",
    "camera_motion_annotation": "large_string",
    "additional_native_field": "string",
}


def _row(clip_id: str, view_name: str, frame_start: int = 0) -> dict[str, object]:
    return {
        "record_schema_version": 4,
        "media_contract_version": 1,
        "clip_id": clip_id,
        "span_group_id": "span-1",
        "view_name": view_name,
        "source_id": "source-1",
        "source_dataset": "droid_lerobot",
        "episode_id": "episode-1",
        "episode_index": 0,
        "subtask_index": None,
        "subtask_name": None,
        "task_index": 0,
        "task_name": "Put the marker in the pot",
        "task_description": None,
        "frame_start": frame_start,
        "frame_end": frame_start + 10,
        "start_ns": frame_start * 1_000_000,
        "end_ns": (frame_start + 10) * 1_000_000,
        "native_fps": 15.0,
        "episode_from_timestamp": 0.0,
        "clip_uri": f"file:///clips/{clip_id}.mp4",
        "action_data_uri": "file:///actions/shared.bin",
        "camera_motion_annotation": None,
    }


ROWS = [
    _row("clip-1", "observation.images.exterior_image_1_left"),
    _row("clip-2", "observation.images.exterior_image_2_left"),
    _row("clip-3", "observation.images.wrist_image_left"),
]


class FakeTable:
    def __init__(self, rows):
        self.rows = rows

    def to_pylist(self):
        return list(self.rows)


class FakeDataset:
    version = 2

    def __init__(self, rows=ROWS, schema=SCHEMA):
        self.rows = rows
        self.schema = schema
        self.requested_columns = None

    def to_table(self, *, columns):
        self.requested_columns = list(columns)
        return FakeTable(self.rows)


class C5ALanceStaticTests(unittest.TestCase):
    def test_required_schema_field_detection(self):
        fields, tests, errors = c5a.validate_schema(SCHEMA)
        self.assertEqual(set(fields), set(SCHEMA))
        self.assertFalse(errors)
        self.assertTrue(any(test["id"] == "C5A-T06" and test["result"] == "PASS" for test in tests))

    def test_native_schema_types_are_accepted(self):
        _, tests, errors = c5a.validate_schema(SCHEMA)
        self.assertFalse(errors)
        self.assertTrue(any(test["id"] == "C5A-T07" and test["result"] == "PASS" for test in tests))

    def test_native_contract_version_values_are_accepted(self):
        _, tests, errors, _ = c5a.validate_records(ROWS)
        self.assertFalse(errors)
        self.assertTrue(any(test["id"] == "C5A-T22" and test["result"] == "PASS" for test in tests))
        self.assertTrue(any(test["id"] == "C5A-T23" and test["result"] == "PASS" for test in tests))

    def test_wrong_contract_version_values_are_rejected(self):
        rows = [_row("clip-1", "view-a")]
        rows[0]["record_schema_version"] = 3
        rows[0]["media_contract_version"] = 2
        _, tests, errors, _ = c5a.validate_records(rows)
        self.assertTrue(any(test["id"] == "C5A-T22" and test["result"] == "FAIL" for test in tests))
        self.assertTrue(any(test["id"] == "C5A-T23" and test["result"] == "FAIL" for test in tests))
        self.assertTrue(errors)

    def test_missing_required_field_detection(self):
        schema = dict(SCHEMA)
        del schema["action_data_uri"]
        _, _, errors = c5a.validate_schema(schema)
        self.assertTrue(any("action_data_uri" in error for error in errors))

    def test_duplicate_clip_id_detection(self):
        rows = [_row("same", "view-a"), _row("same", "view-b")]
        _, tests, errors, _ = c5a.validate_records(rows)
        self.assertTrue(any(test["id"] == "C5A-T11" and test["result"] == "FAIL" for test in tests))
        self.assertTrue(any("Duplicate clip_id" in error for error in errors))

    def test_valid_single_span_multiview_relationship_and_shared_action(self):
        aggregates, tests, errors, _ = c5a.validate_records(
            ROWS, expected_source_dataset="droid_lerobot", expected_fps=15.0
        )
        self.assertFalse(errors)
        self.assertEqual(aggregates["unique_span_group_count"], 1)
        self.assertEqual(aggregates["unique_view_count"], 3)
        self.assertEqual(aggregates["unique_action_uri_count"], 1)
        self.assertEqual(aggregates["records_per_span_group"], {"span-1": 3})
        self.assertTrue(all(test["result"] == "PASS" for test in tests))

    def test_camera_specific_fields_may_differ_within_one_span(self):
        rows = [dict(row) for row in ROWS]
        rows[0]["clip_id"], rows[1]["clip_id"], rows[2]["clip_id"] = "a", "b", "c"
        rows[0]["view_name"], rows[1]["view_name"], rows[2]["view_name"] = "view-a", "view-b", "view-c"
        rows[0]["clip_uri"], rows[1]["clip_uri"], rows[2]["clip_uri"] = "file:///a", "file:///b", "file:///c"
        _, tests, errors, _ = c5a.validate_records(rows)
        self.assertFalse(errors)
        self.assertTrue(any(test["id"] == "C5A-T20" and test["result"] == "PASS" for test in tests))

    def test_inconsistent_source_episode_within_span_is_rejected(self):
        rows = [dict(row) for row in ROWS]
        rows[1]["episode_id"] = "episode-2"
        _, tests, errors, _ = c5a.validate_records(rows)
        self.assertTrue(any(test["id"] == "C5A-T20" and test["result"] == "FAIL" for test in tests))
        self.assertTrue(errors)

    def test_inconsistent_frame_range_within_span_is_rejected(self):
        rows = [dict(row) for row in ROWS]
        rows[1]["frame_end"] = 11
        _, tests, errors, _ = c5a.validate_records(rows)
        self.assertTrue(any(test["id"] == "C5A-T20" and test["result"] == "FAIL" for test in tests))
        self.assertTrue(errors)

    def test_inconsistent_action_uri_within_span_is_rejected(self):
        rows = [dict(row) for row in ROWS]
        rows[2]["action_data_uri"] = "file:///actions/other.bin"
        _, tests, errors, _ = c5a.validate_records(rows)
        self.assertTrue(any(test["id"] == "C5A-T20" and test["result"] == "FAIL" for test in tests))
        self.assertTrue(errors)

    def test_invalid_provenance_is_rejected(self):
        rows = [_row("clip-1", "view-a")]
        rows[0]["source_dataset"] = ""
        _, _, errors, _ = c5a.validate_records(rows, expected_source_dataset="droid_lerobot")
        self.assertTrue(errors)

    def test_invalid_frame_ranges_and_fps_are_rejected(self):
        rows = [_row("clip-1", "view-a")]
        rows[0]["frame_end"] = rows[0]["frame_start"]
        rows[0]["native_fps"] = 0
        _, tests, errors, _ = c5a.validate_records(rows)
        self.assertTrue(any(test["id"] == "C5A-T12" and test["result"] == "FAIL" for test in tests))
        self.assertTrue(any(test["id"] == "C5A-T13" and test["result"] == "FAIL" for test in tests))
        self.assertTrue(errors)

    def test_episode_from_timestamp_accepts_zero_fractional_and_integral_float(self):
        for value in (0.0, 1.25, 2.0):
            rows = [_row("clip-1", "view-a")]
            rows[0]["episode_from_timestamp"] = value
            _, tests, errors, _ = c5a.validate_records(rows)
            self.assertFalse(errors, value)
            self.assertTrue(any(test["id"] == "C5A-T16" and test["result"] == "PASS" for test in tests))

    def test_episode_from_timestamp_rejects_null_nan_infinities_and_nonnumeric(self):
        for value in (None, math.nan, math.inf, -math.inf, "1.25", 2):
            rows = [_row("clip-1", "view-a")]
            rows[0]["episode_from_timestamp"] = value
            _, tests, errors, _ = c5a.validate_records(rows)
            self.assertTrue(any(test["id"] == "C5A-T16" and test["result"] == "FAIL" for test in tests), value)
            self.assertTrue(errors)

    def test_null_optional_fields_are_permitted(self):
        rows = [_row("clip-1", "view-a")]
        rows[0]["task_description"] = None
        rows[0]["subtask_name"] = None
        rows[0]["camera_motion_annotation"] = None
        _, _, errors, _ = c5a.validate_records(rows)
        self.assertFalse(errors)

    def test_schema_type_contract_is_checked(self):
        schema = dict(SCHEMA)
        schema["native_fps"] = "string"
        _, tests, errors = c5a.validate_schema(schema)
        self.assertTrue(any(test["id"] == "C5A-T07" and test["result"] == "FAIL" for test in tests))
        self.assertTrue(errors)

    def test_nominal_timing_is_recorded_without_measured_claim(self):
        aggregates, _, errors, warnings = c5a.validate_records(ROWS)
        self.assertFalse(errors)
        self.assertIn("nominal", aggregates["timing_provenance"])
        self.assertTrue(any("measured timestamp accuracy" in warning for warning in warnings))

    def test_fake_dataset_reads_only_required_metadata_columns(self):
        dataset = FakeDataset()
        report = c5a.validate_dataset(dataset, lance_uri="/fixture/clips.lance", expected_rows=3)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(dataset.requested_columns, list(c5a.REQUIRED_FIELDS))
        self.assertTrue(report["read_only"])
        self.assertEqual(report["dataset_version"], 2)

    def test_evidence_structure_is_deterministic_and_payload_free(self):
        report = c5a.validate_dataset(FakeDataset(), lance_uri="/fixture/clips.lance", expected_rows=3)
        encoded = json.dumps(report, sort_keys=True)
        self.assertEqual(encoded, json.dumps(report, sort_keys=True))
        self.assertIn("schema", report)
        self.assertIn("c5b_checks_deferred", report)
        self.assertNotIn("pixels", encoded.lower())
        self.assertNotIn("binary_payload", encoded.lower())

    def test_cli_arguments_are_explicit(self):
        args = c5a._parser().parse_args(
            ["--lance-uri", "/fixture/clips.lance", "--evidence-dir", "/fixture/evidence", "--expected-rows", "3", "--expected-source-dataset", "droid_lerobot", "--expected-fps", "15"]
        )
        self.assertEqual(args.expected_rows, 3)
        self.assertEqual(args.expected_source_dataset, "droid_lerobot")
        self.assertEqual(args.expected_fps, 15.0)

    def test_nonzero_exit_on_validation_failure(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with mock.patch.object(c5a, "_open_lance_dataset", return_value=FakeDataset(rows=[])):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    code = c5a.main(["--lance-uri", "/fixture/clips.lance", "--evidence-dir", temp_dir, "--expected-rows", "3"])
            self.assertNotEqual(code, 0)
            evidence = json.loads((Path(temp_dir) / "C5A_LANCE_VALIDATION.json").read_text(encoding="utf-8"))
            self.assertEqual(evidence["status"], "FAIL")

    def test_read_only_and_c5_scope_boundaries(self):
        source = Path(c5a.__file__).read_text(encoding="utf-8").lower()
        self.assertNotIn("lance.write", source)
        self.assertNotIn(".insert(", source)
        self.assertNotIn(".delete(", source)
        self.assertNotIn(".update(", source)
        self.assertNotIn(".merge(", source)
        self.assertNotIn("decode(", source)
        self.assertNotIn("c5c", source)
        self.assertIn("c5b_checks_deferred", source)


if __name__ == "__main__":
    unittest.main()
