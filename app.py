"""Zippto Night Owl dashboard (Streamlit). Data: data/orders_clean.parquet, built by analysis.py."""
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
STORES_PER_CITY, STORE_COST = 4, 2300.0  # night-enabled stores per city, Rs per store per night


@st.cache_data
def load():
    d = pd.read_parquet("data/orders_clean.parquet")
    d["period"] = d.is_night.map({True: "Night (0-4)", False: "Day"})
    d["band"] = pd.cut(d.hr, [-1, 3, 7, 11, 15, 19, 23], labels=["00-04", "04-08", "08-12", "12-16", "16-20", "20-24"]).astype(str)
    return d


df = load()
st.title("Zippto Night Owl: are late-night orders making or losing money?")
f = st.columns(4)
cities = f[0].multiselect("City", sorted(df.city.unique()), default=sorted(df.city.unique()))
bands = f[1].multiselect("Hour band (IST)", sorted(df.band.unique()), default=sorted(df.band.unique()))
weeks = f[2].slider("Week (launch = week 9)", 1, 16, (9, 16))
group = f[3].selectbox("Experiment group", ["All", "free_delivery", "control"])

d = df[df.city.isin(cities) & df.band.isin(bands) & df.week_no.between(*weeks)]
if group != "All":
    d = d[d.experiment_group == group]
if d.empty:
    st.warning("No orders match these filters.")
    st.stop()


def store_cost(x):
    """Night store cost for the cities and weeks in x. Fixed cost, so a single experiment group
    is charged its share of the night orders in the same cities and weeks."""
    n = x[x.is_night]
    if n.empty:
        return 0.0
    nights = 7 * len([w for w in range(weeks[0], weeks[1] + 1) if w >= 9])
    total = 0.0
    for c in n.city.unique():
        base = df[(df.city == c) & df.is_night & df.week_no.between(*weeks)]
        total += nights * STORES_PER_CITY * STORE_COST * len(n[n.city == c]) / len(base)
    return total


def repeat(x):
    c = x.groupby("customer_id").size()
    return 100 * (c >= 2).mean()


night = d[d.is_night]
k = st.columns(6)
k[0].metric("Orders", f"{len(d):,}")
k[1].metric("GMV", f"₹{d.gmv.sum()/1e7:.2f} Cr")
k[2].metric("AOV", f"₹{d.gmv.mean():.0f}")
k[3].metric("Margin per order", f"₹{(d.margin_before_store.sum()-store_cost(d))/len(d):.2f}")
k[4].metric("Repeat rate", f"{repeat(d):.1f}%")
k[5].metric("On-time", f"{100*d.on_time.mean():.1f}%")

a, b = st.columns(2)
rows = []
for (c, p), g in d.groupby(["city", "period"]):
    rows.append((c, p, (g.margin_before_store.sum() - store_cost(g)) / len(g)))
a.plotly_chart(px.bar(pd.DataFrame(rows, columns=["City", "Period", "₹ per order"]), x="City", y="₹ per order", color="Period",
                      barmode="group", title="Margin per order, after night store cost"), use_container_width=True)
w = d.groupby(["week_no", "period"]).size().rename("Orders").reset_index()
b.plotly_chart(px.line(w, x="week_no", y="Orders", color="period", markers=True, title="Orders by week"), use_container_width=True)

a, b = st.columns(2)
h = d.groupby("hr").margin_before_store.mean().rename("₹ per order").reset_index()
a.plotly_chart(px.bar(h, x="hr", y="₹ per order", title="Margin per order by hour, before night store cost"), use_container_width=True)
if not night.empty:
    g = night.groupby(["week_no", "experiment_group"]).size().rename("n").reset_index()
    users = {"free_delivery": 21098, "control": 20902}
    if len(cities) == 4:
        g["Night orders per assigned user"] = g.n / g.experiment_group.map(users)
        y = "Night orders per assigned user"
    else:
        g, y = g.rename(columns={"n": "Night orders"}), "Night orders"
    b.plotly_chart(px.line(g, x="week_no", y=y, color="experiment_group", markers=True, title="Experiment by week"), use_container_width=True)

st.subheader("Drill-down by store")
t = d.groupby(["city", "store_id", "period"]).agg(orders=("order_id", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
    margin_before_store_cost=("margin_before_store", "mean"), on_time_pct=("on_time", lambda s: 100 * s.mean())).round(2).reset_index()
st.dataframe(t, use_container_width=True, hide_index=True)
st.caption("Delivered, de-duplicated, non-test orders in IST. Net revenue = 22% of (GMV - discount) + delivery fee. "
           "Night stores cost ₹2,300 per store per night, including nights with no orders.")
