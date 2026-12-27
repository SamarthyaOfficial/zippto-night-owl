-- Q1: Delivered orders after cleaning, all 16 weeks
SELECT count(*) AS delivered_orders FROM orders_clean;
-- Q2: Net GMV by city since launch, ranked
SELECT rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rank, city, round(sum(gmv), 2) AS gmv, round(sum(refund_amount), 2) AS refunds, round(sum(gmv - refund_amount), 2) AS net_gmv FROM orders_clean WHERE since_launch GROUP BY city ORDER BY rank;
-- Q3: Night share of orders since launch (%)
SELECT round(100.0 * avg(is_night::INT), 2) AS night_share_pct FROM orders_clean WHERE since_launch;
-- Q4: Average order value since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(avg(gmv), 2) AS aov FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q5: On-time % since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100.0 * avg(on_time::INT), 2) AS on_time_pct FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q6: Contribution margin per order since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, count(*) AS orders, round(avg(net_revenue), 2) AS net_revenue, round(avg(rider_cost), 2) AS rider, round(avg(packaging_cost), 2) AS packaging, round(CASE WHEN is_night THEN (SELECT sum(store_cost) FROM night_store_cost) / count(*) ELSE 0 END, 2) AS night_store, round(avg(margin_before_store) - CASE WHEN is_night THEN (SELECT sum(store_cost) FROM night_store_cost) / count(*) ELSE 0 END, 2) AS margin_per_order FROM orders_clean WHERE since_launch GROUP BY is_night ORDER BY 1;
-- Q7: Contribution margin per night order by city (most negative first)
SELECT o.city, count(*) AS night_orders, round(avg(margin_before_store), 2) AS margin_before_store, round((sum(margin_before_store) - any_value(c.cost)) / count(*), 2) AS margin_per_order FROM orders_clean o JOIN (SELECT city, sum(store_cost) AS cost FROM night_store_cost GROUP BY 1) c USING (city) WHERE since_launch AND is_night GROUP BY o.city ORDER BY margin_per_order;
-- Q8: Night repeat rate since launch
SELECT count(*) AS night_customers, sum((n >= 2)::INT)::INT AS repeaters, round(100.0 * avg((n >= 2)::INT), 2) AS repeat_rate_pct FROM (SELECT customer_id, count(*) AS n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1);
-- Q9: Refund rate since launch (refunds assigned to the period of the original order)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100.0 * sum(refund_amount) / sum(gmv), 2) AS refund_rate_pct FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q10: Duplicate order rows removed
SELECT count(*) - count(DISTINCT order_id) AS duplicate_rows_removed FROM raw_orders;
-- Q11: Raw rows stamped in UTC
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
-- Q12: Night orders per assigned user by experiment group, and lift
WITH g AS (SELECT e.experiment_group AS grp, count(DISTINCT e.customer_id) AS users, count(o.order_id) AS night_orders FROM experiment e LEFT JOIN orders_clean o ON o.customer_id = e.customer_id AND o.since_launch AND o.is_night GROUP BY 1) SELECT grp, users, night_orders, round(night_orders * 1.0 / users, 4) AS per_user, round(100.0 * ((night_orders * 1.0 / users) / (SELECT night_orders * 1.0 / users FROM g WHERE grp = 'control') - 1), 2) AS lift_vs_control_pct FROM g ORDER BY grp;
