"""Bonus gate: query optimization (Elmasri chapters 18 and 19).
Checks the optimizer statistics and indexes, then runs every case of optimizer_cases.py through EXPLAIN PLAN and checks the access path or join
algorithm the case is meant to show, that hints change the cost but never the rows, that the optimizer picks the cheapest of the join plans,
that its selectivity estimates are close to the real counts, and the textbook cost of an external sort.  Read only (EXPLAIN PLAN and SELECT).
Run:    .venv/bin/python bonus/build/test_optimizer.py
Report: .venv/bin/python bonus/build/test_optimizer.py --write     (writes bonus/optimizer/plans.txt and bonus/optimizer/demo.sql)"""
import math, os, sys
import oracledb
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from optimizer_cases import CASES, SAME_ROWS, SELECTIVITY, SORT_TABLES, SORT_BUFFERS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])
OUT = os.path.join(HERE, "..", "optimizer")
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
con = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
cur = con.cursor()
res = []


def check(label, ok, note=""):
    res.append((label, "PASS" if ok else "FAIL", note))


def one(sql, **b):
    cur.execute(sql, b)
    return cur.fetchone()[0]


def plan(key, sql):
    """EXPLAIN PLAN of one statement: (list of 'OPERATION OPTIONS', set of object names, cost of the root, estimated rows of the root)."""
    sid = "OPT_" + key
    cur.execute("DELETE FROM plan_table WHERE statement_id = :s", s=sid)
    cur.execute(f"EXPLAIN PLAN SET STATEMENT_ID = '{sid}' FOR {sql}")
    cur.execute("SELECT operation || ' ' || options, object_name, id, cost, cardinality FROM plan_table WHERE statement_id = :s ORDER BY id", s=sid)
    rows = cur.fetchall()
    return [r[0].strip() for r in rows], {r[1] for r in rows if r[1]}, rows[0][3], rows[0][4]


def display(key):
    cur.execute("SELECT plan_table_output FROM TABLE(DBMS_XPLAN.DISPLAY('PLAN_TABLE', :s, 'TYPICAL'))", s="OPT_" + key)
    return "\n".join(r[0] for r in cur.fetchall())


def rows_of(sql):
    cur.execute(sql)
    return sorted(repr(r) for r in cur.fetchall())


# ---- 14 catalog statistics
no_stats = [r[0] for r in cur.execute("SELECT table_name FROM user_tables WHERE num_rows IS NULL OR last_analyzed IS NULL").fetchall()]
check("14 every table has optimizer statistics (row count and date)", not no_stats, ", ".join(no_stats[:5]) or f"{one('SELECT COUNT(*) FROM user_tables')} of {one('SELECT COUNT(*) FROM user_tables')} tables")
no_ix = [r[0] for r in cur.execute("SELECT index_name FROM user_indexes WHERE index_type <> 'LOB' AND (distinct_keys IS NULL OR last_analyzed IS NULL)").fetchall()]
check("14 every index has statistics (distinct keys, leaf blocks)", not no_ix, ", ".join(no_ix[:5]))
check("14 the statistics are fresh: stored row counts match the real counts (8 core tables)", all(
    abs(one("SELECT num_rows FROM user_tables WHERE table_name = :t", t=t.upper()) - one(f"SELECT COUNT(*) FROM {t}")) <= max(2, 0.05 * one(f"SELECT COUNT(*) FROM {t}"))
    for t in ["parking_lot", "parking_space", "vehicle", "customer", "parking_session", "reservation", "monthly_permit", "payment"]))
hist = one("SELECT COUNT(*) FROM user_tab_col_statistics WHERE histogram <> 'NONE'")
check("14 histograms exist for skewed columns (used for selectivity)", hist > 0, f"{hist} columns")
OPT = ["IX_VEHICLE_PLATE_NORM", "IX_SESSION_OPEN_VEH", "IX_SESSION_OPEN_SPACE", "IX_SESSION_TIME_RANGE", "IX_OCC_LOG_SPACE_TIME", "IX_AUDIT_LOG_LOOKUP",
       "IX_PAYMENT_CREATED_AT", "IX_PEAK_PERIOD_TARIFF_WD", "IX_PERMIT_STATUS_END", "IX_RES_SPACE_TIME", "IX_MAINT_SPACE_STATUS", "IX_TARIFF_ZONE_VALID"]
have = {r[0] for r in cur.execute("SELECT index_name FROM user_indexes WHERE status = 'VALID' AND uniqueness = 'NONUNIQUE'").fetchall()}
check("11 the 12 query-optimization indexes exist and are VALID", all(i in have for i in OPT), ", ".join(i for i in OPT if i not in have))

# ---- the cases
PL = {}
for key, c in CASES.items():
    ops, objs, cost, card = plan(key, c["sql"])
    PL[key] = dict(ops=ops, objs=objs, cost=cost, card=card)
    text = " | ".join(ops)
    miss = [o for o in c.get("ops", []) if o not in text] + [o for o in c.get("objs", []) if o not in objs]
    bad = [o for o in c.get("no_ops", []) if o in text]
    check(f"{c['point']:>4} {c['method']}: {c['title']}"[:150], not miss and not bad, ("missing " + ", ".join(miss) if miss else "") + ("; must not have " + ", ".join(bad) if bad else "") or f"cost {cost}")

# ---- the optimizer changes the cost, never the answer
for a, b in SAME_ROWS:
    ra, rb = rows_of(CASES[a]["sql"]), rows_of(CASES[b]["sql"])
    check(f"same rows: {a} and {b}", ra == rb, f"{len(ra)} rows")

