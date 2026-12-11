"""Run the three queries from db/queries.sql against the sample data and check the answers."""
from app.db import get_connection, init_db, load_queries


def run_query(conn, index):
    """Run the Nth query (0 = a, 1 = b, 2 = c) from queries.sql."""
    return conn.execute(load_queries()[index][1]).fetchall()


def sample_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "sample.db"))
    init_db(with_sample_data=True)
    return get_connection()


def test_there_are_exactly_three_queries():
    assert len(load_queries()) == 3


def test_seed_meets_the_brief(tmp_path, monkeypatch):
    conn = sample_db(tmp_path, monkeypatch)
    assert conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] >= 3
    assert conn.execute("SELECT COUNT(*) FROM recipients").fetchone()[0] >= 4
    assert conn.execute("SELECT COUNT(*) FROM transfers").fetchone()[0] >= 10
    statuses = {r[0] for r in conn.execute("SELECT DISTINCT status FROM transfers")}
    assert statuses == {"PENDING", "PAID", "FAILED", "CANCELLED"}  # a mix of every status


def test_query_a_pending_older_than_one_hour(tmp_path, monkeypatch):
    rows = run_query(sample_db(tmp_path, monkeypatch), 0)
    # Two PENDING transfers are old enough; the one created 10 minutes ago must NOT appear.
    assert [(r["customer"], r["recipient"]) for r in rows] == [
        ("Farai Ncube", "Tariro Ncube"),   # 2 days old
        ("Tendai Moyo", "Grace Moyo"),     # 3 hours old
    ]


def test_query_b_totals_this_month_highest_first(tmp_path, monkeypatch):
    rows = run_query(sample_db(tmp_path, monkeypatch), 1)
    assert [(r["customer"], r["total_amount"], r["total_fees"]) for r in rows] == [
        ("Farai Ncube", "1020.00", "32.00"),     # 1000 PAID + 20 PENDING (the 70-day-old one is excluded)
        ("Rudo Chikwanha", "800.00", "24.00"),   # 500 PAID + 300 PENDING (the FAILED one is excluded)
        ("Tendai Moyo", "350.00", "11.00"),      # 100 + 50 PAID + 200 PENDING (CANCELLED excluded)
    ]


def test_query_c_customers_with_no_transfers(tmp_path, monkeypatch):
    rows = run_query(sample_db(tmp_path, monkeypatch), 2)
    assert [r["full_name"] for r in rows] == ["Chipo Dube"]
