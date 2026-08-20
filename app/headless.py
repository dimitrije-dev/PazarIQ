from __future__ import annotations

import logging
from dataclasses import dataclass

from app.bootstrap import ApplicationContext
from app.services.alert_service import AlertService
from app.services.analysis_service import AnalysisOptions

log = logging.getLogger(__name__)

QUICK_LIMIT = 4
QUICK_MAX_BYTES = 110 * 1024 * 1024


@dataclass(slots=True)
class HeadlessRequest:
    brand: str | None = None
    all_retailers: bool = False
    limit: int = QUICK_LIMIT
    email: bool = False
    force_refresh: bool = False
    reports: bool = True


def select_datasets(datasets: list, request: HeadlessRequest) -> list:
    """Mirror the desktop quick selection so a scheduled run stays bounded."""
    if request.all_retailers:
        return list(datasets)
    chosen = []
    for dataset in datasets:
        if len(chosen) >= max(1, request.limit):
            break
        size = sum(resource.size_bytes or 0 for resource in dataset.resources)
        if size == 0 or size <= QUICK_MAX_BYTES:
            chosen.append(dataset)
    return chosen or list(datasets)[: max(1, request.limit)]


def run_headless(context: ApplicationContext, request: HeadlessRequest) -> int:
    """Run the complete workflow without a window, for cron, launchd, or Task Scheduler."""
    brands = context.brand_service
    if request.brand:
        match = next((brand for brand in brands.list_brands() if brand.name.casefold() == request.brand.casefold()), None)
        if match is None:
            available = ", ".join(brand.name for brand in brands.list_brands())
            log.error("Brand %r is not configured. Available brands: %s", request.brand, available)
            return 2
        brand_id, brand_name = match.id, match.name
    else:
        selected = brands.get_selected_brand()
        brand_id, brand_name = selected.id, selected.name
    log.info("Headless analysis started for %s", brand_name)
    datasets = select_datasets(context.provider.discover(), request)
    log.info("Selected %d retailer datasets", len(datasets))
    options = AnalysisOptions(
        force_refresh=request.force_refresh, generate_excel=request.reports, generate_html=request.reports,
        generate_charts=request.reports, send_email=request.email,
    )
    result = context.analysis_service.run(
        brand_id, datasets, options,
        progress=lambda value, message: log.info("%3d%%  %s", value, message),
        mode=context.settings.mode,
    )
    if request.reports or request.email:
        context.report_service.generate(result, options)
        for path in result.report_files:
            log.info("Report written: %s", path)
    hits = AlertService(context.db).evaluate(brand_id, result.current, result.changes, result.run_id)
    result.alerts = hits
    for hit in hits:
        log.warning("ALERT  %s", hit.message)
    if request.email:
        from app.email.delivery import send_report
        try:
            send_report(result)
            result.email_status = "sent"
            log.info("Report emailed")
        except Exception as exc:
            result.email_status = f"failed: {exc}"
            log.error("Email delivery failed: %s", exc)
    log.info(
        "Finished: status=%s products=%d retailers=%d new_observations=%d alerts=%d",
        result.status, result.products_found, result.retailers_processed, result.observations_added, len(hits),
    )
    if result.warnings:
        for warning in result.warnings:
            log.warning("%s", warning)
    return 0 if result.status.startswith("completed") else 1
