"""Shared test setup (pytest loads this file automatically)."""
import pytest

from app.db import init_db
from app.main import create_app


@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    """Every test gets its own brand-new empty database file (deleted afterwards by pytest)."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    init_db(with_sample_data=False)

    from app.db import get_connection
    conn = get_connection()
    with conn:
        conn.execute("INSERT INTO customers (full_name, email) VALUES ('Alice', 'a@x.com'), ('Bob', 'b@x.com')")
        conn.execute(
            "INSERT INTO recipients (customer_id, full_name, phone) "
            "VALUES (1, 'Alice Recipient', '+263700000001'), (2, 'Bob Recipient', '+263700000002')"
        )
    yield conn
    conn.close()


@pytest.fixture
def client():
    return create_app().test_client()
