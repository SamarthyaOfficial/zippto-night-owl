# Answer table

Every number below is produced by `sql/02_questions.sql`.

## Q1. Delivered orders after cleaning, all 16 weeks

| delivered_orders |
|---|
| 316981 |

```sql
SELECT count(*) AS delivered_orders FROM orders_clean;
```

## Q2. Net GMV by city since launch, ranked

| rank | city | gmv | refunds | net_gmv |
|---|---|---|---|---|
| 1 | Bengaluru | 32768928.7 | 645156.96 | 32123771.74 |
| 2 | Mumbai | 29750190.0 | 586162.51 | 29164027.49 |
| 3 | Gurugram | 17351666.92 | 334294.26 | 17017372.66 |
| 4 | Hyderabad | 17133019.82 | 317167.3 | 16815852.52 |

```sql
SELECT rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rank, city, round(sum(gmv), 2) AS gmv, round(sum(refund_amount), 2) AS refunds, round(sum(gmv - refund_amount), 2) AS net_gmv FROM orders_clean WHERE since_launch GROUP BY city ORDER BY rank;
```

## Q3. Night share of orders since launch (%)

| night_share_pct |
|---|
| 16.89 |

```sql
SELECT round(100.0 * avg(is_night::INT), 2) AS night_share_pct FROM orders_clean WHERE since_launch;
```

## Q4. Average order value since launch

| period | aov |
|---|---|
| day | 575.3 |
| night | 475.08 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(avg(gmv), 2) AS aov FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1;
```

## Q5. On-time % since launch

| period | on_time_pct |
|---|---|
| day | 66.58 |
| night | 80.31 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100.0 * avg(on_time::INT), 2) AS on_time_pct FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1;
```

## Q6. Contribution margin per order since launch

| period | orders | net_revenue | rider | packaging | night_store | margin_per_order |
|---|---|---|---|---|---|---|
| day | 144383 | 138.99 | 34.81 | 7.0 | 0.0 | 97.17 |
| night | 29343 | 113.71 | 58.0 | 7.0 | 70.23 | -21.52 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, count(*) AS orders, round(avg(net_revenue), 2) AS net_revenue, round(avg(rider_cost), 2) AS rider, round(avg(packaging_cost), 2) AS packaging, round(CASE WHEN is_night THEN (SELECT sum(store_cost) FROM night_store_cost) / count(*) ELSE 0 END, 2) AS night_store, round(avg(margin_before_store) - CASE WHEN is_night THEN (SELECT sum(store_cost) FROM night_store_cost) / count(*) ELSE 0 END, 2) AS margin_per_order FROM orders_clean WHERE since_launch GROUP BY is_night ORDER BY 1;
```

## Q7. Contribution margin per night order by city (most negative first)

| city | night_orders | margin_before_store | margin_per_order |
|---|---|---|---|
| Hyderabad | 5061 | 49.65 | -52.14 |
| Gurugram | 5239 | 47.68 | -50.65 |
| Mumbai | 8973 | 48.01 | -9.41 |
| Bengaluru | 10070 | 49.39 | -1.77 |

```sql
SELECT o.city, count(*) AS night_orders, round(avg(margin_before_store), 2) AS margin_before_store, round((sum(margin_before_store) - any_value(c.cost)) / count(*), 2) AS margin_per_order FROM orders_clean o JOIN (SELECT city, sum(store_cost) AS cost FROM night_store_cost GROUP BY 1) c USING (city) WHERE since_launch AND is_night GROUP BY o.city ORDER BY margin_per_order;
```

## Q8. Night repeat rate since launch

| night_customers | repeaters | repeat_rate_pct |
|---|---|---|
| 8968.0 | 7687.0 | 85.72 |

```sql
SELECT count(*) AS night_customers, sum((n >= 2)::INT)::INT AS repeaters, round(100.0 * avg((n >= 2)::INT), 2) AS repeat_rate_pct FROM (SELECT customer_id, count(*) AS n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1);
```

## Q9. Refund rate since launch (refunds assigned to the period of the original order)

| period | refund_rate_pct |
|---|---|
| day | 1.81 |
| night | 2.72 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100.0 * sum(refund_amount) / sum(gmv), 2) AS refund_rate_pct FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1;
```

## Q10. Duplicate order rows removed

| duplicate_rows_removed |
|---|
| 3702 |

```sql
SELECT count(*) - count(DISTINCT order_id) AS duplicate_rows_removed FROM raw_orders;
```

## Q11. Raw rows stamped in UTC

| utc_rows |
|---|
| 102224 |

```sql
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
```

## Q12. Night orders per assigned user by experiment group, and lift

| grp | users | night_orders | per_user | lift_vs_control_pct |
|---|---|---|---|---|
| control | 20902 | 13589 | 0.6501 | 0.0 |
| free_delivery | 21098 | 15754 | 0.7467 | 14.85 |

```sql
WITH g AS (SELECT e.experiment_group AS grp, count(DISTINCT e.customer_id) AS users, count(o.order_id) AS night_orders FROM experiment e LEFT JOIN orders_clean o ON o.customer_id = e.customer_id AND o.since_launch AND o.is_night GROUP BY 1) SELECT grp, users, night_orders, round(night_orders * 1.0 / users, 4) AS per_user, round(100.0 * ((night_orders * 1.0 / users) / (SELECT night_orders * 1.0 / users FROM g WHERE grp = 'control') - 1), 2) AS lift_vs_control_pct FROM g ORDER BY grp;
```
