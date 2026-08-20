from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)


@dataclass(slots=True)
class CacheUsage:
    files: int
    bytes: int

    @property
    def readable(self) -> str:
        value = float(self.bytes)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if value < 1024 or unit == "TB":
                return f"{value:,.1f} {unit}"
            value /= 1024
        return f"{value:,.1f} TB"


def cache_usage(cache_dir: Path) -> CacheUsage:
    files = [path for path in cache_dir.rglob("*") if path.is_file()] if cache_dir.exists() else []
    return CacheUsage(len(files), sum(path.stat().st_size for path in files))


def purge_cache(cache_dir: Path, older_than_days: int | None = None, keep: tuple[str, ...] = ("source_catalog.json",)) -> CacheUsage:
    """Delete downloaded price files; the history in SQLite is what the app relies on.

    Datasets are re-downloaded on demand, so the cache is disposable — but the
    catalog stays, because losing it forces a full discovery on the next start.
    """
    if not cache_dir.exists():
        return CacheUsage(0, 0)
    cutoff = time.time() - older_than_days * 86400 if older_than_days else None
    removed_files, removed_bytes = 0, 0
    for path in sorted(cache_dir.rglob("*"), key=lambda item: len(item.parts), reverse=True):
        if path.name in keep:
            continue
        try:
            if path.is_file():
                if cutoff is not None and path.stat().st_mtime >= cutoff:
                    continue
                size = path.stat().st_size
                path.unlink()
                removed_files += 1
                removed_bytes += size
            elif path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        except OSError as exc:
            log.warning("Could not remove %s: %s", path, exc)
    return CacheUsage(removed_files, removed_bytes)


def clear_cached_paths(db) -> None:
    """Forget file locations that no longer exist so validation reruns cleanly."""
    from sqlalchemy import select

    from app.database.models import ResourceSource

    with db.session() as session:
        for record in session.scalars(select(ResourceSource).where(ResourceSource.cached_path.is_not(None))):
            if not Path(record.cached_path).exists():
                record.cached_path = None


def directory_size(path: Path) -> str:
    return cache_usage(path).readable


__all__ = ["CacheUsage", "cache_usage", "purge_cache", "clear_cached_paths", "directory_size"]
