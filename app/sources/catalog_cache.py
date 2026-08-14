from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.sources.base import DatasetInfo, ResourceInfo


def save_catalog(path: Path, datasets: list[DatasetInfo]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "datasets": [asdict(dataset) for dataset in datasets],
    }
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def load_catalog(path: Path, max_age: timedelta = timedelta(hours=24)) -> tuple[list[DatasetInfo], bool]:
    if not path.exists():
        return [], False
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        saved_at = datetime.fromisoformat(payload["saved_at"])
        if saved_at.tzinfo is None:
            saved_at = saved_at.replace(tzinfo=timezone.utc)
        datasets = []
        for item in payload.get("datasets", []):
            resources = [ResourceInfo(**resource) for resource in item.pop("resources", [])]
            datasets.append(DatasetInfo(**item, resources=resources))
        return datasets, datetime.now(timezone.utc) - saved_at <= max_age
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return [], False
