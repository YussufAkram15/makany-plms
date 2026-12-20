"""Query-optimization cases (Elmasri 7th edition, chapters 18 and 19), one per topic of the self-study outline.
Method numbers are those of section 18.3: S1 linear search, S2 binary search, S3 primary index or hash key (one record), S4 primary index (several records, ordered), S5 clustering index,
S6 B+-tree secondary index, S7a bitmap index, S7b functional index, and for AND conditions S8 individual index then filter, S9 composite index, S10 intersection of record pointers.
Each case is a read-only query, the outline point it shows and what its EXPLAIN PLAN must contain.  test_optimizer.py runs them as a gate and
writes the readable evidence (bonus/optimizer/plans.txt and bonus/optimizer/demo.sql) with --write.  All dates are fixed, so a plan does not depend on today."""

PAY_RANGE = "p.created_at >= TIMESTAMP '2026-12-17 00:00:00'"      # selective: about 3% of the payments (the optimizer expects 14, 27 really qualify)
JOIN_SQL = "s.entry_time, p.created_at FROM parking_session s JOIN payment p ON p.parking_session_id = s.parking_session_id"

# key -> dict(point, method, title, sql, ops=[...must appear], objs=[...must appear], no_ops=[...must not appear])
CASES = {
    # ---- 11 and 12: selection (S1 to S10)
    "s1_linear": dict(point="11", method="S1 linear search", title="Full table scan, every block is read",
        sql=f"SELECT /*+ FULL(p) */ * FROM payment p WHERE {PAY_RANGE}", ops=["TABLE ACCESS FULL"], objs=["PAYMENT"]),
    "s3_pk_one": dict(point="11", method="S3 primary index, one record", title="Primary key equality: one index probe",
        sql="SELECT * FROM vehicle WHERE vehicle_id = 10", ops=["INDEX UNIQUE SCAN"], objs=["PK_VEHICLE"]),
    "s4_pk_range": dict(point="11", method="S4 primary index, ordered records", title="Primary key range: the leaves are read in order",
        sql="SELECT * FROM parking_session WHERE parking_session_id BETWEEN 100 AND 120", ops=["INDEX RANGE SCAN"], objs=["PK_PARKING_SESSION"]),
    "s6_secondary": dict(point="11", method="S6 B+-tree secondary index", title="Range on a secondary index (new index IX_PAYMENT_CREATED_AT)",
        sql=f"SELECT /*+ INDEX(p IX_PAYMENT_CREATED_AT) */ * FROM payment p WHERE {PAY_RANGE}", ops=["INDEX RANGE SCAN"], objs=["IX_PAYMENT_CREATED_AT"]),
    "s6_unique": dict(point="11", method="S6 B+-tree secondary index", title="Equality on a unique secondary index",
        sql="SELECT * FROM customer WHERE email = 'x@example.com'", ops=["INDEX UNIQUE SCAN"], objs=["UK_CUSTOMER_EMAIL"]),
    "s7b_function": dict(point="11", method="S7b functional index", title="Plate lookup ignoring case and spaces (new functional index on REPLACE(UPPER(plate_number), ' ', ''))",
        sql="SELECT * FROM vehicle WHERE REPLACE(UPPER(plate_number), ' ', '') = 'ABC1234'", ops=["INDEX RANGE SCAN"], objs=["IX_VEHICLE_PLATE_NORM"]),
    "s7b_sparse": dict(point="11", method="S7b functional index (CASE expression, sparse)", title="Open stays only: the index key is NULL, so not stored, once exit_time is set",
        sql="SELECT parking_session_id FROM parking_session WHERE CASE WHEN exit_time IS NULL THEN parking_space_id END = 5", ops=["INDEX RANGE SCAN"], objs=["IX_SESSION_OPEN_SPACE"]),
    "s8_individual": dict(point="12", method="S8 conjunctive selection, individual index", title="One condition uses an index, the other is checked on the rows found (filter)",
        sql="SELECT * FROM payment WHERE cash_drawer_session_id = 5 AND payment_method = 'CASH'", ops=["INDEX RANGE SCAN"], objs=["IX_PAYMENT_CASH_DRAWER_SESSION"]),
    "s9_composite": dict(point="12", method="S9 conjunctive selection, composite index", title="Two conditions answered by one composite index (status, end date)",
        sql="SELECT * FROM monthly_permit WHERE permit_status = 'ACTIVE' AND end_date BETWEEN DATE '2026-12-20' AND DATE '2027-01-19'", ops=["INDEX RANGE SCAN"], objs=["IX_PERMIT_STATUS_END"]),
    "s10_pointers": dict(point="12", method="S10 conjunctive selection, intersection of record pointers", title="Two single-column indexes: their record pointers (rowids) are intersected",
        sql="SELECT /*+ INDEX_COMBINE(p IX_PAYMENT_CREATED_AT IX_PAYMENT_CASH_DRAWER_SESSION) */ * FROM payment p WHERE p.cash_drawer_session_id = 5 AND p.created_at >= TIMESTAMP '2026-10-01 00:00:00'",
        ops=["BITMAP AND", "BITMAP CONVERSION FROM ROWIDS"], objs=["IX_PAYMENT_CREATED_AT", "IX_PAYMENT_CASH_DRAWER_SESSION"]),
    # ---- 13: disjunctive selection
    "or_concat": dict(point="13", method="Disjunction as a union of two searches", title="OR: each condition uses its own index, the results are concatenated",
        sql="SELECT /*+ USE_CONCAT */ * FROM vehicle WHERE vehicle_id = 10 OR REPLACE(UPPER(plate_number), ' ', '') = 'ABC1234'",
        ops=["CONCATENATION", "INDEX UNIQUE SCAN", "INDEX RANGE SCAN"], objs=["PK_VEHICLE", "IX_VEHICLE_PLATE_NORM"]),
    "or_bitmap": dict(point="13", method="Disjunction as a union of record pointers", title="OR: the rowids of both indexes are merged (BITMAP OR)",
        sql="SELECT /*+ NO_EXPAND */ * FROM vehicle WHERE vehicle_id = 10 OR REPLACE(UPPER(plate_number), ' ', '') = 'ABC1234'",
        ops=["BITMAP OR"], objs=["PK_VEHICLE", "IX_VEHICLE_PLATE_NORM"]),
    "or_natural": dict(point="13, 16", method="Optimizer's own choice for the OR", title="The same OR without a hint: the optimizer takes the cheapest of the two plans above",
        sql="SELECT * FROM vehicle WHERE vehicle_id = 10 OR REPLACE(UPPER(plate_number), ' ', '') = 'ABC1234'"),
    "or_full": dict(point="13", method="Disjunction, no index on both sides", title="OR on a small table: one linear scan is cheapest",
        sql="SELECT * FROM monthly_permit WHERE permit_status = 'SUSPENDED' OR end_date = DATE '2026-12-31'", ops=["TABLE ACCESS FULL"], objs=["MONTHLY_PERMIT"]),
    # ---- 3 and 4: query blocks, correlated and uncorrelated subqueries
    "sq_unnested": dict(point="3, 4", method="Correlated subquery, unnested", title="Sessions longer than the average stay of their own vehicle: the optimizer turns the subquery into a join",
        sql="SELECT s.parking_session_id FROM parking_session s WHERE s.exit_time - s.entry_time > (SELECT AVG(x.exit_time - x.entry_time) FROM parking_session x WHERE x.vehicle_id = s.vehicle_id)",
        ops=["HASH JOIN", "HASH GROUP BY"], objs=["VW_SQ_1"], no_ops=["FILTER"]),
    "sq_filter": dict(point="4", method="Correlated subquery, nested-loop style", title="The same query with unnesting forbidden: the subquery is evaluated per outer row (FILTER; Oracle reuses the result for equal vehicle ids)",
        sql="SELECT /*+ NO_UNNEST(@sq) */ s.parking_session_id FROM parking_session s WHERE s.exit_time - s.entry_time > (SELECT /*+ QB_NAME(sq) */ AVG(x.exit_time - x.entry_time) FROM parking_session x WHERE x.vehicle_id = s.vehicle_id)",
        ops=["FILTER", "SORT AGGREGATE"]),
    "sq_uncorrelated": dict(point="4", method="Uncorrelated subquery", title="The inner query does not use the outer row, so it is evaluated once",
        sql="SELECT s.parking_session_id FROM parking_session s WHERE s.entry_time > (SELECT MAX(x.entry_time) - INTERVAL '7' DAY FROM parking_session x)",
        ops=["SORT AGGREGATE"], no_ops=["FILTER"]),
    # ---- 5 and 6: semi-join and anti-join
    "semi_nl": dict(point="5", method="Semi-join", title="EXISTS: customers that have a reservation (stop at the first match)",
        sql="SELECT c.customer_id FROM customer c WHERE EXISTS (SELECT /*+ NL_SJ */ 1 FROM reservation r WHERE r.customer_id = c.customer_id)", ops=["NESTED LOOPS SEMI"]),
    "semi_hash": dict(point="5", method="Semi-join", title="The same EXISTS as a hash semi-join",
        sql="SELECT c.customer_id FROM customer c WHERE EXISTS (SELECT /*+ HASH_SJ */ 1 FROM reservation r WHERE r.customer_id = c.customer_id)", ops=["HASH JOIN SEMI"]),
    "anti_nl": dict(point="6", method="Anti-join", title="NOT EXISTS: customers without a reservation",
        sql="SELECT c.customer_id FROM customer c WHERE NOT EXISTS (SELECT /*+ NL_AJ */ 1 FROM reservation r WHERE r.customer_id = c.customer_id)", ops=["NESTED LOOPS ANTI"]),
    "anti_hash": dict(point="6", method="Anti-join", title="The same NOT EXISTS as a hash anti-join",
        sql="SELECT c.customer_id FROM customer c WHERE NOT EXISTS (SELECT /*+ HASH_AJ */ 1 FROM reservation r WHERE r.customer_id = c.customer_id)", ops=["HASH JOIN ANTI"]),
    "anti_notin": dict(point="6", method="Anti-join", title="NOT IN gives the same anti-join (both columns are NOT NULL)",
        sql="SELECT c.customer_id FROM customer c WHERE c.customer_id NOT IN (SELECT /*+ NL_AJ */ r.customer_id FROM reservation r)", ops=["NESTED LOOPS ANTI"]),
    # ---- 7 to 10 and 16: sorting, join algorithms, the choice of a plan
    "join_natural": dict(point="16", method="Optimizer's own choice", title="Sessions joined to payments, no hint: the cheapest plan is chosen",
        sql=f"SELECT {JOIN_SQL}"),
    "join_merge": dict(point="16", method="Sort-merge join (J2)", title="Both inputs are sorted on the join column (SORT JOIN), then merged (MERGE JOIN)",
        sql=f"SELECT /*+ LEADING(p s) USE_MERGE(s) */ {JOIN_SQL}", ops=["MERGE JOIN", "SORT JOIN"]),
    "join_hash": dict(point="16", method="Hash join", title="The same join with a hash table on the smaller input",
        sql=f"SELECT /*+ LEADING(p s) USE_HASH(s) */ {JOIN_SQL}", ops=["HASH JOIN"]),
    "join_nl": dict(point="16", method="Nested-loop join", title="The same join, one index probe per outer row",
        sql=f"SELECT /*+ LEADING(p s) USE_NL(s) */ {JOIN_SQL}", ops=["NESTED LOOPS"]),
    "sort_order": dict(point="7", method="Sorting a table", title="ORDER BY on a column without an index: the whole table is sorted (in memory: 13 blocks)",
        sql="SELECT * FROM parking_session ORDER BY entry_time DESC, vehicle_id", ops=["SORT ORDER BY", "TABLE ACCESS FULL"]),
    "sort_big": dict(point="7", method="External sorting", title="A sort that does not fit in memory: 740,000 rows are sorted, the plan needs about 96 MB of temporary disk space",
        sql="SELECT * FROM payment a, payment b ORDER BY a.created_at, b.payment_id", ops=["SORT ORDER BY", "MERGE JOIN CARTESIAN"], temp=True),
}

