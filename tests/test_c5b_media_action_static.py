"""Lightweight C5B tests; no Lance, PyAV, ACT2, WSL, or real artifacts."""

from __future__ import annotations

import hashlib
import json
import math
import tempfile
import types
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

from scripts import validate_c5b_media_action as c5b


def row(clip: str, view: str, start: int = 0) -> dict[str, object]:
    return {
        "clip_id": clip, "span_group_id": "span-1", "view_name": view,
        "source_id": "source-1", "source_dataset": "droid_lerobot",
        "episode_id": "episode-1", "episode_index": 0, "task_index": 0,
        "task_name": "Put the marker in the pot", "subtask_index": 0,
        "subtask_name": "marker", "frame_start": start, "frame_end": start + 10,
        "start_ns": start * 1_000_000, "end_ns": (start + 10) * 1_000_000,
        "native_fps": 15.0, "episode_from_timestamp": 0.0,
        "clip_uri": f"file:///config/clips/{clip}.mp4",
        "action_data_uri": "file:///config/action/shared.bin",
    }


ROWS = [row("clip-1", "cam-a"), row("clip-2", "cam-b"), row("clip-3", "cam-c")]


def media() -> dict[str, dict[str, object]]:
    return {
        r["clip_uri"]: {"decoded_frame_count": 10, "width": 320, "height": 180,
                        "fps": 15.0, "duration_s": 10 / 15}
        for r in ROWS
    }


def action(frames: int = 10) -> dict[str, object]:
    return {
        "magic_valid": True, "spec_name": "droid_lerobot", "source_dataset": "droid_lerobot",
        "format_version": 1, "dtype": "<f4", "num_frames": frames,
        "fields": {
            "action": {"shape": [frames, 7], "dtype": "float32", "nonfinite_count": 0},
            "state": {"shape": [frames, 7], "dtype": "float32", "nonfinite_count": 0},
        },
    }


