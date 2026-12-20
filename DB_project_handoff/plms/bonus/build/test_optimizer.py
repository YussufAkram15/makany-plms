"""Bonus gate: query optimization (Elmasri chapters 18 and 19).
Checks the optimizer statistics and indexes, then runs every case of optimizer_cases.py through EXPLAIN PLAN and checks the access path or join
algorithm the case is meant to show, that hints change the cost but never the rows, that the optimizer picks the cheapest of the join plans,
that its selectivity estimates are close to the real counts, and the textbook cost of an external sort.  Read only (EXPLAIN PLAN and SELECT).
Run:    .venv/bin/python bonus/build/test_optimizer.py
Report: .venv/bin/python bonus/build/test_optimizer.py --write     (writes bonus/optimizer/plans.txt and bonus/optimizer/demo.sql)"""
import math, os, sys
import oracledb
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from optimizer_cases import CASES, SAME_ROWS, SELECTIVITY, SORT_TABLES, SORT_BUFFERS, SORT_BIG, BOOK_SORT

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])
OUT = os.path.join(HERE, "..", "optimizer")
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
con = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
cur = con.cursor()
res = []
HINT_NOTE = set()      # cases whose hint Oracle reports as unused although the plan is as shown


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
    abs(one("SELECT num_rows FROM user_tables WHERE table_name = :t", t=t.upper()) - one(f"SELECT COUNT(*) FROM {t}")) <= max(5, 0.10 * one(f"SELECT COUNT(*) FROM {t}"))
    for t in ["parking_lot", "parking_space", "vehicle", "customer", "parking_session", "reservation", "monthly_permit", "payment"]))
hist = one("SELECT COUNT(*) FROM user_tab_col_statistics WHERE histogram <> 'NONE' AND num_distinct > 1")
pm = one("SELECT histogram FROM user_tab_col_statistics WHERE table_name = 'PAYMENT' AND column_name = 'PAYMENT_METHOD'")
check("14 histograms exist on columns with several values; PAYMENT.PAYMENT_METHOD (uneven: card 443, others fewer) has one", hist > 0 and pm != "NONE", f"{hist} columns; payment_method: {pm}")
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
    check(f"{c['point']:>4} {c['method']}: {c['title']}"[:230], not miss and not bad, ("missing " + ", ".join(miss) if miss else "") + ("; must not have " + ", ".join(bad) if bad else "") or f"cost {cost}")

# ---- the optimizer changes the cost, never the answer
for a, b in SAME_ROWS:
    ra, rb = rows_of(CASES[a]["sql"]), rows_of(CASES[b]["sql"])
    check(f"same rows: {a} and {b}", ra == rb, f"{len(ra)} rows")

# ---- 16 how the optimizer chooses
check("4 unnesting the correlated subquery costs far less than running it per row", PL["sq_unnested"]["cost"] * 5 < PL["sq_filter"]["cost"],
      f"{PL['sq_unnested']['cost']} against {PL['sq_filter']['cost']}")
alt = {k: PL[k]["cost"] for k in ("join_merge", "join_hash", "join_nl")}
best = min(alt, key=alt.get)
check("16 without a hint the optimizer takes the cheapest join plan (its plan holds every operation of that alternative)", PL["join_natural"]["cost"] <= min(alt.values()) and set(PL[best]["ops"]) <= set(PL["join_natural"]["ops"]), f"chosen {PL['join_natural']['cost']}; merge {alt['join_merge']}, hash {alt['join_hash']}, nested loops {alt['join_nl']}")
check("13 without a hint the optimizer takes the cheaper OR plan", PL["or_natural"]["cost"] <= min(PL["or_concat"]["cost"], PL["or_bitmap"]["cost"]),
      f"chosen {PL['or_natural']['cost']}; concatenation {PL['or_concat']['cost']}, bitmap or {PL['or_bitmap']['cost']}")
hint_bad = [k for k, c in CASES.items() if "/*+" in c["sql"] and "Unused" in display(k) and k not in HINT_NOTE]
check("every hint in a case is used by the optimizer (no 'U - Unused' in its hint report)", not hint_bad, ", ".join(hint_bad))
check("7 a sort that does not fit in memory needs temporary disk space (plan_table.temp_space)", one("SELECT NVL(MAX(temp_space), 0) FROM plan_table WHERE statement_id = 'OPT_sort_big'") > 10 ** 6,
      f"{one('SELECT NVL(MAX(temp_space), 0) FROM plan_table WHERE statement_id = ' + chr(39) + 'OPT_sort_big' + chr(39))} bytes")

