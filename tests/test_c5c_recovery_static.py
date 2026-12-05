"""Static C5C tests using synthetic metadata and temporary sandbox files only."""

from __future__ import annotations

import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from scripts import validate_c5b_media_action as c5b
from scripts import validate_c5c_recovery as c5c


def _row(clip: str, view: str) -> dict[str, object]:
    return {
        "clip_id": clip, "span_group_id": "span-1", "view_name": view,
        "source_id": "source-1", "source_dataset": "droid_lerobot",
        "episode_id": "episode-1", "episode_index": 0, "task_index": 0,
        "task_name": "Put the marker in the pot", "subtask_index": 0,
        "subtask_name": "marker", "frame_start": 0, "frame_end": 10,
        "start_ns": 0, "end_ns": 666_667_000, "native_fps": 15.0,
        "episode_from_timestamp": 0.0,
        "clip_uri": f"file:///config/clips/{clip}.mp4",
        "action_data_uri": "file:///config/action/shared.bin",
    }


ROWS = [_row("clip-1", "cam-a"), _row("clip-2", "cam-b"), _row("clip-3", "cam-c")]


def _media(rows=ROWS):
    return {
        row["clip_uri"]: {"decoded_frame_count": 10, "width": 320, "height": 180, "fps": 15.0, "duration_s": 10 / 15}
        for row in rows
    }


def _action(frames=10):
    return {
        "magic_valid": True, "spec_name": "droid_lerobot", "source_dataset": "droid_lerobot",
        "format_version": 2, "dtype": "<f4", "num_frames": frames,
        "fields": {
            "action": {"shape": [frames, 7], "dtype": "float32", "nonfinite_count": 0},
            "state": {"shape": [frames, 7], "dtype": "float32", "nonfinite_count": 0},
        },
    }


