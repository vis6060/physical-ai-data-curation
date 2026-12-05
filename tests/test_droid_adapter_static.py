"""Dataset-free static tests for the C3 adapter implementation."""

from __future__ import annotations

import ast
import importlib.util
import re
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ADAPTER_PATH = PROJECT_ROOT / "src" / "droid_adapter.py"
HARNESS_PATH = PROJECT_ROOT / "scripts" / "run_c3_adapter_validation.py"


def load_adapter_module():
    spec = importlib.util.spec_from_file_location("c3_droid_adapter_static", ADAPTER_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError("adapter module spec could not be created")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class DroidAdapterStaticTests(unittest.TestCase):
    def test_adapter_parses_and_imports_without_tensorflow(self):
        source = ADAPTER_PATH.read_text(encoding="utf-8")
        ast.parse(source, filename=str(ADAPTER_PATH))
        module = load_adapter_module()
        self.assertEqual(module.CANONICAL_SCHEMA_VERSION, "1.0.0")

    def test_deterministic_ids_are_stable_and_scoped(self):
        module = load_adapter_module()
        first = module.deterministic_id("DROID-100", "1.0.0", "recording-a")
        second = module.deterministic_id("DROID-100", "1.0.0", "recording-a")
        step = module.deterministic_id("DROID-100", "1.0.0", "recording-a", step_index=0)
        self.assertEqual(first, second)
        self.assertTrue(first.startswith("droid100:episode:"))
        self.assertTrue(step.startswith("droid100:step:"))
        self.assertNotEqual(first, step)
        self.assertRegex(first, r"^droid100:episode:[0-9a-f]{64}$")

    def test_randomized_hash_and_runtime_path_are_absent(self):
        source = ADAPTER_PATH.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\bhash\s*\(", source))
        self.assertNotIn("/home/vis60", source)
        self.assertNotIn("physical-ai-data-curation-runtime", source)

    def test_prohibited_runtime_operations_are_absent_from_adapter(self):
        source = ADAPTER_PATH.read_text(encoding="utf-8").lower()
        for prohibited in (
            "download_and_prepare",
            "import ray",
            "import lance",
            "cosmos_curator",
            "write_bytes",
            "videowriter",
        ):
            self.assertNotIn(prohibited, source)

    def test_harness_defines_required_evidence_outputs(self):
        source = HARNESS_PATH.read_text(encoding="utf-8")
        for filename in (
            "C3_PC_VALIDATION.json",
            "C3_RUNTIME_SCHEMA.json",
            "C3_EPISODE_SUMMARY.jsonl",
            "C3_SAMPLE_CANONICAL.json",
            "C3_PC_SUMMARY.txt",
        ):
            self.assertIn(filename, source)

    def test_harness_has_no_c4_execution_path(self):
        source = HARNESS_PATH.read_text(encoding="utf-8").lower()
        self.assertNotIn("cosmos curator", source)
        self.assertNotIn("import ray", source)
        self.assertNotIn("import lance", source)
        self.assertIn("c4_executed=no", source)


if __name__ == "__main__":
    unittest.main()
