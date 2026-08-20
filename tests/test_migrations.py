from sqlalchemy import inspect, text

from app.database.migrations import apply_schema, missing_columns
from app.database.session import Database


def test_new_tables_and_columns_are_added_to_an_existing_database(tmp_path):
    """An installed copy of the app must survive a model change without a reset."""
    path = tmp_path / "existing.db"
    database = Database(path)
    database.initialize()
    with database.engine.begin() as connection:
        connection.execute(text("DROP TABLE alert_events"))
        connection.execute(text("DROP TABLE price_alerts"))
        connection.execute(text("ALTER TABLE products DROP COLUMN category_name"))
    assert ("products", "category_name") in missing_columns(database.engine)

    reopened = Database(path)
    changes = reopened.initialize()

    tables = set(inspect(reopened.engine).get_table_names())
    assert {"price_alerts", "alert_events"} <= tables
    assert missing_columns(reopened.engine) == []
    assert any("category_name" in change for change in changes)


def test_apply_schema_is_a_no_op_when_the_database_is_current(tmp_path):
    database = Database(tmp_path / "current.db")
    database.initialize()
    assert apply_schema(database.engine) == []
