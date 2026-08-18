import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.cleanup import cleanup_files


def make_old(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"old")
    old_time = (datetime.now(timezone.utc) - timedelta(days=10)).timestamp()
    os.utime(path, (old_time, old_time))


def test_cleanup_only_removes_expired_whitelisted_files(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    outputs = tmp_path / "outputs"
    processed = assets / "processed" / "old.png"
    thumbnails = assets / "thumbnails" / "old-thumb.png"
    failed = assets / "generated" / "failed" / "old.mp4"
    preview = outputs / "preview" / "old-preview.mp4"
    final = outputs / "final" / "old-final.mp4"
    protected = assets / "processed" / "protected.png"
    for path in (processed, thumbnails, failed, preview, final, protected):
        make_old(path)

    dry_run = cleanup_files(
        assets,
        outputs,
        temp_days=7,
        failed_days=30,
        dry_run=True,
        protected_paths=[str(protected)],
    )
    assert dry_run["removed_count"] == 3
    assert dry_run["protected_count"] == 1
    assert final.is_file()

    result = cleanup_files(
        assets,
        outputs,
        temp_days=7,
        failed_days=5,
        dry_run=False,
        protected_paths=[str(protected)],
    )
    assert result["removed_count"] == 4
    assert not processed.is_file()
    assert not thumbnails.is_file()
    assert not failed.is_file()
    assert not preview.is_file()
    assert protected.is_file()
    assert final.is_file()
