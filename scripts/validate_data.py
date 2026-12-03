#!/usr/bin/env python3
"""Coteja todos los valores y su procedencia con las fuentes originales."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .build_data import ROOT, build_dataset, load_json, load_sources
except ImportError:
    from build_data import ROOT, build_dataset, load_json, load_sources


def validate_repository(root: Path) -> list[str]:
    try:
        manifest = load_json(root / "data" / "source_manifest.json")
        load_sources(root, manifest, download=False)
        expected = build_dataset(root, manifest)
        observed = load_json(root / "forecasts.json")
    except (OSError, ValueError, KeyError) as error:
        return [str(error)]

    # Normaliza las claves de año al formato JSON antes de comparar.
    expected = json.loads(json.dumps(expected))
    if observed != expected:
        return ["forecasts.json difiere de las fuentes. Regenera con python scripts/build_data.py."]
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    errors = validate_repository(args.root.resolve())
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    data = load_json(args.root / "forecasts.json")
    print(
        f"VALIDACIÓN OK | variables={len(data['actual'])} | "
        f"vintages={len(data['vintages'])} | último={data['meta']['latestReport']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
