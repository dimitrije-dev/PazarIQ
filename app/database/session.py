from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from app.database.migrations import SCHEMA_VERSION, apply_schema
from app.database.models import AppMetadata, Brand
from app.ingestion.normalizer import normalize_text


class Database:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.engine = create_engine(f"sqlite:///{path}", future=True)

        @event.listens_for(self.engine, "connect")
        def _sqlite_settings(dbapi_connection, _record):  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

        self.Session = sessionmaker(self.engine, expire_on_commit=False)

    def initialize(self) -> list[str]:
        """Bring an existing database file up to the current model definition."""
        changes = apply_schema(self.engine)
        with self.session() as session:
            version = session.get(AppMetadata, "schema_version")
            if version is None:
                session.add(AppMetadata(key="schema_version", value=str(SCHEMA_VERSION)))
            else:
                version.value = str(SCHEMA_VERSION)
            if session.scalar(select(Brand).limit(1)) is None:
                session.add(Brand(name="Benlian", normalized_name=normalize_text("Benlian"), selected=True))
        return changes

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self.Session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