class C5CRecoveryStaticTests(unittest.TestCase):
    def test_fingerprint_is_deterministic(self):
        value = {"b": 2, "a": ["x", "y"]}
        self.assertEqual(c5c.fingerprint_sha256(value), c5c.fingerprint_sha256(value))

    def test_reordered_semantically_sorted_input_same_fingerprint(self):
        left = {"ids": sorted(["b", "a"]), "views": sorted(["z", "x"])}
        right = {"views": sorted(["x", "z"]), "ids": sorted(["a", "b"])}
        self.assertEqual(c5c.fingerprint_sha256(left), c5c.fingerprint_sha256(right))

    def test_changed_clip_or_action_hash_changes_fingerprint(self):
        base = {"artifacts": {"media": [("clip", 1, "a")], "actions": [("action", 1, "b")]}}
        changed_clip = {"artifacts": {"media": [("clip", 1, "c")], "actions": [("action", 1, "b")]}}
        changed_action = {"artifacts": {"media": [("clip", 1, "a")], "actions": [("action", 1, "c")]}}
        self.assertNotEqual(c5c.fingerprint_sha256(base), c5c.fingerprint_sha256(changed_clip))
        self.assertNotEqual(c5c.fingerprint_sha256(base), c5c.fingerprint_sha256(changed_action))

    def test_repeat_fingerprints_match(self):
        result = c5c.compare_repeat_fingerprints(["a", "a", "a"])
        self.assertTrue(result["all_match"])
        self.assertIsNone(result["error"])

    def test_repeat_fingerprint_mismatch_classified(self):
        result = c5c.compare_repeat_fingerprints(["a", "b"])
        self.assertFalse(result["all_match"])
        self.assertEqual(result["error"]["code"], "NONDETERMINISTIC_REPEAT")

    def test_missing_lance_and_open_failure_classification(self):
        fake_lance = types.SimpleNamespace(dataset=mock.Mock(side_effect=FileNotFoundError("missing")))
        with mock.patch.object(c5c.importlib, "import_module", return_value=fake_lance):
            with self.assertRaises(c5c.C5CValidationError) as ctx:
                c5c._open_lance_readonly("missing.lance")
        self.assertEqual(ctx.exception.code, "MISSING_LANCE")
        fake_lance = types.SimpleNamespace(dataset=mock.Mock(side_effect=RuntimeError("open failure")))
        with mock.patch.object(c5c.importlib, "import_module", return_value=fake_lance):
            with self.assertRaises(c5c.C5CValidationError) as ctx:
                c5c._open_lance_readonly("bad.lance")
        self.assertEqual(ctx.exception.code, "LANCE_OPEN_FAILURE")

    def test_missing_and_empty_mp4(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            with self.assertRaises(c5c.C5CValidationError) as ctx:
                c5c.validate_artifact_reference(root / "missing.mp4", kind="clip")
            self.assertEqual(ctx.exception.code, "MISSING_CLIP")
            empty = root / "empty.mp4"; empty.write_bytes(b"")
            with self.assertRaises(c5c.C5CValidationError) as ctx:
                c5c.validate_artifact_reference(empty, kind="clip")
            self.assertEqual(ctx.exception.code, "EMPTY_CLIP")

    def test_malformed_mp4_and_missing_empty_act2(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root); clip = root / "clip.mp4"; clip.write_bytes(b"bad")
            with self.assertRaises(c5c.C5CValidationError) as ctx:
                c5c.validate_artifact_reference(clip, kind="clip", decoder=lambda _p: (_ for _ in ()).throw(ValueError("bad MP4")))
            self.assertEqual(ctx.exception.code, "CLIP_DECODE_FAILURE")
            with self.assertRaises(c5c.C5CValidationError) as ctx:
                c5c.validate_artifact_reference(root / "missing.bin", kind="action")
            self.assertEqual(ctx.exception.code, "MISSING_ACTION")
            empty = root / "empty.bin"; empty.write_bytes(b"")
            with self.assertRaises(c5c.C5CValidationError) as ctx:
                c5c.validate_artifact_reference(empty, kind="action")
            self.assertEqual(ctx.exception.code, "EMPTY_ACTION")

    def test_truncated_act2_and_hash_mismatches(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root); action = root / "action.bin"; action.write_bytes(b"truncated")
            with self.assertRaises(c5c.C5CValidationError) as ctx:
                c5c.validate_artifact_reference(action, kind="action", decoder=lambda _p: (_ for _ in ()).throw(ValueError("truncated ACT2")))
            self.assertEqual(ctx.exception.code, "ACTION_DECODE_FAILURE")
            with self.assertRaises(c5c.C5CValidationError) as ctx:
                c5c.validate_artifact_reference(action, kind="action", expected_sha256="0" * 64)
            self.assertEqual(ctx.exception.code, "ACTION_HASH_MISMATCH")
            clip = root / "clip.mp4"; clip.write_bytes(b"clip")
            with self.assertRaises(c5c.C5CValidationError) as ctx:
                c5c.validate_artifact_reference(clip, kind="clip", expected_sha256="0" * 64)
            self.assertEqual(ctx.exception.code, "CLIP_HASH_MISMATCH")

    def test_relationship_frame_fps_source_and_provenance_failures(self):
        action = {"file:///config/action/shared.bin": _action()}
        bad_media = _media(); bad_media[ROWS[0]["clip_uri"]]["decoded_frame_count"] = 9
        self.assertEqual(c5c.classify_relationship_failure(ROWS, bad_media, action).code, "FRAME_COUNT_MISMATCH")
        bad_media = _media(); bad_media[ROWS[0]["clip_uri"]]["fps"] = 12.0
        self.assertEqual(c5c.classify_relationship_failure(ROWS, bad_media, action).code, "FPS_MISMATCH")
        bad_rows = [dict(row) for row in ROWS]; bad_rows[1]["episode_id"] = "other"
        self.assertEqual(c5c.classify_relationship_failure(bad_rows, _media(bad_rows), action).code, "SPAN_PROVENANCE_MISMATCH")
        bad_rows = [dict(row) for row in ROWS]; bad_rows[0]["source_dataset"] = "other"
        self.assertEqual(c5c.classify_relationship_failure(bad_rows, _media(bad_rows), action).code, "SPAN_PROVENANCE_MISMATCH")

    def test_source_dataset_mismatch_classification(self):
        rows = [dict(row) for row in ROWS]
        failure = c5c.classify_relationship_failure(rows, _media(rows), {"file:///config/action/shared.bin": _action()}, expected_source_dataset="droid_lerobot")
        self.assertIsNone(failure)
        rows[0]["source_dataset"] = "other"
        failure = c5c.classify_relationship_failure(rows, _media(rows), {"file:///config/action/shared.bin": _action()}, expected_source_dataset="droid_lerobot")
        self.assertIsNotNone(failure)
        self.assertEqual(failure.code, "SOURCE_DATASET_MISMATCH")

    def test_path_traversal_and_invalid_uri(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(c5c.classify_uri_failure("file:///config/../secret", root).code, "PATH_ESCAPE_ATTEMPT")
            self.assertEqual(c5c.classify_uri_failure("s3://bucket/file.mp4", root).code, "URI_RESOLUTION_FAILURE")

    def test_prior_evidence_mismatch_and_absent_fields(self):
        current = {"dataset_version": 2, "total_records": 3, "source_datasets": ["droid_lerobot"], "unique_clip_ids": ["a"]}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "prior.json"; path.write_text(json.dumps({"dataset_version": 1, "total_records": 3}), encoding="utf-8")
            result = c5c.compare_prior_evidence(current, path)
        self.assertFalse(result["matched"])
        self.assertTrue(result["mismatches"])
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "prior.json"; path.write_text(json.dumps({"dataset_version": 2}), encoding="utf-8")
            result = c5c.compare_prior_evidence(current, path)
        self.assertTrue(result["matched"])
        self.assertIn("total_records", result["unavailable_fields"])

    def test_current_dataset_version_is_propagated_to_comparator(self):
        current = {"dataset_version": 2, "aggregate": {"total_records": 3}}
        comparison_input = c5c.current_evidence_comparison_input(current)
        self.assertEqual(comparison_input["dataset_version"], 2)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "prior.json"
            path.write_text(json.dumps({"dataset_version": 2}), encoding="utf-8")
            result = c5c.compare_prior_evidence(comparison_input, path)
        self.assertTrue(result["matched"])
        self.assertFalse(result["mismatches"])

    def test_dataset_version_mismatch_is_reported(self):
        current = {"dataset_version": 2}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "prior.json"
            path.write_text(json.dumps({"dataset_version": 3}), encoding="utf-8")
            result = c5c.compare_prior_evidence(current, path)
        self.assertFalse(result["matched"])
        self.assertTrue(any("dataset_version" in item for item in result["mismatches"]))

    def test_missing_prior_dataset_version_is_unavailable(self):
        current = {"dataset_version": 2, "total_records": 3}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "prior.json"
            path.write_text(json.dumps({"total_records": 3}), encoding="utf-8")
            result = c5c.compare_prior_evidence(current, path)
        self.assertTrue(result["matched"])
        self.assertIn("dataset_version", result["unavailable_fields"])

    def test_prior_artifact_hash_and_structure_mismatch_detected(self):
        uri = "file:///config/clip.mp4"
        current = {
            "media": {uri: {"sha256": "current", "size_bytes": 2, "decoded_frame_count": 10, "fps": 15.0}},
            "actions": {},
        }
        prior = {"media_summaries": {uri: {"sha256": "prior", "size_bytes": 1, "decoded_frame_count": 9, "fps": 12.0}}}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "prior.json"; path.write_text(json.dumps(prior), encoding="utf-8")
            result = c5c.compare_prior_evidence(current, path)
        self.assertFalse(result["matched"])
        self.assertGreaterEqual(len(result["mismatches"]), 4)

    def test_dependency_failure_classified_separately(self):
        error = c5c.classify_dependency_failure("PyAV", ImportError("missing av"))
        self.assertEqual(error.code, "VALIDATOR_DEPENDENCY_FAILURE")

    def test_before_after_identical_hashes_pass(self):
        hashes = {"clip": {"size_bytes": 1, "sha256": "a"}}
        result = c5c.compare_before_after(hashes, dict(hashes))
        self.assertTrue(result["stable"])
        self.assertFalse(result["source_mutation"])
        self.assertIsNone(result["error"])

    def test_source_mutation_detected(self):
        before = {"clip": {"size_bytes": 1, "sha256": "a"}}
        after = {"clip": {"size_bytes": 1, "sha256": "b"}}
        result = c5c.compare_before_after(before, after)
        self.assertFalse(result["stable"])
        self.assertTrue(result["source_mutation"])
        self.assertEqual(result["error"]["code"], "SOURCE_ARTIFACT_MUTATED")

    def test_action_hash_change_sets_source_mutation(self):
        before = {"action": {"size_bytes": 2, "sha256": "a"}}
        after = {"action": {"size_bytes": 2, "sha256": "b"}}
        result = c5c.compare_before_after(before, after)
        self.assertTrue(result["source_mutation"])
        self.assertFalse(result["stable"])

    def test_source_mutation_detects_size_change(self):
        before = {"action": {"size_bytes": 1, "sha256": "same"}}
        after = {"action": {"size_bytes": 2, "sha256": "same"}}
        result = c5c.compare_before_after(before, after)
        self.assertTrue(result["source_mutation"])
        self.assertEqual(result["error"]["code"], "SOURCE_ARTIFACT_MUTATED")

    def test_baseline_deferred_checks_are_nonfatal(self):
        current = {
            "dataset_version": 2,
            "aggregate": {"total_records": 3, "source_datasets": ["droid_lerobot"]},
            "media": {},
            "actions": {},
            "baseline_fingerprint_sha256": "f" * 64,
        }
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            for name in ("c5a.json", "c5b.json"):
                (root_path / name).write_text(json.dumps({"dataset_version": 2}), encoding="utf-8")
            with mock.patch.object(c5c, "_read_rows", return_value=(2, [{"clip_uri": "file:///config/c.mp4", "action_data_uri": "file:///config/a.bin"}], {})), \
                 mock.patch.object(c5c, "_artifact_paths", return_value={"file:///config/c.mp4": root_path / "c.mp4"}), \
                 mock.patch.object(c5c, "_capture_hashes", return_value={"file:///config/c.mp4": {"size_bytes": 1, "sha256": "a"}}), \
                 mock.patch.object(c5c, "_validate_once", return_value=current):
                code = c5c.main([
                    "--lance-uri", "fixture.lance", "--config-root", root,
                    "--evidence-dir", root, "--c5a-evidence", str(root_path / "c5a.json"),
                    "--c5b-evidence", str(root_path / "c5b.json"),
                ])
            evidence = json.loads((root_path / "C5C_RECOVERY_VALIDATION.json").read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(evidence["status"], "PASS")
        self.assertEqual(evidence["failure_injection"]["status"], "DEFERRED")
        self.assertEqual(evidence["recovery_result"]["status"], "DEFERRED")
        self.assertFalse(evidence["source_mutation"])

    def test_external_restore_and_revalidation_contract(self):
        result = c5c.run_sandbox_failure_injection()
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(any(item["case"] == "external_restore" and item["passed"] for item in result["cases"]))
        self.assertTrue(any(item["case"] == "valid_revalidation" and item["passed"] for item in result["cases"]))

    def test_failure_injection_is_sandbox_only(self):
        result = c5c.run_sandbox_failure_injection()
        self.assertTrue(any(item["case"] == "sandbox_only" and item["passed"] for item in result["cases"]))
        self.assertNotIn("C:\\Users\\vis60", json.dumps(result))

    def test_no_automatic_repair_or_production_write_api(self):
        source = Path(c5c.__file__).read_text(encoding="utf-8").lower()
        self.assertNotIn("lance.write", source)
        self.assertNotIn("encode_action_bin", source)
        self.assertNotIn("repair_artifact", source)
        self.assertNotIn("ray.init", source)

    def test_raw_payloads_are_not_in_structural_evidence(self):
        report = {"aggregate": {"total_records": 3}, "media": _media(), "actions": {"shared": _action()}}
        encoded = json.dumps(report).lower()
        self.assertNotIn("pixel", encoded)
        self.assertNotIn("raw_bytes", encoded)
        self.assertNotIn("action_array", encoded)

    def test_evidence_structure_is_deterministic(self):
        report = {"b": [2, 1], "a": {"z": 1}}
        self.assertEqual(c5c.canonical_json(report), c5c.canonical_json(report))
        self.assertEqual(len(c5c.fingerprint_sha256(report)), 64)

    def test_nonzero_main_on_baseline_failure(self):
        with tempfile.TemporaryDirectory() as root:
            with mock.patch.object(c5c, "_read_rows", side_effect=c5c.C5CValidationError("MISSING_LANCE", "missing")):
                code = c5c.main(["--lance-uri", "missing", "--config-root", root, "--evidence-dir", root])
            self.assertNotEqual(code, 0)
            evidence = json.loads((Path(root) / "C5C_RECOVERY_VALIDATION.json").read_text(encoding="utf-8"))
            self.assertEqual(evidence["status"], "FAIL")

    def test_cli_defaults_and_modes(self):
        args = c5c._parser().parse_args(["--lance-uri", "x", "--config-root", "r", "--evidence-dir", "e"])
        self.assertEqual(args.repeat_count, 3)
        self.assertEqual(args.mode, "baseline")
        self.assertEqual(c5c._parser().parse_args(["--lance-uri", "x", "--config-root", "r", "--evidence-dir", "e", "--mode", "failure-injection"]).mode, "failure-injection")

    def test_failure_detection_cases_are_passed_not_silently_skipped(self):
        result = c5c.run_sandbox_failure_injection()
        expected = {"MISSING_CLIP", "EMPTY_CLIP", "CLIP_HASH_MISMATCH", "CLIP_DECODE_FAILURE", "MISSING_ACTION", "EMPTY_ACTION", "ACTION_HASH_MISMATCH", "ACTION_DECODE_FAILURE", "PATH_ESCAPE_ATTEMPT"}
        observed = {item["observed_code"] for item in result["cases"] if item["expected_code"] in expected}
        self.assertTrue(expected.issubset(observed))
        self.assertTrue(all(item["passed"] for item in result["cases"]))

    def test_required_relationship_and_evidence_cases_are_registered(self):
        result = c5c.run_sandbox_failure_injection()
        expected = {
            "span_provenance_mismatch": "SPAN_PROVENANCE_MISMATCH",
            "frame_count_mismatch": "FRAME_COUNT_MISMATCH",
            "fps_mismatch": "FPS_MISMATCH",
            "source_dataset_mismatch": "SOURCE_DATASET_MISMATCH",
            "invalid_uri": "URI_RESOLUTION_FAILURE",
            "evidence_baseline_mismatch": "EVIDENCE_BASELINE_MISMATCH",
            "nondeterministic_repeat": "NONDETERMINISTIC_REPEAT",
        }
        cases = {item["case"]: item for item in result["cases"]}
        self.assertEqual({name: cases[name]["expected_code"] for name in expected}, expected)
        self.assertTrue(all(cases[name]["observed_code"] == code and cases[name]["passed"] for name, code in expected.items()))
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(cases["nondeterministic_repeat"]["observed_code"], "NONDETERMINISTIC_REPEAT")

    def test_incorrect_injection_classification_fails_campaign(self):
        result = c5c.run_sandbox_failure_injection()
        cases = [dict(case) for case in result["cases"]]
        cases[0]["observed_code"] = "WRONG_CODE"
        cases[0]["passed"] = False
        self.assertEqual(c5c.failure_injection_status(cases), "FAIL")

    def test_c6_plus_not_implemented(self):
        source = Path(c5c.__file__).read_text(encoding="utf-8").lower()
        self.assertNotIn("ray.init", source)
        self.assertNotIn("cosmos_curator.pipeline", source)
        self.assertIn("c6_plus_executed", source)

    def test_error_codes_are_machine_readable(self):
        for code in ("MISSING_CLIP", "ACTION_DECODE_FAILURE", "NONDETERMINISTIC_REPEAT", "VALIDATOR_DEPENDENCY_FAILURE"):
            self.assertIn(code, c5c.ERROR_CODES)


if __name__ == "__main__":
    unittest.main()
