-- Sample data. Dates are relative to "now" so the queries always have something to show.
-- Fee rule: 3% of amount, minimum 2.00. All money is in cents (10000 = USD 100.00).

INSERT INTO customers (full_name, email) VALUES
  ('Tendai Moyo',    'tendai@example.com'),   -- id 1
  ('Rudo Chikwanha', 'rudo@example.com'),     -- id 2
  ('Farai Ncube',    'farai@example.com'),    -- id 3
  ('Chipo Dube',     'chipo@example.com');    -- id 4 (never sends a transfer)

INSERT INTO recipients (customer_id, full_name, phone) VALUES
  (1, 'Grace Moyo',      '+263771000001'),   -- id 1
  (1, 'Peter Moyo',      '+263771000002'),   -- id 2
  (2, 'Linda Chikwanha', '+263771000003'),   -- id 3
  (3, 'Blessing Ncube',  '+263771000004'),   -- id 4
  (3, 'Tariro Ncube',    '+263771000005');   -- id 5

INSERT INTO transfers (customer_id, recipient_id, amount_cents, fee_cents, total_cents, status, created_at) VALUES
  (1, 1,  10000,  300,  10300, 'PAID',      datetime('now', 'start of month', '+1 minute')),
  (1, 2,   5000,  200,   5200, 'PAID',      datetime('now', 'start of month', '+2 minutes')),
  (1, 1,  20000,  600,  20600, 'PENDING',   datetime('now', '-3 hours')),
  (1, 2,   1000,  200,   1200, 'CANCELLED', datetime('now', '-2 days')),
  (2, 3,  50000, 1500,  51500, 'PAID',      datetime('now', 'start of month', '+3 minutes')),
  (2, 3,   7500,  225,   7725, 'FAILED',    datetime('now', '-1 day')),
  (2, 3,  30000,  900,  30900, 'PENDING',   datetime('now', '-10 minutes')),
  (3, 4, 100000, 3000, 103000, 'PAID',      datetime('now', 'start of month', '+4 minutes')),
  (3, 5,   2000,  200,   2200, 'PENDING',   datetime('now', '-2 days')),
  (3, 4,   6000,  200,   6200, 'PAID',      datetime('now', '-70 days'));   -- old: not "this month"
