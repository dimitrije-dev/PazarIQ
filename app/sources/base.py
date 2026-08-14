from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class ResourceInfo:
    url: str
    filename: str
    mime_type: str | None = None
    size_bytes: int | None = None
    sha1: str | None = None
    permalink: str | None = None
    description: str = ""
    score: int = 0


@dataclass(slots=True)
class DatasetInfo:
    url: str
    title: str = ""
    organization_name: str = "Unknown retailer"
    portal_id: str | None = None
    resources: list[ResourceInfo] = field(default_factory=list)


class SourceError(RuntimeError):
    """Recoverable official-source problem."""

