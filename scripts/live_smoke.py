from __future__ import annotations

import argparse
from pathlib import Path

from app.bootstrap import bootstrap
from app.config.settings import AppSettings
from app.ingestion.csv_reader import scan_brand_rows, validate_price_csv
from app.ingestion.resource_selector import select_price_resources


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-download-mb", type=int, default=150)
    parser.add_argument("--max-sources", type=int, default=27)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    settings = AppSettings(portable=True, project_root=root)
    context = bootstrap(settings)
    urls = context.provider.discover_dataset_urls()
    print(f"reuse_page=ok datasets={len(urls)}")
    match = None
    compatible = 0
    for index, url in enumerate(urls[:args.max_sources], 1):
        dataset = context.provider.parse_dataset_page(url)
        resources = select_price_resources(dataset.resources)
        print(f"[{index}/{len(urls)}] {dataset.organization_name}: {len(resources)} price resource(s)")
        for resource in resources:
            if resource.size_bytes and resource.size_bytes > args.max_download_mb * 1024 * 1024:
                print(f"  skip {resource.filename}: {resource.size_bytes / 1024**2:.1f} MB")
                continue
            cached = context.analysis_service.downloader.download(resource)
            valid, reason, fmt = validate_price_csv(cached.path)
            print(f"  schema={'ok' if valid else reason} delimiter={fmt.separator!r}")
            if valid:
                compatible += 1
                rows = scan_brand_rows(cached.path, "Benlian")
                if rows:
                    match = (dataset, resource, rows)
                    break
        if match:
            break
    assert compatible, "No real compatible resource was found"
    assert match, "No real Benlian match was found within the bounded sources"
    dataset, resource, rows = match
    print(f"benlian_match=ok retailer={dataset.organization_name!r} resource={resource.filename!r} rows={len(rows)} raw_brand={rows[0]['brand_raw']!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

