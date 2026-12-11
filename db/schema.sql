-- =====================================================================
-- Wiremit transfers service: DATABASE SCHEMA (SQLite)
--
-- Design ideas, in plain words:
--   1. Let the DATABASE protect the data, not only the API. If someone
--      bypasses the API (a script, a manual edit), bad data is still refused.
--   2. Money is stored as whole CENTS in INTEGER columns (USD 103.00 = 10300).
--      Decimals/floats can round wrongly (0.1 + 0.2 != 0.3); integers never do.
--   3. Timestamps are UTC text 'YYYY-MM-DD HH:MM:SS'. In this format,
--      alphabetical order = chronological order, so sorting and comparing work.
-- =====================================================================

-- ---------------------------------------------------------------------
-- CUSTOMERS: people who send money.
-- ---------------------------------------------------------------------
CREATE TABLE customers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,         -- unique number given automatically
    full_name   TEXT NOT NULL CHECK (length(trim(full_name)) > 0),  -- not empty or only spaces
    email       TEXT NOT NULL UNIQUE                       -- no two customers share an email
                CHECK (email LIKE '%_@_%._%'),             -- must look like a@b.c
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))    -- filled in automatically (UTC)
                CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]')
);

-- ---------------------------------------------------------------------
-- RECIPIENTS: people a customer has saved to send money to.
-- Each recipient belongs to exactly ONE customer.
-- ---------------------------------------------------------------------
CREATE TABLE recipients (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL
                REFERENCES customers (id) ON DELETE CASCADE,  -- owner; deleting a customer deletes their recipients
    full_name   TEXT NOT NULL CHECK (length(trim(full_name)) > 0),
    phone       TEXT NOT NULL CHECK (length(trim(phone)) > 0),
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),

    -- id is already unique by itself. This extra UNIQUE (id, customer_id) looks redundant,
    -- but it gives the transfers table something to point at so it can prove
    -- "this recipient belongs to THIS customer" (see the composite foreign key below).
    UNIQUE (id, customer_id)
);

-- ---------------------------------------------------------------------
-- TRANSFERS: each row is one money transfer.
-- ---------------------------------------------------------------------
CREATE TABLE transfers (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id  INTEGER NOT NULL,
    recipient_id INTEGER NOT NULL,

    -- Money, all in cents.
    amount_cents INTEGER NOT NULL
                 CHECK (amount_cents BETWEEN 1000 AND 100000),     -- USD 10.00 .. 1,000.00
    fee_cents    INTEGER NOT NULL,
    total_cents  INTEGER NOT NULL,

    status       TEXT NOT NULL DEFAULT 'PENDING'
                 CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at   TEXT NOT NULL DEFAULT (datetime('now')),

    -- The customer pays amount + fee.
    CHECK (total_cents = amount_cents + fee_cents),

    -- The fee rule, enforced by the database: 3% of the amount, rounded half-up to the cent,
    -- never less than USD 2.00 (200 cents).  3% of X cents = X*3/100; adding 50 before the
    -- integer division rounds half-up.  Example: 6667 cents -> (20001+50)/100 = 200 -> 2.00.
    -- (The same rule lives in app/fees.py; tests check they agree.)
    CHECK (fee_cents = MAX(200, (amount_cents * 3 + 50) / 100)),

    -- Link to the customer.
    FOREIGN KEY (customer_id) REFERENCES customers (id),

    -- Link to the recipient AND the customer together. This pair must exist in recipients,
    -- so a transfer can never use somebody else's saved recipient.
    FOREIGN KEY (recipient_id, customer_id) REFERENCES recipients (id, customer_id)
);

-- ---------------------------------------------------------------------
-- INDEXES: shortcuts that make common lookups fast (like a book's index).
-- ---------------------------------------------------------------------
-- "all transfers of customer X, newest first"  (GET /customers/{id}/transfers, query b)
CREATE INDEX idx_transfers_customer_created ON transfers (customer_id, created_at);
-- "PENDING transfers older than ..."  (query a)
CREATE INDEX idx_transfers_status_created   ON transfers (status, created_at);

-- ---------------------------------------------------------------------
-- TRIGGERS: rules a plain CHECK cannot express because they compare OLD and NEW values.
-- ---------------------------------------------------------------------
-- Rule 1: a transfer's money details can never change after it is created.
CREATE TRIGGER transfers_money_is_immutable
BEFORE UPDATE OF customer_id, recipient_id, amount_cents, fee_cents, total_cents ON transfers
BEGIN
    SELECT RAISE(ABORT, 'transfer details cannot be changed after creation');
END;

-- Rule 2: only a PENDING transfer may change status. PAID, FAILED and CANCELLED are final.
CREATE TRIGGER transfers_status_is_final
BEFORE UPDATE OF status ON transfers
WHEN OLD.status <> 'PENDING'
BEGIN
    SELECT RAISE(ABORT, 'only PENDING transfers can change status');
END;
