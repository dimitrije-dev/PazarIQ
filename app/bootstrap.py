from __future__ import annotations

import logging
from dataclasses import dataclass

from app.config.settings import AppSettings
from app.database.session import Database
from app.demo.provider import DemoProvider
from app.ingestion.downloader import ResourceDownloader
from app.reporting.report_service import ReportService
from app.services.analysis_service import AnalysisService
from app.services.brand_service import BrandService
from app.sources.data_gov_rs import DataGovRsProvider


@dataclass(slots=True)
class ApplicationContext:
    settings: AppSettings
    db: Database
    brand_service: BrandService
    analysis_service: AnalysisService
    report_service: ReportService
    provider: object


def bootstrap(settings: AppSettings) -> ApplicationContext:
    settings.ensure_directories()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[logging.FileHandler(settings.logs_dir / "brand-price-monitor.log", encoding="utf-8"), logging.StreamHandler()],
        force=True,
    )
    db = Database(settings.database_path)
    db.initialize()
    downloader = ResourceDownloader(settings.cache_dir, settings.request_timeout, settings.retries)
    analysis = AnalysisService(db, downloader)
    provider = DemoProvider() if settings.mode == "demo" else DataGovRsProvider(settings.reuse_page_url, settings.request_timeout, settings.retries)
    return ApplicationContext(settings, db, BrandService(db), analysis, ReportService(db, analysis, settings.reports_dir), provider)

