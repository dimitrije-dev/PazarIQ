from __future__ import annotations

from app.sources.base import ResourceInfo


EXCLUDED_HINTS = ("ean", "sifarnik", "spisak-mpo", "spisak_mpo", "dokument", "documentation", "uputstvo")
PRICE_HINTS = ("cene-proizvoda", "cene_proizvoda", "cenovnik", "price")


def score_resource(resource: ResourceInfo) -> int:
    name = resource.filename.lower()
    mime = (resource.mime_type or "").lower()
    score = 0
    if name.endswith(".csv"):
        score += 40
    if "text/csv" in mime or mime == "csv":
        score += 30
    if any(hint in name for hint in PRICE_HINTS):
        score += 40
    if any(hint in name for hint in EXCLUDED_HINTS):
        score -= 100
    resource.score = score
    return score


def select_price_resources(resources: list[ResourceInfo]) -> list[ResourceInfo]:
    candidates = [resource for resource in resources if score_resource(resource) >= 50]
    return sorted(candidates, key=lambda resource: (-resource.score, resource.filename.lower()))

