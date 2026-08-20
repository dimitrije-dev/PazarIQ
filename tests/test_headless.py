from app.bootstrap import ApplicationContext
from app.config.settings import AppSettings
from app.demo.provider import DemoProvider
from app.headless import HeadlessRequest, run_headless, select_datasets
from app.ingestion.downloader import ResourceDownloader
from app.reporting.report_service import ReportService
from app.services.alert_service import AlertService
from app.services.analysis_service import AnalysisService
from app.services.brand_service import BrandService
from app.sources.base import DatasetInfo, ResourceInfo


def dataset(name: str, size: int) -> DatasetInfo:
    return DatasetInfo(url=f"https://example.test/{name}", organization_name=name, resources=[ResourceInfo(url="u", filename="f", size_bytes=size)])


def context(database, tmp_path) -> ApplicationContext:
    settings = AppSettings(mode="demo", portable=True)
    downloader = ResourceDownloader(tmp_path / "cache")
    analysis = AnalysisService(database, downloader)
    return ApplicationContext(settings, database, BrandService(database), analysis, ReportService(database, analysis, tmp_path / "reports"), DemoProvider())


def test_quick_selection_stays_bounded():
    datasets = [dataset("small", 1024), dataset("national", 900 * 1024 * 1024), dataset("also-small", 2048)]
    chosen = select_datasets(datasets, HeadlessRequest(limit=2))
    assert [item.organization_name for item in chosen] == ["small", "also-small"]
    assert len(select_datasets(datasets, HeadlessRequest(all_retailers=True))) == 3


def test_headless_run_updates_history_and_evaluates_alerts(database, tmp_path):
    application = context(database, tmp_path)
    brand = application.brand_service.get_selected_brand()
    AlertService(database).add_alert(brand.id, "price_below", 300)
    assert run_headless(application, HeadlessRequest(reports=False)) == 0
    assert application.analysis_service.history_rows(brand.id)
    assert AlertService(database).recent_events(brand.id)


def test_headless_reports_an_unknown_brand_without_running(database, tmp_path):
    application = context(database, tmp_path)
    assert run_headless(application, HeadlessRequest(brand="Nonexistent", reports=False)) == 2
