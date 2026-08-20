from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Brand(Base):
    __tablename__ = "brands"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    normalized_name: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    selected: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    aliases: Mapped[list["BrandAlias"]] = relationship(back_populates="brand", cascade="all, delete-orphan")


class BrandAlias(Base):
    __tablename__ = "brand_aliases"
    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), index=True)
    source_value: Mapped[str] = mapped_column(String(240))
    normalized_value: Mapped[str] = mapped_column(String(240), index=True)
    brand: Mapped[Brand] = relationship(back_populates="aliases")
    __table_args__ = (UniqueConstraint("brand_id", "normalized_value"),)


class DatasetSource(Base):
    __tablename__ = "dataset_sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(Text, unique=True)
    title: Mapped[str] = mapped_column(String(400), default="")
    organization_name: Mapped[str] = mapped_column(String(240), default="Unknown retailer", index=True)
    portal_id: Mapped[str | None] = mapped_column(String(64))
    discovered_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_checked_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    resources: Mapped[list["ResourceSource"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")


class ResourceSource(Base):
    __tablename__ = "resource_sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("dataset_sources.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(Text)
    permalink: Mapped[str | None] = mapped_column(Text)
    filename: Mapped[str] = mapped_column(String(500))
    mime_type: Mapped[str | None] = mapped_column(String(120))
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    sha1: Mapped[str | None] = mapped_column(String(40), index=True)
    etag: Mapped[str | None] = mapped_column(String(300))
    last_modified: Mapped[str | None] = mapped_column(String(200))
    cached_path: Mapped[str | None] = mapped_column(Text)
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime)
    compatible: Mapped[bool | None] = mapped_column(Boolean)
    compatibility_note: Mapped[str | None] = mapped_column(Text)
    dataset: Mapped[DatasetSource] = relationship(back_populates="resources")
    __table_args__ = (UniqueConstraint("dataset_id", "url"),)


class RetailOrganization(Base):
    __tablename__ = "retail_organizations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(240), unique=True, index=True)
    dataset_url: Mapped[str | None] = mapped_column(Text)
    formats: Mapped[list["RetailFormat"]] = relationship(back_populates="organization")


class RetailFormat(Base):
    __tablename__ = "retail_formats"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("retail_organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(240), index=True)
    normalized_name: Mapped[str] = mapped_column(String(240), index=True)
    organization: Mapped[RetailOrganization] = relationship(back_populates="formats")
    __table_args__ = (UniqueConstraint("organization_id", "normalized_name"),)


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id"), index=True)
    ean: Mapped[str | None] = mapped_column(String(32), index=True)
    name: Mapped[str] = mapped_column(String(600))
    normalized_name: Mapped[str] = mapped_column(String(600), index=True)
    unit: Mapped[str | None] = mapped_column(String(80))
    category_code: Mapped[str | None] = mapped_column(String(100))
    category_name: Mapped[str | None] = mapped_column(String(300))
    brand: Mapped[Brand] = relationship()
    __table_args__ = (
        Index("ix_products_brand_ean", "brand_id", "ean"),
        UniqueConstraint("brand_id", "ean", name="uq_product_brand_ean"),
    )


class RetailerProduct(Base):
    __tablename__ = "retailer_products"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    retailer_id: Mapped[int] = mapped_column(ForeignKey("retail_formats.id"), index=True)
    source_name: Mapped[str] = mapped_column(String(600))
    source_brand: Mapped[str] = mapped_column(String(240))
    source_ean: Mapped[str | None] = mapped_column(String(64))
    __table_args__ = (UniqueConstraint("product_id", "retailer_id", "source_name"),)


class PriceObservation(Base):
    __tablename__ = "price_observations"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    retailer_id: Mapped[int] = mapped_column(ForeignKey("retail_formats.id"), index=True)
    resource_id: Mapped[int | None] = mapped_column(ForeignKey("resource_sources.id"), index=True)
    price_list_date: Mapped[date] = mapped_column(Date, index=True)
    regular_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    discount_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    discount_start: Mapped[date | None] = mapped_column(Date)
    discount_end: Mapped[date | None] = mapped_column(Date)
    effective_price: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    vat_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    source_fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    raw_json: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    product: Mapped[Product] = relationship()
    retailer: Mapped[RetailFormat] = relationship()


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id"), index=True)
    mode: Mapped[str] = mapped_column(String(20), default="live")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(40), default="running", index=True)
    products_found: Mapped[int] = mapped_column(Integer, default=0)
    retailers_processed: Mapped[int] = mapped_column(Integer, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    results: Mapped[list["AnalysisRetailerResult"]] = relationship(back_populates="run", cascade="all, delete-orphan")


class AnalysisRetailerResult(Base):
    __tablename__ = "analysis_retailer_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    dataset_id: Mapped[int | None] = mapped_column(ForeignKey("dataset_sources.id"))
    retailer_name: Mapped[str] = mapped_column(String(240))
    status: Mapped[str] = mapped_column(String(40))
    rows_matched: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(Text)
    run: Mapped[AnalysisRun] = relationship(back_populates="results")


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("analysis_runs.id"), index=True)
    report_type: Mapped[str] = mapped_column(String(30))
    file_path: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    emailed_at: Mapped[datetime | None] = mapped_column(DateTime)


class AppMetadata(Base):
    __tablename__ = "app_metadata"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class PriceAlert(Base):
    """A rule the user wants checked automatically after every analysis."""

    __tablename__ = "price_alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), index=True)
    rule: Mapped[str] = mapped_column(String(40))
    threshold: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))
    ean: Mapped[str | None] = mapped_column(String(32), index=True)
    retailer: Mapped[str | None] = mapped_column(String(240))
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_triggered_at: Mapped[datetime | None] = mapped_column(DateTime)
    brand: Mapped[Brand] = relationship()


class AlertEvent(Base):
    """One recorded trigger, kept so the same fact is never reported twice."""

    __tablename__ = "alert_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("price_alerts.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("analysis_runs.id"))
    product_name: Mapped[str] = mapped_column(String(600))
    retailer: Mapped[str] = mapped_column(String(240))
    message: Mapped[str] = mapped_column(Text)
    value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    observed_on: Mapped[date | None] = mapped_column(Date)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    alert: Mapped[PriceAlert] = relationship()
