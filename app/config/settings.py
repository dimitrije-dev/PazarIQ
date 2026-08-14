from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from platformdirs import user_cache_dir, user_data_dir, user_log_dir
from pydantic import BaseModel, Field


class AppSettings(BaseModel):
    app_name: str = "PazarIQ"
    app_version: str = "1.0.0"
    mode: Literal["live", "demo"] = "live"
    reuse_page_url: str = "https://data.gov.rs/sr/reuses/cenovnici-po-uredbi/"
    request_timeout: float = 45.0
    retries: int = 3
    project_root: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2])
    portable: bool = False

    @property
    def data_dir(self) -> Path:
        return (self.project_root / "data") if self.portable else Path(user_data_dir("BrandPriceMonitor", "OpenAI"))

    @property
    def cache_dir(self) -> Path:
        return (self.project_root / "data" / "cache") if self.portable else Path(user_cache_dir("BrandPriceMonitor", "OpenAI"))

    @property
    def logs_dir(self) -> Path:
        return (self.project_root / "logs") if self.portable else Path(user_log_dir("BrandPriceMonitor", "OpenAI"))

    @property
    def reports_dir(self) -> Path:
        return self.project_root / "reports"

    @property
    def database_path(self) -> Path:
        return self.data_dir / ("brand_price_monitor_demo.db" if self.mode == "demo" else "brand_price_monitor.db")

    def ensure_directories(self) -> None:
        for path in (self.data_dir, self.cache_dir, self.logs_dir, self.reports_dir):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=2)
def get_settings(mode: str = "live", portable: bool = False) -> AppSettings:
    settings = AppSettings(mode=mode, portable=portable)  # type: ignore[arg-type]
    settings.ensure_directories()
    return settings
