"""Lightweight C4 static tests; no runtime dependencies are imported."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / "src" / "droid_lerobot_bridge.py"
EXPORT = ROOT / "scripts" / "export_c4_lerobot_sample.py"
INSPECT = ROOT / "scripts" / "inspect_c4_curator_upstream.py"
VALIDATE = ROOT / "scripts" / "validate_c4_pc_evidence.py"


class C4BridgeStaticTests(unittest.TestCase):
    def test_required_c4_files_exist(self):
        required = [
            ROOT / "requirements-c4-bridge.txt",
            BRIDGE,
            EXPORT,
            INSPECT,
            VALIDATE,
            ROOT / "tests" / "test_c4_bridge_static.py",
            ROOT / "configs" / "c4" / "README.md",
            ROOT / "docs" / "C4_CURATOR_INTEGRATION.md",
        ]
        self.assertTrue(all(path.is_file() for path in required))

    def test_sources_parse_without_runtime_imports(self):
        for path in (BRIDGE, EXPORT, INSPECT, VALIDATE):
            ast.parse(path.read_text(encoding="utf-8"))
        bridge = BRIDGE.read_text(encoding="utf-8")
        self.assertNotIn("import tensorflow", bridge)
        self.assertNotIn("import tensorflow_datasets", bridge)
        self.assertNotRegex(bridge, r"(?m)^from lerobot")

    def test_deterministic_selection_and_nominal_timing(self):
        source = BRIDGE.read_text(encoding="utf-8")
        self.assertIn("DEFAULT_EPISODE_INDEXES = (0, 49, 99)", source)
        self.assertIn("SOURCE_NOMINAL_FPS = 15.0", source)
        self.assertIn('"timing_type": "derived_nominal"', source)
        self.assertIn('"measured_timestamp": False', source)
        self.assertIn("def parse_episode_indexes", source)

    def test_fps_contract_normalizes_integral_rates_and_rejects_invalid_rates(self):
        from src.droid_lerobot_bridge import BridgeError, validate_fps

        self.assertEqual(validate_fps(15), 15)
        self.assertEqual(validate_fps(15.0), 15)
        for invalid in (15.5, 0, -1):
            with self.assertRaises(BridgeError):
                validate_fps(invalid)

    def test_cli_and_writer_use_integer_fps_boundary(self):
        bridge = BRIDGE.read_text(encoding="utf-8")
        export = EXPORT.read_text(encoding="utf-8")
        self.assertIn('def validate_fps(fps: int | float) -> int:', bridge)
        self.assertIn('"fps": fps', bridge)
        self.assertIn('"lerobot_writer_fps": fps', bridge)
        self.assertIn('parser.add_argument("--fps", type=int, default=int(SOURCE_NOMINAL_FPS))', export)
        self.assertIn('"lerobot_writer_fps": manifest["lerobot_writer_fps"]', export)
        self.assertNotIn("Fraction", bridge)

    def test_no_hardcoded_user_path_or_network_upload(self):
        source = "\n".join(path.read_text(encoding="utf-8") for path in (BRIDGE, EXPORT, INSPECT, VALIDATE))
        self.assertNotIn("/home/vis60", source)
        self.assertNotIn("push_to_hub", source)
        self.assertNotIn("requests.", source)
        self.assertNotIn("urllib.", source)

    def test_bridge_reuses_c3_and_avoids_prohibited_runtime_components(self):
        source = BRIDGE.read_text(encoding="utf-8")
        self.assertIn("from src.droid_adapter import iter_raw_episodes, normalize_episode", source)
        self.assertNotRegex(source, r"(?i)\bray\b")
        self.assertNotRegex(source, r"(?i)\bcosmos_curator\b")
        self.assertNotRegex(source, r"(?i)\blance\b")
        self.assertNotIn("download_and_prepare", source)
        self.assertIn("PROJECT_ROOT", source)
        self.assertIn("runtime output must be outside", source)

    def test_official_lerobot_writer_and_no_manual_layout(self):
        source = BRIDGE.read_text(encoding="utf-8")
        self.assertIn("LeRobotDataset", source)
        self.assertIn('getattr(LeRobotDataset, "create", None)', source)
        self.assertIn("writer.add_frame", source)
        self.assertIn("writer.save_episode", source)
        self.assertIn('"use_videos": True', source)
        self.assertNotIn("ffmpeg", source.lower())
        self.assertNotIn(".mp4", source.lower())
        self.assertNotIn("pyarrow", source)
        self.assertNotIn("pandas", source)
        self.assertNotIn("to_parquet", source)

    def test_camera_features_are_native_video_features(self):
        source = BRIDGE.read_text(encoding="utf-8")
        self.assertIn('"video", _array_shape(observation[name])', source)
        self.assertIn('["height", "width", "channels"]', source)
        self.assertIn('dtype in {"image", "video"}', source)

    def test_export_records_data_rows_and_counts_only_mp4_media(self):
        export = EXPORT.read_text(encoding="utf-8")
        validator = VALIDATE.read_text(encoding="utf-8")
        self.assertIn('path.suffix.lower() == ".mp4"', export)
        self.assertIn('"selected_data_frame_count": manifest["selected_data_frame_count"]', export)
        self.assertIn('bridge.get("selected_data_frame_count") == 839', validator)
        self.assertIn('bridge.get("generated_media_file_count", 0) > 0', validator)

    def test_evidence_summary_excludes_image_payloads(self):
        source = EXPORT.read_text(encoding="utf-8")
        self.assertIn('"full_image_payloads_in_evidence": False', source)
        self.assertNotIn("base64", source.lower())
        self.assertIn("C4_BRIDGE_SUMMARY.json", source)

    def test_curator_compatibility_features_and_dtypes(self):
        source = BRIDGE.read_text(encoding="utf-8")
        self.assertIn('CURATOR_ACTION_SHAPE = (7,)', source)
        self.assertIn('CURATOR_STATE_SHAPE = (7,)', source)
        self.assertIn('features["observation.state"]', source)
        self.assertIn('_feature("float32", CURATOR_ACTION_SHAPE)', source)
        self.assertIn('_feature("float32", CURATOR_STATE_SHAPE)', source)
        self.assertIn('"lerobot_action_dtype": "float32"', source)
        self.assertIn('"lerobot_state_dtype": "float32"', source)
        self.assertIn('"curator_act2_dtype": "float32"', source)

    def test_state_mapping_is_explicit_and_does_not_fallback_to_joint_state(self):
        source = BRIDGE.read_text(encoding="utf-8")
        state_builder = source.split("def _curator_state", 1)[1].split("def _string_feature", 1)[0]
        self.assertIn("CURATOR_STATE_FIELDS", source)
        self.assertIn("cartesian_position", state_builder)
        self.assertIn("gripper_position", state_builder)
        self.assertIn("np.concatenate", state_builder)
        self.assertNotIn("joint_position", state_builder)
        self.assertIn("joint_position", source)  # richer state remains separately preserved

    def test_incompatible_state_shapes_are_rejected(self):
        source = BRIDGE.read_text(encoding="utf-8")
        self.assertIn("def _require_shape", source)
        self.assertIn('zip(CURATOR_STATE_FIELDS, ((6,), (1,)))', source)
        self.assertIn("raise BridgeError", source)
        self.assertIn("constructed observation.state shape", source)

    def test_native_registration_and_manifest_contract_are_documented(self):
        bridge = BRIDGE.read_text(encoding="utf-8")
        docs = (ROOT / "docs" / "C4_CURATOR_INTEGRATION.md").read_text(encoding="utf-8")
        config = (ROOT / "configs" / "c4" / "README.md").read_text(encoding="utf-8")
        self.assertIn('CURATOR_SOURCE_DATASET = "droid_lerobot"', bridge)
        self.assertIn('"curator_source_dataset": CURATOR_SOURCE_DATASET', bridge)
        self.assertIn('"curator_action_contract"', bridge)
        self.assertIn("source_action_dtype", bridge)
        self.assertIn("native DROID ACT2", docs)
        self.assertIn("observation.state", docs)
        self.assertIn("droid_lerobot", docs)
        self.assertIn("float64", docs)
        self.assertIn("float32", docs)
        self.assertIn("no nvidia source patch is required", docs.lower())
        self.assertIn("droid_lerobot", config)

    def test_no_upstream_modification_or_c5_functionality(self):
        source = "\n".join(
            path.read_text(encoding="utf-8") for path in (BRIDGE, EXPORT, INSPECT)
        ).lower()
        self.assertIn("read-only", source)
        self.assertNotIn("action_binary_spec_by_dataset", source)
        self.assertNotIn("c4_closeout", source)
        self.assertNotIn("create_lance", source)
        self.assertNotIn("write_lance", source)

    def test_lerobot_reserved_fields_are_not_user_features(self):
        source = BRIDGE.read_text(encoding="utf-8")
        schema = source.split("def build_features", 1)[1].split("def _language_values", 1)[0]
        self.assertNotIn('features["task"]', schema)
        self.assertNotIn('features["frame_index"]', schema)
        self.assertNotIn('features["timestamp"]', schema)

    def test_writer_frame_has_task_but_not_reserved_fields(self):
        source = BRIDGE.read_text(encoding="utf-8")
        frame = source.split("def _frame", 1)[1].split("def _create_lerobot_writer", 1)[0]
        self.assertIn('frame["task"]', frame)
        self.assertNotIn('"frame_index"', frame)
        self.assertNotIn('"timestamp"', frame)

    def test_task_mapping_uses_primary_language_without_fabrication(self):
        source = BRIDGE.read_text(encoding="utf-8")
        task = source.split("def _task_from_language", 1)[1].split("def _frame", 1)[0]
        self.assertIn('language.get("language_instruction", "")', task)
        self.assertIn("return str", task)
        self.assertNotIn("raise BridgeError", task)
        self.assertNotIn("language_instruction_2", task)
        self.assertNotIn("language_instruction_3", task)
        self.assertIn('"language_instruction",', source)
        self.assertIn('"language_instruction_2",', source)
        self.assertIn('"language_instruction_3",', source)

    def test_lerobot_timing_is_writer_managed_and_provenance_is_retained(self):
        source = BRIDGE.read_text(encoding="utf-8")
        docs = (ROOT / "docs" / "C4_CURATOR_INTEGRATION.md").read_text(encoding="utf-8")
        self.assertIn('"timing_type": "derived_nominal"', source)
        self.assertIn('"rate_hz": float(fps)', source)
        self.assertIn('"measured_timestamp": False', source)
        self.assertIn('"lerobot_writer_fps": fps', source)
        self.assertIn('"source_step_index"', source)
        self.assertIn("LeRobot 0.7.0 writer", docs)
        self.assertIn("timestamp = frame_index / fps", docs)
        self.assertIn("not a measured DROID timestamp", docs)
        self.assertIn("synchronization accuracy", docs)

    def test_scalar_feature_declarations_match_runtime_values(self):
        source = BRIDGE.read_text(encoding="utf-8")
        self.assertIn('return _feature("string", (1,))', source)
        self.assertIn('features["source_step_index"] = _feature("int64", (1,))', source)
        self.assertIn('np.asarray([int(step_index)], dtype=np.int64)', source)
        self.assertNotIn('"source_step_index": int(step_index)', source)
        self.assertNotIn('"source_step_index": [step_index]', source)
        self.assertNotIn('"source_step_index": [int(step_index)]', source)
        self.assertIn('frame[name] = language.get(name, "")', source)
        self.assertIn('"source_episode_id": episode_id', source)
        self.assertIn('"source_reference": source_reference', source)
        self.assertIn('frame["task"] = _task_from_language(raw_step)', source)

    def test_numeric_frame_values_match_lerobot_schema_at_runtime(self):
        try:
            import numpy as np
        except ImportError:  # pragma: no cover - environment-dependent
            self.skipTest("NumPy is unavailable")
        from src.droid_lerobot_bridge import (
            _frame,
            build_features,
            validate_feature_schema,
            validate_frame_against_features,
        )

        zero_action = np.zeros((7,), dtype=np.float64)
        observation = {
            "cartesian_position": np.zeros((6,), dtype=np.float64),
            "gripper_position": np.zeros((1,), dtype=np.float64),
            "joint_position": np.zeros((7,), dtype=np.float64),
            "exterior_image_1_left": np.zeros((180, 320, 3), dtype=np.uint8),
            "exterior_image_2_left": np.zeros((180, 320, 3), dtype=np.uint8),
            "wrist_image_left": np.zeros((180, 320, 3), dtype=np.uint8),
        }
        raw_step = {
            "action": zero_action,
            "action_dict": {"joint_position": np.zeros((7,), dtype=np.float64)},
            "observation": observation,
            "language_instruction": "primary task",
        }
        features = build_features(raw_step)
        validate_feature_schema(features)
        frame = _frame(raw_step, {"episode_id": "episode"}, episode_id="episode", source_reference="source", step_index=4)
        validate_frame_against_features(frame, features)

        self.assertEqual(features["source_step_index"]["shape"], (1,))
        self.assertEqual(features["source_step_index"]["dtype"], "int64")
        for name in (
            "observation.images.exterior_image_1_left",
            "observation.images.exterior_image_2_left",
            "observation.images.wrist_image_left",
        ):
            self.assertEqual(features[name]["dtype"], "video")
            self.assertEqual(features[name]["shape"], (180, 320, 3))
            self.assertEqual(features[name]["names"], ["height", "width", "channels"])
        self.assertIsInstance(frame["source_step_index"], np.ndarray)
        self.assertEqual(frame["source_step_index"].shape, (1,))
        self.assertEqual(frame["source_step_index"].dtype, np.dtype("int64"))
        self.assertEqual(frame["source_step_index"].tolist(), [4])
        self.assertIsInstance(frame["action"], np.ndarray)
        self.assertEqual((frame["action"].shape, frame["action"].dtype), ((7,), np.dtype("float32")))
        self.assertIsInstance(frame["observation.state"], np.ndarray)
        self.assertEqual((frame["observation.state"].shape, frame["observation.state"].dtype), ((7,), np.dtype("float32")))
        for name, definition in features.items():
            if definition.get("dtype") in {"int64", "float32", "float64"}:
                self.assertIsInstance(frame[name], np.ndarray)
                self.assertEqual(frame[name].shape, tuple(definition["shape"]))
                self.assertEqual(frame[name].dtype, np.dtype(definition["dtype"]))
            if definition.get("dtype") == "string":
                self.assertEqual(tuple(definition["shape"]), (1,))
                self.assertIsInstance(frame[name], str)
                self.assertNotIsInstance(frame[name], (list, np.ndarray))
        self.assertIsInstance(frame["task"], str)
        self.assertEqual(frame["task"], "primary task")
        self.assertNotIn("frame_index", frame)
        self.assertNotIn("timestamp", frame)

        empty_primary = dict(raw_step)
        empty_primary.update(
            {
                "language_instruction": "",
                "language_instruction_2": "secondary task",
                "language_instruction_3": "tertiary task",
            }
        )
        empty_frame = _frame(
            empty_primary,
            {"episode_id": "episode"},
            episode_id="episode",
            source_reference="source",
            step_index=5,
        )
        self.assertEqual(empty_frame["task"], "")
        self.assertIsInstance(empty_frame["task"], str)
        self.assertEqual(empty_frame["language_instruction_2"], "secondary task")
        self.assertEqual(empty_frame["language_instruction_3"], "tertiary task")

        all_empty = dict(empty_primary)
        all_empty.update(
            {
                "language_instruction_2": "",
                "language_instruction_3": "",
            }
        )
        all_empty_frame = _frame(
            all_empty,
            {"episode_id": "episode"},
            episode_id="episode",
            source_reference="source",
            step_index=6,
        )
        self.assertEqual(all_empty_frame["task"], "")

    def test_unsupported_empty_string_shape_is_rejected(self):
        from src.droid_lerobot_bridge import BridgeError, validate_feature_schema

        with self.assertRaises(BridgeError):
            validate_feature_schema({"bad_string": {"dtype": "string", "shape": ()}})


if __name__ == "__main__":
    unittest.main()
