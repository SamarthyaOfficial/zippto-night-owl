-- Cleaning. Input: raw CSVs in data_raw/. Output: orders_clean (delivered orders, one row each).
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('data_raw/orders.csv', header=true, all_varchar=true);

CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('data_raw/stores.csv', header=true);
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('data_raw/customers.csv', header=true);
CREATE OR REPLACE TABLE experiment AS SELECT * FROM read_csv('data_raw/experiment_assignment.csv', header=true);
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('data_raw/cost_rider_by_hour.csv', header=true);

-- 1. legacy_pos rows are in UTC (they end in Z): add 5h30m to get IST.
-- 2. City comes in 13 spellings: map to 4.
CREATE OR REPLACE TABLE typed AS
SELECT order_id, customer_id, store_id, rider_id,
  CASE lower(trim(city))
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city,
  CASE WHEN created_at LIKE '%Z'
    THEN strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL '5 hours 30 minutes'
    ELSE strptime(created_at, '%Y-%m-%d %H:%M:%S') END AS ts_ist,
  source_system, status, gmv::DOUBLE gmv, discount::DOUBLE discount, delivery_fee::DOUBLE delivery_fee,
  promo_code, promised_minutes::INT promised_minutes, delivered_minutes::DOUBLE delivered_minutes,
  is_test::BOOLEAN is_test
FROM raw_orders;

-- 3. The same order can appear once per source system: keep one row per order_id.
CREATE OR REPLACE TABLE deduped AS
SELECT * FROM typed
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system) = 1;

-- 4. Refund rows are stamped 6 hours AFTER the order, so they are joined to the
--    original order instead of being bucketed by their own timestamp.
CREATE OR REPLACE TABLE refunds AS
SELECT replace(order_id, '-R', '') AS order_id, sum(-gmv) AS refund_amount
FROM deduped WHERE status = 'REFUNDED' AND NOT is_test GROUP BY 1;

-- 5. Delivered, non-test orders with their own refund, night flag and variable margin.
CREATE OR REPLACE TABLE orders_clean AS
SELECT o.*, hour(o.ts_ist)::INT AS hr, hour(o.ts_ist) < 4 AS is_night,
  o.ts_ist >= TIMESTAMP '2026-09-28' AS since_launch,
  (date_diff('day', DATE '2026-08-03', o.ts_ist::DATE) // 7 + 1)::INT AS week_no,
  coalesce(r.refund_amount, 0) AS refund_amount,
  o.delivered_minutes <= o.promised_minutes AS on_time,
  0.22 * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
  c.rider_cost_per_order AS rider_cost, 7.0 AS packaging_cost,
  0.22 * (o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7.0 AS margin_before_store,
  e.experiment_group
FROM deduped o
LEFT JOIN refunds r USING (order_id)
JOIN rider_cost c ON c.hour = hour(o.ts_ist)
LEFT JOIN experiment e USING (customer_id)
WHERE o.status = 'DELIVERED' AND NOT o.is_test;

-- 6. Fixed night cost: every night-enabled store, every night since launch, orders or not.
CREATE OR REPLACE TABLE night_store_cost AS
SELECT s.city, n.d::DATE AS night_date, count(*) * 2300.0 AS store_cost,
  (date_diff('day', DATE '2026-08-03', n.d::DATE) // 7 + 1)::INT AS week_no
FROM stores s, generate_series(TIMESTAMP '2026-09-28', TIMESTAMP '2026-11-22', INTERVAL 1 DAY) n(d)
WHERE s.night_enabled GROUP BY 1, 2;