# the same rows must come back whatever the access path or algorithm (the optimizer changes the cost, never the answer)
SAME_ROWS = [("s1_linear", "s6_secondary"), ("or_concat", "or_bitmap"), ("or_natural", "or_concat"), ("sq_unnested", "sq_filter"), ("join_merge", "join_hash"),
             ("join_hash", "join_nl"), ("semi_nl", "semi_hash"), ("anti_nl", "anti_hash"), ("anti_nl", "anti_notin")]

# point 15: a condition, the table it is on (selectivity = rows that qualify / rows of the table)
SELECTIVITY = [
    ("equality, 3 distinct values", "payment", "payment_method = 'CARD'"),
    ("equality, few distinct values", "monthly_permit", "permit_status = 'ACTIVE'"),
    ("range on a date", "payment", "created_at >= TIMESTAMP '2026-12-17 00:00:00'"),
    ("primary key equality", "vehicle", "vehicle_id = 10"),
    ("two conditions (AND)", "payment", "payment_method = 'CARD' AND created_at >= TIMESTAMP '2026-11-01 00:00:00'"),
]

# point 10: external sorting of these tables (b = blocks from the catalog)
SORT_TABLES = ["parking_session", "payment", "audit_log"]
SORT_BIG = [1024, 10000, 1000000]       # blocks of a table that really needs an external sort (the sample tables are tiny: Oracle sorts them in memory)
SORT_BUFFERS = [3, 5, 10]
BOOK_SORT = dict(b=1024, nB=5, nR=205, dM=4, passes=4, cost=10240)       # the worked example of section 18.2 (written as literals on purpose)
