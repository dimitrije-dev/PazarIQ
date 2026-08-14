from app.ingestion.resource_selector import select_price_resources
from app.sources.data_gov_rs import DataGovRsProvider
from app.sources.catalog_cache import load_catalog, save_catalog


def test_reuse_page_discovery_is_scoped_and_deduplicated(fixtures_dir):
    html = (fixtures_dir / "reuse_page.html").read_text()
    provider = DataGovRsProvider("https://data.gov.rs/sr/reuses/test/")
    try:
        urls = provider.discover_dataset_urls(html)
    finally:
        provider.close()
    assert urls == ["https://data.gov.rs/sr/datasets/price-list-a/", "https://data.gov.rs/sr/datasets/price-list-b/"]


def test_dataset_page_json_ld_parsing(fixtures_dir):
    provider = DataGovRsProvider("https://data.gov.rs/sr/reuses/test/")
    try:
        dataset = provider.parse_dataset_page("https://data.gov.rs/sr/datasets/x/", (fixtures_dir / "dataset_page.html").read_text())
    finally:
        provider.close()
    assert dataset.organization_name == "Example Retail Group"
    assert dataset.portal_id == "dataset-123"
    assert len(dataset.resources) == 2
    assert dataset.resources[1].size_bytes == 2048


def test_resource_selection_excludes_auxiliary_file(fixtures_dir):
    provider = DataGovRsProvider("https://data.gov.rs/sr/reuses/test/")
    try:
        dataset = provider.parse_dataset_page("https://data.gov.rs/sr/datasets/x/", (fixtures_dir / "dataset_page.html").read_text())
    finally:
        provider.close()
    selected = select_price_resources(dataset.resources)
    assert [resource.filename for resource in selected] == ["cene-proizvoda-example.csv"]


def test_source_catalog_roundtrip(tmp_path, fixtures_dir):
    provider = DataGovRsProvider("https://data.gov.rs/sr/reuses/test/")
    try:
        dataset = provider.parse_dataset_page("https://data.gov.rs/sr/datasets/x/", (fixtures_dir / "dataset_page.html").read_text())
    finally:
        provider.close()
    target = tmp_path / "catalog.json"
    save_catalog(target, [dataset])
    loaded, fresh = load_catalog(target)
    assert fresh
    assert loaded[0].organization_name == "Example Retail Group"
    assert loaded[0].resources[1].filename == "cene-proizvoda-example.csv"
