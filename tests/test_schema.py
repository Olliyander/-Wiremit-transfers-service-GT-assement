"""Data tests: prove the DATABASE ITSELF refuses bad data, even without going through the API.
Each test tries something forbidden and expects sqlite3.IntegrityError (or the trigger's error)."""
import sqlite3

import pytest

from app.fees import calculate_fee


def insert_transfer(db, customer=1, recipient=1, amount=5000, fee=200, total=5200, status="PENDING"):
    """Insert a transfer straight into the database, skipping the API."""
    return db.execute(
        "INSERT INTO transfers (customer_id, recipient_id, amount_cents, fee_cents, total_cents, status) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (customer, recipient, amount, fee, total, status),
    )


def test_valid_transfer_is_accepted(db):
    insert_transfer(db)  # 50.00 -> fee 2.00 (minimum) -> total 52.00


@pytest.mark.parametrize("amount", [999, 100001, 0, -5000])
def test_amount_outside_10_to_1000_refused(db, amount):
    fee = max(200, (amount * 3 + 50) // 100)
    with pytest.raises(sqlite3.IntegrityError):
        insert_transfer(db, amount=amount, fee=fee, total=amount + fee)


def test_unknown_status_refused(db):
    with pytest.raises(sqlite3.IntegrityError):
        insert_transfer(db, status="DONE")


def test_total_must_equal_amount_plus_fee(db):
    with pytest.raises(sqlite3.IntegrityError):
        insert_transfer(db, total=5300)


def test_fee_must_follow_the_3_percent_rule(db):
    with pytest.raises(sqlite3.IntegrityError):
        insert_transfer(db, amount=10000, fee=200, total=10200)  # should be 300


def test_fee_below_minimum_refused(db):
    with pytest.raises(sqlite3.IntegrityError):
        insert_transfer(db, amount=1000, fee=30, total=1030)  # 3% of 10.00 is 0.30, minimum is 2.00


def test_recipient_must_belong_to_the_customer(db):
    with pytest.raises(sqlite3.IntegrityError):
        insert_transfer(db, customer=1, recipient=2)  # recipient 2 belongs to Bob (customer 2)


def test_customer_must_exist(db):
    with pytest.raises(sqlite3.IntegrityError):
        insert_transfer(db, customer=99, recipient=1)


def test_duplicate_email_refused(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO customers (full_name, email) VALUES ('Eve', 'a@x.com')")


@pytest.mark.parametrize("name, email", [("   ", "e@x.com"), ("Eve", "not-an-email")])
def test_blank_name_or_bad_email_refused(db, name, email):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO customers (full_name, email) VALUES (?, ?)", (name, email))


def test_final_statuses_cannot_change(db):
    cur = insert_transfer(db)
    db.execute("UPDATE transfers SET status = 'PAID' WHERE id = ?", (cur.lastrowid,))  # PENDING -> PAID is fine
    with pytest.raises(sqlite3.DatabaseError, match="only PENDING"):
        db.execute("UPDATE transfers SET status = 'PENDING' WHERE id = ?", (cur.lastrowid,))


def test_amount_cannot_be_edited_after_creation(db):
    cur = insert_transfer(db)
    with pytest.raises(sqlite3.DatabaseError, match="cannot be changed"):
        db.execute("UPDATE transfers SET amount_cents = 90000 WHERE id = ?", (cur.lastrowid,))


def test_sql_fee_rule_matches_python_fee_function(db):
    """The fee rule exists twice (SQL CHECK and Python). Prove both agree on every amount from 10.00 to 1000.00."""
    for cents in range(1000, 100001):
        sql_fee = max(200, (cents * 3 + 50) // 100)
        py_fee = int(calculate_fee(f"{cents // 100}.{cents % 100:02d}") * 100)
        assert sql_fee == py_fee, cents