# ---- 15 selectivity
SEL = []
for label, table, cond in SELECTIVITY:
    n = one(f"SELECT COUNT(*) FROM {table}")
    actual = one(f"SELECT COUNT(*) FROM {table} WHERE {cond}")
    _, _, _, est = plan("sel", f"SELECT * FROM {table} WHERE {cond}")
    ndv = None
    SEL.append((label, table, cond, n, actual, est))
    ok = est is not None and (est <= 3 if actual == 0 else actual / 3 <= est <= actual * 3 + 1)
    check(f"15 selectivity estimate within 3x of the real count: {label}", ok, f"{table}: estimated {est} of {n} rows, real {actual}")

# ---- 7 to 10 external sort (textbook formula, buffers nB)
def merge_passes(runs, dm):
    """The merging phase by simulation: each pass merges dM runs into one."""
    n = 0
    while runs > 1:
        runs = math.ceil(runs / dm)
        n += 1
    return n


SORT = []
for t, b in [(t, one("SELECT blocks FROM user_tables WHERE table_name = :t", t=t.upper())) for t in SORT_TABLES] + [(f"hypothetical {x}-block table", x) for x in SORT_BIG]:
    for nb in SORT_BUFFERS:
        runs = math.ceil(b / nb)
        dm = min(nb - 1, runs)
        passes = 0 if runs <= 1 else math.ceil(math.log(runs) / math.log(dm))
        cost = b if b <= nb else 2 * b + 2 * b * passes
        SORT.append((t, b, nb, runs, dm, passes, cost, merge_passes(runs, dm) if runs > 1 else 0))
check("8, 9 the merging phase simulated pass by pass needs as many passes as the formula ceil(log_dM(nR))", all(p == sim for _, _, _, _, _, p, _, sim in SORT), f"{len(SORT)} cases")
by_t = {}
for t, b, nb, r, d, p, c, s in SORT:
    by_t.setdefault(t, []).append(c)
check("10 more buffers never cost more (2b + 2b*passes, or b when the table fits in memory)", all(v == sorted(v, reverse=True) for v in by_t.values()), "buffers " + ", ".join(map(str, SORT_BUFFERS)))
bk = [(r, d, p, c) for t, b, nb, r, d, p, c, s in SORT if b == BOOK_SORT["b"] and nb == BOOK_SORT["nB"]][0]
check("10 the textbook example (b = 1024 blocks, nB = 5 buffers): nR = 205 runs, 4-way merge, 4 passes, cost 2b + 2b*4 = 10240 block transfers", bk == (BOOK_SORT["nR"], BOOK_SORT["dM"], BOOK_SORT["passes"], BOOK_SORT["cost"]), f"{bk}")
big = [c for t, b, nb, r, d, p, c, s in SORT if b == 1000000 and nb == 10][0]
check("10 a 1,000,000-block table with 10 buffers: nR = 100000, 9-way merge, 6 passes, cost 14,000,000 block transfers", big == 14000000, f"{big}")
tmp = one("SELECT NVL(MAX(temp_space), 0) FROM plan_table WHERE statement_id = 'OPT_sort_order'")
check("7 the sample tables are sorted in memory: ORDER BY on a 13-block table needs no temporary disk space", tmp == 0, f"temp space {tmp} bytes")

