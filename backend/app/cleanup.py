from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable


def cleanup_files(
    asset_root: Path,
    output_root: Path,
    *,
    temp_days: int,
    failed_days: int,
    dry_run: bool,
    protected_paths: Iterable[str] = (),
) -> dict:
    now = datetime.now(timezone.utc)
    protected = {Path(path).resolve() for path in protected_paths if path}
    targets = (
        ("temporary", asset_root / "processed", timedelta(days=temp_days)),
        ("temporary", asset_root / "thumbnails", timedelta(days=temp_days)),
        ("temporary", output_root / "preview", timedelta(days=temp_days)),
        ("failed", asset_root / "generated" / "failed", timedelta(days=failed_days)),
    )
    removed_count = 0
    removed_bytes = 0
    protected_count = 0
    by_kind = {"temporary": 0, "failed": 0}
    for kind, root, age in targets:
        resolved_root = root.resolve()
        if not resolved_root.is_dir():
            continue
        cutoff = now - age
        for path in resolved_root.rglob("*"):
            if not path.is_file() or path.is_symlink():
                continue
            candidate = path.resolve()
            if resolved_root not in candidate.parents:
                continue
            modified = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
            if modified >= cutoff:
                continue
            if candidate in protected:
                protected_count += 1
                continue
            removed_count += 1
            removed_bytes += path.stat().st_size
            by_kind[kind] += 1
            if not dry_run:
                path.unlink()
    return {
        "dry_run": dry_run,
        "removed_count": removed_count,
        "removed_bytes": removed_bytes,
        "protected_count": protected_count,
        "by_kind": by_kind,
    }
