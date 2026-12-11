-- =====================================================================
-- The three required queries. Run them with:  python -m app.run_queries
-- =====================================================================

-- (a) PENDING transfers older than 1 hour, with customer and recipient names.
-- JOIN = glue rows together using matching ids. WHERE keeps only the old PENDING ones.
-- minutes_waiting turns the age into a number a human can read.
-- Uses index idx_transfers_status_created (status, created_at).
SELECT t.id,
       c.full_name                                     AS customer,
       r.full_name                                     AS recipient,
       printf('%.2f', t.amount_cents / 100.0)          AS amount,
       t.created_at,
       CAST((julianday('now') - julianday(t.created_at)) * 24 * 60 AS INTEGER) AS minutes_waiting
FROM transfers  t
JOIN customers  c ON c.id = t.customer_id
JOIN recipients r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < datetime('now', '-1 hour')
ORDER BY t.created_at;

-- (b) Total amount and total fees per customer for THIS month, highest first.
-- GROUP BY = one output row per customer; SUM adds up their transfers.
-- The date test is a "half-open range": from the 1st of this month (included) up to
-- the 1st of next month (excluded). That never misses or double-counts midnight.
-- FAILED and CANCELLED are left out: no money actually moved (assumption stated in README).
-- Sums are done in whole cents and only divided by 100 for display.
SELECT c.id,
       c.full_name                                     AS customer,
       COUNT(*)                                        AS transfers,
       printf('%.2f', SUM(t.amount_cents) / 100.0)     AS total_amount,
       printf('%.2f', SUM(t.fee_cents)    / 100.0)     AS total_fees
FROM customers c
JOIN transfers t ON t.customer_id = c.id
WHERE t.created_at >= datetime('now', 'start of month')
  AND t.created_at <  datetime('now', 'start of month', '+1 month')
  AND t.status IN ('PENDING', 'PAID')
GROUP BY c.id, c.full_name
ORDER BY SUM(t.amount_cents) DESC;

-- (c) Customers who have never sent a transfer.
-- NOT EXISTS asks: "is there no transfer row for this customer?"
-- (A LEFT JOIN ... WHERE t.id IS NULL gives the same answer; NOT EXISTS reads closer to the question.)
SELECT c.id, c.full_name, c.email
FROM customers c
WHERE NOT EXISTS (SELECT 1 FROM transfers t WHERE t.customer_id = c.id);
