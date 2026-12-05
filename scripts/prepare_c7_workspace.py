"""Prepare a non-destructive C7 Lance working copy for native embeddings."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

try:
    from scripts import c7_embeddings_common as c7
except ModuleNotFoundError:  # pragma: no cover - direct script support
    import c7_embeddings_common as c7


def _load_lance() -> Any:
    try:
        import lance
    except ImportError as exc:  # pragma: no cover - PC runtime only
        raise RuntimeError(f"Lance is required for C7 workspace preparation: {exc}") from exc
    return lance


def _open_dataset(lance_uri: str) -> Any:
    return _load_lance().dataset(lance_uri)


def _dataset_version(dataset: Any) -> Any:
    value = getattr(dataset, "version", None)
    return value() if callable(value) else value


def _read_rows(dataset: Any, columns: Sequence[str]) -> list[Mapping[str, Any]]:
    table = dataset.to_table(columns=list(columns))
    return list(table.to_pylist()) if hasattr(table, "to_pylist") else list(table)


def _row_count(dataset: Any, rows: Sequence[Mapping[str, Any]]) -> int:
    count = getattr(dataset, "count_rows", None)
    if callable(count):
        return int(count())
    return len(rows)


def validate_paths(source_lance: Path, destination_lance: Path) -> None:
    if source_lance.resolve() == destination_lance.resolve():
        raise ValueError("destination Lance path must differ from source Lance path")
    if not source_lance.exists():
        raise FileNotFoundError(f"source Lance dataset does not exist: {source_lance}")
    if destination_lance.exists():
        raise FileExistsError(f"destination already exists; refusing to overwrite: {destination_lance}")


def prepare_workspace(source_lance: Path, destination_lance: Path, evidence_dir: Path) -> dict[str, Any]:
    validate_paths(source_lance, destination_lance)
    source = _open_dataset(str(source_lance))
    source_schema = getattr(source, "schema", None)
    if callable(source_schema):
        source_schema = source_schema()
    source_names = c7.schema_names(source_schema)
    existing_embeddings = sorted(name for name in source_names if name.startswith("embedding_"))
    if existing_embeddings:
        raise ValueError(f"source already contains C7 embedding columns: {existing_embeddings}")
    source_rows = _read_rows(source, c7.BASE_FIELDS)
    source_count = _row_count(source, source_rows)
    if source_count != len(source_rows):
        raise ValueError(f"source row-count readback mismatch: count_rows={source_count}, rows={len(source_rows)}")

    destination_lance.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source_lance, destination_lance)
    destination = _open_dataset(str(destination_lance))
    destination_schema = getattr(destination, "schema", None)
    if callable(destination_schema):
        destination_schema = destination_schema()
    destination_names = c7.schema_names(destination_schema)
    destination_rows = _read_rows(destination, c7.BASE_FIELDS)
    destination_count = _row_count(destination, destination_rows)
    if destination_count != source_count:
        raise ValueError(f"copied row count differs: source={source_count}, destination={destination_count}")
    if set(c7.BASE_FIELDS) - set(destination_names):
        missing = sorted(set(c7.BASE_FIELDS) - set(destination_names))
        raise ValueError(f"copied dataset is missing base fields: {missing}")
    if any(name.startswith("embedding_") for name in destination_names):
        raise ValueError("fresh C7 working copy unexpectedly contains embedding columns")

    evidence = {
        "milestone": "C7",
        "status": "PASS",
        "source_lance_uri": str(source_lance),
        "destination_lance_uri": str(destination_lance),
        "source_lance_version": _dataset_version(source),
        "destination_initial_lance_version": _dataset_version(destination),
        "source_schema_fields": source_names,
        "destination_schema_fields": destination_names,
        "base_fields": list(c7.BASE_FIELDS),
        "source_row_count": source_count,
        "destination_row_count": destination_count,
        "row_count_preserved": source_count == destination_count,
        "base_fingerprint_sha256": c7.base_fingerprint(source_rows),
        "destination_base_fingerprint_sha256": c7.base_fingerprint(destination_rows),
        "base_fingerprint_matches": c7.base_fingerprint(source_rows) == c7.base_fingerprint(destination_rows),
        "clip_ids": sorted(str(row.get("clip_id")) for row in source_rows),
        "span_group_ids": sorted(str(row.get("span_group_id")) for row in source_rows),
        "views": sorted(str(row.get("view_name")) for row in source_rows),
        "row_identities": [list(identity) for identity in c7.row_identity(source_rows)],
        "source_datasets": sorted({str(row.get("source_dataset")) for row in source_rows}),
        "task_names": sorted({str(row.get("task_name")) for row in source_rows}),
        "artifact_uris": {
            "clip_uri": sorted(str(row.get("clip_uri")) for row in source_rows),
            "action_data_uri": sorted(str(row.get("action_data_uri")) for row in source_rows),
        },
        "embedding_columns_present": sorted(set(source_names) & set(c7.EMBEDDING_FIELDS)),
        "action_embedding_status": c7.ACTION_EMBEDDING_STATUS,
        "action_embedding_reason": c7.ACTION_EMBEDDING_REASON,
        "read_only_source": True,
        "media_and_action_payloads_copied": False,
    }
    if not evidence["base_fingerprint_matches"]:
        evidence["status"] = "FAIL"
        raise RuntimeError("copied base fingerprint does not match source")
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "C7_PRE_EMBED_BASELINE.json").write_text(
        json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return evidence


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare a non-destructive C7 Lance working copy.")
    parser.add_argument("--source-lance", required=True, help="Source C4-C6 Lance dataset path")
    parser.add_argument("--destination-lance", required=True, help="New C7 working-copy Lance dataset path")
    parser.add_argument("--evidence-dir", required=True, help="Directory for C7 baseline evidence")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        evidence = prepare_workspace(Path(args.source_lance), Path(args.destination_lance), Path(args.evidence_dir))
    except Exception as exc:  # pragma: no cover - runtime error evidence
        print(json.dumps({"milestone": "C7", "status": "FAIL", "errors": [f"{type(exc).__name__}: {exc}"]}, indent=2))
        return 1
    print(json.dumps(evidence, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
