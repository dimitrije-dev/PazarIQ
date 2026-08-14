from __future__ import annotations

import hashlib
import json
import logging
import random
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx

from app.sources.base import ResourceInfo, SourceError

log = logging.getLogger(__name__)


@dataclass(slots=True)
class CacheResult:
    path: Path
    from_cache: bool
    sha256: str
    etag: str | None = None
    last_modified: str | None = None
    content_length: int | None = None


class ResourceDownloader:
    def __init__(self, cache_dir: Path, timeout: float = 45, retries: int = 3):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout
        self.retries = retries

    def _paths(self, resource: ResourceInfo) -> tuple[Path, Path]:
        key = hashlib.sha256((resource.permalink or resource.url).encode()).hexdigest()[:20]
        safe_name = Path(urlparse(resource.url).path).name or resource.filename
        folder = self.cache_dir / key
        folder.mkdir(parents=True, exist_ok=True)
        return folder / safe_name, folder / "metadata.json"

    def download(self, resource: ResourceInfo, force: bool = False) -> CacheResult:
        local = Path(resource.url.removeprefix("file://"))
        if local.exists():
            digest = hashlib.sha256(local.read_bytes()).hexdigest()
            return CacheResult(local, True, digest, content_length=local.stat().st_size)
        target, metadata_path = self._paths(resource)
        old: dict = {}
        if metadata_path.exists():
            try:
                old = json.loads(metadata_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                old = {}
        if target.exists() and not force and resource.sha1 and old.get("source_sha1") == resource.sha1:
            return CacheResult(target, True, old.get("sha256", ""), old.get("etag"), old.get("last_modified"), target.stat().st_size)
        headers = {"User-Agent": "BrandPriceMonitor/1.0"}
        if target.exists() and not force:
            if old.get("etag"):
                headers["If-None-Match"] = old["etag"]
            if old.get("last_modified"):
                headers["If-Modified-Since"] = old["last_modified"]
        last_error: Exception | None = None
        for attempt in range(self.retries):
            temp = target.with_suffix(target.suffix + ".part")
            try:
                digest = hashlib.sha256()
                with httpx.stream("GET", resource.url, headers=headers, timeout=httpx.Timeout(self.timeout, read=max(self.timeout, 180)), follow_redirects=True) as response:
                    if response.status_code == 304 and target.exists():
                        return CacheResult(target, True, old.get("sha256", ""), old.get("etag"), old.get("last_modified"), target.stat().st_size)
                    response.raise_for_status()
                    with temp.open("wb") as handle:
                        for chunk in response.iter_bytes(1024 * 1024):
                            handle.write(chunk)
                            digest.update(chunk)
                    temp.replace(target)
                    metadata = {
                        "resource_url": resource.url,
                        "permalink": resource.permalink,
                        "filename": resource.filename,
                        "source_sha1": resource.sha1,
                        "sha256": digest.hexdigest(),
                        "etag": response.headers.get("etag"),
                        "last_modified": response.headers.get("last-modified"),
                        "content_length": target.stat().st_size,
                        "downloaded_at": datetime.now(timezone.utc).isoformat(),
                    }
                    metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
                    return CacheResult(target, False, digest.hexdigest(), metadata["etag"], metadata["last_modified"], target.stat().st_size)
            except (httpx.HTTPError, OSError) as exc:
                last_error = exc
                temp.unlink(missing_ok=True)
                if attempt + 1 < self.retries:
                    time.sleep((2**attempt) + random.random() * 0.2)
        raise SourceError(f"Failed to download {resource.filename}: {last_error}") from last_error
