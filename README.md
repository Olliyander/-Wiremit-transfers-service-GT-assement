# Wiremit Transfers Service (v1)

A small REST API for sending USD transfers to saved recipients.
Fee: **3% of the amount, minimum USD 2.00**. The customer pays amount + fee. Amounts must be 10–1,000.

**Stack:** Python 3.12, Flask, SQLite, pytest, Docker, GitHub Actions.

## Where I focused, and why
I chose **Data**: a careful schema and sharp SQL queries. In a payments service the data is what must
never be wrong, so I made the database protect itself instead of trusting the API alone:
- **Money is stored as integer cents**, never floats, so there are no rounding errors.
- **CHECK constraints** enforce the amount range (10–1,000), the allowed statuses, `total = amount + fee`,
  and the fee rule itself (3%, rounded half-up, minimum USD 2.00).
- A **composite foreign key** `(recipient_id, customer_id)` means a transfer can never use another customer's recipient.
- **Triggers** make a transfer's money details immutable and make PAID / FAILED / CANCELLED final.
- **Indexes** match the queries (checked with `EXPLAIN QUERY PLAN`; query (a) uses `idx_transfers_status_created`).
- **48 automated tests**, many of which attack the database directly (bypassing the API) to prove it refuses bad data,
  and which run each SQL query against the sample data and check the exact answer.

I used SQLite (allowed by the brief) so the service runs anywhere with no database setup.
Everything else (API, Docker, CI) is kept simple but working. I did not build a web page or mobile screen.

## Start the service

**With Docker (one command):**
```bash
docker compose up --build
```
The API is on http://localhost:8000. On first start the database file is created from
`db/schema.sql` and `db/seed.sql`. To reset the data: `docker compose down -v`.

**Without Docker:**
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.init_db            # creates data/transfers.db with sample data
flask --app app.main run --port 8000
```
The database location is read from the `DATABASE_PATH` environment variable (see `.env.example`).

Try it:
```bash
curl localhost:8000/health
curl -X POST localhost:8000/transfers -H 'Content-Type: application/json' \
     -d '{"customerId":1,"recipientId":1,"amount":100}'
curl localhost:8000/transfers/1
curl -X PATCH localhost:8000/transfers/1/cancel
curl "localhost:8000/customers/1/transfers?status=PENDING"
```

## Run the tests
```bash
pytest -v
```
Each test uses its own temporary database, so your real data is never touched.
CI (`.github/workflows/ci.yml`) runs the tests and builds the Docker image on every push.

## SQL queries
`db/queries.sql` holds the three queries (a, b, c). To run them and print the results:
```bash
python -m app.run_queries
```

## Endpoints
| Endpoint | Notes |
|---|---|
| `GET /health` | `{"status":"ok"}`, or 503 if the database can't be reached |
| `POST /transfers` | body `customerId`, `recipientId`, `amount`; 201 on success, 400 on bad input |
| `GET /transfers/{id}` | 404 if missing |
| `PATCH /transfers/{id}/cancel` | 409 if not PENDING, 404 if missing |
| `GET /customers/{id}/transfers` | newest first, optional `?status=`; 404 if customer missing |

## Fee bug fixes (Task 2)
The original had four bugs: `0.3` is 30% (should be `0.03`); `fee == 2` compares instead of assigning, so the
minimum never applied; `round(fee)` rounded to whole dollars; and floats are inexact for money.
Fixed in `app/fees.py` using `Decimal` and round-half-up to cents.

## Assumptions
- Money is stored in the database as whole **cents** (integers) and returned in JSON as strings like `"103.00"`.
- Unknown customer, or a recipient that isn't the customer's, returns **400** (the brief asks for 400 on invalid input).
- Amounts with more than 2 decimal places are rejected.
- Query (b) counts only PENDING and PAID transfers; FAILED and CANCELLED moved no money.
- Seed dates are relative to "now" so the queries always show data. Timestamps are UTC.

## Design trade-offs (things I'd explain on the call)
- The fee rule exists twice: in `app/fees.py` (to calculate it) and as a CHECK in `db/schema.sql` (to guard it).
  `tests/test_schema.py` checks they agree for every amount from 10.00 to 1,000.00. If the rate ever changes, both must change.
- SQLite has no true decimal type, which is why I store cents as integers.
- Timestamps are UTC text (`YYYY-MM-DD HH:MM:SS`) so they sort and compare correctly.

## Not finished / what I'd do next
- No web page or mobile screen.
- No authentication (any caller can act for any customer).
- Idempotency keys on `POST /transfers` so a retry can't create a duplicate.
- A way to mark transfers PAID/FAILED (payment provider callback), pagination, and migrations.
- Move to PostgreSQL for real production use with many concurrent writers.
