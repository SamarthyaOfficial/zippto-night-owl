"""Runs the SQL, answers the 12 questions, reads out the experiment, saves outputs/."""
import json, re
import duckdb, numpy as np, pandas as pd
from scipy import stats

con = duckdb.connect()
con.execute(open("sql/01_clean.sql", encoding="utf-8").read())
one = lambda q: con.execute(q).fetchone()[0]

# --- sanity checks: stop if an assumption about the data is false
assert one("SELECT count(*) FROM typed WHERE city IS NULL") == 0
assert one("SELECT count(*) FROM orders_clean o JOIN stores s USING(store_id) WHERE o.city<>s.city") == 0
assert one("SELECT count(*) FROM orders_clean WHERE is_night AND NOT since_launch") == 0
assert one("SELECT count(*) FROM orders_clean o JOIN stores s USING(store_id) WHERE is_night AND NOT night_enabled") == 0
assert one("SELECT count(*) FROM refunds r ANTI JOIN orders_clean USING(order_id)") == 0
assert one("SELECT count(DISTINCT ts_ist::DATE) FROM orders_clean WHERE is_night") == 56
assert one("SELECT count(*) FROM (SELECT order_id FROM typed GROUP BY 1 HAVING count(DISTINCT (ts_ist,city,gmv,status))>1)") == 0
raw = one("SELECT count(*) FROM raw_orders")
quality = pd.DataFrame([
 ["Duplicate rows (same order_id)", raw - one("SELECT count(*) FROM deduped"), "Kept one row per order_id"],
 ["Rows stamped in UTC", one("SELECT count(*) FROM raw_orders WHERE created_at LIKE '%Z'"), "Added 5h30m to get IST"],
 ["Rows with a non-standard city spelling", one("SELECT count(*) FROM raw_orders WHERE city NOT IN ('Bengaluru','Mumbai','Gurugram','Hyderabad')"), "Mapped 13 spellings to 4 cities"],
 ["Test orders (after dedupe)", one("SELECT count(*) FROM deduped WHERE is_test"), "Removed"],
 ["Cancelled orders (after dedupe, non-test)", one("SELECT count(*) FROM deduped WHERE status='CANCELLED' AND NOT is_test"), "Removed"],
 ["Refund rows (after dedupe, non-test)", one("SELECT count(*) FROM deduped WHERE status='REFUNDED' AND NOT is_test"), "Joined to the original order; stamped 6h later"],
], columns=["issue", "rows", "fix"])
quality.to_csv("outputs/data_quality.csv", index=False)

# --- the 12 questions
md, answers = ["# Answer table\n\nEvery number below is produced by `sql/02_questions.sql`.\n"], {}
for m in re.finditer(r"-- (Q\d+): (.+?)\n(.+?;)", open("sql/02_questions.sql", encoding="utf-8").read(), re.S):
    q, title, sql = m.groups(); df = con.execute(sql).df(); answers[q] = df.to_dict("records")
    md.append(f"## {q}. {title}\n\n| " + " | ".join(df.columns) + " |\n|" + "---|" * len(df.columns) + "\n" +
              "\n".join("| " + " | ".join(str(v) for v in r) + " |" for r in df.values.tolist()) + f"\n\n```sql\n{sql}\n```\n")
    print(q, title); print(df.to_string(index=False))
open("outputs/ANSWERS.md", "w", encoding="utf-8").write("\n".join(md))

# --- experiment, one row per ASSIGNED user (intention to treat)
u = con.execute("""SELECT e.customer_id, e.experiment_group grp, any_value(c.city) city, any_value(c.signup_date) signup,
  count(o.order_id) FILTER (o.since_launch AND o.is_night) night_orders,
  count(o.order_id) FILTER (o.since_launch AND NOT o.is_night) day_post,
  count(o.order_id) FILTER (NOT o.since_launch) day_pre,
  coalesce(sum(o.margin_before_store) FILTER (o.since_launch AND o.is_night),0) night_margin,
  coalesce(sum(o.margin_before_store) FILTER (o.since_launch),0) total_margin
  FROM experiment e JOIN customers c USING(customer_id) LEFT JOIN orders_clean o USING(customer_id) GROUP BY 1,2""").df()