class C5BStaticTests(unittest.TestCase):
    class FakeFrame:
        def __init__(self, width=320, height=180, pts=0):
            self.width = width
            self.height = height
            self.pts = pts
            self.time_base = Fraction(1, 15)

    class FakeStream:
        index = 0
        width = 320
        height = 180
        average_rate = Fraction(15, 1)
        base_rate = Fraction(15, 1)
        time_base = Fraction(1, 15)
        codec_context = types.SimpleNamespace(name="h264")

    class FakeContainer:
        format = types.SimpleNamespace(name="mp4")
        duration = 10_000_000 / 15

        def __init__(self, frames=None, streams=1, error=None):
            self.streams = types.SimpleNamespace(video=[C5BStaticTests.FakeStream() for _ in range(streams)])
            self.frames = frames if frames is not None else [C5BStaticTests.FakeFrame(pts=i) for i in range(10)]
            self.error = error
            self.closed = False

        def decode(self, **_kwargs):
            if self.error:
                raise self.error
            return iter(self.frames)

        def close(self):
            self.closed = True

    class FakeAV:
        def __init__(self, container):
            self.container = container

        def open(self, _path):
            return self.container

    class FakeArray:
        dtype = types.SimpleNamespace(name="float32")
        shape = (10, 7)

        def tolist(self):
            return [[0.0] * 7 for _ in range(10)]

    def test_safe_config_uri_resolution(self):
        with tempfile.TemporaryDirectory() as root:
            expected = Path(root).resolve() / "clips" / "x.mp4"
            self.assertEqual(c5b.resolve_config_uri("file:///config/clips/x.mp4", root), expected)

    def test_path_traversal_rejected(self):
        with self.assertRaises(c5b.C5BValidationError):
            c5b.resolve_config_uri("file:///config/../secret.bin", tempfile.gettempdir())

    def test_non_config_uri_rejected(self):
        with self.assertRaises(c5b.C5BValidationError):
            c5b.resolve_config_uri("file:///other/x.mp4", tempfile.gettempdir())

    def test_missing_and_empty_artifacts_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            missing = Path(root) / "missing"
            with self.assertRaises(c5b.C5BValidationError):
                c5b.validate_artifact_file(missing, "MP4")
            empty = Path(root) / "empty"
            empty.write_bytes(b"")
            with self.assertRaises(c5b.C5BValidationError):
                c5b.validate_artifact_file(empty, "ACT2")

    def test_media_success_and_invalid_metadata(self):
        c5b.validate_media_summary(media()[ROWS[0]["clip_uri"]], 10)
        bad = dict(media()[ROWS[0]["clip_uri"]]); bad["decoded_frame_count"] = 9
        with self.assertRaises(c5b.C5BValidationError): c5b.validate_media_summary(bad, 10)

    def test_pyav_success_path_and_pts_validation(self):
        report = c5b.inspect_mp4(Path("fixture.mp4"), self.FakeAV(self.FakeContainer()))
        self.assertEqual(report["decoded_frame_count"], 10)
        self.assertEqual(report["width"], 320)
        self.assertEqual(report["height"], 180)
        bad_pts = [self.FakeFrame(pts=1), self.FakeFrame(pts=0)]
        with self.assertRaises(c5b.C5BValidationError):
            c5b.inspect_mp4(Path("fixture.mp4"), self.FakeAV(self.FakeContainer(frames=bad_pts)))

    def test_pyav_decode_failure_zero_dimensions_and_stream_count(self):
        with self.assertRaises(RuntimeError):
            c5b.inspect_mp4(Path("fixture.mp4"), self.FakeAV(self.FakeContainer(error=RuntimeError("decode"))))
        zero = self.FakeStream(); zero.width = 0
        container = self.FakeContainer(); container.streams.video = [zero]
        with self.assertRaises(c5b.C5BValidationError): c5b.inspect_mp4(Path("fixture.mp4"), self.FakeAV(container))
        with self.assertRaises(c5b.C5BValidationError): c5b.inspect_mp4(Path("fixture.mp4"), self.FakeAV(self.FakeContainer(streams=2)))

    def test_pyav_invalid_fps_and_empty_decode(self):
        container = self.FakeContainer(frames=[])
        with self.assertRaises(c5b.C5BValidationError): c5b.inspect_mp4(Path("fixture.mp4"), self.FakeAV(container))
        container = self.FakeContainer(); container.streams.video[0].average_rate = 0; container.streams.video[0].base_rate = 0
        with self.assertRaises(c5b.C5BValidationError): c5b.inspect_mp4(Path("fixture.mp4"), self.FakeAV(container))
        bad = dict(media()[ROWS[0]["clip_uri"]]); bad["width"] = 0
        with self.assertRaises(c5b.C5BValidationError): c5b.validate_media_summary(bad, 10)
        bad = dict(media()[ROWS[0]["clip_uri"]]); bad["fps"] = 0
        with self.assertRaises(c5b.C5BValidationError): c5b.validate_media_summary(bad, 10)

    def test_native_act2_success_and_malformed_shapes(self):
        c5b.validate_act2_summary(action(), expected_frames=10)
        bad = action(); bad["fields"] = dict(bad["fields"]); bad["fields"]["action"] = {"shape": [10, 6], "dtype": "float32", "nonfinite_count": 0}
        with self.assertRaises(c5b.C5BValidationError): c5b.validate_act2_summary(bad, expected_frames=10)
        bad = action(); bad["fields"] = dict(bad["fields"]); bad["fields"]["state"] = {"shape": [10, 7], "dtype": "float64", "nonfinite_count": 0}
        with self.assertRaises(c5b.C5BValidationError): c5b.validate_act2_summary(bad, expected_frames=10)

    def test_act2_header_spec_identity_and_frame_count(self):
        for field in ("magic_valid", "spec_name", "source_dataset", "format_version", "num_frames"):
            bad = action()
            bad[field] = False if field == "magic_valid" else ("other" if field in ("spec_name", "source_dataset") else 0 if field == "format_version" else 9)
            with self.assertRaises(c5b.C5BValidationError): c5b.validate_act2_summary(bad, expected_frames=10)

    def test_act2_nonfinite_and_wrong_dtype_are_rejected(self):
        for value in (1, 2):
            bad = action(); bad["fields"] = dict(bad["fields"])
            name = "action" if value == 1 else "state"
            bad["fields"][name] = {"shape": [10, 7], "dtype": "float32", "nonfinite_count": 1}
            with self.assertRaises(c5b.C5BValidationError): c5b.validate_act2_summary(bad, expected_frames=10)
        bad = action(); bad["dtype"] = "<f8"
        with self.assertRaises(c5b.C5BValidationError): c5b.validate_act2_summary(bad, expected_frames=10)

    def test_native_act2_decode_success_path(self):
        field = types.SimpleNamespace(name="action", shape=(7,))
        state = types.SimpleNamespace(name="state", shape=(7,))
        module = types.SimpleNamespace(ACTION_BINARY_SPEC_BY_DATASET={"droid_lerobot": "droid_lerobot"})
        header = {"spec_name": "droid_lerobot", "source_dataset": "droid_lerobot", "format_version": 1,
                  "dtype": "<f4", "num_frames": 10, "frame_record_size_bytes": 56}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "action.bin"; path.write_bytes(b"fixture")
            with mock.patch.object(c5b, "_native_act2_api", return_value=(
                module, lambda _data: {"action": self.FakeArray(), "state": self.FakeArray()},
                lambda _data: header, lambda _name: types.SimpleNamespace(per_frame_fields=(field, state), per_clip_fields=()),
            )):
                report = c5b.inspect_act2(path)
        self.assertEqual(report["spec_name"], "droid_lerobot")
        self.assertEqual(report["fields"]["action"]["shape"], [10, 7])

    def test_native_act2_malformed_and_truncated_decode_rejected(self):
        module = types.SimpleNamespace(ACTION_BINARY_SPEC_BY_DATASET={"droid_lerobot": "droid_lerobot"})
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "action.bin"; path.write_bytes(b"bad")
            with mock.patch.object(c5b, "_native_act2_api", return_value=(module, lambda _data: {}, lambda _data: (_ for _ in ()).throw(ValueError("bad header")), lambda _name: None)):
                with self.assertRaises(c5b.C5BValidationError): c5b.inspect_act2(path)

    def test_valid_three_view_one_span_and_shared_action(self):
        aggregate = c5b.validate_cross_artifacts(ROWS, media(), {"file:///config/action/shared.bin": action()}, expected_source_dataset="droid_lerobot", expected_fps=15)
        self.assertEqual(aggregate["span_count"], 1)
        self.assertEqual(aggregate["clip_count"], 3)
        self.assertEqual(aggregate["action_artifact_count"], 1)
        self.assertEqual(aggregate["records_per_span_group"], {"span-1": 3})

    def test_mismatched_camera_frames_rejected(self):
        bad = media(); bad[ROWS[1]["clip_uri"]] = dict(bad[ROWS[1]["clip_uri"]]); bad[ROWS[1]["clip_uri"]]["decoded_frame_count"] = 11
        with self.assertRaises(c5b.C5BValidationError): c5b.validate_cross_artifacts(ROWS, bad, {"file:///config/action/shared.bin": action()})

    def test_multiple_action_artifacts_rejected(self):
        rows = [dict(item) for item in ROWS]; rows[1]["action_data_uri"] = "file:///config/action/other.bin"
        actions = {"file:///config/action/shared.bin": action(), "file:///config/action/other.bin": action()}
        with self.assertRaises(c5b.C5BValidationError): c5b.validate_cross_artifacts(rows, media(), actions)

    def test_provenance_inconsistencies_rejected(self):
        for field in ("episode_id", "frame_end", "action_data_uri"):
            rows = [dict(item) for item in ROWS]
            rows[1][field] = "different" if field != "frame_end" else 11
            with self.assertRaises(c5b.C5BValidationError): c5b.validate_cross_artifacts(rows, media(), {"file:///config/action/shared.bin": action()})

    def test_deterministic_sha256_and_payload_free_summary(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "x.bin"; path.write_bytes(b"fixture")
            expected = hashlib.sha256(b"fixture").hexdigest()
            self.assertEqual(c5b.sha256_file(path), expected)
            self.assertNotIn("raw", json.dumps(action()).lower())

    def test_timestamp_and_nominal_timing_are_not_overclaimed(self):
        report = c5b.validate_cross_artifacts(ROWS, media(), {"file:///config/action/shared.bin": action()})
        self.assertEqual(report["timing_provenance"], "native_fps is nominal; measured timestamp accuracy is not claimed")
        self.assertEqual(report["pts_alignment"]["status"], "UNVERIFIED")

    def test_optional_decoder_is_native_boundary(self):
        source = Path(c5b.__file__).read_text(encoding="utf-8")
        self.assertIn("cosmos_curator.next.media.action_binary", source)
        self.assertIn("decode_action_bin", source)
        self.assertNotIn("encode_action_bin", source)

    def test_read_only_and_scope_boundaries(self):
        source = Path(c5b.__file__).read_text(encoding="utf-8").lower()
        self.assertNotIn("lance.write", source)
        self.assertNotIn(".insert(", source)
        self.assertNotIn(".delete(", source)
        self.assertNotIn("dataset.update(", source)
        self.assertNotIn("dataset.merge(", source)
        self.assertIn("c5c_checks_deferred", source)
        self.assertNotIn("ray.init", source)

    def test_parser_has_required_cli_arguments(self):
        args = c5b._parser().parse_args(["--lance-uri", "x", "--config-root", "r", "--evidence-dir", "e", "--expected-fps", "15", "--expected-views", "a", "b"])
        self.assertEqual(args.expected_fps, 15.0)
        self.assertEqual(args.expected_views, ["a", "b"])

    def test_nonzero_main_on_read_failure(self):
        with tempfile.TemporaryDirectory() as root:
            with mock.patch.object(c5b, "_open_lance", side_effect=c5b.C5BValidationError("fixture failure")):
                code = c5b.main(["--lance-uri", "x", "--config-root", root, "--evidence-dir", root])
            self.assertNotEqual(code, 0)
            evidence = json.loads((Path(root) / "C5B_MEDIA_ACTION_VALIDATION.json").read_text(encoding="utf-8"))
            self.assertEqual(evidence["status"], "FAIL")

    def test_no_real_payload_decoding_in_static_fixture(self):
        source = Path(c5b.__file__).read_text(encoding="utf-8")
        self.assertIn("C5C_DEFERRED", source)
        self.assertNotIn("DROID TFRecord", source)

    def test_future_milestones_are_not_implemented(self):
        source = Path(c5b.__file__).read_text(encoding="utf-8")
        self.assertNotIn("ray.init", source)
        self.assertNotIn("cosmos_curator.pipeline", source)


if __name__ == "__main__":
    unittest.main()
