from __future__ import annotations

from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.database.models import Brand, BrandAlias, ResourceSource
from app.database.session import Database
from app.ingestion.csv_reader import distinct_brand_values
from app.ingestion.normalizer import normalize_text


class BrandService:
    def __init__(self, db: Database):
        self.db = db

    def list_brands(self) -> list[Brand]:
        with self.db.session() as session:
            return list(session.scalars(select(Brand).options(selectinload(Brand.aliases)).order_by(Brand.name)))

    def get_selected_brand(self) -> Brand:
        with self.db.session() as session:
            brand = session.scalar(select(Brand).options(selectinload(Brand.aliases)).where(Brand.selected.is_(True)))
            if brand is None:
                brand = session.scalar(select(Brand).options(selectinload(Brand.aliases)).order_by(Brand.id))
            if brand is None:
                raise RuntimeError("No brand is configured")
            return brand

    def add_brand(self, name: str, select_brand: bool = False) -> Brand:
        name = name.strip()
        normalized = normalize_text(name)
        if not normalized:
            raise ValueError("Brand name cannot be empty")
        with self.db.session() as session:
            if session.scalar(select(Brand).where(Brand.normalized_name == normalized)):
                raise ValueError("This brand already exists")
            if select_brand:
                session.execute(update(Brand).values(selected=False))
            brand = Brand(name=name, normalized_name=normalized, selected=select_brand)
            session.add(brand)
            session.flush()
            return brand

    def rename_brand(self, brand_id: int, name: str) -> None:
        normalized = normalize_text(name)
        if not normalized:
            raise ValueError("Brand name cannot be empty")
        with self.db.session() as session:
            brand = session.get(Brand, brand_id)
            if not brand:
                raise ValueError("Brand was not found")
            brand.name, brand.normalized_name = name.strip(), normalized

    def delete_brand(self, brand_id: int) -> None:
        with self.db.session() as session:
            brand = session.get(Brand, brand_id)
            if not brand:
                return
            if session.query(Brand).count() <= 1:
                raise ValueError("At least one brand must remain")
            was_selected = brand.selected
            session.delete(brand)
            session.flush()
            if was_selected:
                replacement = session.scalar(select(Brand).order_by(Brand.id))
                if replacement:
                    replacement.selected = True

    def select_brand(self, brand_id: int) -> None:
        with self.db.session() as session:
            session.execute(update(Brand).values(selected=False))
            brand = session.get(Brand, brand_id)
            if not brand:
                raise ValueError("Brand was not found")
            brand.selected = True

    def add_alias(self, brand_id: int, source_value: str) -> BrandAlias:
        normalized = normalize_text(source_value)
        if not normalized:
            raise ValueError("Alias cannot be empty")
        with self.db.session() as session:
            existing = session.scalar(select(BrandAlias).where(BrandAlias.brand_id == brand_id, BrandAlias.normalized_value == normalized))
            if existing:
                return existing
            alias = BrandAlias(brand_id=brand_id, source_value=source_value.strip(), normalized_value=normalized)
            session.add(alias)
            session.flush()
            return alias

    def remove_alias(self, alias_id: int) -> None:
        with self.db.session() as session:
            alias = session.get(BrandAlias, alias_id)
            if alias:
                session.delete(alias)

    def discover_cached_brand_values(self) -> list[str]:
        """Scan only compatible files already present in cache; never triggers downloads."""
        with self.db.session() as session:
            paths = [row.cached_path for row in session.scalars(select(ResourceSource).where(ResourceSource.compatible.is_(True))) if row.cached_path]
        discovered: dict[str, str] = {}
        for value in paths:
            path = Path(value)
            if not path.exists():
                continue
            try:
                for raw in distinct_brand_values(path):
                    normalized = normalize_text(raw)
                    if normalized and normalized not in discovered:
                        discovered[normalized] = raw
            except (OSError, ValueError):
                continue
        return sorted(discovered.values(), key=str.casefold)