T, C = u[u.grp == "free_delivery"], u[u.grp == "control"]
def diff(a, b):
    d = a.mean() - b.mean(); se = np.sqrt(a.var() / len(a) + b.var() / len(b)); 
    return dict(free=a.mean(), control=b.mean(), diff=d, lo=d - 1.96 * se, hi=d + 1.96 * se, lift_pct=100 * d / b.mean() if b.mean() else None, p=2 * stats.norm.sf(abs(d / se)))
exp = {"users_free": len(T), "users_control": len(C), "srm_p": stats.chisquare([len(T), len(C)]).pvalue,
  "city_balance_p": stats.chi2_contingency(pd.crosstab(u.city, u.grp))[1],
  "pre_period_orders": diff(T.day_pre, C.day_pre),
  "conversion": diff((T.night_orders > 0) * 1.0, (C.night_orders > 0) * 1.0),
  "night_orders_per_user": diff(T.night_orders, C.night_orders),
  "night_orders_per_active_user": diff(T.night_orders[T.night_orders > 0], C.night_orders[C.night_orders > 0]),
  "day_orders_per_user": diff(T.day_post, C.day_post),
  "night_margin_per_user_before_store": diff(T.night_margin, C.night_margin),
  "total_margin_per_user_before_store": diff(T.total_margin, C.total_margin)}
no = con.execute("SELECT experiment_group grp, customer_id, gmv, margin_before_store m FROM orders_clean WHERE is_night").df()
for k, c in [("aov", "gmv"), ("night_margin_per_order_before_store", "m")]:
    exp[k] = diff(no[no.grp == "free_delivery"][c], no[no.grp == "control"][c])
wk = con.execute("SELECT week_no, experiment_group grp, count(*) n FROM orders_clean WHERE is_night GROUP BY 1,2").df().pivot(index="week_no", columns="grp", values="n")
wk["free_per_user"], wk["control_per_user"] = wk.free_delivery / len(T), wk.control / len(C)
wk["lift_pct"] = 100 * (wk.free_per_user / wk.control_per_user - 1)
wk.to_csv("outputs/experiment_weekly.csv")
# novelty test: does the weekly gap shrink? first 4 weeks vs last 4, per user
h = con.execute("""SELECT e.customer_id, e.experiment_group grp, count(o.order_id) FILTER (o.week_no<=12) - count(o.order_id) FILTER (o.week_no>12) d
  FROM experiment e LEFT JOIN orders_clean o ON o.customer_id=e.customer_id AND o.is_night GROUP BY 1,2""").df()
exp["novelty_first4_minus_last4"] = diff(h[h.grp == "free_delivery"].d, h[h.grp == "control"].d)
# --- bonus: do night users order more by day? compare each user's own change (before vs after launch)
u["night_user"] = u.night_orders > 0
u["change"] = u.day_post - u.day_pre
exp["bonus_day_pre"] = diff(u[u.night_user].day_pre, u[~u.night_user].day_pre)
exp["bonus_day_change"] = diff(u[u.night_user].change, u[~u.night_user].change)
# --- how margin could turn positive, and refund sensitivity
b = con.execute("SELECT count(*) n, avg(margin_before_store) v, avg(0.22*refund_amount) rf, avg(delivery_fee) fee FROM orders_clean WHERE is_night").df().iloc[0]
sc = float(one("SELECT sum(store_cost) FROM night_store_cost"))
exp["unit"] = dict(night_orders=int(b.n), before_store=b.v, store_cost_total=sc, store_per_order=sc / b.n, total_night_loss=b.n * b.v - sc,
  margin_lost_on_refunds_per_order=b.rf, orders_per_store_night=b.n / (16 * 56), city_store=con.execute("SELECT city, count(*)/(4*56.0) per_store_night FROM orders_clean WHERE is_night GROUP BY 1").df().to_dict("records"))
json.dump({"answers": answers, "experiment": exp}, open("outputs/results.json", "w"), indent=1, default=float)
print(json.dumps(exp, indent=1, default=float)); print(wk.round(4)); print(quality)
con.execute("""COPY (SELECT order_id, customer_id, city, store_id, ts_ist, hr, week_no, is_night, since_launch, gmv, discount, delivery_fee, refund_amount, on_time, net_revenue, rider_cost, margin_before_store, experiment_group
  FROM orders_clean) TO 'data/orders_clean.parquet' (FORMAT parquet, COMPRESSION zstd)""")
