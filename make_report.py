"""Builds outputs/REPORT.pdf from outputs/results.json, so the report cannot drift from the queries."""
import json
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
import csv

R = json.load(open("outputs/results.json")); A, E = R["answers"], R["experiment"]; U = E["unit"]
S = getSampleStyleSheet(); S["BodyText"].spaceAfter = 5
P = lambda t, s="BodyText": Paragraph(t, S[s])
def T(rows, w=None):
    t = Table([[P(str(c)) for c in r] for r in rows], colWidths=w, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .4, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dfe8f7")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t
by = lambda q, k, v: {r[k]: r[v] for r in A[q]}
m, city = by("Q6", "period", "margin_per_order"), by("Q7", "city", "margin_per_order")
cm = E["night_margin_per_order_before_store"]; be = 2300 / cm["control"]
vol = {r["city"]: r["per_store_night"] for r in U["city_store"]}
wk = list(csv.DictReader(open("outputs/experiment_weekly.csv")))
L = E["night_orders_per_user"]
s = [P("Zippto Night Owl: CFO memo", "Title"),
 P("<b>Decision:</b> stop free night delivery now. Keep nights in Bengaluru and Mumbai with the Rs 25 fee. Pause nights in Hyderabad and Gurugram, or test them with fewer stores."),
 P("<b>Answer:</b> nights lose money. Each night order loses Rs %.2f, against a profit of Rs %.2f by day. Since launch, nights have lost Rs %.2f lakh." % (-m["night"], m["day"], -U["total_night_loss"] / 1e5)),
 P("Three pieces of evidence", "Heading2"),
 P("<b>1. The fixed store cost is the problem, not the order itself.</b> A night order earns Rs %.2f before store cost. Stores then cost Rs %.2f per order, because each store handles only %.0f orders a night." % (U["before_store"], U["store_per_order"], U["orders_per_store_night"])),
 P("<b>2. The loss sits mainly in two cities.</b> Hyderabad loses Rs %.2f and Gurugram Rs %.2f per night order. Mumbai loses Rs %.2f and Bengaluru Rs %.2f, both close to break-even." % tuple(-city[c] for c in ("Hyderabad", "Gurugram", "Mumbai", "Bengaluru"))),
 P("<b>3. Free delivery bought a temporary bump.</b> It raised night orders per user by %.1f%% overall, but the lift fell from %.0f%% in week 9 to %.1f%% in week 16. It did not bring in significantly more night buyers (p = %.2f), and it cut night margin by Rs %.2f per assigned user." % (L["lift_pct"], float(wk[0]["lift_pct"]), abs(float(wk[-1]["lift_pct"])), E["conversion"]["p"], -E["night_margin_per_user_before_store"]["diff"])),
 P("Why this should work", "Heading2"),
 P("With the fee, an order earns about Rs %.0f before store cost, so a store breaks even at about <b>%.0f orders a night</b>. Today: Bengaluru %.0f, Mumbai %.0f, Gurugram %.0f, Hyderabad %.0f." % (cm["control"], be, vol["Bengaluru"], vol["Mumbai"], vol["Gurugram"], vol["Hyderabad"])),
 P("Risks", "Heading2"),
 P("Volume may fall when the fee returns, and Mumbai has little room above break-even. Growth's habit argument is partly true: %.0f%% of night customers ordered at night twice or more. But we have no evidence that night use raises day orders. Refunds are not in the brief's margin formula; including lost goods margin would worsen each night order by about Rs %.2f. Rider and store costs are averages from the cost sheet." % (A["Q8"][0]["repeat_rate_pct"], U["margin_lost_on_refunds_per_order"])),
 PageBreak(), P("The 12 questions", "Heading1"), P("Queries: sql/02_questions.sql. Full output with each query: outputs/ANSWERS.md.")]
two = lambda q, k, f="%s": "Night " + f % by(q, "period", k)["night"] + "; day " + f % by(q, "period", k)["day"]
s.append(T([["#", "Question", "Answer"],
 [1, "Delivered orders after cleaning", "{:,}".format(A["Q1"][0]["delivered_orders"])],
 [2, "Net GMV by city since launch", "<br/>".join("%d. %s: Rs %s" % (r["rank"], r["city"], "{:,.2f}".format(r["net_gmv"])) for r in A["Q2"])],
 [3, "Night share of orders", "%s%%" % A["Q3"][0]["night_share_pct"]],
 [4, "Average order value", two("Q4", "aov", "Rs %.2f")], [5, "On-time", two("Q5", "on_time_pct", "%.2f%%")],
 [6, "Contribution margin per order", two("Q6", "margin_per_order", "Rs %.2f")],
 [7, "Most negative city, per night order", "%s, Rs %.2f" % (A["Q7"][0]["city"], A["Q7"][0]["margin_per_order"])],
 [8, "Night repeat rate", "{}% ({:,} of {:,})".format(A["Q8"][0]["repeat_rate_pct"], A["Q8"][0]["repeaters"], A["Q8"][0]["night_customers"])],
 [9, "Refund rate", two("Q9", "refund_rate_pct", "%.2f%%")], [10, "Duplicate rows removed", "{:,}".format(A["Q10"][0]["duplicate_rows_removed"])],
 [11, "Raw rows in UTC", "{:,}".format(A["Q11"][0]["utc_rows"])],
 [12, "Night orders per assigned user", "Free delivery %.4f; control %.4f; lift %.2f%%" % (L["free"], L["control"], L["lift_pct"])]], [25, 190, 280]))
s += [PageBreak(), P("Data cleaning", "Heading1"), T([["Issue", "Rows", "Fix"]] + [[r["issue"], "{:,}".format(int(r["rows"])), r["fix"]] for r in csv.DictReader(open("outputs/data_quality.csv"))], [210, 60, 225]),
 Spacer(1, 6), P("Refund rows carry a time exactly 6 hours after the order. Bucketing them by their own time would mark refunds of 18:00-22:00 orders as night refunds, so each refund is matched to its original order."),
 P("Experiment readout", "Heading1"),
 P("<b>Randomisation holds.</b> %s free and %s control users (sample-ratio p = %.2f), cities balanced (p = %.2f), same orders per user before launch (p = %.2f)." % ("{:,}".format(E["users_free"]), "{:,}".format(E["users_control"]), E["srm_p"], E["city_balance_p"], E["pre_period_orders"]["p"]))]
rows = [["Measure", "Free", "Control", "Difference (95% CI)", "p"]]
for n, k in [("Share who ordered at night", "conversion"), ("Night orders per assigned user", "night_orders_per_user"), ("Night AOV, Rs", "aov"), ("Night margin per order before store cost, Rs", "night_margin_per_order_before_store"), ("Night margin per assigned user before store cost, Rs", "night_margin_per_user_before_store"), ("Day orders per assigned user", "day_orders_per_user")]:
    e = E[k]; rows.append([n, "%.3f" % e["free"], "%.3f" % e["control"], "%.3f (%.3f to %.3f)" % (e["diff"], e["lo"], e["hi"]), "<0.001" if e["p"] < .001 else "%.3f" % e["p"]])
s += [T(rows, [165, 60, 60, 160, 50]), Spacer(1, 6),
 P("<b>Novelty effect.</b> Weekly lift, weeks 9 to 16: " + ", ".join("%.1f%%" % float(r["lift_pct"]) for r in wk) + ". The gap in the first four weeks was significantly larger than in the last four (p < 0.001). The overall %.1f%% therefore overstates the lasting effect." % L["lift_pct"]),
 P("<b>Could it be wrong?</b> Order-level tests (AOV, margin per order) treat orders as independent although users repeat, so their intervals are somewhat too narrow; the user-level results do not have this problem. Several measures were tested at once. Eight weeks cannot show long-run habit, and prices or marketing may differ later."),
 P("Bonus: do night users order more by day?", "Heading1"),
 P("No evidence that they do. Night users' day orders changed by %.3f per user after launch relative to everyone else (95%% CI %.3f to %.3f, p = %.2f). This comparison is observational." % (E["bonus_day_change"]["diff"], E["bonus_day_change"]["lo"], E["bonus_day_change"]["hi"], E["bonus_day_change"]["p"])),
 P("AI judgment", "Heading1"),
 P("Claude Code (Anthropic) wrote the SQL, analysis code, dashboard and the draft of this report. Checks: assertions in analysis.py stop the run if the data breaks an assumption (city matches store, no night orders before launch or at stores not open at night, every refund has an order, duplicates agree on content)."),
 P("One place a first pass was wrong: grouping rows by their own timestamp appeared to show 1,461 night rows before night delivery existed. They were refund rows, stamped 6 hours after evening orders. That led to matching refunds to the original order.")]
SimpleDocTemplate("outputs/REPORT.pdf", pagesize=A4, title="Zippto Night Owl report", leftMargin=50, rightMargin=50, topMargin=45, bottomMargin=45).build(s)
