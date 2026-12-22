from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from twiggy.infrastructure.database.dataset_loader import (
    DatasetValidationError,
    validate_and_load_dataset,
)

DEFAULT_RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"


def main() -> int:
    """Validate raw Twiggy dataset files and print a summary report."""
    parser = argparse.ArgumentParser(description="Validate official Twiggy Genie datasets.")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--source", choices=["json", "csv"], default="json")
    parser.add_argument("--no-parity", action="store_true")
    args = parser.parse_args()

    try:
        report = validate_and_load_dataset(
            args.raw_dir,
            source=args.source,
            check_parity=not args.no_parity,
        )
    except DatasetValidationError as exc:
        print(json.dumps({"valid": False, "errors": exc.errors}, indent=2), file=sys.stderr)
        return 1

    summary = asdict(report)
    summary.pop("restaurants", None)
    summary.pop("dishes", None)
    summary["valid"] = True
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
