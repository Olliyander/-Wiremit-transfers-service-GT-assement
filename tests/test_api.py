"""API tests: call each endpoint like a real client would and check the response.
The `client` and `db` fixtures (see conftest.py) give every test a fresh empty database."""
# Helper: create a transfer through the API (customer 1 owns recipient 1, customer 2 owns recipient 2).
def make_transfer(client, amount=100, customer=1, recipient=1):
    return client.post("/transfers", json={"customerId": customer, "recipientId": recipient, "amount": amount})


# ---- health ----
def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok"}


def test_health_error_when_database_down(client, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", "/no/such/folder/x.db")  # cannot be opened
    assert client.get("/health").status_code == 503


# ---- create ----
def test_create_transfer_calculates_fee_and_total(client):
    r = make_transfer(client, 100)
    assert r.status_code == 201
    body = r.get_json()
    assert (body["amount"], body["fee"], body["total"], body["status"]) == ("100.00", "3.00", "103.00", "PENDING")


def test_minimum_fee_applied(client):
    body = make_transfer(client, 10).get_json()
    assert (body["fee"], body["total"]) == ("2.00", "12.00")


def test_amount_boundaries_accepted(client):
    assert make_transfer(client, 10).status_code == 201
    assert make_transfer(client, 1000).status_code == 201


def test_invalid_amounts_rejected(client):
    for bad in [9.99, 1000.01, 0, -50, "abc", None, True, 10.123, [10]]:
        r = make_transfer(client, bad)
        assert r.status_code == 400, bad
        assert "error" in r.get_json()


def test_missing_or_bad_ids_rejected(client):
    assert client.post("/transfers", json={"amount": 50}).status_code == 400
    assert client.post("/transfers", json={"customerId": "1", "recipientId": 1, "amount": 50}).status_code == 400
    assert client.post("/transfers", data="not json", content_type="application/json").status_code == 400


def test_unknown_customer_rejected(client):
    r = make_transfer(client, 50, customer=999, recipient=1)
    assert r.status_code == 400
    assert "customer" in r.get_json()["error"]


def test_recipient_of_another_customer_rejected(client):
    r = make_transfer(client, 50, customer=1, recipient=2)  # recipient 2 belongs to Bob
    assert r.status_code == 400
    assert "recipient" in r.get_json()["error"]


# ---- get one ----
def test_database_refuses_someone_elses_recipient_even_if_api_is_bypassed(db):
    import sqlite3
    import pytest
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO transfers (customer_id, recipient_id, amount_cents, fee_cents, total_cents) "
                   "VALUES (1, 2, 5000, 200, 5200)")


def test_get_transfer_and_404(client):
    tid = make_transfer(client).get_json()["id"]
    assert client.get(f"/transfers/{tid}").get_json()["id"] == tid
    assert client.get("/transfers/9999").status_code == 404


# ---- cancel ----
def test_cancel_pending_then_409_on_second_cancel(client):
    tid = make_transfer(client).get_json()["id"]
    r = client.patch(f"/transfers/{tid}/cancel")
    assert r.status_code == 200 and r.get_json()["status"] == "CANCELLED"
    assert client.patch(f"/transfers/{tid}/cancel").status_code == 409


def test_cancel_paid_transfer_is_409(client, db):
    tid = make_transfer(client).get_json()["id"]
    with db:
        db.execute("UPDATE transfers SET status = 'PAID' WHERE id = ?", (tid,))
    assert client.patch(f"/transfers/{tid}/cancel").status_code == 409


def test_cancel_missing_transfer_is_404(client):
    assert client.patch("/transfers/9999/cancel").status_code == 404


# ---- list ----
def test_list_newest_first_and_status_filter(client):
    first = make_transfer(client, 20).get_json()["id"]
    second = make_transfer(client, 30).get_json()["id"]
    client.patch(f"/transfers/{first}/cancel")

    ids = [t["id"] for t in client.get("/customers/1/transfers").get_json()]
    assert ids == [second, first]

    cancelled = client.get("/customers/1/transfers?status=CANCELLED").get_json()
    assert [t["id"] for t in cancelled] == [first]


def test_list_bad_status_400_and_unknown_customer_404(client):
    assert client.get("/customers/1/transfers?status=WRONG").status_code == 400
    assert client.get("/customers/999/transfers").status_code == 404