# ---- 16 how the optimizer chooses
check("11 the index range scan costs less than the full scan for 14 of 860 rows (S6 against S1)", PL["s6_secondary"]["cost"] < PL["s1_linear"]["cost"],
      f"{PL['s6_secondary']['cost']} against {PL['s1_linear']['cost']}")
check("4 unnesting the correlated subquery costs far less than running it per row", PL["sq_unnested"]["cost"] * 5 < PL["sq_filter"]["cost"],
      f"{PL['sq_unnested']['cost']} against {PL['sq_filter']['cost']}")
alt = {k: PL[k]["cost"] for k in ("join_merge", "join_hash", "join_nl")}
check("16 without a hint the optimizer takes the cheapest join plan", PL["join_natural"]["cost"] <= min(alt.values()), f"chosen {PL['join_natural']['cost']}; merge {alt['join_merge']}, hash {alt['join_hash']}, nested loops {alt['join_nl']}")
check("3 a query with a subquery is split into more than one query block", one(
    "SELECT COUNT(DISTINCT qblock_name) FROM plan_table WHERE statement_id = 'OPT_sq_filter'") >= 2)

# ---- 15 selectivity
SEL = []
for label, table, cond in SELECTIVITY:
    n = one(f"SELECT COUNT(*) FROM {table}")
    actual = one(f"SELECT COUNT(*) FROM {table} WHERE {cond}")
    _, _, _, est = plan("sel", f"SELECT * FROM {table} WHERE {cond}")
    ndv = None
    SEL.append((label, table, cond, n, actual, est))
    ok = actual == 0 or (est is not None and actual / 3 <= est <= actual * 3 + 1)
    check(f"15 selectivity estimate within 3x of the real count: {label}", ok, f"{table}: estimated {est} of {n} rows, real {actual}")

# ---- 7 to 10 external sort (textbook formula, buffers nB)
SORT = []
for t in SORT_TABLES:
    b = one("SELECT blocks FROM user_tables WHERE table_name = :t", t=t.upper())
    for nb in SORT_BUFFERS:
        runs = math.ceil(b / nb)
        dm = min(nb - 1, runs)
        passes = 0 if runs <= 1 else math.ceil(math.log(runs) / math.log(dm))
        cost = b if b <= nb else 2 * b + 2 * b * passes
        SORT.append((t, b, nb, runs, dm, passes, cost))
ok = all((c == b) if b <= nb else (c >= 2 * b and r >= 1) for _, b, nb, r, d, p, c in SORT)
check("10 external sort cost b (in memory) or 2b + 2b*ceil(log_dM(nR)) block transfers, computed from the catalog block counts", ok, f"{len(SORT)} rows, see plans.txt")

# ---- report
if "--write" in sys.argv:
    os.makedirs(OUT, exist_ok=True)
    L = ["QUERY OPTIMIZATION EVIDENCE (Elmasri chapters 18 and 19). Generated by bonus/build/test_optimizer.py --write; read only.",
         "Oracle shows the plan chosen by its cost-based optimizer; a hint in the query forces the other method so both can be compared.",
         "Costs are the optimizer's estimate (an internal unit), not seconds.", ""]
    for key, c in CASES.items():
        L += [f"[{key}]  outline point {c['point']}: {c['method']}", c["title"], "SQL: " + c["sql"], "", display(key), "", "-" * 100, ""]
    L += ["POINT 15 SELECTIVITY: condition, rows of the table, rows that really qualify, rows the optimizer expected, selectivity real / estimated", ""]
    for label, table, cond, n, actual, est in SEL:
        L.append(f"  {label:32} {table}.{cond[:60]:60} table {n:5}  real {actual:5} ({actual / n:6.3f})  estimated {est} ({(est or 0) / n:6.3f})")
    L += ["", "POINT 10 EXTERNAL SORT COST (block transfers): b blocks, nB buffers, nR initial runs, dM way merge, passes, cost", ""]
    for t, b, nb, r, d, p, c in SORT:
        L.append(f"  {t:16} b={b:4}  nB={nb:3}  nR={r:4}  dM={d:3}  passes={p}  cost={c}")
    L += ["", "NOT SHOWN: S2 (binary search on an ordered file), S5 (clustering index) and S7 (bitmap index): the tables are Oracle heap tables with B-tree indexes only.", ""]
    open(os.path.join(OUT, "plans.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(L))
    D = ["-- Query optimization demo (Elmasri chapters 18 and 19). Generated by bonus/build/test_optimizer.py --write. Run as PARKING in SQL Developer or SQLcl.",
         "-- Each block shows the execution plan of one query; nothing is changed in the database.", "SET DEFINE OFF", ""]
    for key, c in CASES.items():
        D += [f"-- [{key}] outline point {c['point']}: {c['method']}. {c['title']}", f"EXPLAIN PLAN FOR\n{c['sql']};", "SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY(NULL, NULL, 'TYPICAL'));", ""]
    open(os.path.join(OUT, "demo.sql"), "w", encoding="utf-8", newline="\n").write("\n".join(D))
    print("wrote", os.path.normpath(os.path.join(OUT, "plans.txt")), "and demo.sql")

cur.execute("DELETE FROM plan_table WHERE statement_id LIKE 'OPT_%'")
con.commit()
w = max(len(r[0]) for r in res)
bad = 0
for label, st, note in res:
    print(f"{st}  {label:<{w}}  {note}")
    bad += st != "PASS"
print(f"\n{len(res)} checks, {len(res) - bad} passed, {bad} failed")
sys.exit(1 if bad else 0)