# ---- report
if "--write" in sys.argv:
    os.makedirs(OUT, exist_ok=True)
    L = ["QUERY OPTIMIZATION EVIDENCE (Elmasri chapters 18 and 19). Generated by bonus/build/test_optimizer.py --write; read only.",
         "Oracle shows the plan chosen by its cost-based optimizer; a hint in the query forces the other method so both can be compared.",
         "Costs are the optimizer's estimate (an internal unit), not seconds.",
         "POINT 1 THE PIPELINE: Oracle parses the statement, rewrites it (the transformer: for example a subquery becomes the view VW_SQ_1 joined to the outer block, see [sq_unnested]),",
         "estimates rows and cost from the catalog statistics (the Rows and Cost columns below), picks the cheapest plan, and then executes it.",
         "POINT 2 THE MISNOMER: the optimizer finds a good plan, not the best one: it works from estimates (see point 15: it expects 14 rows for a date range where 27 qualify).",
         "A case with a hint shows an alternative the optimizer would not choose by itself; the gate compares its cost with the natural plan, and checks that the same rows come back.", ""]
    for key, c in CASES.items():
        L += [f"[{key}]  outline point {c['point']}: {c['method']}", c["title"], "SQL: " + c["sql"], "", display(key), "", "-" * 100, ""]
    L += ["POINT 15 SELECTIVITY: condition, rows of the table, rows that really qualify, rows the optimizer expected, selectivity real / estimated", ""]
    for label, table, cond, n, actual, est in SEL:
        L.append(f"  {label:32} {table}.{cond[:60]:60} table {n:5}  real {actual:5} ({actual / n:6.3f})  estimated {est} ({(est or 0) / n:6.3f})")
    L += ["", "POINT 10 EXTERNAL SORT COST (block transfers): b blocks, nB buffers, nR initial runs, dM way merge, passes, cost", ""]
    for t, b, nb, r, d, p, c, s in SORT:
        L.append(f"  {t:30} b={b:8}  nB={nb:3}  nR={r:7}  dM={d:3}  passes={p}  cost={c}")
    L += ["", "POINT 7: the sample tables are a few blocks, so Oracle sorts them in memory (plan temp space = 0). The rows with hypothetical sizes show what the formula gives when a sort does not fit."]
    L += ["", "POINT 3 QUERY BLOCKS: the query blocks Oracle splits a statement into (unnested subquery: the outer block and the view VW_SQ_1)", ""]
    for key in ("sq_unnested", "sq_filter"):
        cur.execute("SELECT DISTINCT qblock_name FROM plan_table WHERE statement_id = :s ORDER BY 1", s="OPT_" + key)
        L.append(f"  {key:12} " + ", ".join(r[0] for r in cur.fetchall() if r[0]))
    L += ["", "POINT 14 CATALOG STATISTICS (USER_TABLES, USER_TAB_COL_STATISTICS): rows, blocks, distinct values, histogram type", ""]
    for tb, col in (("PAYMENT", None), ("PAYMENT", "PAYMENT_METHOD"), ("PAYMENT", "CREATED_AT"), ("PARKING_SESSION", None), ("MONTHLY_PERMIT", "PERMIT_STATUS"), ("VEHICLE", "PLATE_NUMBER")):
        if col is None:
            cur.execute("SELECT num_rows, blocks, avg_row_len FROM user_tables WHERE table_name = :t", t=tb)
            r = cur.fetchone()
            L.append(f"  {tb:16} rows {r[0]:5}  blocks {r[1]:3}  average row length {r[2]} bytes")
        else:
            cur.execute("SELECT num_distinct, num_nulls, histogram, num_buckets FROM user_tab_col_statistics WHERE table_name = :t AND column_name = :c", t=tb, c=col)
            r = cur.fetchone()
            L.append(f"  {tb + '.' + col:32} distinct values {r[0]:5}  nulls {r[1]:3}  histogram {r[2]} ({r[3]} buckets)")
    L += ["", "POINT 15 FORMULA: for an equality condition without a histogram the optimizer takes selectivity = 1 / (number of distinct values), estimated rows = selectivity * rows of the table.",
          "With a histogram (PAYMENT.PAYMENT_METHOD above) it uses the real frequency of the value, which is why the first row of the selectivity table is exact.", ""]
    L += ["", "POINT 11, S5 (clustering): clustering factor of an index = how well the table rows follow the index order (near the block count = clustered; near the row count = scattered)", ""]
    for ix in ("PK_PAYMENT", "IX_PAYMENT_CREATED_AT", "IX_PAYMENT_CASH_DRAWER_SESSION", "IX_PARKING_SESSION_VEHICLE_ID"):
        cur.execute("SELECT i.clustering_factor, t.blocks, t.num_rows FROM user_indexes i JOIN user_tables t ON t.table_name = i.table_name WHERE i.index_name = :i", i=ix)
        r = cur.fetchone()
        L.append(f"  {ix:34} clustering factor {r[0]:5}  (table: {r[1]} blocks, {r[2]} rows)")
    L += ["", "NOT SHOWN: S2 (binary search on an ordered file), S5 (clustering index) and S7a (bitmap index): the tables are Oracle heap tables with B-tree indexes only.", ""]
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
