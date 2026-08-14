from __future__ import annotations

from pathlib import Path

from app.sources.base import DatasetInfo, ResourceInfo


class DemoProvider:
    def discover(self, progress=None) -> list[DatasetInfo]:
        root = Path(__file__).parent
        datasets = []
        for index, (organization, filename) in enumerate((("Demo Market North", "demo_north.csv"), ("Demo Market South", "demo_south.csv")), start=1):
            path = root / filename
            if progress:
                progress(index, 2, organization)
            datasets.append(DatasetInfo(
                url=f"demo://{organization.lower().replace(' ', '-')}", title="Offline demonstration price list",
                organization_name=organization, portal_id=f"demo-{index}",
                resources=[ResourceInfo(url=str(path), filename=f"cene-proizvoda-{filename}", mime_type="text/csv", size_bytes=path.stat().st_size)],
            ))
        return datasets

