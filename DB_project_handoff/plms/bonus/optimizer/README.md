# Query optimization in the Makany PLMS (Elmasri chapters 18 and 19)

Query optimization means: the database returns the **same rows**, but chooses a cheaper way to get them. This folder and the files named below are where chapters 18 and 19 show up in the code. The part about statistics, indexes and rewritten views was started by KAHRABH; the gate and the evidence were added when it was merged.

## What is in the code

| Outline point (self-study) | Where it is in the project |
|---|---|
| 14 Catalog statistics | `bonus/sql/14_optimizer_stats.sql` (`DBMS_STATS.GATHER_SCHEMA_STATS` with histograms), run last by `r3/build/rebuild.sh` |
| 11, 12 Selection methods S1 to S10 (numbering of section 18.3) | the 12 query-optimization indexes in `r3/build/ddl.py` (`OPT_INDEXES`, written to `r3/sql/03_indexes.sql`); cases S1, S3, S4, S6, S7b (functional index, also with `CASE`), S8 (individual index), S9 (composite index), S10 (intersection of record pointers) in `bonus/build/optimizer_cases.py` |
| 13 Disjunctive selection | cases `or_concat`, `or_bitmap`, `or_natural`, `or_full` |
| 3, 4 Query blocks, correlated and uncorrelated subqueries | cases `sq_unnested`, `sq_filter`, `sq_uncorrelated`; the views in `bonus/sql/07_views.sql` where a per-row subquery became a `LEFT JOIN` |
| 5, 6 Semi-join, anti-join | cases `semi_nl`, `semi_hash`, `anti_nl`, `anti_hash`, `anti_notin` (`EXISTS`, `NOT EXISTS`, `NOT IN`); R4 reports 9b and 13 use `NOT EXISTS` |
| 7 to 10 External sorting | cases `sort_order` (in memory) and `sort_big` (about 96 MB of temporary space in the plan); the merging passes are simulated and the cost 2b + 2b*passes is checked against the book example (b = 1024, nB = 5: 10240) in `bonus/build/test_optimizer.py` |
| 15 Selectivity | `test_optimizer.py` compares the optimizer's row estimate with the real count |
| 16 How the optimizer chooses | cases `join_natural`, `join_merge` (sort-merge join J2), `join_hash`, `join_nl`: the plan without a hint is the cheapest of the three |
| 1, 2 Pipeline, "misnomer" | explained in the header of `plans.txt`; the gate shows that the optimizer works from estimates (for a date range it expects 14 rows and 27 qualify) |

Not shown, because the tables are Oracle heap tables with B-tree indexes: S2 (binary search on an ordered file), S5 (clustering index; the evidence prints the clustering factor instead) and S7a (bitmap index).

## Other changes made for speed (same answers)
- `bonus/sql/07_views.sql`: seven views read a second table once with a `LEFT JOIN` instead of running a subquery for every row. This is safe only because the joined column is `UNIQUE` (`UK_PARKING_SESSI_RESERVATION_I`, `UK_LOST_TICKET_REPOR_TICKET_ID`, `UK_PAYMENT_VIOLATION_ID`) or because the subquery is grouped first. If one of those `UNIQUE` constraints is dropped, the views would repeat rows.
- `bonus/sql/11_exit_fee.sql`, `12_kiosk.sql`, `r3/sql/04_triggers.sql`: fewer small queries per call; the kiosk finds a car through `IX_VEHICLE_PLATE_NORM` and the sparse index of open stays.
- `bonus/gui/plms_db.py`: the row limit is a bind variable, and the privileges of a screen are read once.
- `bonus/sql/13_lot_map.sql`: the lot clock is read only for occupied spaces.
- Not merged: the rewrite of R4 reports 2 to 16. The R4 queries, their relational algebra, the screenshots and `verify_ra.py` belong together, and they stay as in `r4/build/reports_def.py`.

## Evidence
- `bonus/build/test_optimizer.py` is the 12th gate (57 checks, read only). It checks the statistics and indexes, the plan of every case, that hinted and natural plans return the same rows, that the optimizer picks the cheaper plan, the selectivity estimates and the external sort cost.
- `bonus/optimizer/plans.txt` holds the execution plan of every case, written by `test_optimizer.py --write`; `bonus/optimizer/demo.sql` holds the same cases to run in SQL Developer.
- Examples from the plans (the cost is Oracle's estimate, not seconds): the correlated subquery costs 11 when Oracle turns it into a join and 502 when it must run once per row; an index range scan costs 4 against 5 for a full scan on a range that selects about 3% of a small table (the margin is thin because the table has 13 blocks); for the join of sessions and payments the chosen hash join costs 10, the sort-merge join 12 and the nested-loop join 865.

## How to run
```bash
.venv/bin/python DB_project_handoff/plms/bonus/build/test_optimizer.py            # the gate
.venv/bin/python DB_project_handoff/plms/bonus/build/test_optimizer.py --write    # also writes plans.txt and demo.sql
```
The database must be running (`./db-on.sh`) and built with `r3/build/rebuild.sh` (this also gathers the statistics).

## Status (Elmasri chapters 18 and 19 in the code)
- Statistics, indexes, plan cases, equal-rows checks: **Fixed** (the S-method numbers were corrected after a review against the book) (gate passes; a negative test with one index made invisible failed the 3 checks that need it).
- Speed (measured 20 Dec with `bonus/build/measure_optimizer.py`, on the sample data of about 8,900 rows; it compares the old view text from git with the view now in the database, by the number of rows as well as the rows themselves): all 7 views return the same rows as before, but they run in about 0.1 to 3.5 ms either way, so the rewrite is not faster in real time. The optimizer's cost estimate falls for `v_drawer_expected` (473 to 15) and `v_report_revenue_monthly` (48 to 36), rises for `v_reservation_state` (3 to 8), and the measured time for `v_drawer_expected` is 0.9 ms against 0.7 ms. The speed-ups in KAHRABH's first notes (5 to 17 times) are therefore **not confirmed** and are not used in any document.
- The kiosk plate lookup (for a car that is parked now): 0.04 ms with the plate index and the open-stay index, 0.15 ms without the plate index only, 0.35 ms without both (full scans, hash join). The gain is real but tiny at this size; it is the chapter 18 and 19 topic (statistics, indexes, unnesting) that matters when the tables grow.
- Kiosk concurrency: two kiosks paying for one plate at the same moment are tested in `test_kiosk.py` (one payment is written, the other kiosk gets the message "This car has just been paid or has left"). Without the row lock the test fails with a raw `ORA-00001`: **Fixed**. The test cannot force the two calls to overlap, so a run where they happen one after the other also passes; it is the missing-lock run that shows the overlap happens.
- The four foreign-key indexes that the new composite indexes made redundant are no longer created (`ddl.py` skips a foreign-key index when a query-optimization index starts with the same column): **Fixed**; the schema has 82 foreign-key indexes, not 86.
- R4 reports 3a and 16 use `SYSDATE`; after the last date of the sample data they return no rows: **Open**, a stated limit (changing them means new screenshots and algebra).
