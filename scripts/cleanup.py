"""Remove expired temporary and failed assets without touching final outputs."""

from __future__ import annotations

import argparse
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.cleanup import cleanup_files


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--temp-days", type=int, default=7)
    parser.add_argument("--failed-days", type=int, default=30)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    result = cleanup_files(
        args.data_root / "assets",
        args.data_root / "outputs",
        temp_days=args.temp_days,
        failed_days=args.failed_days,
        dry_run=args.dry_run,
    )
    print(f"dry_run: {result['dry_run']}")
    print(f"temporary: {result['by_kind']['temporary']}")
    print(f"failed: {result['by_kind']['failed']}")
    print(f"protected: {result['protected_count']}")


if __name__ == "__main__":
    main()
