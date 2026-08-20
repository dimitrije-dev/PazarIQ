from __future__ import annotations

import logging

from sqlalchemy import Engine, inspect, text

from app.database.models import Base

log = logging.getLogger(__name__)

# Existing installations carry a database created by an earlier release, so every
# schema change has to be applied to that file instead of only to fresh ones.
# SQLite accepts ADD COLUMN for nullable columns, which covers every additive
# change made so far; anything destructive belongs in an explicit step below.
SCHEMA_VERSION = 2


def _column_type(column, engine: Engine) -> str:
    return column.type.compile(dialect=engine.dialect)


def missing_columns(engine: Engine) -> list[tuple[str, str]]:
    """Columns declared by the models but absent from the database file."""
    inspector = inspect(engine)
    present_tables = set(inspector.get_table_names())
    missing: list[tuple[str, str]] = []
    for table in Base.metadata.sorted_tables:
        if table.name not in present_tables:
            continue
        existing = {column["name"] for column in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name not in existing:
                missing.append((table.name, column.name))
    return missing


def apply_schema(engine: Engine) -> list[str]:
    """Create new tables and add new nullable columns, then report what changed."""
    applied: list[str] = []
    inspector = inspect(engine)
    known_tables = set(inspector.get_table_names())
    Base.metadata.create_all(engine)
    created = set(inspect(engine).get_table_names()) - known_tables
    applied.extend(f"created table {name}" for name in sorted(created))
    for table_name, column_name in missing_columns(engine):
        table = Base.metadata.tables[table_name]
        column = table.columns[column_name]
        if not column.nullable and column.default is None and column.server_default is None:
            log.warning("Column %s.%s is required and cannot be added automatically", table_name, column_name)
            continue
        definition = _column_type(column, engine)
        with engine.begin() as connection:
            connection.execute(text(f'ALTER TABLE "{table_name}" ADD COLUMN "{column_name}" {definition}'))
        applied.append(f"added column {table_name}.{column_name}")
    for change in applied:
        log.info("Schema migration: %s", change)
    return applied
