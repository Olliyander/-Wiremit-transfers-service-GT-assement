"""The API. Each function below handles one URL (an 'endpoint')."""
from decimal import Decimal, InvalidOperation

from flask import Flask, jsonify, request

from .db import get_connection
from .fees import calculate_fee

# Business rules for the amount (USD).
MIN_AMOUNT = Decimal("10")
MAX_AMOUNT = Decimal("1000")
STATUSES = {"PENDING", "PAID", "FAILED", "CANCELLED"}


# ---------------------------------------------------------------------------
# Small helper functions
# ---------------------------------------------------------------------------
def to_cents(value: Decimal) -> int:
    """USD -> cents: Decimal('103.00') becomes 10300 (how the database stores money)."""
    return int(value * 100)


def money(cents: int) -> str:
    """Cents -> text: 10300 becomes '103.00'. We send money as text so no precision is lost."""
    return f"{Decimal(cents) / 100:.2f}"


def transfer_json(row):
    """Turn one database row into the JSON the API returns (camelCase names, money as text)."""
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        "amount": money(row["amount_cents"]),
        "fee": money(row["fee_cents"]),
        "total": money(row["total_cents"]),
        "status": row["status"],
        # The database stores 'YYYY-MM-DD HH:MM:SS' in UTC; make it standard ISO 8601 ('...T...Z').
        "createdAt": row["created_at"].replace(" ", "T") + "Z",
    }


def error(message, status):
    """Build an error response like {"error": "..."} with the given HTTP status code."""
    return jsonify({"error": message}), status


def parse_id(value, name):
    """An id must be a positive whole number. Raises ValueError with a clear message if not."""
    # In Python True is an int (True == 1), so reject booleans explicitly.
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


def parse_amount(value):
    """Check the amount and return it as an exact Decimal. Raises ValueError if invalid."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("amount must be a number")
    try:
        amount = Decimal(str(value))
    except InvalidOperation:                      # e.g. "abc"
        raise ValueError("amount must be a number")
    if not amount.is_finite():                    # rejects NaN and Infinity
        raise ValueError("amount must be a number")
    if amount != amount.quantize(Decimal("0.01")):  # more than 2 decimal places, e.g. 10.123
        raise ValueError("amount can have at most 2 decimal places")
    if not (MIN_AMOUNT <= amount <= MAX_AMOUNT):
        raise ValueError("amount must be between 10 and 1000")
    return amount


# ---------------------------------------------------------------------------
# The app and its endpoints
# ---------------------------------------------------------------------------
def create_app():
    app = Flask(__name__)

    @app.get("/health")
    def health():
        """Is the service alive AND able to reach its database?"""
        try:
            conn = get_connection()
            try:
                conn.execute("SELECT 1 FROM customers LIMIT 1")  # also proves the tables exist
            finally:
                conn.close()
        except Exception:
            return error("database unreachable", 503)  # 503 = service unavailable
        return jsonify({"status": "ok"})

    @app.post("/transfers")
    def create_transfer():
        """Create a PENDING transfer after validating everything."""
        # silent=True: if the body isn't valid JSON we get None instead of a crash.
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return error("request body must be a JSON object", 400)

        # Step 1: validate the input shape and the amount range. 400 = bad request.
        try:
            customer_id = parse_id(body.get("customerId"), "customerId")
            recipient_id = parse_id(body.get("recipientId"), "recipientId")
            amount = parse_amount(body.get("amount"))
        except ValueError as exc:
            return error(str(exc), 400)

        # Step 2: work out the fee and total.
        fee = calculate_fee(amount)
        total = amount + fee

        conn = get_connection()
        try:
            with conn:  # commits if everything works, rolls back if an error is raised
                # Step 3: does the customer exist?
                if conn.execute("SELECT 1 FROM customers WHERE id = ?", (customer_id,)).fetchone() is None:
                    return error("customer not found", 400)

                # Step 4: does the recipient exist AND belong to this customer?
                if conn.execute(
                    "SELECT 1 FROM recipients WHERE id = ? AND customer_id = ?",
                    (recipient_id, customer_id),
                ).fetchone() is None:
                    return error("recipient does not exist or does not belong to this customer", 400)

                # Step 5: save it as PENDING. The '?' placeholders are filled safely by SQLite,
                # which prevents SQL injection (never build SQL by gluing user text into a string).
                cur = conn.execute(
                    """INSERT INTO transfers (customer_id, recipient_id, amount_cents, fee_cents, total_cents, status)
                       VALUES (?, ?, ?, ?, ?, 'PENDING')""",
                    (customer_id, recipient_id, to_cents(amount), to_cents(fee), to_cents(total)),
                )
                row = conn.execute("SELECT * FROM transfers WHERE id = ?", (cur.lastrowid,)).fetchone()
        finally:
            conn.close()  # always release the connection
        return jsonify(transfer_json(row)), 201  # 201 = created

    @app.get("/transfers/<int:transfer_id>")
    def get_transfer(transfer_id):
        """Return one transfer, or 404 if there isn't one with that id."""
        conn = get_connection()
        try:
            row = conn.execute("SELECT * FROM transfers WHERE id = ?", (transfer_id,)).fetchone()
        finally:
            conn.close()
        if row is None:
            return error("transfer not found", 404)
        return jsonify(transfer_json(row))

    @app.patch("/transfers/<int:transfer_id>/cancel")
    def cancel_transfer(transfer_id):
        """Cancel a PENDING transfer. 409 (conflict) if it is in any other status."""
        conn = get_connection()
        try:
            with conn:
                # ONE atomic statement: "change to CANCELLED, but only if it is still PENDING".
                # Because the check and the change happen together, two people cancelling
                # (or one cancelling while it gets paid) at the same moment cannot both win.
                cur = conn.execute(
                    "UPDATE transfers SET status = 'CANCELLED' WHERE id = ? AND status = 'PENDING'",
                    (transfer_id,),
                )
                if cur.rowcount == 0:  # nothing was changed: find out why
                    existing = conn.execute("SELECT status FROM transfers WHERE id = ?", (transfer_id,)).fetchone()
                    if existing is None:
                        return error("transfer not found", 404)
                    return error(f"only PENDING transfers can be cancelled (this one is {existing['status']})", 409)
                row = conn.execute("SELECT * FROM transfers WHERE id = ?", (transfer_id,)).fetchone()
        finally:
            conn.close()
        return jsonify(transfer_json(row))

    @app.get("/customers/<int:customer_id>/transfers")
    def customer_transfers(customer_id):
        """List a customer's transfers, newest first. Optional filter: ?status=PENDING"""
        status = request.args.get("status")
        if status is not None:
            status = status.upper()
            if status not in STATUSES:
                return error("status must be one of " + ", ".join(sorted(STATUSES)), 400)

        conn = get_connection()
        try:
            if conn.execute("SELECT 1 FROM customers WHERE id = ?", (customer_id,)).fetchone() is None:
                return error("customer not found", 404)
            sql = "SELECT * FROM transfers WHERE customer_id = ?"
            params = [customer_id]
            if status:                      # add the filter only when it was requested
                sql += " AND status = ?"
                params.append(status)
            # id DESC is a tie-breaker for transfers created in the same second.
            sql += " ORDER BY created_at DESC, id DESC"
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
        return jsonify([transfer_json(r) for r in rows])

    # Make unknown URLs / wrong methods return JSON like everything else.
    @app.errorhandler(404)
    def not_found(_):
        return error("not found", 404)

    @app.errorhandler(405)
    def method_not_allowed(_):
        return error("method not allowed", 405)

    return app


# The ready-made app object that gunicorn / flask start.
app = create_app()
