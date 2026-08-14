from app.demo.provider import DemoProvider
from app.ingestion.downloader import ResourceDownloader
from app.services.analysis_service import AnalysisOptions, AnalysisService
from app.services.brand_service import BrandService


def test_database_seed_and_brand_crud(database):
    service = BrandService(database)
    assert service.get_selected_brand().name == "Benlian"
    created = service.add_brand("Example", select_brand=True)
    service.add_alias(created.id, "Example Foods")
    assert service.get_selected_brand().name == "Example"
    assert service.get_selected_brand().aliases[0].source_value == "Example Foods"


def test_demo_analysis_is_idempotent_and_learns_aliases(database, tmp_path):
    brands = BrandService(database)
    brand = brands.get_selected_brand()
    service = AnalysisService(database, ResourceDownloader(tmp_path / "cache"))
    datasets = DemoProvider().discover()
    first = service.run(brand.id, datasets, AnalysisOptions(generate_excel=False, generate_html=False, generate_charts=False), mode="demo")
    second = service.run(brand.id, datasets, AnalysisOptions(generate_excel=False, generate_html=False, generate_charts=False), mode="demo")
    assert first.products_found == 2
    assert first.retailers_processed == 2
    assert first.observations_added == 8
    assert second.observations_added == 0
    assert len(brands.get_selected_brand().aliases) >= 2
    discovered = brands.discover_cached_brand_values()
    assert "Benlian Food" in discovered
    assert "BENLIAN" in discovered
