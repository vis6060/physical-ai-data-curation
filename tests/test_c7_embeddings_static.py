"""Static C7 tests using synthetic rows; no Lance, Ray, models, or media."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from scripts import c7_embeddings_common as c7
from scripts import prepare_c7_workspace as prep
from scripts import validate_c7_embeddings as validator


def _vector(value: float = 1.0) -> list[float]:
    return [value] + [0.0] * (c7.EXPECTED_DIMENSION - 1)


def _row(clip: str = "clip-1", view: str = "camera-a") -> dict[str, object]:
    row = {field: f"{field}-value" for field in c7.BASE_FIELDS}
    row.update(
        {
            "record_schema_version": 4,
            "media_contract_version": 1,
            "clip_id": clip,
            "span_group_id": "span-1",
            "view_name": view,
            "source_dataset": "droid_lerobot",
            "episode_index": 0,
            "subtask_index": 0,
            "task_index": 0,
            "frame_start": 0,
            "frame_end": 166,
            "start_ns": 0,
            "end_ns": 11_066_666_667,
            "native_fps": 15.0,
            "episode_from_timestamp": 0.0,
            c7.TEXT_VECTOR_FIELD: _vector(),
            c7.TEXT_SUBTASK_VECTOR_FIELD: _vector(),
            c7.TEXT_MODEL_FIELD: "native-text-id",
            c7.IMAGE_VECTOR_FIELD: _vector(),
            c7.IMAGE_MODEL_FIELD: "native-image-id",
        }
    )
    return row


def _schema(include_text: bool = True, include_image: bool = True, action: bool = False) -> dict[str, str]:
    schema: dict[str, str] = {field: "string" for field in c7.BASE_FIELDS}
    if include_text:
        schema.update(
            {
                c7.TEXT_VECTOR_FIELD: "fixed_size_list<item: float>[384]",
                c7.TEXT_SUBTASK_VECTOR_FIELD: "fixed_size_list<item: float>[384]",
                c7.TEXT_MODEL_FIELD: "string",
            }
        )
    if include_image:
        schema.update(
            {
                c7.IMAGE_VECTOR_FIELD: "fixed_size_list<item: float>[384]",
                c7.IMAGE_MODEL_FIELD: "string",
            }
        )
    if action:
        schema[c7.ACTION_VECTOR_FIELD] = "fixed_size_list<item: float>[97]"
    return schema


def _baseline(rows: list[dict[str, object]]) -> dict[str, object]:
    return {
        "base_fingerprint_sha256": c7.base_fingerprint(rows),
        "destination_row_count": len(rows),
        "clip_ids": sorted(row["clip_id"] for row in rows),
        "span_group_ids": sorted(row["span_group_id"] for row in rows),
        "views": sorted(row["view_name"] for row in rows),
        "row_identities": [list(item) for item in c7.row_identity(rows)],
        "base_fields": list(c7.BASE_FIELDS),
    }


class C7EmbeddingsStaticTests(unittest.TestCase):
    def test_source_lance_cannot_equal_destination(self):
        with tempfile.TemporaryDirectory() as root:
            source = Path(root) / "same.lance"
            source.mkdir()
            with self.assertRaises(ValueError):
                prep.validate_paths(source, source)

    def test_existing_destination_is_refused(self):
        with tempfile.TemporaryDirectory() as root:
            source = Path(root) / "source.lance"; source.mkdir()
            destination = Path(root) / "destination.lance"; destination.mkdir()
            with self.assertRaises(FileExistsError):
                prep.validate_paths(source, destination)

    def test_preparation_does_not_overwrite_source(self):
        with tempfile.TemporaryDirectory() as root:
            source = Path(root) / "source.lance"; source.mkdir()
            marker = source / "marker"; marker.write_bytes(b"source")
            before = marker.read_bytes()
            prep.validate_paths(source, Path(root) / "destination.lance")
            self.assertEqual(marker.read_bytes(), before)

    def test_baseline_fingerprint_is_deterministic(self):
        rows = [_row(), _row("clip-2", "camera-b")]
        self.assertEqual(c7.base_fingerprint(rows), c7.base_fingerprint(list(reversed(rows))))

    def test_embedding_columns_are_excluded_from_base_fingerprint(self):
        row = _row(); original = c7.base_fingerprint([row])
        row[c7.TEXT_VECTOR_FIELD] = _vector(2.0)
        self.assertEqual(original, c7.base_fingerprint([row]))

    def test_changed_base_value_changes_fingerprint(self):
        row = _row(); original = c7.base_fingerprint([row])
        row["task_name"] = "changed"
        self.assertNotEqual(original, c7.base_fingerprint([row]))

    def test_row_count_mismatch_detected(self):
        rows = [_row()]
        report = validator.validate_embedding_data(rows, _schema(), _baseline([_row(), _row("clip-2", "camera-b")]), expected_rows=2)
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(any("row count" in error for error in report["errors"]))

    def test_clip_id_mismatch_detected(self):
        baseline_rows = [_row(), _row("clip-2", "camera-b")]
        rows = [_row("changed"), _row("clip-2", "camera-b")]
        report = validator.validate_embedding_data(rows, _schema(), _baseline(baseline_rows))
        self.assertFalse(report["row_alignment"])

    def test_expected_text_group_recognized(self):
        report = validator.validate_embedding_data([_row()], _schema(), _baseline([_row()]))
        self.assertTrue(report["checks"]["text_schema"])

    def test_pyarrow_style_schema_names_and_field_enumeration(self):
        class Field:
            def __init__(self, name: str, type_name: str):
                self.name = name
                self.type = type_name

        class ArrowLikeSchema:
            type_map = {
                c7.TEXT_VECTOR_FIELD: "fixed_size_list<item: float>[384]",
                c7.TEXT_SUBTASK_VECTOR_FIELD: "fixed_size_list<item: float>[384]",
                c7.TEXT_MODEL_FIELD: "string",
                c7.IMAGE_VECTOR_FIELD: "fixed_size_list<item: float>[384]",
                c7.IMAGE_MODEL_FIELD: "string",
            }
            names = list(type_map)

            def field(self, name: str):
                return Field(name, self.type_map[name])

        types = c7.schema_types(ArrowLikeSchema())
        self.assertEqual(types[c7.TEXT_VECTOR_FIELD], "fixed_size_list<item: float>[384]")
        self.assertEqual(types[c7.TEXT_SUBTASK_VECTOR_FIELD], "fixed_size_list<item: float>[384]")
        self.assertEqual(types[c7.TEXT_MODEL_FIELD], "string")
        self.assertEqual(types[c7.IMAGE_VECTOR_FIELD], "fixed_size_list<item: float>[384]")
        self.assertEqual(types[c7.IMAGE_MODEL_FIELD], "string")

    def test_validator_reads_schema_and_rows_through_lance_style_api(self):
        rows = [_row()]
        baseline = _baseline(rows)

        class Field:
            def __init__(self, name: str, type_name: str):
                self.name = name
                self.type = type_name

        class ArrowLikeSchema:
            def __init__(self):
                self._types = _schema()
                self.names = list(self._types)

            def field(self, name: str):
                return Field(name, self._types[name])

        class Table:
            def to_pylist(self):
                return rows

        class Dataset:
            schema = ArrowLikeSchema()
            version = 5

            def to_table(self, columns):
                self.columns = columns
                return Table()

        with tempfile.TemporaryDirectory() as root:
            baseline_path = Path(root) / "baseline.json"
            baseline_path.write_text(json.dumps(baseline), encoding="utf-8")
            with mock.patch.object(validator, "_open_dataset", return_value=Dataset()):
                code = validator.main([
                    "--lance-uri", "fixture",
                    "--baseline-evidence", str(baseline_path),
                    "--evidence-dir", root,
                    "--expected-rows", "1",
                ])
            report = json.loads((Path(root) / "C7_EMBEDDING_VALIDATION.json").read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["schema"][c7.IMAGE_VECTOR_FIELD]["dimension"], 384)
        self.assertEqual(report["text"]["task"]["null_rows"], 0)

    def test_empty_schema_is_not_silently_accepted(self):
        report = validator.validate_embedding_data([_row()], {}, _baseline([_row()]))
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(report["errors"])

    def test_schema_api_failure_is_classified(self):
        with self.assertRaises(c7.SchemaReadError):
            c7.schema_types(object())

    def test_validator_schema_api_failure_uses_lance_schema_error_code(self):
        with tempfile.TemporaryDirectory() as root:
            baseline = Path(root) / "baseline.json"; baseline.write_text("{}", encoding="utf-8")
            with mock.patch.object(validator, "_open_dataset", return_value=SimpleNamespace(schema=object())):
                code = validator.main([
                    "--lance-uri", "fixture",
                    "--baseline-evidence", str(baseline),
                    "--evidence-dir", root,
                ])
            report = json.loads((Path(root) / "C7_EMBEDDING_VALIDATION.json").read_text(encoding="utf-8"))
        self.assertNotEqual(code, 0)
        self.assertEqual(report["errors"][0]["code"], "LANCE_SCHEMA_READ_FAILURE")

    def test_missing_text_group_detected(self):
        report = validator.validate_embedding_data([_row()], _schema(include_text=False), _baseline([_row()]))
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(any("embedding_text_task" in error for error in report["errors"]))

    def test_expected_image_group_recognized(self):
        report = validator.validate_embedding_data([_row()], _schema(), _baseline([_row()]))
        self.assertTrue(report["checks"]["image_schema"])

    def test_missing_image_group_detected(self):
        report = validator.validate_embedding_data([_row()], _schema(include_image=False), _baseline([_row()]))
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(any("embedding_image" in error for error in report["errors"]))

    def test_384_dimensional_text_vector_accepted(self):
        self.assertEqual(validator.validate_embedding_data([_row()], _schema(), _baseline([_row()]))["status"], "PASS")

    def test_wrong_text_dimension_rejected(self):
        row = _row(); row[c7.TEXT_VECTOR_FIELD] = [1.0]
        report = validator.validate_embedding_data([row], _schema(), _baseline([row]))
        self.assertEqual(report["status"], "FAIL")

    def test_384_dimensional_image_vector_accepted(self):
        self.assertEqual(validator.validate_embedding_data([_row()], _schema(), _baseline([_row()]))["image"]["populated_rows"], 1)

    def test_wrong_image_dimension_rejected(self):
        row = _row(); row[c7.IMAGE_VECTOR_FIELD] = [1.0]
        report = validator.validate_embedding_data([row], _schema(), _baseline([row]))
        self.assertEqual(report["status"], "FAIL")

    def test_float32_is_accepted(self):
        self.assertTrue(c7.fixed_vector_type_compatible("fixed_size_list<item: float>[384]", 384, "float32"))

    def test_wrong_dtype_is_rejected(self):
        self.assertFalse(c7.fixed_vector_type_compatible("fixed_size_list<item: double>[384]", 384, "float32"))

    def test_finite_text_vector_accepted(self):
        result = c7.vector_validation(_vector(), schema_dtype="float32")
        self.assertEqual(result["status"], "PASS")

    def test_nan_text_vector_rejected(self):
        values = _vector(); values[0] = float("nan")
        self.assertEqual(c7.vector_validation(values, schema_dtype="float32")["status"], "FAIL")

    def test_infinity_text_vector_rejected(self):
        values = _vector(); values[0] = float("inf")
        self.assertEqual(c7.vector_validation(values, schema_dtype="float32")["status"], "FAIL")

    def test_finite_image_vector_accepted(self):
        self.assertEqual(c7.vector_validation(_vector(), schema_dtype="float32")["finite_values"], 384)

    def test_nan_image_vector_rejected(self):
        values = _vector(); values[-1] = float("nan")
        self.assertTrue(c7.vector_validation(values, schema_dtype="float32")["failed"])

    def test_normalized_text_vector_accepted(self):
        self.assertEqual(c7.vector_validation(_vector(), schema_dtype="float32")["norm"], 1.0)

    def test_non_unit_text_vector_rejected(self):
        self.assertEqual(c7.vector_validation(_vector(2.0), schema_dtype="float32")["status"], "FAIL")

    def test_normalized_image_vector_accepted(self):
        self.assertEqual(c7.vector_validation(_vector(), schema_dtype="float32")["status"], "PASS")

    def test_non_unit_image_vector_rejected(self):
        self.assertEqual(c7.vector_validation(_vector(0.5), schema_dtype="float32")["status"], "FAIL")

    def test_null_text_vector_counted(self):
        row = _row(); row[c7.TEXT_VECTOR_FIELD] = None
        report = validator.validate_embedding_data([row], _schema(), _baseline([row]))
        self.assertEqual(report["text"]["task"]["null_rows"], 1)

    def test_null_image_vector_counted(self):
        row = _row(); row[c7.IMAGE_VECTOR_FIELD] = None
        report = validator.validate_embedding_data([row], _schema(), _baseline([row]))
        self.assertEqual(report["image"]["null_rows"], 1)

    def test_empty_model_id_rejected(self):
        row = _row(); row[c7.TEXT_MODEL_FIELD] = ""
        report = validator.validate_embedding_data([row], _schema(), _baseline([row]))
        self.assertEqual(report["status"], "FAIL")

    def test_model_id_consistency_recorded(self):
        rows = [_row(), _row("clip-2", "camera-b")]
        rows[1][c7.TEXT_MODEL_FIELD] = "other-text-id"
        report = validator.validate_embedding_data(rows, _schema(), _baseline(rows))
        self.assertFalse(report["text"]["task"]["model_id_consistent"])

    def test_action_group_absence_is_deferred(self):
        report = validator.validate_embedding_data([_row()], _schema(), _baseline([_row()]))
        self.assertEqual(report["action_embedding_status"], c7.ACTION_EMBEDDING_STATUS)
        self.assertTrue(report["checks"]["action_deferred"])

    def test_unexpected_action_group_detected(self):
        report = validator.validate_embedding_data([_row()], _schema(action=True), _baseline([_row()]))
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["action_embedding_status"], "UNEXPECTED_PRESENT")

    def test_config_enables_exactly_text_and_image(self):
        text = Path("configs/C7_DROID_TEXT_IMAGE_EMBEDDINGS.yaml").read_text(encoding="utf-8")
        self.assertIn("kind: embeddings", text)
        self.assertIn("  - text", text)
        self.assertIn("  - image", text)

    def test_config_does_not_enable_action(self):
        text = Path("configs/C7_DROID_TEXT_IMAGE_EMBEDDINGS.yaml").read_text(encoding="utf-8")
        self.assertNotIn("  - action", text)

    def test_base_logical_data_preserved_after_additive_columns(self):
        row = _row(); baseline = _baseline([row])
        row[c7.IMAGE_VECTOR_FIELD] = _vector(0.5)
        row[c7.TEXT_VECTOR_FIELD] = _vector(0.5)
        row[c7.TEXT_SUBTASK_VECTOR_FIELD] = _vector(0.5)
        report = validator.validate_embedding_data([row], _schema(), baseline)
        self.assertTrue(report["base_data_preserved"])
        self.assertTrue(report["checks"]["embedding_columns_additive"])

    def test_removed_base_field_fails_additive_schema_check(self):
        schema = _schema(); del schema["task_name"]
        report = validator.validate_embedding_data([_row()], schema, _baseline([_row()]))
        self.assertFalse(report["checks"]["embedding_columns_additive"])

    def test_full_vectors_absent_from_evidence_json(self):
        report = validator.validate_embedding_data([_row()], _schema(), _baseline([_row()]))
        encoded = json.dumps(report)
        self.assertNotIn('"embedding_text_task": [', encoded)
        self.assertFalse(report["full_vectors_in_evidence"])

    def test_deterministic_evidence_structure(self):
        rows = [_row()]; baseline = _baseline(rows)
        first = validator.validate_embedding_data(rows, _schema(), baseline)
        second = validator.validate_embedding_data(rows, _schema(), baseline)
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))

    def test_nonzero_exit_on_failed_acceptance(self):
        with tempfile.TemporaryDirectory() as root:
            code = validator.main([
                "--lance-uri", "missing",
                "--baseline-evidence", str(Path(root) / "missing.json"),
                "--evidence-dir", root,
            ])
        self.assertNotEqual(code, 0)

    def test_c8_remains_unimplemented(self):
        source = Path(validator.__file__).read_text(encoding="utf-8").lower()
        self.assertIn("c8_executed", source)
        self.assertNotIn("similarity_search", source)
        self.assertNotIn("cluster", source)


if __name__ == "__main__":
    unittest.main()
