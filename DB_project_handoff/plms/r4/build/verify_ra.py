# -*- coding: utf-8 -*-
"""Evidence that the SQL of an R4 report returns what its relational algebra says.
The algebra of each report is re-implemented here BY HAND in plain Python (sets, joins, groups) from the raw tables and compared with the rows the SQL returns. This does not parse the printed algebra text; the text itself is checked by reading (the independent review) and by the natural-join attribute check in r4/build/check_joins.py.
Run:  .venv/bin/python r4/build/verify_ra.py"""
import datetime as dt, os, sys
from collections import defaultdict
from decimal import Decimal
import oracledb
oracledb.defaults.fetch_decimals = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from reports_def import REPORTS

ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
con = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
cur = con.cursor()
SQL = {str(r["n"]): r["sql"] for r in REPORTS}


def rows(sql):
    cur.execute(sql)
    return cur.fetchall()


def T(name):
    cur.execute(f"SELECT * FROM {name}")
    cols = [c[0].lower() for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


lot_of_space = {}
zone = {z["parking_zone_id"]: z for z in T("parking_zone")}
level = {l["parking_level_id"]: l for l in T("parking_level")}
for s in T("parking_space"):
    lot_of_space[s["parking_space_id"]] = level[zone[s["parking_zone_id"]]["parking_level_id"]]["parking_lot_id"]
lots = {l["parking_lot_id"]: l for l in T("parking_lot")}
sessions = T("parking_session")
payments = T("payment")
res = {"ok": 0, "bad": 0}


def cmp(label, got, want):
    ok = got == want
    res["ok" if ok else "bad"] += 1
    print(("ok   " if ok else "FAIL ") + label + ("" if ok else f"\n   SQL : {str(got)[:300]}\n   RA  : {str(want)[:300]}"))


# 6: busiest lot(s) = lots whose session count equals the maximum
cnt = defaultdict(int)
for s in sessions:
    cnt[lot_of_space[s["parking_space_id"]]] += 1
m = max(cnt.values())
cmp("report 6 (N, M, selection of the maximum)", sorted((r[0], r[1]) for r in rows(SQL["6"])), sorted((lots[l]["lot_name"], c) for l, c in cnt.items() if c == m))

# 7: closed sessions longer than their lot's average
closed = [s for s in sessions if s["exit_time"] is not None]
mins = lambda s: (s["exit_time"].replace(microsecond=0) - s["entry_time"].replace(microsecond=0)).total_seconds() / 60.0
by = defaultdict(list)
for s in closed:
    by[lot_of_space[s["parking_space_id"]]].append(mins(s))
avg = {l: sum(v) / len(v) for l, v in by.items()}
want = sorted(s["parking_session_id"] for s in closed if mins(s) > 2 * avg[lot_of_space[s["parking_space_id"]]])
cmp("report 7 (grouped average joined back, more than twice)", sorted(r[1] for r in rows(SQL["7"])), want)

# 8: customers with a permit INTERSECT customers with a reservation
perm = {p["customer_id"] for p in T("monthly_permit") if p["customer_id"] is not None}
resv = {r["customer_id"] for r in T("reservation")}
cmp("report 8 (INTERSECT)", sorted(r[0] for r in rows(SQL["8"])), sorted(perm & resv))

# 9b: division, vehicles with a session in every lot of Egypt
city_c = {c["city_id"]: c["country_id"] for c in T("city")}
dist_c = {d["district_id"]: city_c[d["city_id"]] for d in T("district")}
eg_id = [c["country_id"] for c in T("country") if c["iso_code"] == "EG"][0]
eg_lots = {l for l, row in lots.items() if dist_c[row["district_id"]] == eg_id}
seen = defaultdict(set)
for s in sessions:
    seen[s["vehicle_id"]].add(lot_of_space[s["parking_space_id"]])
plate = {v["vehicle_id"]: v["plate_number"] for v in T("vehicle")}
cmp("report 9b (division)", sorted(r[0] for r in rows(SQL["9b"])), sorted(vid for vid, ls in seen.items() if eg_lots <= ls))


# 9: vehicles MINUS vehicles that ever had a session
veh = {v["vehicle_id"] for v in T("vehicle")}
cmp("report 9 (difference)", sorted(r[0] for r in rows(SQL["9"])), sorted(veh - {s["vehicle_id"] for s in sessions}))

# 10: UNION of customers (e-mail of the form x@y.z, one row per phone) and employees
import re
phones = defaultdict(list)
for cp in T("customer_phone"):
    phones[cp["customer_id"]].append(cp["phone_number"])
pat = re.compile(r"^.*.@..*\..+$", re.S)
want10 = set()
for c in T("customer"):
    if c["email"] and pat.match(c["email"]):
        for ph in (phones[c["customer_id"]] or [None]):
            want10.add((c["first_name"] + " " + c["last_name"], "Customer", c["email"], ph))
for e in T("employee"):
    want10.add((e["first_name"] + " " + e["last_name"], e["job_role"], e["email"], e["phone"]))
cmp("report 10 (UNION of customers and employees)", sorted((tuple(r) for r in rows(SQL["10"])), key=str), sorted(want10, key=str))

# 12: permits expiring in the next 30 days
today = dt.date.today()
corp = {c["corporate_account_id"]: c["company_name"] for c in T("corporate_account")}
cust = {c["customer_id"]: c["first_name"] + " " + c["last_name"] for c in T("customer")}
plan_t = {p["subscription_plan_id"]: p for p in T("subscription_plan")}
want12 = sorted((p["monthly_permit_id"], cust[p["customer_id"]] if p["customer_id"] else corp[p["corporate_account_id"]], lots[plan_t[p["subscription_plan_id"]]["parking_lot_id"]]["lot_name"],
                 plan_t[p["subscription_plan_id"]]["plan_name"], p["end_date"].date(), (p["end_date"].date() - today).days)
                for p in T("monthly_permit") if p["permit_status"] in ("ACTIVE", "SUSPENDED") and today <= p["end_date"].date() <= today + dt.timedelta(days=30))
got12 = sorted((r[0], r[1], r[2], r[3], r[4].date(), int(r[5])) for r in rows(SQL["12"]))
cmp("report 12 (selection on the end date, outer joins, holder)", got12, want12)

# 13: violations without a payment (difference)
paid_v = {p["violation_id"] for p in payments if p["violation_id"] is not None}
vtype = {x["violation_type_id"]: x["type_name"] for x in T("violation_type")}
vplate = {x["vehicle_id"]: x["plate_number"] for x in T("vehicle")}
want13 = sorted(v_["violation_id"] for v_ in T("violation") if v_["violation_id"] not in paid_v)
cmp("report 13 (violations MINUS paid violations)", sorted(r[0] for r in rows(SQL["13"])), want13)

# 15: refunds by lot and payment method (payments of parking sessions)
city_c = {c["city_id"]: c["country_id"] for c in T("city")}
dist_c = {d["district_id"]: city_c[d["city_id"]] for d in T("district")}
cur_code = {c["currency_id"]: c["currency_code"] for c in T("currency")}
ctry_cur = {c["country_id"]: c["currency_id"] for c in T("country")}
cur_of_lot = {l: cur_code[ctry_cur[dist_c[row["district_id"]]]] for l, row in lots.items()}
sess_lot = {s["parking_session_id"]: lot_of_space[s["parking_space_id"]] for s in sessions}
resv_lot = {r["reservation_id"]: lot_of_space[r["parking_space_id"]] for r in T("reservation")}
plan_lot = {p["subscription_plan_id"]: p["parking_lot_id"] for p in T("subscription_plan")}
perm_lot = {p["monthly_permit_id"]: plan_lot[p["subscription_plan_id"]] for p in T("monthly_permit")}
viol_lot = {v_["violation_id"]: v_["parking_lot_id"] for v_ in T("violation")}
refunded = defaultdict(float)
for r in T("refund"):
    refunded[r["payment_id"]] += float(r["refund_amount"])
agg = defaultdict(lambda: [0, 0.0, 0, 0.0])
for p in payments:
    if not p["parking_session_id"]:
        continue
    lot = sess_lot[p["parking_session_id"]]
    x = agg[(lots[lot]["lot_name"], p["payment_method"])]
    x[0] += 1
    x[1] += float(p["base_amount"] - p["discount_value"] + p["tax_amount"])
    if p["payment_id"] in refunded:
        x[2] += 1
        x[3] += refunded[p["payment_id"]]
def pct15(paid, ref):
    return round(100 * ref / paid, 2) if paid else None      # refund_pct of the printed RESULT step
want15 = sorted((c, m, x[0], round(x[1], 2), x[2], round(x[3], 2), pct15(x[1], x[3])) for (c, m), x in agg.items())
got15 = sorted((r[0], r[1], r[2], round(float(r[3]), 2), r[4], round(float(r[5]), 2), None if r[6] is None else round(float(r[6]), 2)) for r in rows(SQL["15"]))
cmp("report 15 (by lot and method)", got15, want15)

# 11: reservation counters per lot
sess_by_res = {s["reservation_id"] for s in sessions if s["reservation_id"] is not None}
now = dt.datetime.now()
per = defaultdict(lambda: [0, 0, 0, 0])
for r in T("reservation"):
    x = per[lot_of_space[r["parking_space_id"]]]
    x[0] += 1
    if r["cancelled_at"] is not None:
        x[1] += 1
    elif r["reservation_id"] in sess_by_res:
        x[2] += 1
    elif r["end_time"] < now:
        x[3] += 1
want = sorted((lots[l]["lot_name"], v[0], v[1], v[2], v[3]) for l, v in per.items())
cmp("report 11 (counts of selections over the outer-joined relation)", sorted(tuple(r[:5]) for r in rows(SQL["11"])), want)

# 1: occupancy now = group of spaces by lot, zone code, status
sp = T("parking_space")
gg = defaultdict(int)
for s in sp:
    z = zone[s["parking_zone_id"]]
    gg[(lots[level[z["parking_level_id"]]["parking_lot_id"]]["lot_name"], z["zone_code"], s["space_status"])] += 1
cmp("report 1 (join of four relations, grouped count)", sorted(tuple(r) for r in rows(SQL["1"])), sorted((a, b, c, n) for (a, b, c), n in gg.items()))

# 4: revenue per country in EGP (PAY_LOT = session payments, rate of the payment's month, EGP itself has rate 1)
rate = {}
cur2 = {c["currency_id"]: c["currency_code"] for c in T("currency")}
for r in T("exchange_rate"):
    rate[(cur2[r["from_currency_id"]], r["rate_date"].date())] = Decimal(str(r["rate"]))
ctry = {c["country_id"]: c for c in T("country")}
city = {c["city_id"]: c for c in T("city")}
dist = {d["district_id"]: d for d in T("district")}
lot_cur = {l: cur2[ctry[city[dist[lots[l]["district_id"]]["city_id"]]["country_id"]]["currency_id"]] for l in lots}
lot_country = {l: ctry[city[dist[lots[l]["district_id"]]["city_id"]]["country_id"]]["country_name"] for l in lots}
perm_plan = {m["monthly_permit_id"]: m["subscription_plan_id"] for m in T("monthly_permit")}
plan_lot = {p["subscription_plan_id"]: p["parking_lot_id"] for p in T("subscription_plan")}
resv_space = {r["reservation_id"]: r["parking_space_id"] for r in T("reservation")}
sess_space = {s["parking_session_id"]: s["parking_space_id"] for s in sessions}
viol_lot = {v["violation_id"]: v["parking_lot_id"] for v in T("violation")}
tot = defaultdict(lambda: [Decimal(0), Decimal(0)])
for p in payments:
    if not p["parking_session_id"]:
        continue
    lot = lot_of_space[sess_space[p["parking_session_id"]]]
    amt = p["base_amount"] - p["discount_value"] + p["tax_amount"]
    r_ = Decimal(1) if lot_cur[lot] == "EGP" else rate[(lot_cur[lot], p["created_at"].date().replace(day=1))]
    tot[(lot_country[lot], lot_cur[lot])][0] += amt
    tot[(lot_country[lot], lot_cur[lot])][1] += amt * r_
want = sorted((k[0], k[1], v[0], v[1].quantize(Decimal("0.01"))) for k, v in tot.items())
got = sorted((r[0], r[1], Decimal(str(r[2])), Decimal(str(r[3]))) for r in rows(SQL["4"]))
cmp("report 4 (PAY_LOT, rate join, sums)", got, want)

# 14: drawers with a variance
pay_d = defaultdict(Decimal)
ref_d = defaultdict(Decimal)
pmap = {p["payment_id"]: p for p in payments}
for p in payments:
    if p["cash_drawer_session_id"]:
        pay_d[p["cash_drawer_session_id"]] += p["base_amount"] - p["discount_value"] + p["tax_amount"]
for r in T("refund"):
    d = pmap[r["payment_id"]]["cash_drawer_session_id"]
    if d:
        ref_d[d] += r["refund_amount"]
want = sorted(d["cash_drawer_session_id"] for d in T("cash_drawer_session") if d["closed_at"] is not None and d["counted_balance"] != d["opening_balance"] + pay_d[d["cash_drawer_session_id"]] - ref_d[d["cash_drawer_session_id"]])
cmp("report 14 (drawers whose count differs from the expected balance)", sorted(r[0] for r in rows(SQL["14"])), want)


# 3a / 3b: PAY_LOT * LOT_GEO grouped by day and by month
db_now, db_today = rows("SELECT SYSDATE, TRUNC(SYSDATE) FROM dual")[0]
def pay_lot_rows():
    out = []
    for p in payments:
        if not p["parking_session_id"]:
            continue
        lot = lot_of_space[sess_space[p["parking_session_id"]]]
        out.append((p, lot, p["base_amount"] - p["discount_value"] + p["tax_amount"]))
    return out
PL = pay_lot_rows()
g = defaultdict(lambda: [0, Decimal(0)])
for p, lot, amt in PL:
    if db_today - dt.timedelta(days=13) <= p["created_at"] <= db_now:
        k = (lots[lot]["lot_name"], p["created_at"].replace(hour=0, minute=0, second=0, microsecond=0))
        g[k][0] += 1; g[k][1] += amt
cmp("report 3a (selection on the last 14 days, grouped by day)", sorted((a, b, n, Decimal(str(t))) for (a, b), (n, t) in g.items()), sorted((r[0], r[1], r[2], Decimal(str(r[3]))) for r in rows(SQL["3a"])))
g = defaultdict(lambda: [0, Decimal(0)])
for p, lot, amt in PL:
    k = (lots[lot]["lot_name"], p["created_at"].strftime("%Y-%m"))
    g[k][0] += 1; g[k][1] += amt
cmp("report 3b (grouped by month, HAVING as a selection)", sorted((a, b, n, Decimal(str(t))) for (a, b), (n, t) in g.items() if t > 1000), sorted((r[0], r[1], r[2], Decimal(str(r[3]))) for r in rows(SQL["3b"])))

# 5: session payments of Egyptian lots by vehicle type and space type, in EGP before tax
vm = {v["vehicle_model_id"]: v for v in T("vehicle_model")}
vt = {t["vehicle_type_id"]: t["type_name"] for t in T("vehicle_type")}
vehicle = {v["vehicle_id"]: v for v in T("vehicle")}
st = {t["space_type_id"]: t["type_name"] for t in T("space_type")}
space = {s["parking_space_id"]: s for s in sp}
sess = {s["parking_session_id"]: s for s in sessions}
g = defaultdict(lambda: [0, Decimal(0)])
for p, lot, amt in PL:
    if lot_country[lot] != "Egypt":
        continue
    s_ = sess[p["parking_session_id"]]
    k = (vt[vm[vehicle[s_["vehicle_id"]]["vehicle_model_id"]]["vehicle_type_id"]], st[space[s_["parking_space_id"]]["space_type_id"]])
    g[k][0] += 1; g[k][1] += p["base_amount"] - p["discount_value"]
cmp("report 5 (session payments by vehicle type and space type, in EGP)", sorted((a, b, n, t.quantize(Decimal("0.01"))) for (a, b), (n, t) in g.items()), sorted((r[0], r[1], r[2], Decimal(str(r[3]))) for r in rows(SQL["5"])))

# 2: entries per lot and hour of the day
g = defaultdict(int)
for s_ in sessions:
    g[(lots[lot_of_space[s_["parking_space_id"]]]["lot_name"], s_["entry_time"].hour)] += 1
cmp("report 2 (sessions grouped by lot and entry hour)", sorted((a, h, n) for (a, h), n in g.items()), sorted(tuple(r) for r in rows(SQL["2"])))

# 16: lots whose 30-day occupancy is under 40 percent, with the average first-hour price of the current tariffs
from decimal import ROUND_HALF_UP
cap = defaultdict(int)
for s in sp:
    cap[lot_of_space[s["parking_space_id"]]] += 1
win0 = db_now - dt.timedelta(days=30)
used = defaultdict(Decimal)
for s in sessions:                                   # sessions that ended in the last 30 days, counted in full
    if s["exit_time"] is not None and s["exit_time"] >= win0:
        sec = (s["exit_time"].replace(microsecond=0) - s["entry_time"].replace(microsecond=0)).total_seconds()
        used[lot_of_space[s["parking_space_id"]]] += Decimal(int(sec)) / 60
pct = {l: (100 * used[l] / (cap[l] * 30 * 1440)).quantize(Decimal("0.1"), ROUND_HALF_UP) for l in lots}
zone_lot = {z["parking_zone_id"]: level[z["parking_level_id"]]["parking_lot_id"] for z in zone.values()}
first_hour = defaultdict(list)
for t in T("tariff"):
    if t["valid_to"] is None:
        for r in T("tariff_rule"):
            if r["tariff_id"] == t["tariff_id"] and r["from_minute"] == 0:
                first_hour[zone_lot[t["parking_zone_id"]]].append(r["price"])
want = sorted((lots[l]["lot_name"], pct[l], (sum(v) / len(v)).quantize(Decimal("0.01"), ROUND_HALF_UP), (sum(v) / len(v) * Decimal("0.9")).quantize(Decimal("0.01"), ROUND_HALF_UP))
              for l, v in first_hour.items() if pct[l] < 40)
got = sorted((r[0], Decimal(str(r[1])), Decimal(str(r[2])), Decimal(str(r[3]))) for r in rows(SQL["16"]))
cmp("report 16 (occupancy from the sessions, average first-hour price, the 10 percent suggestion)", got, want)

print(f"\n{res['ok']} reports agree with their relational algebra, {res['bad']} differ")
sys.exit(1 if res["bad"] else 0)
